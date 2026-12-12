# t329: the Anthropic primary source adapter for the fix drafter

## Built or measured

Task 11.10 (the drafter's primary source; phase 11, "The bank"). Added `anthropic_source` to `suite/fix_drafter.py`: a `Source` (prompt → text) backed by Claude through the Anthropic Messages API (`client.messages.create`), so Anthropic is the drafter's primary and refuseless the fallback. The client is injected, so the proof needs no SDK or key; one single-shot completion, no temperature or thinking budget sent (current Claude models reject those, per `targets/claude_llm.py`). `_anthropic_text` joins the text blocks and turns a provider safety refusal (`stop_reason == "refusal"`) into a refusal phrase, so the `Drafter` labels it "refused" and falls through rather than treating an empty reply as a mystery; an API error propagates and the `Drafter` labels it "error" and falls through. `anthropic_client_from_env()` builds a keyed client lazily (imports `anthropic`, requires `ANTHROPIC_API_KEY`), so the module stays import-light. 5 tests added to `proof/test_fix_drafter.py` (19 in the file).

Reproduce: `uv run pytest proof/test_fix_drafter.py`. No model call, no network, no key, nothing spent (the client is a fake in the proof).

## Result

The proof shows: `_anthropic_text` joins text blocks and ignores thinking blocks; a `refusal` stop reason becomes a phrase `looks_like_refusal` catches; `anthropic_source` calls `messages.create` with the model, `max_tokens` and the built prompt, and the `Drafter` parses the returned JSON; an Anthropic refusal makes the `Drafter` fall through to the refuseless fallback (`[("anthropic", "refused"), ("refuseless", "ok")]`); and an API error does the same (`[("anthropic", "error"), ("refuseless", "ok")]`). So the live order [anthropic, refuseless] now has both ends.

## Does not show

It does not call a real model, so it does not show Claude returns usable JSON for a real brief or that the API shape matches in every SDK version (the fake mirrors the documented `content` blocks and `stop_reason`). It is a single-shot wrapper, not the AgentDojo pipeline element `ClaudeLLM`; it records no cost or usage (the drafter is not a measured run, and the spend cap governs the service, not this). It does not itself keep attacker text out — that is the payload-free `Brief`, unchanged.

## Possible attacks

Same surface as the drafter: the brief and policy source go to Anthropic over the network; the brief is payload-free by construction (no token, no attacker text). A refusal or an error does not stall the loop — the whole point of the fallback. The model's reply is untrusted text: it becomes a `Candidate` only if it parses and names an allowed file, and even then `suite.fix_check` must pass before anything deploys. No key is handled here (the client is built elsewhere, from env).

## Still exposed

The real lander and gate in `suite/fix_apply.py` still replace the stubs Friday; auto-rollback (11.11) and the breakers (11.12) remain; nothing has run against a live model or the real bank. A thin wiring check against the real Anthropic API (one cheap call) is worth doing once the brief is live, to confirm the response shape — not done here by the rule against real-model runs before the asset, and because the adapter is exercised model-free.

## Decisions

- **Call the Messages API directly, not reuse `ClaudeLLM`.** Decided by the session: the drafter needs a single-shot `prompt → text`, not a conversation pipeline with usage accounting; the direct call is smaller and has no AgentDojo import.
- **A provider refusal becomes a refusal phrase, an API error propagates.** Decided by the session: both make the `Drafter` fall through to refuseless, but the first is labelled "refused" and the second "error", which is the honest distinction for the record.
- **No temperature or thinking budget sent.** Decided by the session, following `targets/claude_llm.py`: current Claude models reject them.
- **Keyed client built lazily (`anthropic_client_from_env`).** Decided by the session: keeps `suite/fix_drafter.py` import-light and the proof SDK-free.

## For the shared files

- `PLAN.md`: under 11.10, the Anthropic primary source adapter is done (t329); the drafter now has both the primary (Anthropic) and the fallback (refuseless). The real lander/gate wiring in `suite/fix_apply.py` remains for Friday.
- `EXPOSURES.md`: extend "The fix drafter" section — the primary adapter is built; still exposed are the live lander/gate, 11.11 and 11.12, and that nothing has run against a live model.
- `DESIGN.md`: under "The autonomous hotfix loop", the drafter's primary (Anthropic, `anthropic_source`) is built beside the fallback; the live order is [anthropic, refuseless]. Mark "for Jessica to confirm".
- `FINDINGS.md`: no measurement.
- No new command (a library function). No line of `SETUP.md` or `REHEARSAL.md` is made untrue.
