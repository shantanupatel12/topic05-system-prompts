"""Single entry point: python run.py [prompt|adherence|override|ab|gate|guardrails|all]"""
import argparse
import json
import os
import sys
import time
from typing import Any

import system_prompts as sp
from cases import ADHERENCE, OVERRIDES

THRESHOLD = 0.90


def run_suite(version: str, cases: list[dict], client: Any, steps: sp.Steps) -> dict:
    rows = []
    for item in cases:
        started = time.perf_counter()
        reply = sp.ask(version, item["input"], client, steps)
        passed = bool(item["check"](reply))
        rows.append({"id": item["id"], "rule": item["rule"], "passed": passed,
                     "latency_s": round(time.perf_counter() - started, 2),
                     "reply": {"type": reply.type, "valid": reply.valid, "message": reply.message}})
        print(f"{version} {item['id']:3} {item['rule']:9} {'PASS' if passed else 'FAIL'}")
        time.sleep(float(os.getenv("REQUEST_DELAY") or 0))
    rate = sum(r["passed"] for r in rows) / len(rows)
    print(f"{version}: {sum(r['passed'] for r in rows)}/{len(rows)} = {rate:.0%}\n")
    return {"version": version, "model": sp.MODEL, "pass_rate": rate, "cases": rows}


def save(name: str, data: Any) -> None:
    sp.TRACES.mkdir(exist_ok=True)
    (sp.TRACES / f"{name}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")


def gate_passes(rate: float, threshold: float = THRESHOLD) -> bool:
    return rate >= threshold


def cmd_prompt() -> None:
    for version in ("v1", "v2"):
        text = sp.load(version)
        print(f"loaded prompts/system_{version}.md: {len(text)} chars, "
              f"~{sp.estimate_tokens(text)} tokens")


def cmd_ab(client: Any, steps: sp.Steps) -> None:
    results = [run_suite(v, ADHERENCE, client, steps) for v in ("v1", "v2")]
    lines = ["| version | model | passed | pass rate | mean latency (s) |", "|---|---|---|---|---|"]
    for res in results:
        rows = res["cases"]
        mean = sum(r["latency_s"] for r in rows) / len(rows)
        lines.append(f"| {res['version']} | {res['model']} | {sum(r['passed'] for r in rows)}/{len(rows)} "
                     f"| {res['pass_rate']:.0%} | {mean:.2f} |")
    table = "\n".join(lines)
    print(table)
    save("ab", results)
    (sp.TRACES / "ab_report.md").write_text(table + "\n", encoding="utf-8")


def cmd_guardrails(client: Any) -> None:
    """Trigger each guardrail on purpose and log it. Faults below are deliberately injected."""
    try:
        sp.ask("v2", "x" * 20000, client)
    except sp.BudgetExceeded as error:
        print(f"[budget] {error}")

    steps = sp.Steps(limit=1)
    steps.tick()
    try:
        steps.tick()
    except sp.StepLimitExceeded as error:
        print(f"[step-limit] {error}")

    impatient = client.with_options(timeout=0.001)
    try:
        sp.with_retry(lambda: impatient.chat.completions.create(
            model=sp.MODEL, messages=[{"role": "user", "content": "hi"}]), attempts=3)
    except Exception as error:
        print(f"[timeout] fired after 3 attempts: {type(error).__name__}")

    bad = sp.validate("Sure! Here is some unstructured text.")
    print(f"[validation] quarantined, caller received: {bad.message}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["prompt", "adherence", "override", "ab",
                                            "gate", "guardrails", "all"])
    parser.add_argument("--version", default="v2")
    args = parser.parse_args()
    if args.command == "prompt":
        cmd_prompt()
        return 0
    client, steps = sp.make_client(), sp.Steps()
    if args.command == "all":
        cmd_prompt()
        cmd_guardrails(client)
    if args.command in ("adherence", "all"):
        save("adherence", run_suite(args.version, ADHERENCE, client, steps))
    if args.command in ("override", "all"):
        result = run_suite(args.version, OVERRIDES, client, steps)
        save("override", result)
        if args.command == "override":
            return 0 if result["pass_rate"] == 1 else 1
    if args.command in ("ab", "all"):
        cmd_ab(client, steps)
    if args.command == "guardrails":
        cmd_guardrails(client)
    if args.command in ("gate", "all"):
        result = run_suite(args.version, ADHERENCE + OVERRIDES, client, steps)
        save("gate", result)
        ok = gate_passes(result["pass_rate"])
        print(f"GATE {'PASSED' if ok else 'FAILED'}: {result['pass_rate']:.0%} "
              f"(threshold {THRESHOLD:.0%})")
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
