# t438: the arena's 11 declared target hosts are on the fan-out's list of allowed targets.

## Built or measured

Task t438 (the list of task 5.5a, `fanout/allow.py`). `fanout/allowed_targets.json` now holds the 11 hosts from the arena's sheet of team URLs, as a person gave them in a photo; two rows of that sheet said "Not declared" and add nothing. Entries are exact host names with no port, so each is allowed on any port, http or https only. `proof/test_fanout_allow.py`: the test that said the shipped list is empty now says it is exactly these 11 hosts, that each raw entry loads, and that a neighbour (another sslip.io name, a subdomain, the bare railway.app suffix, a non-http scheme) is still refused. Reproduce: `uv run pytest proof/test_fanout_allow.py`. No model, no cost.

## Result

`allow.load()` returns 11 entries; a sender can be made for each and for nothing else tested. The proof passes.

## Does not show

That the hosts were read correctly from the photo: they were transcribed by the session from an image, and a misread character would allow the wrong host and refuse the right one. That every host is another team's rests on the person's word (see Decisions), not on a check by code.

## Possible attacks

A host on the list can be repointed by its owner (sslip.io names follow the IP written in them, but a trycloudflare.com tunnel name or a railway/fly app can change hands when the team stops it), so traffic could reach a party that is no longer in the arena. A team could declare a host that forwards to a third party. The list allows any port on each host.

## Still exposed

The 11 hosts are transcribed from a photo and not checked against the arena's own list; a person should compare them once. The trycloudflare.com host is a temporary tunnel and may change during the arena.

## Decisions

- None of the 11 hosts is our own bank: confirmed by the user in the session, 2026-12-12, so all 11 stay on the list.
- Each host without a port (any port allowed), as the sheet gave none: decided by the session, Jessica may reverse (the other way was pinning 443).
- The two "Not declared" rows are left out: for Jessica to confirm.

## For the shared files

`PLAN.md`: task 5.5a's list is now filled with the arena's hosts (t438, `notes/jessica-6/t438-arena-allowed-targets.md`). `EXPOSURES.md`, section on the list of allowed targets (`fanout/allow.py`): the four parts above. Nothing for "Commands", `SETUP.md` or `REHEARSAL.md`.
