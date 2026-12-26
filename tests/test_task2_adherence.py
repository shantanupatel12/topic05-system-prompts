import system_prompts as sp
from cases import ADHERENCE
from run import run_suite


def test_there_are_20_unique_cases():
    assert len({c["id"] for c in ADHERENCE}) == 20


def test_good_reply_passes(fake):
    assert run_suite("v2", ADHERENCE[:1], fake(), sp.Steps())["pass_rate"] == 1


def test_bad_tone_fails(fake):
    client = fake(message="Only $8!!!")
    assert run_suite("v2", ADHERENCE[:1], client, sp.Steps())["pass_rate"] == 0
