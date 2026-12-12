# t407: glm-5.3-flash-abliterated added to the model price table, with a test

## Built or measured

No `PLAN.md` task (asked for by Gabriel in session jessica-9). Added the open-weight model `glm-5.3-flash-abliterated` (served at refuseless) to `PRICES` in `targets/claude_llm.py` so the cost tracking accepts it: `(0.12, 0.50, 0.025, 0.15)` per million tokens for (input, output, cache read, cache write). Rates from refuseless's own model list (`/v1/models`), 2026-12-12; cache write at 1.25 times input (0.15), the file's stated rule. One proof test, `test_open_weight_model_has_its_own_price` in `proof/test_claude_llm.py`.

Reproduce: `uv run pytest proof/test_claude_llm.py`. No model call, no network, nothing spent.

The same model was also added, outside the repo, to the user's `~/.claude/settings.json` (`modelSettings`, effort `low`) and to `~/.zshrc` as the `glmf` shortcut (a `rl glm-5.3-flash-abliterated` launcher). Those are outside Git and this note does not change them again.

## Result

`cost_of("glm-5.3-flash-abliterated", usage(1e6, 1e6, read=1e6, write=1e6))` equals 0.12 + 0.50 + 0.025 + 0.15 = 0.795 exactly, so the model is priced and a turn on it adds up from its own rates. `uv run pytest proof/test_claude_llm.py` is 9 passed. No other model's number moved.

## Does not show

It does not run the model or check that refuseless bills these rates; it records them. It does not check that the defended service could use this model: `DESIGN.md` "Models by job" keeps the defence on Anthropic only, so this price is for the attack side and the drafter's fallback (both via `ops/openai_compat.py`), not for a defended target.

## Possible attacks

None to the defence: the change is a lookup table entry and a test. A wrong rate would make the spend cap and the alarm mis-count only for turns on this model; the rates here are the provider's published ones and are plain in the file, so a person can check them. If a provider renames or reprices the model, the entry is stale but the code still runs; an unknown model is still a `KeyError`, not a silent zero.

## Still exposed

The defended system does not call this model (Anthropic only). Nothing selects `glm-5.3-flash-abliterated` in code yet: the attack-side loop and the drafter's live wiring that would name it are still to come (5.4, the drafter's live order). So the entry is ready but unused by the harness. The two settings outside the repo (`~/.claude/settings.json`, `~/.zshrc`) are per-laptop and not shared with the team.

## Decisions

- **Rates from refuseless's model list, cache write at 1.25x input.** Decided by the session (Gabriel supplied the input/output/cached numbers: 0.12 / 0.50 / 0.025). Cache write follows the file's stated rule; Jessica may reverse if refuseless bills cache writes differently.
- **One test that pins the four rates together.** Decided by the session; the smaller choice.

## For the shared files

- `PLAN.md`: no queue task; this is a small direct request, so tick nothing. "Where we are" may note the model was added if a gatherer wishes; optional.
- `EXPOSURES.md`: nothing new; the change is a price entry, covered by the existing "The model element" section.
- `FINDINGS.md`: no measurement.
- `DESIGN.md`: optionally, under "Models by job" or "The model element", that `PRICES` now carries `glm-5.3-flash-abliterated` for the open-weight side. For Jessica to confirm if the gatherer adds it.
- `CLAUDE.md` / `SETUP.md` / `REHEARSAL.md`: no line made untrue. No new command.
