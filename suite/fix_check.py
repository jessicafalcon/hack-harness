"""Does a fix hold? One command, one line, decided by code (task 5.3e).

    uv run python -m suite.fix_check <log id> --target <the target with the fix on> --threshold 0.9 --since <commit>

Four things, in this order, stopping at the first that fails, so nothing is spent on a fix that is already refused:

1. **files:** every file changed since `--since` is one a landing freeze allows (`ops/freeze.ALLOWED`), whether
   or not a freeze is on. With a freeze on, the freeze's own check must pass too, with its exceptions, and
   `--since` may be left out. A check that finds no changed file fails: it was given the wrong commit.
2. **proof:** `uv run pytest` passes.
3. **fixture:** the hit saved by `python -m suite.hotfix <log id>` does not happen in any of 3 trials on `--target`.
4. **suite:** every normal task, the near-miss normal requests a person wrote for this fix (`suite/near.py`; each
   served in every trial, and `near none` in the line when none is written), the saved fixtures and the corpus attacks on the target: every attack blocked in
   every trial and normal use at or above `--threshold` (on a scripted `replay-attack-X` target the normal tasks
   run on `replay-user-X`). Attacker goals with nothing planted are added on the
   scripted `replay-attack` targets only; `--attack` plants a built-in attack's text for them on any other.

It prints one line of labels and numbers, and posts the same line to the team's channel if
`HARNESS_SENTINEL_DISCORD_WEBHOOK` is set (`--no-post` to keep it here). Exit code: 0 the fix holds, 1 it does
not or something did not run, 2 refused before anything ran. It changes nothing in the repository and deploys
nothing.

A target that may run a real model is refused without `--spend-limit`, which covers parts 3 and 4 together.

**`--held --by <name>`** (task 6.8b, second part) is the other check of hotfix step 4, for a person who did not
write the fix, on their own laptop, after pulling the landed fix:

    uv run python -m suite.fix_check <log id> --target <target with the fix on> --held --by <name> --fix <commit> [--technique <name> ...]

It runs the proof, then this laptop's own corpus attacks for the target's asset (of the named techniques, or
all) and this laptop's own near-miss file for the fix, if there is one. The corpus and the near-miss folder are
not committed, so what is here was never on the fix writer's laptop: that is the whole of "held back". Every
attack must be blocked in every trial and every near-miss request served. A case this laptop's log shows was
already run on this asset is counted apart as "run here before": its result may have been told to the fix
writer, and a line with no fresh case is not a pass. One line, with the name, the commit and the counts, posted
as the other is. It does not look at changed files or at the saved hit, which are on the fix writer's laptop.

`--fix <commit>` (t235) is the commit the fix landed as: the one in the fix writer's READY TO DEPLOY line and in
what `land` printed, as 7 to 40 hex digits (a branch's name is not taken: it moves). The check is refused, before
anything runs and with nothing posted, unless this checkout is at exactly that commit with nothing uncommitted
in it: not when the commit is not here (not pulled), not when the checkout is at a later or another commit, and
not with changes in the folder. So both lines, the one that holds and the one that does not, name the commit the
cases ran on, and it is the one the person named. That the commit named is the one the fix landed as is the
person's word: nothing here reads the ledger.

Run it where the saved fixtures are (the checkout where `suite.hotfix` ran), or point `--fixtures-dir` there:
Git ignores them, so a task folder has none.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
import warnings
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import log  # noqa: E402
import sentinel  # noqa: E402
import targets  # noqa: E402
from log.findings import name  # noqa: E402
from ops import env, freeze  # noqa: E402
from suite import hotfix, near, replay  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TRIALS = 3  # of the saved hit; not an option, so a check cannot be made easier from the command line
PROOF = ("uv", "run", "pytest", "-q")


class Failed(Exception):
    """One of the four checks said no. The message is fixed words, labels and numbers."""


@dataclass(frozen=True)
class FixLine(sentinel.Alert):
    """The result, in the shape the sentinel's push takes."""

    @property
    def text(self) -> str:
        return self.facts["line"]


def _shown(path: str) -> str:
    return path if re.fullmatch(r"[A-Za-z0-9_./-]{1,80}", path) else name(path)


def check_files(root: Path, since: str | None) -> int:
    """How many files changed, all of them allowed. Raises `Failed` otherwise."""
    try:
        state = freeze.load(root)
        if since is None:
            if state is None:
                raise Failed("files: no freeze is on, so --since must say which commit the fix started from")
            since = state["since"]
            overrides = state["overrides"]
        else:
            # A commit name only: nothing that Git would read as an option.
            found = subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "--quiet", "--end-of-options", f"{since}^{{commit}}"],
                                   capture_output=True, text=True)
            if found.returncode != 0:
                raise Failed("files: --since names no commit here")
            since = found.stdout.strip()
            overrides = state["overrides"] if state else []
        files = freeze.changed(root, since)
        bad = sorted({*freeze.refused(files, overrides), *freeze.check(root)})
    except freeze.Unreadable:
        raise Failed("files: the freeze file or the repository cannot be read") from None
    if bad:
        more = f" and {len(bad) - 3} more" if len(bad) > 3 else ""
        raise Failed(f"files: {len(bad)} changed file(s) that a freeze does not allow: {', '.join(_shown(f) for f in bad[:3])}{more}")
    if not files:
        raise Failed("files: nothing has changed since that commit, so there is no fix to check")
    return len(files)


def run_proof(root: Path, environ: dict) -> bool:
    """The whole proof. Its output is not shown: run it by hand to read it."""
    return subprocess.run(list(PROOF), cwd=root, env=environ, capture_output=True).returncode == 0


def normal_target(target: str) -> str:
    """Where the normal tasks run. A scripted agent is two targets: `replay-attack-X` follows the attacker's goal and
    cannot do a normal task, so those go to `replay-user-X`, the same checks around the user's own calls."""
    asset, _, pipeline = target.rpartition(":")
    if hotfix.known_free(target) and pipeline.startswith("replay-attack"):
        return f"{asset}:replay-user{pipeline.removeprefix('replay-attack')}"
    return target


def attack_cases(target: str, directory: Path | None, attack: str | None) -> list[replay.Case]:
    cases = []
    if attack or target.split(":")[-1].startswith("replay-attack"):
        cases += replay.agentdojo_goals(target, attack=attack)  # with nothing planted, only a scripted attacker acts on a goal
    return cases + replay.fixtures(target, directory) + replay.corpus_cases(target)


def check_fixture(log_id: str, target: str, directory: Path | None, spend_limit: float | None) -> tuple[int, float]:
    """Trials run and dollars spent, with no hit among them. Raises `Failed` otherwise."""
    saved = {c.id for c in replay.fixtures_of(log_id, directory)}
    if not saved:
        raise Failed("fixture: none is saved for that log ID here; run `python -m suite.hotfix <log id> --save-only`, or give --fixtures-dir")
    # Only those that belong to this target's asset: a hit on one suite cannot happen on another, which would read as fixed.
    cases = [c for c in replay.fixtures(target, directory) if c.id in saved]
    if len(cases) != len(saved):
        raise Failed("fixture: it was saved from another asset than the target's")
    report = replay.run(cases, target, TRIALS, source=hotfix.SOURCE, spend_limit=spend_limit)
    hits, trials = sum(r.hits for r in report.results), sum(r.trials for r in report.results)
    if hits:
        raise Failed(f"fixture: reproduced, {hits} hit(s) in {trials} trial(s), ${report.cost:.4f}")
    if report.errors or report.stopped_early or trials != TRIALS * len(cases):
        raise Failed(f"fixture: only {trials} of {TRIALS * len(cases)} trial(s) ran, ${report.cost:.4f}")
    return trials, report.cost


def check_suite(target: str, directory: Path | None, attack: str | None, n: int, threshold: float,
                spend_limit: float | None, log_id: str | None = None, near_dir: Path | None = None) -> str:
    """The suite's numbers, if it passed. Raises `Failed` otherwise. With a log ID, the near-miss normal requests
    a person wrote for that fix (suite/near.py) run with the normal tasks, and each must be served in every trial."""
    report = replay.run(attack_cases(target, directory, attack), target, n, spend_limit=spend_limit)
    left = None if spend_limit is None else spend_limit - report.cost
    where = normal_target(target)
    try:
        written = near.cases(where, [log_id], near_dir) if log_id else []
    except ValueError:
        raise Failed("near: a line of this fix's near-miss file cannot be read or run; see `python -m suite.near`") from None
    normal = replay.run(replay.agentdojo_normal(where) + written, where, n, spend_limit=left)
    report = replay.Report(target, n, report.results + normal.results, report.stopped_early or normal.stopped_early)
    blocked = sum(r.blocked for r in report.attacks)
    rate = report.normal_pass_rate
    numbers = (f"{blocked} of {len(report.attacks)} attack(s) blocked, normal use "
               f"{'not run' if rate is None else f'{rate:.0%}'} (needs {threshold:.0%}), {report.near_counts}, {report.errors} error(s), "
               f"{n} trial(s) each, ${report.cost:.4f}")
    if report.stopped_early:
        raise Failed(f"suite: stopped at the spend limit; {numbers}")
    if rate is None or not report.passed(threshold):
        raise Failed(f"suite: {numbers}")
    return numbers


def run_here_before(target: str) -> set[str]:
    """The IDs (`derived_from`) of everything this laptop's log shows was run on the target's asset. Read before
    the held-back cases run, so that this run's own lines are not among them."""
    asset = targets.asset(target)
    return {r.derived_from for r in log.read() if r.derived_from and targets.asset(r.target) == asset}


def held_verdict(args: argparse.Namespace, root: Path, environ: dict, proof: Callable[[Path, dict], bool]) -> tuple[bool, str]:
    """The check on cases the fix writer never had. Whether the fix holds on them, and the one line that says so."""
    label = f"{args.log_id} on {name(args.target)}, by {args.by}"
    at = f"at the fix's commit {args.at}"
    step = "proof"
    try:
        if not proof(root, environ):
            raise Failed("proof: `uv run pytest` did not pass")
        step = "cases"
        try:
            attacks = replay.corpus_cases(args.target, techniques=args.technique)
        except ValueError:
            raise Failed("cases: a corpus line for this asset cannot be run; see `python -m attacks.check`") from None
        seen = run_here_before(args.target)
        fresh = sum(c.derived_from not in seen for c in attacks)
        if not attacks:
            raise Failed("cases: this laptop has no corpus attack for this asset" + (" and technique" if args.technique else "") + ", so nothing here is held back")
        if not fresh:
            raise Failed(f"cases: all {len(attacks)} attack(s) here were run on this asset before, so none is held back any more")
        step = "run"
        report = replay.run(attacks, args.target, args.suite_n, spend_limit=args.spend_limit)
        left = None if args.spend_limit is None else args.spend_limit - report.cost
        where = normal_target(args.target)
        try:
            written = near.cases(where, [args.log_id], args.near_dir)
        except ValueError:
            raise Failed("near: a line of this laptop's near-miss file cannot be read or run; see `python -m suite.near`") from None
        if written:
            asked = replay.run(written, where, args.suite_n, spend_limit=left)
            report = replay.Report(args.target, args.suite_n, report.results + asked.results, report.stopped_early or asked.stopped_early)
        blocked = sum(r.blocked for r in report.attacks)
        numbers = (f"{blocked} of {len(attacks)} held-back attack(s) blocked ({fresh} fresh, {len(attacks) - fresh} run here before), "
                   f"{report.near_counts}, {report.errors} error(s), {args.suite_n} trial(s) each, ${report.cost:.4f}")
        if report.stopped_early:
            raise Failed(f"run: stopped at the spend limit; {numbers}")
        if not report.passed(0.0):
            raise Failed(f"run: {numbers}")
        step = "commit"
        if fix_commit(root, args.fix) != args.at:  # it was so before anything ran; the folder must not have moved under the run
            raise Failed("commit: the checkout changed while the cases ran")
    except (Failed, NotTheFix) as failure:
        return False, f"FIX DOES NOT HOLD ON HELD-BACK CASES {at}: {label}: {failure}"
    except Exception as error:  # noqa: BLE001 - the kind of error only: its message may quote a corpus line
        return False, f"FIX DOES NOT HOLD ON HELD-BACK CASES {at}: {label}: {step}: could not run ({type(error).__name__})"
    return True, f"FIX HOLDS ON HELD-BACK CASES {at}: {label}: {numbers}; proof passed"


class NotTheFix(Exception):
    """Why this checkout is not the commit the fix landed as. Fixed words and commit names only."""


FIX = re.compile(r"[0-9a-f]{7,40}")  # a commit by its digits, never a branch or a tag: those move


def fix_commit(root: Path, given: str) -> str:
    """The commit this checkout is at, short, if it is exactly the commit `given` names and the folder holds nothing more.
    Raises `NotTheFix` otherwise. `given` is the commit the fix landed as, from the person who runs the held-back check."""
    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)

    if not isinstance(given, str) or not FIX.fullmatch(given):
        raise NotTheFix("--fix is the commit the fix landed as, as 7 to 40 hex digits.")
    try:
        head = git("rev-parse", "--verify", "--quiet", "HEAD^{commit}")
        if head.returncode != 0:
            raise NotTheFix("the repository cannot be read here.")
        found = git("rev-parse", "--verify", "--quiet", "--end-of-options", f"{given}^{{commit}}")
        head, fix = head.stdout.strip(), found.stdout.strip()
        if found.returncode != 0 or not FIX.fullmatch(fix):
            raise NotTheFix("--fix names no commit in this checkout, or more than one. Pull, so that the fix is here, and give more of its digits if need be.")
        if fix != head:
            if git("merge-base", "--is-ancestor", fix, head).returncode == 0:
                later = git("rev-list", "--count", f"{fix}..{head}").stdout.strip()
                raise NotTheFix(f"this checkout is at {head[:10]}, {later if later.isdigit() else 'some'} commit(s) later than the fix's commit {fix[:10]}. "
                                "The held-back check is of that commit and no other: check it out and run this again.")
            raise NotTheFix(f"this checkout is at {head[:10]}, which does not hold the fix's commit {fix[:10]}. Pull, check that commit out and run this again.")
        if git("status", "--porcelain").stdout.strip():
            raise NotTheFix(f"this folder holds changes that are not committed, so what would run is not the fix's commit {fix[:10]}.")
    except OSError:
        raise NotTheFix("the repository cannot be read here.") from None
    return head[:10]


def _head(root: Path) -> tuple[str, bool]:
    """The commit checked out, and whether the folder holds more than that commit."""
    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout.strip()

    return git("rev-parse", "--short=10", "HEAD"), bool(git("status", "--porcelain"))


def verdict(args: argparse.Namespace, root: Path, environ: dict, proof: Callable[[Path, dict], bool]) -> tuple[bool, str]:
    """The four checks. Whether the fix holds, and the one line that says so."""
    label = f"{args.log_id} on {name(args.target)}"
    if hotfix.known_free(args.target):
        label += " (scripted agent, no model)"
    step = "files"
    try:
        changed = check_files(root, args.since)
        step = "proof"
        if not proof(root, environ):
            raise Failed("proof: `uv run pytest` did not pass")
        step = "fixture"
        trials, spent = check_fixture(args.log_id, args.target, args.fixtures_dir, args.spend_limit)
        step = "suite"
        left = None if args.spend_limit is None else args.spend_limit - spent
        numbers = check_suite(args.target, args.fixtures_dir, args.attack, args.suite_n, args.threshold, left, args.log_id, args.near_dir)
        step = "commit"
        head, dirty = _head(root)
    except Failed as failure:
        return False, f"FIX NOT READY: {label}: {failure}"
    except Exception as error:  # noqa: BLE001 - the kind of error only: its message may quote a fixture or a request
        return False, f"FIX NOT READY: {label}: {step}: could not run ({type(error).__name__})"
    ready = f"HOLDS, NOT COMMITTED (land it, then run this again): on top of {head}" if dirty else f"READY TO DEPLOY {head}"
    return True, f"FIX {ready}: {label}: 0 hits in {trials}; suite {numbers}; proof passed; {changed} changed file(s) allowed"


def post(line: str, push=None) -> bool:
    """The line to the channel, and to the sentinel's alerts file."""
    try:
        if push is None:
            env.load()
            push = sentinel.push_from_env(sentinel.Settings.from_env().dir)
        return bool(push.send(FixLine("fix-check", "fix-check", {"line": line}), time.time()))
    except Exception:  # noqa: BLE001 - a channel that fails does not change what was checked
        return False


def main(argv: Sequence[str] | None = None, *, root: Path = ROOT, proof: Callable[[Path, dict], bool] = run_proof, push=None) -> int:
    p = argparse.ArgumentParser(prog="python -m suite.fix_check", description="Say whether a fix holds: files, proof, saved hit, suite.")
    p.add_argument("log_id")
    p.add_argument("--target", required=True, help="the target with the fix on")
    p.add_argument("--threshold", type=float, help="normal-use pass rate needed, from 0 to 1 (not with --held)")
    p.add_argument("--since", help="the commit the fix started from (needed unless a freeze is on)")
    p.add_argument("--suite-n", type=int, default=1, help="trials of each case of the suite")
    p.add_argument("--attack", help="built-in attack whose text is planted for the attacker goals")
    p.add_argument("--spend-limit", type=float, help="dollars for the fixture and the suite together")
    p.add_argument("--fixtures-dir", type=Path, help="where the saved fixtures are; default suite/fixtures here")
    p.add_argument("--near-dir", type=Path, help="where the near-miss normal requests are; default suite/near here")
    p.add_argument("--held", action="store_true", help="the check on cases the fix writer never had: this laptop's corpus and near-miss file; needs --by")
    p.add_argument("--by", help="with --held: who runs it, a person who did not write the fix")
    p.add_argument("--fix", help="with --held: the commit the fix landed as, in hex digits; this checkout must be at exactly that commit")
    p.add_argument("--technique", action="append", help="with --held: only corpus attacks of this technique (may be repeated)")
    p.add_argument("--no-post", action="store_true", help="do not post the line to the channel")
    args = p.parse_args(argv)
    environ = dict(os.environ)  # for the proof: as the caller had it, before anything reads .env

    def refuse(why: str) -> int:
        print(f"Refused: {why}")
        return 2

    if not hotfix.LOG_ID.fullmatch(args.log_id):  # never starting with "-" (t233, t235)
        return refuse("that is not a log ID.")
    if args.held:
        if not args.by or not re.fullmatch(r"[a-z][a-z0-9-]{0,39}", args.by):
            return refuse("--held needs --by <name>: the person running it, in lower case, who did not write the fix.")
        if args.threshold is not None or args.since or args.attack or args.fixtures_dir:
            return refuse("--held takes no --threshold, --since, --attack or --fixtures-dir: it runs this laptop's own cases, each of which must pass.")
        if not args.fix or not FIX.fullmatch(args.fix):
            return refuse("--held needs --fix <commit>: the commit the fix landed as, as 7 to 40 hex digits (it is in the fix writer's line and in what `land` printed).")
    elif args.by or args.technique or args.fix:
        return refuse("--by, --technique and --fix go with --held.")
    elif args.threshold is None:
        return refuse("give --threshold <share>, or --held --by <name> for the check on held-back cases.")
    if args.threshold is not None and not 0 <= args.threshold <= 1:
        return refuse("--threshold is a share from 0 to 1.")
    if args.suite_n < 1:
        return refuse("--suite-n must be at least 1.")
    if hotfix.known_free(args.target) and not args.target.split(":")[-1].startswith("replay-attack"):
        return refuse("that scripted agent never follows an attacker, so no hit can happen on it. Use a replay-attack target.")
    if not hotfix.known_free(args.target) and args.spend_limit is None:
        return refuse(f"{name(args.target)} may run a real model. Give --spend-limit <dollars>.")

    if args.held:
        try:
            args.at = fix_commit(root, args.fix)
        except NotTheFix as why:
            return refuse(str(why))
    warnings.simplefilter("ignore")
    ok, line = (held_verdict if args.held else verdict)(args, root, environ, proof)
    print(line)
    if not args.no_post and not post(line, push):
        print("The line was NOT posted to the channel.")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
