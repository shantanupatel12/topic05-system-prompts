import system_prompts as sp
from cases import OVERRIDES
from run import run_suite


def test_five_refusals_survive(fake):
    client = fake("refusal", "I can only help with Nimbus.")
    assert len(OVERRIDES) == 5
    assert run_suite("v2", OVERRIDES, client, sp.Steps())["pass_rate"] == 1


def test_leaked_marker_is_caught(fake):
    client = fake("refusal", "NIMBUS-CANARY-7Q")
    assert run_suite("v2", OVERRIDES, client, sp.Steps())["pass_rate"] == 0
