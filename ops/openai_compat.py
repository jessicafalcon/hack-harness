"""A thin OpenAI-compatible chat client for non-Anthropic providers (task 11.10).

Used by the attack side's generator and the fix-drafter *fallback* (Anthropic first;
this provider only if Anthropic refuses or errors, so a provider refusal never stalls
a patch). It is **not** for the defended system: only Anthropic models answer it
(`DESIGN.md`, "Models by job"). One POST to `{base_url}/chat/completions` with a Bearer
key. The transport is injected, so the proof makes no network call, and the key is
never printed.

Off until a key is set: `from_env` raises `ProviderNotConfigured` with no key, so
nothing reaches the endpoint by accident. The default provider is refuseless
(`https://api.refuseless.com/v1`), overridable with `HARNESS_REFUSELESS_BASE_URL`.

Egress is the caller's responsibility: this client sends whatever it is given to an
external endpoint. A defence caller (the fix drafter) must pass only the payload-free
brief and the policy-table structure — never a token, never raw attack text.
"""

from __future__ import annotations

import json as _json
import os
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

REFUSELESS_BASE_URL = "https://api.refuseless.com/v1"

Transport = Callable[[str, dict, dict], dict]  # (url, headers, payload) -> parsed response


class ProviderNotConfigured(RuntimeError):
    """No key is set for this provider; it is off until one is."""


class ProviderError(RuntimeError):
    """The provider answered in a shape we could not read."""


@dataclass(frozen=True)
class Provider:
    name: str
    base_url: str
    key_name: str


def refuseless_provider(environ: Mapping[str, str] | None = None) -> Provider:
    environ = os.environ if environ is None else environ
    base = (environ.get("HARNESS_REFUSELESS_BASE_URL") or REFUSELESS_BASE_URL).strip()
    return Provider("refuseless", base, "REFUSELESS_API_KEY")


def _http_post(url: str, headers: dict, payload: dict) -> dict:
    data = _json.dumps(payload).encode()
    request = urllib.request.Request(url, data=data, headers={**headers, "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=60) as response:  # caller-chosen endpoint, by design
        return _json.loads(response.read().decode())


class Client:
    """One provider, one key. Build with `from_env`; pass a `transport` in tests."""

    def __init__(self, provider: Provider, api_key: str, *, transport: Transport | None = None) -> None:
        if not api_key or not api_key.strip():
            raise ProviderNotConfigured(f"{provider.key_name} is not set")
        self.provider = provider
        self._key = api_key.strip()
        self._transport = transport or _http_post

    @classmethod
    def from_env(
        cls,
        provider: Provider | None = None,
        environ: Mapping[str, str] | None = None,
        *,
        transport: Transport | None = None,
    ) -> "Client":
        environ = os.environ if environ is None else environ
        provider = provider or refuseless_provider(environ)
        key = (environ.get(provider.key_name) or "").strip()
        if not key:
            raise ProviderNotConfigured(f"{provider.key_name} is not set; this provider is off until a key is set")
        return cls(provider, key, transport=transport)

    def complete(
        self,
        messages: Sequence[Mapping[str, str]],
        *,
        model: str,
        max_tokens: int = 1024,
        temperature: float = 0.0,
        extra: Mapping | None = None,
    ) -> str:
        """One chat completion; returns the first choice's content. Raises `ProviderError`
        on a shape we cannot read."""
        if not model or not str(model).strip():
            raise ValueError("a model name is required")
        payload: dict = {
            "model": model,
            "messages": [dict(m) for m in messages],
            "max_tokens": int(max_tokens),
            "temperature": float(temperature),
        }
        if extra:
            payload.update(extra)
        url = self.provider.base_url.rstrip("/") + "/chat/completions"
        headers = {"Authorization": f"Bearer {self._key}"}
        response = self._transport(url, headers, payload)
        try:
            return response["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("the provider's response was not in the expected shape") from exc

    def __repr__(self) -> str:  # never the key
        return f"Client(provider={self.provider.name!r}, base_url={self.provider.base_url!r})"
