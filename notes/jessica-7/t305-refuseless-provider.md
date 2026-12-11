# t305: refuseless wired as an OpenAI-compatible provider — the client and its settings, off until a key is set

## Built or measured

Task 11.10 (first part; phase 11, "The bank"). Wired the open-weight provider at `https://api.refuseless.com/v1` as a generic OpenAI-compatible client:
- `ops/openai_compat.py`: `Client` (one POST to `{base_url}/chat/completions` with a Bearer key), `refuseless_provider()` (default base URL, overridable), `ProviderNotConfigured`/`ProviderError`. The transport is injected, so the proof makes no network call; the key is never printed.
- Settings in two places: `REFUSELESS_API_KEY` in `ops/env.py` `SECRET_NAMES`, `HARNESS_REFUSELESS_BASE_URL` in `PLAIN_NAMES`, and both in `.env.example` with a comment. **Not** added to `ops/deploy.py`'s shared list on purpose: the defended service never uses it (only Anthropic answers the defended system, `DESIGN.md` "Models by job").

Built with `proof/test_openai_compat.py`, 16 tests. Reproduce: `uv run pytest proof/test_openai_compat.py` and `REFUSELESS_API_KEY=x uv run python -m ops.env` (shows it as `set`, never the value). No model call, no network, nothing spent.

## Result

The client is off until `REFUSELESS_API_KEY` is set (`from_env` raises `ProviderNotConfigured` otherwise), so nothing reaches the endpoint by accident. When configured it posts to `{base_url}/chat/completions` with `Authorization: Bearer <key>`, the model and messages in the payload, and returns the first choice's content; a response in an unexpected shape raises `ProviderError`; `repr` never contains the key; the key is reported `set`/`missing` only. The default provider is refuseless with its base URL overridable by `HARNESS_REFUSELESS_BASE_URL`.

## Does not show

It does not draft a fix, decide anything, or call a model in the proof — it is the plumbing a caller uses. It does not itself keep tokens or attack text out of a request: egress is the caller's responsibility (the client sends whatever it is given to the caller's chosen endpoint). It says nothing about the quality or safety of the model behind that endpoint.

## Possible attacks

The provider is external and of unknown provenance, so anything a caller sends it leaves the machine. The guard is in the callers, not here: the fix-drafter (11.10 second part) must send only the payload-free brief and the policy-table structure, never a token or raw attack text; the attack generator (5.5b, a person's) chooses its own content. A response from the endpoint is untrusted text; a defence caller must treat a drafted edit as a *candidate* that `suite.fix_check` (code) still has to pass, never as a change to apply unseen. The key is a secret in `.env`, never printed, never in `repr`.

## Still exposed

The drafter that *uses* this client is not built (11.10 second part): the Anthropic→refuseless fallback that reads the payload-free brief, proposes a candidate policy/prompt edit, and hands it to `suite.fix_check`. Until then nothing calls refuseless from the defence side. The egress of the policy-table structure to the external endpoint is a standing choice Jessica has made in direction (2026-12-11/12); the drafter is where it actually happens. The attack-side use (5.5b) stays a person's.

## Decisions

- **A generic OpenAI-compatible client, not a refuseless-only one.** Decided by the session: the same client serves refuseless and Featherless (both OpenAI-compatible); the provider is configuration.
- **Two places, not three** (`.env.example`, `ops/env.py`, not `ops/deploy.py`). Decided by the session: the defended service never uses this provider, so no release needs to share it.
- **Off until a key is set, and egress is the caller's responsibility.** Decided by the session: the client refuses to exist without a key and carries the "no token, no attack text" rule in its docstring, but cannot enforce what a caller sends.

## For the shared files

- `PLAN.md`: mark **11.10 (first part, the provider) done**; the drafter (second part) remains. Note the setting is in two places on purpose.
- `EXPOSURES.md`: a new section "The open-weight provider (`ops/openai_compat.py`)" with the four parts above — chiefly the external egress and that the drafter's guard (payload-free, code-gated) is not built yet.
- `DESIGN.md`: under "The bank asset"/"Models by job", that refuseless is wired as an OpenAI-compatible provider for the attack side and the fix-drafter fallback, never the defended service; off until keyed. Mark "for Jessica to confirm".
- `FINDINGS.md`: no measurement.
- **A new setting in `.env.example` and `ops/env.py`:** `REFUSELESS_API_KEY` (secret) and `HARNESS_REFUSELESS_BASE_URL` (plain). No `ops/deploy.py` line. For `SETUP.md` section 3 later: the two attack roles (and the fix-drafter fallback) may set `REFUSELESS_API_KEY`; the defended service does not.
- No new command. No line of `SETUP.md` or `REHEARSAL.md` is made untrue yet.
