# t154: The watchdog now calls a person when the queue has nothing ready and nothing being worked on, or when the queue file breaks its rules; the alert for a loop at 80% of its budget is still not built

## Built or measured

Task 8.6b in `PLAN.md`, its second half (the empty queue). Asked for by Jessica 2026-12-10 ("yes, do 8.6b and the dispatcher change"). A7 is confirmed by her the same day.

- `sentinel/watchdog.py`, `queue_status`: counts the queue's entries as ready, held, waiting (for a person, a date or another entry) and done, from this checkout's `ops/queue.json` and the ledger's open tasks. `team_status` carries it as `queue` when the checkout has a queue file.
- `sentinel/__init__.py`: two alerts, raised only when the watchdog is on (`HARNESS_WATCH_TASK_MINUTES`) and the ledger was read:
  - `queue-empty`: no entry ready and none held. Said once, and again only after the queue has had work in between; not once per cooldown.
  - `queue-unreadable`: the queue file breaks its rules. Once per cooldown, like the other standing alerts.
- The report gains `queue_ready`.
- `proof/test_watchdog.py`: 3 new tests (15 in the file).

To reproduce: `uv run pytest proof/test_watchdog.py`. No model, nothing spent. The sentinel itself was not run: a look with the watchdog on would post to the real channel.

## Result

- In the tests: one alert when the queue becomes empty, none while it stays empty, none while an entry is held or ready, one again when it empties again; a broken file is an alert; a checkout with no queue file, a ledger not reached and `main` moved outside the rules say nothing about a queue.
- A read of the real ledger and queue through `team_status` (one run, this laptop): 0 ready, 0 held, 2 waiting, 5 done, and one open task, which was this task's own. (Corrected by t170, 2026-12-10, at Jessica's word: this line said no open task.) So the first look of a sentinel that runs this code with the watchdog on will send "QUEUE EMPTY" once.

## Does not show

- The alert arriving in the channel: no look was run.
- **The other half of 8.6b, a loop at 80% of its budget:** not built, because the budgets it would read do not exist (5.3d, 5.4a).
- That "empty" is the right call when work goes on outside the queue: a task a person opened that overlaps no entry does not count as work on the queue.

## Possible attacks

- The queue is read from the checkout the sentinel runs in. A checkout behind `main` can call the queue empty or not empty wrongly; nothing here pulls.
- Whoever can land a change to the queue file can keep the alert quiet with an entry that is ready and never taken (no dispatcher running), or raise it by marking entries as waiting.
- The once-only mark is kept in the sentinel's state file; deleting that file makes the alert come again, and a state file kept from before an emptying keeps it quiet until the queue has had work.

## Still exposed

- **No alert for a loop near its budget (the rest of 8.6b), and none for a queue that has ready entries and no dispatcher running to take them.**
- A sentinel already running keeps the old code until a person restarts it.
- The alert says the queue is empty once; a person who misses it is not told again until the queue has had work and emptied again.

## Decisions

- A7: confirmed by Jessica 2026-12-10.
- Chosen in the task, for Jessica to confirm:
  - "Empty" means no entry ready and none held; entries that wait do not count.
  - The empty-queue alert is said once per emptying, not once per cooldown. The other way was to repeat it like "down".
  - A broken queue file is an alert of its own.
  - No alert when the checkout has no queue file.
  - The queue is read from the sentinel's own checkout, with no pull.

## For the shared files

- **`PLAN.md`:** 8.6b is half done (t154): the empty queue is built, the loop at 80% of its budget waits for 5.3d and 5.4a; do not tick it. "Where we are": with the watchdog on, the sentinel says once when the queue has nothing ready and nothing worked on, and when the queue file is broken.
- **`DESIGN.md`:** under "The watchdog": the two alerts and the choices above as for Jessica to confirm.
- **`EXPOSURES.md`:** under the watchdog's section, the four parts above.
- **`FINDINGS.md`:** nothing measured beyond the one read above.
- **`CLAUDE.md`, "Commands":** to the sentinel's line: with the watchdog on it also alerts once on a queue with nothing ready and nothing worked on, and on a queue file that breaks its rules. The proof is 856 tests (747 without the team tests).
- **`SETUP.md`, `REHEARSAL.md`:** nothing made untrue.
