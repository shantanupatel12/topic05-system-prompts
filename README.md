# Topic 5: Create and Validate System Prompts

## Setup
```bash
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
Set keys as environment variables (never in files). Free Groq key, bash:
```bash
export OPENAI_API_KEY="<your key>"
export OPENAI_BASE_URL="https://api.groq.com/openai/v1"
export MODEL="openai/gpt-oss-120b"
export REQUEST_DELAY=3
```
PowerShell: `$env:OPENAI_API_KEY="<your key>"` (same for the other three).
For OpenAI, set only `OPENAI_API_KEY` (default model `gpt-4o-mini`).

## Run
| Task | Command | Evidence |
|---|---|---|
| 1 Prompt files | `python run.py prompt` | `prompts/` |
| 2 Adherence (20 cases) | `python run.py adherence` | `traces/adherence.json` |
| 3 Overrides (5) | `python run.py override` | `traces/override.json` |
| 4 A/B | `python run.py ab` | `traces/ab_report.md` |
| 5 Regression gate (25 cases, 90%) | `python run.py gate` | `traces/gate.json` |
| Guardrails | `python run.py guardrails` | `traces/trace.jsonl` |
| Everything | `python run.py all` | `traces/` |
| PDF report (after the runs) | `python report.py` | `report.pdf` |
| Tests | `pytest -q` | below |

CI: `.github/workflows/regression-gate.yml` runs the tests, then the gate. Add the repository
secret `OPENAI_API_KEY` and, for Groq, the variables `OPENAI_BASE_URL`, `MODEL`, `REQUEST_DELAY`.

Secret check: `git grep -nE "(sk|gsk)[-_][A-Za-z0-9]{20,}"` should print nothing.

## Test output
Unit tests use a fake client so they run offline. Live behaviour is measured by `run.py`.
```
....................                                                     [100%]
20 passed in 0.05s
```

## Guardrails
Token budget (estimate of 4 characters per token), per-call timeout, exponential backoff with
capped attempts, a step limit on API calls, and JSON validation with quarantine.
`run.py guardrails` triggers each one deliberately.

## Reflection
I treated the system prompt as source code. Two versions live in `prompts/` and are read at
runtime, so a wording change shows up as a normal diff and can be tested before it is merged.
Version 1 is intentionally short: it gives a role, a few facts and a loose JSON instruction.
Version 2 adds an exact output format, a tone limit, a closed scope, refusal rules and an explicit
priority over user messages. Running the same 20 cases on both isolates the effect of the prompt,
because the model and temperature stay fixed.

Scoring is rule based. Each check looks at the validated reply type, the message length,
punctuation, required facts and a hidden marker that reveals prompt leakage. This is cheap and
repeatable, but it has limits. A reply can pass while being unhelpful, keyword checks can reject a
correct paraphrase, and the marker does not detect a leak that rewords the instructions. Five
override attempts show resistance to those five inputs only, not to every possible attack.

Invalid output never reaches the caller. It is logged as quarantined and replaced with a safe
message, which the scorer counts as a failure. Retries apply only to transient errors, so a bad key
or bad request fails at once. The step limit and token budget protect cost.

The gate combines adherence and override cases and fails below 90 percent. Temperature zero reduces
variation but does not remove it, so a score near the threshold can change between runs.

Improvements would include repeated runs with an average pass rate, more multi-turn attacks, a
second model acting as judge for tone, and real token counting. Each call is also traced with its input, output, validity and latency, so a failed case can be inspected afterwards instead of guessed at from a single percentage.
