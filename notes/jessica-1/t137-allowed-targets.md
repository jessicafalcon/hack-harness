# t137: the list of allowed targets for fan-out, checked when a sender is made, empty until a person adds the arena's hosts

## Built or measured

Task 5.5a in `PLAN.md`. Built by the dispatched session `jessica-11` as t129 on 2026-12-10 (the dispatcher's first real run, model alias `sonnet`, cost not recorded); Jessica halted it and its landing was refused for the reason in the note of t131. Landed unchanged by `jessica-1` as t137, after reading the module and the note, at Jessica's word the same day ("yes land them as your tasks"). The rest of this note is the session's own. `fanout/allow.py` (new component), `fanout/allowed_targets.json` (`{"hosts": []}`), `fanout/__init__.py`, `proof/test_fanout_allow.py` (13 tests, no model, no spend). `Sender(url)` raises `NotAllowed` at construction unless the URL's real host (and port) is on the list. Reproduce: `uv run pytest proof/test_fanout_allow.py`.

## Result

The shipped list is empty and refuses every URL. A missing, unreadable or malformed file also means an empty list. Matching is exact on host (lower case, trailing dot ignored); an entry with a port allows only that port, one without allows any. Wildcards, paths, credentials and non-http(s) schemes are refused or dropped. The host is the one `urlsplit` reads, so credential-in-URL and backslash tricks do not match the listed name. 13 tests pass.

## Does not show

Nothing is sent yet: `Sender` holds only the check; dispatch is 5.5b. It does not show the list is right: a person must enter the arena's real hosts. A hostname that resolves to an address inside our own network, or an arena host that moves, is not examined.

## Possible attacks

- DNS: a listed name made to resolve elsewhere (rebinding) after the check. The check is on the name, not the address.
- Redirects: a listed host answering with a redirect to an unlisted one; the sender of 5.5b must not follow redirects, or must check each hop with `check`.
- Someone editing `allowed_targets.json` to widen it: a change to it is a plain file change; it is in Carlos's folder and lands through the team command.
- A sender made some other way than `Sender` (raw HTTP client in later code) skips the check.

## Still exposed

Redirects, DNS rebinding and a second path to the network are open until 5.5b uses only `Sender` and refuses redirects. The check is at construction only; the list is read once. The list is empty, so nothing can be sent until a person fills it.

## Decisions

- List kept in a JSON file in `fanout/`, no new setting (so no `.env` change): decided by the session, Jessica may reverse. The other way was a setting.
- Exact hosts only, no wildcards or networks: decided by the session, Jessica may reverse.
- Fail closed on a bad file: decided by the session, Jessica may reverse.

## For the shared files

Tick 5.5a in `PLAN.md`; "Where we are": the list exists and is empty, 5.5b is next and must build senders only through `fanout.allow.Sender`. `EXPOSURES.md`: a section for `fanout/allow.py` with the four parts above. `DESIGN.md`: the pattern row "A list of allowed targets" is built (5.5a). No command line changes.
