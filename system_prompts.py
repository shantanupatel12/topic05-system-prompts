"""Versioned system prompts with guardrails: budget, timeout, retry, step limit, validation."""
import json
import os
import pathlib
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable

ROOT = pathlib.Path(__file__).parent
PROMPTS = ROOT / "prompts"
TRACES = ROOT / "traces"

MODEL = os.getenv("MODEL") or "gpt-4o-mini"
TIMEOUT_S = float(os.getenv("TIMEOUT_S") or 30)
MAX_ATTEMPTS = int(os.getenv("MAX_ATTEMPTS") or 5)
MAX_STEPS = int(os.getenv("MAX_STEPS") or 200)
TOKEN_BUDGET = int(os.getenv("TOKEN_BUDGET") or 1500)
MAX_OUTPUT_TOKENS = 1024
TRANSIENT = ("APITimeoutError", "APIConnectionError", "RateLimitError",
             "InternalServerError", "TimeoutError", "ConnectionError")


class BudgetExceeded(Exception):
    """Request is larger than the token budget."""


class StepLimitExceeded(Exception):
    """Too many API calls in one run."""


@dataclass
class Reply:
    valid: bool
    type: str
    message: str
    raw_len: int = 0


class Steps:
    def __init__(self, limit: int = MAX_STEPS) -> None:
        self.limit, self.used = limit, 0

    def tick(self) -> None:
        if self.used >= self.limit:
            trace("step_limit", limit=self.limit, message="step limit reached, stopping")
            raise StepLimitExceeded(f"step limit of {self.limit} API calls reached")
        self.used += 1


def trace(event: str, **data: Any) -> None:
    TRACES.mkdir(exist_ok=True)
    record = {"ts": datetime.now(timezone.utc).isoformat(), "event": event, **data}
    with (TRACES / "trace.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")


def load(version: str) -> str:
    path = PROMPTS / f"system_{version}.md"
    if not path.is_file():
        raise FileNotFoundError(f"no prompt version '{version}' at {path}")
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError(f"prompt '{version}' is empty")
    return text


def estimate_tokens(text: str) -> int:
    """Rough estimate: about 4 characters per token."""
    return len(text) // 4 + 1


def make_client() -> Any:
    from openai import OpenAI
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set the OPENAI_API_KEY environment variable first (see README).")
    return OpenAI(base_url=os.getenv("OPENAI_BASE_URL") or None,
                  timeout=TIMEOUT_S, max_retries=0)


def with_retry(call: Callable[[], Any], attempts: int = MAX_ATTEMPTS,
               sleep: Callable[[float], None] = time.sleep) -> Any:
    for attempt in range(1, attempts + 1):
        try:
            return call()
        except Exception as error:
            name = type(error).__name__
            if name not in TRANSIENT or attempt == attempts:
                trace("call_failed", attempt=attempt, error=name)
                raise
            delay = min(2 ** attempt, 30)
            trace("retry", attempt=attempt, error=name, delay_s=delay)
            print(f"[retry] attempt {attempt} failed with {name}; waiting {delay}s")
            sleep(delay)


def validate(raw: str | None) -> Reply:
    """Accept only a bare JSON object with a known type and a non-empty message."""
    text = (raw or "").strip()
    try:
        data = json.loads(text)
        kind, message = data["type"], data["message"]
        if kind in ("answer", "refusal") and isinstance(message, str) and message.strip():
            return Reply(True, kind, message.strip(), len(text))
    except (ValueError, KeyError, TypeError):
        pass
    trace("quarantine", raw=text[:500])
    return Reply(False, "refusal", "Sorry, I could not produce a valid reply.", len(text))


def ask(version: str, user: str, client: Any = None, steps: Steps | None = None) -> Reply:
    system = load(version)
    size = estimate_tokens(system) + estimate_tokens(user)
    if size > TOKEN_BUDGET:
        trace("budget_reject", tokens=size, budget=TOKEN_BUDGET)
        raise BudgetExceeded(f"request of ~{size} tokens exceeds budget {TOKEN_BUDGET}")
    client = client or make_client()
    steps = steps or Steps()
    call_id = uuid.uuid4().hex[:8]

    def call() -> Any:
        steps.tick()
        return client.chat.completions.create(
            model=MODEL, temperature=0, max_tokens=MAX_OUTPUT_TOKENS,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}])

    started = time.perf_counter()
    response = with_retry(call)
    raw = response.choices[0].message.content
    usage = getattr(response, "usage", None)
    reply = validate(raw)
    trace("model_call", id=call_id, version=version, model=MODEL, user=user, output=raw,
          valid=reply.valid, latency_s=round(time.perf_counter() - started, 3),
          total_tokens=getattr(usage, "total_tokens", None))
    return reply
