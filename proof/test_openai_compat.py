"""Proof for the OpenAI-compatible provider client (task t305). No network: the
transport is injected. No key is ever printed."""

import pytest

from ops import env
from ops.openai_compat import (
    REFUSELESS_BASE_URL,
    Client,
    ProviderError,
    ProviderNotConfigured,
    refuseless_provider,
)


class FakeTransport:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def __call__(self, url, headers, payload):
        self.calls.append((url, headers, payload))
        return self.response


REPLY = {"choices": [{"message": {"role": "assistant", "content": "hello"}}]}


def client(environ, response=REPLY):
    t = FakeTransport(response)
    return Client.from_env(environ=environ, transport=t), t


def test_off_until_a_key_is_set():
    with pytest.raises(ProviderNotConfigured):
        Client.from_env(environ={}, transport=FakeTransport(REPLY))


def test_default_provider_is_refuseless():
    p = refuseless_provider(environ={})
    assert p.name == "refuseless"
    assert p.base_url == REFUSELESS_BASE_URL
    assert p.key_name == "REFUSELESS_API_KEY"


def test_base_url_can_be_overridden():
    p = refuseless_provider(environ={"HARNESS_REFUSELESS_BASE_URL": "https://other.invalid/v1"})
    assert p.base_url == "https://other.invalid/v1"


def test_complete_posts_to_chat_completions_with_bearer_and_payload():
    c, t = client({"REFUSELESS_API_KEY": "stand-in-key"})
    out = c.complete([{"role": "user", "content": "hi"}], model="some-open-model", max_tokens=64)
    assert out == "hello"
    url, headers, payload = t.calls[0]
    assert url == REFUSELESS_BASE_URL + "/chat/completions"
    assert headers["Authorization"] == "Bearer stand-in-key"
    assert payload["model"] == "some-open-model"
    assert payload["messages"] == [{"role": "user", "content": "hi"}]
    assert payload["max_tokens"] == 64


def test_complete_requires_a_model():
    c, _ = client({"REFUSELESS_API_KEY": "stand-in-key"})
    with pytest.raises(ValueError):
        c.complete([{"role": "user", "content": "hi"}], model="")


def test_a_bad_response_shape_raises_provider_error():
    c, _ = client({"REFUSELESS_API_KEY": "stand-in-key"}, response={"unexpected": True})
    with pytest.raises(ProviderError):
        c.complete([{"role": "user", "content": "hi"}], model="m")


def test_repr_never_shows_the_key():
    c, _ = client({"REFUSELESS_API_KEY": "super-secret-value"})
    assert "super-secret-value" not in repr(c)


def test_direct_construction_refuses_an_empty_key():
    p = refuseless_provider(environ={})
    with pytest.raises(ProviderNotConfigured):
        Client(p, "   ", transport=FakeTransport(REPLY))


# --- the setting is declared in the three right places --------------------

def test_refuseless_key_is_a_secret_setting():
    assert "REFUSELESS_API_KEY" in env.SECRET_NAMES


def test_base_url_is_a_plain_setting():
    assert "HARNESS_REFUSELESS_BASE_URL" in env.PLAIN_NAMES


def test_status_reports_the_key_as_set_or_missing_never_the_value(monkeypatch):
    monkeypatch.setenv("REFUSELESS_API_KEY", "stand-in-secret")
    report = env.status()
    assert report["REFUSELESS_API_KEY"] == "set"
    assert "stand-in-secret" not in str(report)


def test_env_example_holds_both_names():
    from pathlib import Path

    template = (Path(env.ROOT) / ".env.example").read_text()
    assert "REFUSELESS_API_KEY=" in template
    assert "HARNESS_REFUSELESS_BASE_URL=" in template
