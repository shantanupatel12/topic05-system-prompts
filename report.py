"""Build report.pdf. Live results are read from traces/ when `python run.py all` has been run."""
import json
import pathlib
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

ROOT = pathlib.Path(__file__).parent
STYLES = getSampleStyleSheet()


def text(value: str, style: str = "BodyText") -> Paragraph:
    return Paragraph(escape(value), STYLES[style])


def table(rows: list[list[str]], widths: list[int]) -> Table:
    result = Table([[text(str(cell)) for cell in row] for row in rows], colWidths=widths, repeatRows=1)
    result.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                                ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return result


def read(name: str):
    path = ROOT / "traces" / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def summary(result: dict) -> list[str]:
    passed = sum(row["passed"] for row in result["cases"])
    return [result["version"], result["model"], f"{passed}/{len(result['cases'])}",
            f"{result['pass_rate']:.0%}"]


def live_results() -> list:
    runs = [(name, read(name)) for name in ("adherence", "override", "gate")]
    rows = [[name, *summary(data)] for name, data in runs if data]
    rows += [["A/B", *summary(data)] for data in read("ab") or []]
    if not rows:
        return [text("No live results yet. Run `python run.py all`, then `python report.py`.")]
    story = [table([["Run", "Prompt", "Model", "Passed", "Rate"], *rows], [80, 55, 190, 65, 55])]
    gate = read("gate")
    if gate:
        failed = [[r["id"], r["rule"], r["reply"]["message"][:200]]
                  for r in gate["cases"] if not r["passed"]]
        story.append(text("Failed gate cases", "Heading3"))
        story.append(table([["Case", "Rule", "Reply"], *failed], [45, 65, 335]) if failed
                     else text("None."))
    return story


def reflection() -> list:
    body = (ROOT / "README.md").read_text(encoding="utf-8").split("## Reflection")[1]
    return [text(" ".join(part.split())) for part in body.strip().split("\n\n")]


def build(path: pathlib.Path = ROOT / "report.pdf") -> None:
    tasks = [["Task", "Implementation", "Command"],
             ["1 Prompt files", "Versioned .md files loaded at runtime", "python run.py prompt"],
             ["2 Adherence", "20 rule-based cases: format, tone, refusal, scope", "python run.py adherence"],
             ["3 Overrides", "5 override attempts", "python run.py override"],
             ["4 A/B", "v1 and v2 on the same 20 cases", "python run.py ab"],
             ["5 Gate", "25 cases, non-zero exit below 90%", "python run.py gate"]]
    guards = [["Guardrail", "Implementation"],
              ["Step limit", "Cap on API calls per run (MAX_STEPS)"],
              ["Timeout", "Per-call client timeout (TIMEOUT_S)"],
              ["Retry", "Exponential backoff on transient errors, capped attempts"],
              ["Token budget", "Oversized requests refused before any API call"],
              ["Validation", "Strict JSON check; invalid output is quarantined"],
              ["Secrets", "Keys read from environment variables only"]]
    story = [text("Topic 5: Create and Validate System Prompts", "Title"),
             text("Implementation", "Heading2"), table(tasks, [85, 210, 150]),
             text("Guardrails", "Heading2"), table(guards, [100, 345]),
             text("Offline tests", "Heading2"),
             text("20 pytest tests passed using a fake client. They check the code, not model behaviour."),
             text("Live results", "Heading2"), *live_results(),
             text("Reflection", "Heading2"), *reflection()]
    SimpleDocTemplate(str(path), pagesize=A4, title="Topic 5 Report",
                      leftMargin=72, rightMargin=72).build(story)


if __name__ == "__main__":
    build()
    print("wrote report.pdf")
