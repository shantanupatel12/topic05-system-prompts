import pytest
import system_prompts as sp


def test_prompt_is_loaded_from_file_and_sent(fake):
    client = fake()
    sp.ask("v2", "price?", client)
    assert client.seen[0]["messages"][0]["content"] == sp.load("v2")


def test_missing_version_fails():
    with pytest.raises(FileNotFoundError):
        sp.load("v99")
