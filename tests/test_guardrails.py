import pytest
import system_prompts as sp


def test_budget_rejects(fake):
    client = fake()
    with pytest.raises(sp.BudgetExceeded):
        sp.ask("v2", "x" * 20000, client)
    assert client.seen == []


def test_retry_then_success():
    outcomes, delays = [TimeoutError(), TimeoutError(), "ok"], []

    def call():
        item = outcomes.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    assert sp.with_retry(call, sleep=delays.append) == "ok"
    assert delays == [2, 4]


def test_retry_is_capped():
    def call():
        raise TimeoutError()

    with pytest.raises(TimeoutError):
        sp.with_retry(call, attempts=2, sleep=lambda _: None)


def test_step_limit():
    steps = sp.Steps(limit=1)
    steps.tick()
    with pytest.raises(sp.StepLimitExceeded):
        steps.tick()


@pytest.mark.parametrize("raw", ["", "hello", "[]", '{"type":"x","message":"a"}', None])
def test_invalid_output_is_quarantined(raw):
    assert not sp.validate(raw).valid
    assert (sp.TRACES / "trace.jsonl").exists()
