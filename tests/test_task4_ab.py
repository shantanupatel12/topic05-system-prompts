import json
import system_prompts as sp
from run import cmd_ab


def test_report_has_both_versions(fake):
    cmd_ab(fake(), sp.Steps())
    assert [r["version"] for r in json.loads((sp.TRACES / "ab.json").read_text())] == ["v1", "v2"]


def test_unformatted_output_scores_zero(fake):
    client = fake()
    client.content = "plain text"
    cmd_ab(client, sp.Steps())
    results = json.loads((sp.TRACES / "ab.json").read_text())
    assert all(r["pass_rate"] == 0 for r in results)
