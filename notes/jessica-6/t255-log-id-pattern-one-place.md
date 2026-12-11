# t255: the pattern for a log ID is written once, in `log/__init__.py`, and the five commands that check one use that object

## Built or measured

- Not a numbered task of `PLAN.md`: the item the note of t233 left ("the pattern is copied, not imported from one place"), asked for by Jessica 2026-12-11.
- `log/__init__.py` now holds `LOG_ID`, beside `new_id`, which makes the IDs. `suite/hotfix.py`, `suite/near.py`, `suite/fix_brief.py` and `sentinel/repro.py` take it from there and keep their own name `LOG_ID` for it; `suite/fix_check.py` already used `hotfix.LOG_ID`. No pattern changed: the same text as before. Nothing in `defence/`.
- `suite/near.py` and `sentinel/repro.py` now import `log`; both already ran beside it (the near-miss check reads log lines for "served"; the sentinel reads the log).
- Proof: `proof/test_hotfix.py`, one test changed: the four names are one object, and no file under `log/`, `suite/`, `sentinel/`, `ops/`, `recorder/`, `defence/`, `targets/`, `attacks/` or `fanout/` but `log/__init__.py` holds the pattern's text (either of the two forms it has had).
- Reproduce: `uv run pytest proof/test_hotfix.py` (about 3 seconds, no model, no cost). No real model was run and nothing was spent.

## Result

- 141 tests of the seven proof files of the modules touched pass; the two commands that changed their imports start (`suite.near` on a file that is not there; `sentinel.repro` and `suite.fix_brief` import).
- The proof: 1081 tests, 966 without the team tests: no test added or removed.

## Does not show

- That every place that takes a log ID checks it. `suite.replay`'s `save_fixtures` and `fixtures_of`, and `python -m log reply`, take an ID and are not held to the pattern here; they are reached through commands that check it, or by a person.
- Anything new about behaviour: nothing changed for any input.

## Possible attacks

- **One place to weaken.** A change to `log.LOG_ID` now changes every command at once, where before a test held four copies alike. The test of t233 still lists what must pass and what must not (a leading dash, a slash, a space, 81 characters).
- `log/__init__.py` is on no owner's list and not among the files a freeze allows to change; a loosened pattern would land on the proof alone, and the proof has the cases above.

## Still exposed

- The commands named under "Does not show" that take an ID without the check.
- Next for this session, at Jessica's word: 5.6a.

## Decisions

- **In `log/__init__.py`, beside `new_id`,** not in a new module. For Jessica to confirm.
- **Each module keeps its own name for it** (`hotfix.LOG_ID` and so on), so nothing that reads those names changes. For Jessica to confirm.

## For the shared files

- `PLAN.md`: no numbered task to tick. "Where we are": the log ID pattern is written once (`notes/jessica-6/t255-log-id-pattern-one-place.md`). The line "The proof" is unchanged by this task: 1081 and 966.
- `EXPOSURES.md`: in "A log ID never starts with a dash (t233)", "Possible attacks", "The same rule copied in four files can drift: the test holds the four alike, and a fifth place with its own pattern is not held" is no longer true: it is one object, and the test fails on a second written copy.
- `DESIGN.md`: the decision of t233 "the pattern is copied, not imported from one place … for Jessica to confirm" is replaced by the two above.
- `FINDINGS.md`, "Commands", `SETUP.md`, `REHEARSAL.md`: nothing.
- No correction was made to another record.
