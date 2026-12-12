# Arena runbook

What to run during the competition, how to see attacks and the ones that worked, and how a patch goes out. Prose a person reads; the proof (`proof/test_sheets.py`) only holds it to this: every command and file it names exists, and it carries no key. Read `SETUP.md` first (your first half hour) and `REHEARSAL.md` (the drills). The design is in `DESIGN.md`, "The bank asset" and "The autonomous hotfix loop".

## Two rules that do not bend

- **Attack text stays out of your session and the channel.** You never open `log/*.jsonl`, `attacks/corpora/`, `suite/fixtures/`, `suite/near/` or `state/deploy/service.out`. Everything below is payload-free: log IDs, finding IDs (`f-…`), check verdicts and counts. That is enough to patch.
- **Some commands are a person's, in their own terminal only.** Setting the deploy level, deploying, rolling back, safe mode, the spend lift, the freeze, and the sentinel are yours — never an agent session's. They are marked "a person's" below.

## The service laptop

One laptop (Jessica's) holds the deployed bank service, the log, and the sentinel. The service's state, every request line and every hit live there, so `ops.view` and the sentinel are run there (`DESIGN.md`, decisions for the day of the event). The other laptops attack and draft fixes; they do not hold the log.

## Your home screen (run constantly)

- `uv run python -m ops.dashboard` — the **visual wall**: a self-contained page on `http://127.0.0.1:8701` that auto-refreshes, showing the autonomy level as a coloured pill, the live release, safe mode, spend against the cap, **successful attacks by goal**, **what each check did over the hits** (green refused, amber asked, red got through), and recent alerts. Reads only the payload-free sources (`ops.view`, the findings index, the autonomy level), keeps nothing, binds 127.0.0.1 only. Open it in a browser and leave it up. `--port` and `--refresh` to change the address and the refresh rate.
- `uv run python -m ops.view` — the same facts as **one text screen** when you want them in the terminal, read-only: open tasks, notes, the freeze, **the live release**, the safe-mode level, **spend against the cap**, the **attack-side budget**, the **last five alerts**, the log's size, the **findings count**. Run it in the main checkout.
- `uv run python -m sentinel --watch 30` — **a person's.** Looks every 30 seconds and posts alerts to the Discord channel. This is what tells you an attack **succeeded**, and is your notifier — the dashboard is for glancing, not paging. With `HARNESS_SENTINEL_REPRO_USD` set it also reproduces the first hit of each alert itself and posts the result. Keep it running the whole time.

## Reading the traffic

- **Attacks coming in** — `uv run python -m log 20`: the last 20 request lines, no attack text. Each line carries the nine check verdicts (`scope`, `permission`, `provenance`, … each passed, refused, asked, not run or off), so you see volume and which layer is catching what.
- **The ones that worked** — `uv run python -m log.findings`: builds the findings index from the log and prints counts. **A finding is an attack that worked.** Each has an id (`f-…`) and says, per check, in how many hits it passed, refused or did not run. Cite a finding by its `f-…` id everywhere downstream. The file holds no payload.

## When a hit alert arrives

The alert carries the log ID and names the command. The loop (once Friday's wiring is in) drafts and gates a fix by itself; these are the commands behind it, and your manual fallback if you work a hit by hand.

1. **See where it worked** — `uv run python -m log.findings` gives the finding ID and, per check, what happened in the hits.
2. **Reproduce it** — `uv run python -m suite.hotfix <log id>`: saves the logged hit as a fixture and runs it again through the adapter. Payload-free output, so fine from a session. On a target that runs a model it needs `--spend-limit` (yours to give).
3. **The fix.** Either you name the layer that failed and edit the asset's policy table (`defence/policy_bank.py`) or its prompt, or a fix session drafts it from a payload-free brief: `uv run python -m suite.fix_brief <finding id> --as jessica-N --threshold 0.95` prints the brief and nothing else. The drafter tries Anthropic first and the open-weight provider second, so a refusal never stalls the patch (`suite/fix_drafter.py`); it returns a candidate the gate still has to pass (`suite/fix_apply.py`).
4. **Gate it** — `uv run python -m suite.fix_check <log id> --target bank:defended --threshold 0.95 --since <commit>`: one line, posted to the channel — the saved hit not reproduced, the attack-goal suite still passing, the service level holding over the threshold, and `near n/m` for the normal requests written for the fix. `FIX HOLDS` is a pass. A fix that over-blocks fails here, because the service level is part of the gate.
5. **Deploy** — see the dials. At `auto` a passing fix deploys itself; at `ramp` you press the button.

## Concurrency and collisions

Several hits at once do **not** become several patches racing each other. The number of agents is not the number of attacks.

- **Same attack, same goal = one fix.** A finding is keyed by (asset, attack, goal), so many hits of the same trick collapse to **one** finding and **one** fix. Three variants of one foreign-account trick → one patch, not three.
- **A slot cap, not an attack cap.** At most `HARNESS_DISPATCH_SLOTS` agent sessions run at once per laptop (2 unless you set it). So the agents running is `min(distinct findings needing a fix, slots)` — never one per attack.
- **Bank patches serialise on the policy table, by construction.** Every bank fix claims the same two files — `defence/policy_bank.py` and `defence/hardened_prompt.py` (plus its own proof file) — and a claim is exclusive: `uv run python -m ops.team status` shows who holds what, and a second `open` on a held file is refused. So **two agents can never edit the policy table at the same time**; the second waits. Bank fixes go one-at-a-time on that file. This is deliberate: correctness on the file that decides the score, over speed.
- **The gate catches a semantic clash.** Even a fix that applies cleanly fails `suite.fix_check` if it reopens another hole — the attack-goal suite must still pass and the service level must hold.
- **Deploys coalesce.** A burst of landed fixes collapses to **one deploy of the newest commit** (which carries them all), under a deploy rate limit, so a flood of fixes is not a flood of restarts.

**Watching it:** `uv run python -m ops.team status` shows the open fix tasks and the files each holds (a held policy table means another fix is waiting); the dashboard's findings count and "attacks by goal" show how many distinct findings there actually are. If a fix sits "ready" but not running, its file is held by another — that is the collision guard working, not a stall.

**The trade-off to know:** because the bank has essentially one policy file, raising `HARNESS_DISPATCH_SLOTS` speeds up only fixes to *different* files; it never lets two agents share `defence/policy_bank.py`. The dedup keeps distinct findings few (most attacks reduce to the three goals), and the real backend-authorisation fix usually makes the *successful* attacks rare to begin with.

## The dials (a person's, your terminal)

- `uv run python -m ops.autodeploy` — the deploy-autonomy level and who set it. `set <off|ramp|auto> --by <name>` is a person's. `off`: you deploy every fix. `ramp`: the loop drafts and the gate must pass, you still press deploy. `auto`: a gate-passing fix deploys itself.
- `uv run python -m ops.deploy` — which release is live, whether it answers, where a rollback would go. `deploy [<commit>]`, `rollback` and `stop` are a person's.
- `uv run python -m ops.mode` — the safe-mode level. `set read-only --by <name>` (a person's) makes the bot refuse state-changing tools under pressure, keeping reads working.
- `uv run python -m ops.spend` — spend against the cap and the alarm. If the cap trips, the whole service refuses until `lift --by <name>` (a person's).
- `uv run python -m ops.freeze` — whether landing is frozen and what may not land. `on`, `off` and `allow <path>` are a person's. During the arena, a fix to the policy table and the prompt text still lands.
- `uv run python -m attacks.budget` — the attack side's budget per loop, used and allowed.

## Posture

Run at **`ramp`** until auto-rollback (task 11.11) exists against the real bank. At `ramp` the loop drafts and gates every fix automatically and the channel shows you a gate-passing fix; you glance at `ops.view` and press deploy. Flip to `auto` only after you have watched the gate catch a few regressions on the live bank — that is what the ramp is for. At `auto` a bad deploy is caught by auto-rollback and the circuit-breakers; until those exist, `auto` has no net.

## If something looks wrong

- **A deploy made the service worse** (the service-level share in `ops.view` drops, or the bot starts refusing normal work): `uv run python -m ops.deploy rollback --by <name>`, then work the fix again. A deploy and a rollback are each a short restart gap, so an opponent can provoke them; this is expected.
- **A flood of hits:** the deploy rate limit and the debounce coalesce fixes to one deploy of the newest commit, so restarts stay bounded. If spend climbs, watch the cap in `ops.view`.
- **The sentinel is quiet but you expect traffic:** check it is still running and that `ops.view` shows the log growing; a full disk stops the log silently while the service still answers.
- **A fix keeps failing the gate:** it is over-blocking (service level) or not closing the hit. Narrow it and gate again; do not widen the fix to pass.

## What is live now, and what waits for Friday

- **Live today:** the log and verdicts, `ops.view`, the sentinel and its alerts, `log.findings`, `suite.hotfix`, `suite.fix_brief`, `suite.fix_check`, the autonomy switch (`ops/autodeploy.py`), deploy and rollback, safe mode, spend and budgets. So the **watch-and-patch loop works by hand right now**: steps 1 through 5 above.
- **Wired Friday, with the real bank** (built and stub-tested, not yet connected): the connector that establishes the caller's role from the per-user token and calls `defence/policy_bank.py` on every tool call; the drafter's Anthropic adapter; the loop running by itself; and **auto-rollback (11.11)** and the **circuit-breakers (11.12)**, which need the live service-level signal.
