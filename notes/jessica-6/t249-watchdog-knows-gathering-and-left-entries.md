# t249: the sentinel says once when the dispatcher has given up on an entry or on the gathering, and no longer calls the queue empty while a gathering is open

## Built or measured

- Not a numbered task of `PLAN.md`: the item the note of t197 left ("the watchdog does not know the id `gather`; what it says of a gathering that fails twice was not looked at"), asked for by Jessica 2026-12-11.
- What I found when I looked: after two failed tries the dispatcher leaves an entry, or the gathering, "for a person", and says so only in its own terminal. The watchdog said nothing; and it counted such an entry as ready, so the queue was "not empty" while nothing would ever be started. In the other direction it could call the queue empty while a gathering was at work, since a gathering is no entry of the queue. Read from the code; no dispatcher was run.
- Changed `sentinel/watchdog.py` (nothing in `defence/`):
  - `left_for_a_person` reads the dispatcher's own count of failed tries (`team_dispatch.json` in the Git folder the clone's checkouts share) and gives the entries at `ops.dispatch.TRIES` or more, `gather` among them. It reads one file and changes nothing.
  - `gathering_open`: an open task that holds one of the shared files, whoever started it.
  - `queue_status` no longer counts an entry the dispatcher gave up on as ready; it is counted apart as `left`.
- Changed `sentinel/__init__.py`: a new alert, `entry-left:<id>`: "LEFT FOR A PERSON: the dispatcher on this laptop tried the queue entry 1.2 2 times without a landing and will not start it again …", or "the gathering of the notes that wait". Said once per entry until it is no longer left; a look that could not read the ledger forgets nothing. The queue is not called empty while a gathering is open. With the watchdog on only, as the rest of what it reads from the ledger.
- Proof: `proof/test_watchdog.py`, 5 new tests and 2 changed (two exact tables gained the new keys). Throwaway repositories and stand-in values.
- Reproduce: `uv run pytest proof/test_watchdog.py` (about 4 seconds, no model, no cost). The sentinel was not run. No real model was run and nothing was spent.

## Result

- Two entries left, one of them the gathering: two alerts, each said once over looks hours apart; one that is no longer left and is left again later is said again.
- A look that did not reach the ledger between two looks: the alert is not repeated.
- A stand-in for text as an entry's id, and as a count of tries: neither reaches an alert; the id is shown as a hash.
- With the counts written by the dispatcher's own code in a throwaway clone: an entry tried twice and the gathering are left, an entry tried once is not; the queue's count goes from "1 ready, 1 left" to "0 ready" when the other is left too. Three kinds of damaged file give nothing left, and the read makes no file.
- A queue with nothing ready and a gathering open: no "QUEUE EMPTY"; said when the gathering is over.
- The proof: 1077 tests, 964 without the team tests, counted in the task folder (5 added to 1072 and 959).

## Does not show

- A real dispatcher giving up on a real entry, or the alert arriving in the channel.
- Anything about a dispatcher on another laptop: the count of tries is a file on the laptop that runs the dispatcher, so only a sentinel on the same laptop sees it (8.3b says both run on Jessica's).
- That a task holding a shared file is really a gathering: a review task that claims `PLAN.md` counts the same.

## Possible attacks

- **The file is the sentinel's only word on it:** whoever can write `team_dispatch.json` in the Git folder can raise this alert for any name, or keep it quiet by emptying the file. Names go through the label rule and at most 20 entries are read per look.
- **Making entries fail** (a task that cannot be done, a provider refusal) now calls a person once per entry: 99 entries per range of the queue bounds it, and each is said once.
- **An open task on a shared file silences "QUEUE EMPTY"** for as long as it is open; the alert for a task open too long still fires for it.

## Still exposed

- The alert tells a person to start the dispatcher with `--fresh`, which forgets every entry's tries, not only that one's.
- A damaged count file reads as "nothing left": a silent state. The dispatcher itself treats it the same way and would try everything again.
- Ready entries with no dispatcher running are still not called.

## Decisions

- **The watchdog reads the dispatcher's file** rather than the dispatcher posting its own alert: the dispatcher stays without a push or a webhook. For Jessica to confirm.
- **Said once per entry,** as the empty queue is. For Jessica to confirm.
- **Any open task on a shared file counts as a gathering at work** for the empty-queue alert. For Jessica to confirm.
- **An entry the dispatcher gave up on is not "ready"** in the watchdog's count; `ops.queue` itself still shows it as ready, since the queue does not know about tries. For Jessica to confirm.

## For the shared files

- `PLAN.md`: no numbered task to tick. "Where we are": the watchdog says when the dispatcher has given up on an entry or the gathering (`notes/jessica-6/t249-watchdog-knows-gathering-and-left-entries.md`). The line "The proof": 1077 tests, 964 without the team tests.
- `EXPOSURES.md`: under "The queue in the watchdog (task 8.6b, first half, t154)" or beside it. In "A gathering the dispatcher starts by itself (task 8.8, t197)", if it says the watchdog does not know `gather`, that is no longer true.
- `FINDINGS.md`: t249, the two silent states found (an entry left and counted as ready; the queue called empty during a gathering), read from the code; `uv run pytest proof/test_watchdog.py`.
- `DESIGN.md`: the four decisions, as "for Jessica to confirm", under the watchdog.
- "Commands" in `CLAUDE.md`, the line of `python -m sentinel`: it may add "With the watchdog on it also says once when the dispatcher on that laptop has given up on an entry or on the gathering."
- `SETUP.md`, `REHEARSAL.md`: nothing.
- No correction was made to another record.
