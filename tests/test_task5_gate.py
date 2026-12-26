import sys
import run
import system_prompts as sp


def test_gate_threshold():
    assert run.gate_passes(0.92)
    assert not run.gate_passes(0.88)


def test_gate_fails_the_build(fake, monkeypatch):
    monkeypatch.setattr(sp, "make_client", lambda: fake(message="wrong!"))
    monkeypatch.setattr(sys, "argv", ["run.py", "gate"])
    assert run.main() == 1
