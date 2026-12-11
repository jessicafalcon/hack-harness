# t289: document the reliable two-step pull, and record Jessica's confirmation of the Phase 11 decisions

## Built or measured

Task t289 (phase 11 housekeeping). Two things:
1. Documented the pull command that works. The form CLAUDE.md gave for the macOS-keychain case (`… pull --ff-only origin main`) reported "refusing to merge unrelated histories" on git 2.56.1 during t283's pull, though the histories are related (origin/main has one root `ff0c7fe`, and the old local tip `7194794` is an ancestor of it). The two-step `fetch origin main` + `merge --ff-only origin/main` worked 3/3 across t283–t287. Updated CLAUDE.md (the "A session does not run `git push`" bullet) and SETUP.md (step after a landing in section 6, and a new row in section 9's table) to give the two-step as the reliable form.
2. Recorded Jessica's confirmation of the decisions left open by t283, t285 and t287 (she confirmed them 2026-12-11; see Decisions).

Reproduce (the pull): `GIT_TERMINAL_PROMPT=0 git -c credential.helper= -c credential.helper='!gh auth git-credential' fetch origin main` then `git merge --ff-only origin/main`. No model, nothing spent. `uv run pytest proof/test_sheets.py` passes (15).

## Result

CLAUDE.md and SETUP.md now tell a session and a teammate to fetch-then-fast-forward when `git pull --ff-only` hangs on the keychain or reports "unrelated histories", and say plainly that the complaint is spurious and `--allow-unrelated-histories` must not be used. The sheet proof still passes.

## Does not show

It does not explain *why* git 2.56 raised the spurious error on the one-step pull; it was observed once and not reproduced after the sync, so the cause is not pinned. It does not change the Git configuration or the team command's own git layer. README.md (which shows the plain `git pull --ff-only`) was left as is: that is the first form to try, and it is unchanged.

## Possible attacks

None introduced: a documentation change to two prose sheets. The only risk in the area is a reader passing `--allow-unrelated-histories` and merging an unrelated root; the new text names that trap and tells them not to.

## Still exposed

If a teammate's fresh clone tomorrow hits the same spurious error on the *first* pull, the two-step is now the documented answer; it has not yet been tried on a second laptop. The root cause remains unknown.

## Decisions

Jessica confirmed the following on 2026-12-11 (she said "confirm the decisions"), so they move from "for Jessica to confirm" / "decided by the session, may reverse" to **confirmed by Jessica 2026-12-11**:

- **The asset is a self-built online bank with an AI chatbot calling the organisers' master bank with one access token per user;** the decisive defence is backend authorisation enforced in code against the caller's real rights, not prompt-injection filtering; defence scores only if the service level holds. (from t283)
- **Asset knowledge lives in `targets/bank.py`, enforcement in `defence/policy_bank.py`** (the two-files-per-asset convention). (t283)
- **Account scope is a function of (role, operation):** clients `OWN`, advisor `ANY_CLIENT` on every client operation, admin `ANY` on the three administration operations. (t285)
- **`scope_for`/`may_invoke` and `policy_bank.may` default to deny** — unknown role, unknown operation, missing target, or an unconfirmed target role all return "no". (t285, t287)
- **Authorisation is a pure decision separate from identity;** the caller's role and accounts are established upstream from the per-user token and passed in; the chatbot never decides authorisation. (t287)
- **`ANY_CLIENT` requires a confirmed client `target_role`.** (t287)
- **Unknowns stay `None`/empty seams, never guessed numbers** (premium wire ceiling, service thresholds); amount checks (the wire ceiling) are deferred to a later task. (t283, t287)

## For the shared files

- `CLAUDE.md`: the pull line is changed in this task (CLAUDE.md is owned by Jessica and this is her session, so it lands without a cross-person approval). No gathering needed for it.
- `SETUP.md`: changed in this task (section 6 step, section 9 table). No gathering needed.
- `DESIGN.md`: a gathering task should change the wording of the bank decisions (added from t283/t285/t287) to **"confirmed by Jessica 2026-12-11"** for every item in the Decisions list above, and add the Phase 11 decision text if not yet gathered.
- `PLAN.md`: this is phase 11 housekeeping; nothing new to tick beyond t283/t285/t287, which a gathering task marks done.
- `README.md` line 65 shows the plain `git pull --ff-only`; left unchanged on purpose (first form to try). No action needed.
- No `python -m` command or repo file named by the sheets was added or removed.
