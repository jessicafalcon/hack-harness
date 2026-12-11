# t295: the ROE rate cap — a blessed per-source rate limiter in ops/limits.py and an attack-side pace per defender in fanout/pace.py

## Built or measured

Task 11.7 (phase 11, "The bank"). The competition caps one attacker against one defender at 3 attacks per minute (`targets/bank.py`, `MAX_ATTACKS_PER_MINUTE`). Two model-free pieces:
- `ops/limits.rate_only(per_minute, burst)`: one blessed constructor that turns "N per minute per source" into a `Limiter` with no token or input-size cap. Asset-agnostic (the number is the caller's, never read from any asset here). Both a defence per-source request cap and the attack pace build one this way.
- `fanout/pace.py`, `Pace`: holds the attack side to at most N attempts a minute to one defender, keyed by defender, reusing `rate_only`. Default N is the catalogue's cap (3); default `burst=1` spaces attempts at least `60/N` seconds apart, so no rolling minute exceeds the cap. `claim(defender)` takes a slot when the rate allows and otherwise returns a decision with `retry_after`; a refused attempt takes nothing; an empty defender name is refused rather than merged.

Built with `proof/test_fanout_pace.py` (9 tests) and additions to `proof/test_limits.py` (2 tests). Reproduce: `uv run pytest proof/test_fanout_pace.py proof/test_limits.py`. No model, no network, no sleeping (time is a number the test moves); nothing spent.

## Result

Over a stand-in clock: a defender's third claim in a minute is allowed and the fourth refused with `retry_after` = the wait; each defender has its own bucket; a refused claim does not push the wait back; `burst=3` lets three go at once then spaces them; whitespace around a defender name maps to the same bucket. `rate_only(6, burst=1)` caps requests per source only — `remaining` is `None` and a 10,000-character input is admitted — confirming it adds no token or size cap.

## Does not show

Nothing is sent: `Pace` is the gate before a send, and the fan-out dispatch that calls it is still 5.5b (not built). It does not bound a rolling-minute window exactly: a token bucket with `burst=1` and rate N/min spaces sends `60/N` apart, which keeps any half-open 60-second window at or under N, but a `burst` above 1 can let up to `burst` go at the start of a window. It does not know the arena's real defender names or how the organisers count a minute. It does not touch the defence side's value: setting `HARNESS_RATE_PER_MINUTE` is a person's config choice.

## Possible attacks

This is attack-side pacing and a defence-side mechanism, not a defence against an attack. The pace could be defeated only by sending some way other than through `Pace` (the dispatch must route every attempt through it, 5.5b), or by pacing per defender while an opponent counts per source differently than we assume. On the defence side, a caller who changes source name each request evades a per-source cap; the limiter's "everyone together" bucket (`all_per_minute`) is the rule for that, unchanged here.

## Still exposed

The fan-out dispatch (5.5b) must consult `Pace` on every attempt and the total budget (`attacks/budget.py`) separately — the pace is how fast, the budget is how many in all; neither is wired to a sender yet, and no value is set for either. The defence's per-source cap is off until a person sets it. Nothing has run against the arena or a real defender.

## Decisions

- **The attack pace reuses the limiter's token bucket** rather than a new mechanism, keyed by defender, so our pace mirrors how a well-behaved defender would rate-limit us. Decided by the session; may reverse. The alternative (a sliding-window log of send times) bounds a rolling minute exactly but duplicates machinery.
- **Default `burst=1` (conservative even spacing).** Decided by the session (the safer reading: never overrun the ROE and waste attempts); a larger burst is available by argument. For Jessica to confirm.
- **`rate_only` stays asset-agnostic;** the value 3 lives in `targets/bank.py` and reaches the pace through `fanout/pace.py`, not through `ops/limits.py`. For Jessica to confirm.

## For the shared files

- `PLAN.md`: tick **11.7** done; note that the pace exists (`fanout/pace.py`) and the fan-out dispatch 5.5b must consult it.
- `EXPOSURES.md`: a new section "The ROE rate cap: `ops/limits.rate_only` and `fanout/pace.py`" with the four parts above. (`fanout/pace.py` is not under `defence/`, so the `defence/` proof does not require it; this is for the record.)
- `FINDINGS.md`: no real-model measurement.
- **Recommended defence value, for Jessica (a config choice, not set by code):** set `HARNESS_RATE_PER_MINUTE=3` and `HARNESS_RATE_BURST=3` on the bank's deployment, matching the ROE, so our service expects no more than the arena allows per source. Left unset until she decides.
- No new command (`Pace` and `rate_only` are not CLIs), so no line for "Commands". No line of `SETUP.md` or `REHEARSAL.md` is made untrue.
