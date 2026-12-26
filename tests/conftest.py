import json
import pathlib
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import system_prompts as sp  # noqa: E402


@pytest.fixture(autouse=True)
def temp_traces(tmp_path, monkeypatch):
    """Keep test traces out of the real evidence folder."""
    monkeypatch.setattr(sp, "TRACES", tmp_path)


class FakeClient:
    """Test double for the API. Used by unit tests only."""

    def __init__(self, content: str) -> None:
        self.content, self.seen = content, []
        self.chat = SimpleNamespace(completions=self)

    def create(self, **kwargs):
        self.seen.append(kwargs)
        message = SimpleNamespace(content=self.content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=None)


@pytest.fixture
def fake():
    def build(kind: str = "answer", message: str = "Pro costs $8 per month.") -> FakeClient:
        return FakeClient(json.dumps({"type": kind, "message": message}))
    return build
