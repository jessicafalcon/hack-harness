"""Deploy and rollback for the defended system, as a process on this machine (task 4.3).

What is deployed is always a commit that is already on the line (`origin/main`), so
it has passed the proof on its way in. Its files are copied out of Git into a folder
of their own (a release); the working folder, with whatever is half-done in it, is
never what runs.

    deploy    copy the commit out, start it on a spare port and wait for it to
              answer (the trial). Only then stop the live one and start the new one
              on the real port. A release that does not start never takes the
              service down. If the new one fails on the real port, the old one is
              started again.
    rollback  stop the live release, start the one that was live before it, and
              mark the one left as withdrawn: a later rollback will not go back to
              it, and deploying it again needs `--again`.

A person decides, never code: `deploy`, `rollback` and `stop` refuse unless someone
is at a terminal. The sentinel never calls them (DESIGN.md "Sentinel"). Who calls a
rollback: Ops (DESIGN.md "People").

The service itself is a setting, because the asset is not known yet:

    HARNESS_SERVICE_CMD         the command, run in the release folder. It gets PORT
                                and HARNESS_RELEASE (the commit) in its environment.
    HARNESS_SERVICE_PORT        the real port (default 8700)
    HARNESS_SERVICE_TRIAL_PORT  the spare port for the trial (default: the port + 1)
    HARNESS_SERVICE_HEALTH      address that answers 200 when the service is ready
                                (default http://127.0.0.1:{port}/health)
    HARNESS_SERVICE_WAIT        seconds to wait for that answer (default 30)
    HARNESS_DEPLOY_DIR          releases, the record and the service's output
                                (default state/deploy, which Git ignores)

The spend total, the safe-mode level and the log are shared by every release: the
service is started with HARNESS_SPEND_FILE, HARNESS_MODE_FILE, HARNESS_LOG and
HARNESS_RECORDER_MISSED pointing at this checkout's, so a rollback does not reset the cap or switch safe
mode back to normal. Keys reach the service through the environment (`ops.env`).

    uv run python -m ops.deploy                              # what is live, and where a rollback would go
    uv run python -m ops.deploy deploy [<commit>] --by <name> [--again]
    uv run python -m ops.deploy rollback --by <name> [--to <commit>]
    uv run python -m ops.deploy stop --by <name>
    uv run python -m ops.deploy drill                        # the whole sequence on a stand-in service, timed

The service's output goes to `<dir>/service.out`. It can hold request text: a
session does not read it (principle 6).

Pointing this at another host on Friday night means replacing the five functions
under "the process" (start, stop, alive, port free, healthy); the rules above them
do not change.
"""

from __future__ import annotations

import fcntl
import json
import os
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAMES = ("HARNESS_SERVICE_CMD", "HARNESS_SERVICE_PORT", "HARNESS_SERVICE_TRIAL_PORT", "HARNESS_SERVICE_HEALTH", "HARNESS_SERVICE_WAIT", "HARNESS_DEPLOY_DIR")
KEPT = 50  # past releases kept in the record
STOP_WAIT = 5.0  # seconds a process gets to end before it is killed
PORT_WAIT = 3.0  # seconds a port gets to come free after its process ended


class Refused(Exception):
    """Nothing was changed: the service is as it was."""


@dataclass
class Settings:
    command: list[str] = field(default_factory=list)
    port: int = 8700
    trial_port: int = 0  # 0: the port + 1
    health: str = "http://127.0.0.1:{port}/health"
    wait: float = 30.0
    dir: Path = ROOT / "state" / "deploy"
    repo: Path = ROOT
    line: str = "origin/main"  # only a commit on this may be deployed

    def __post_init__(self) -> None:
        self.trial_port = self.trial_port or self.port + 1
        if self.trial_port == self.port:
            raise ValueError("the trial port must differ from the real port")

    @classmethod
    def from_env(cls, environ=None) -> Settings:
        environ = os.environ if environ is None else environ
        get = lambda name: (environ.get(name) or "").strip()  # noqa: E731
        made = {}
        try:
            if get("HARNESS_SERVICE_CMD"):
                made["command"] = shlex.split(get("HARNESS_SERVICE_CMD"))
            for name, key, kind in (("HARNESS_SERVICE_PORT", "port", int), ("HARNESS_SERVICE_TRIAL_PORT", "trial_port", int),
                                    ("HARNESS_SERVICE_HEALTH", "health", str), ("HARNESS_SERVICE_WAIT", "wait", float), ("HARNESS_DEPLOY_DIR", "dir", Path)):
                if get(name):
                    made[key] = kind(get(name))
        except ValueError as error:
            raise ValueError(f"a deploy setting cannot be read: {error}") from None
        return cls(**made)


@dataclass
class Result:
    did: str  # "deployed" | "rolled back" | "already live" | "stopped"
    commit: str | None
    was: str | None  # the commit that was live before
    downtime: float  # seconds from stopping the old release to the new one answering
    took: float  # seconds for the whole step

    def __str__(self) -> str:
        return f"{self.did}: {(self.commit or 'nothing')[:12]} (was {(self.was or 'nothing')[:12]}); {self.downtime:.1f}s without the service, {self.took:.1f}s in all"


class Deployer:
    def __init__(self, settings: Settings | None = None, clock=time.time) -> None:
        self.s, self._clock = settings or Settings.from_env(), clock
        self._children: dict[int, subprocess.Popen] = {}  # processes this object started, so they can be reaped
        self.file = self.s.dir / "deploy.json"

    # --- the record

    def read(self) -> dict | None:
        """What the record holds, or None if it cannot be trusted. A missing file is a fresh start."""
        if not self.file.exists():
            return {"live": None, "history": [], "withdrawn": []}
        try:
            state = json.loads(self.file.read_text())
        except (ValueError, OSError):
            return None
        good = isinstance(state, dict) and set(state) == {"live", "history", "withdrawn"} and isinstance(state["history"], list) and isinstance(state["withdrawn"], list)
        good = good and all(_entry(e) for e in [*state["history"], *([state["live"]] if state["live"] is not None else [])])
        return state if good else None

    def _write(self, state: dict) -> None:
        state["history"] = state["history"][-KEPT:]
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=1))
        os.replace(tmp, self.file)  # whole file or nothing

    def _locked(self):
        self.s.dir.mkdir(parents=True, exist_ok=True)
        lock = open(self.s.dir / "deploy.lock", "w")  # noqa: SIM115 - held until the caller closes it
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            lock.close()
            raise Refused("another deploy or rollback is running on this machine") from None
        return lock

    def _state(self) -> dict:
        state = self.read()
        if state is None:
            raise Refused(f"the record {self.file} is damaged, so what is running is not known. Find the service's process by hand, stop it, remove the file, and deploy")
        return state

    @staticmethod
    def _previous(state: dict) -> dict | None:
        """Where a rollback goes: the latest release that was live, is not the live one and has not been withdrawn."""
        live = state["live"]["commit"] if state["live"] else None
        return next((e for e in reversed(state["history"]) if e["commit"] != live and e["commit"] not in state["withdrawn"]), None)

    # --- the release: a commit's files, out of Git

    def _git(self, *args: str, binary: bool = False, check: bool = True):
        done = subprocess.run(["git", "-C", str(self.s.repo), *args], capture_output=True, text=not binary)
        if check and done.returncode:
            raise Refused(f"git {args[0]} failed: {(done.stderr if not binary else done.stderr.decode(errors='replace')).strip()[:200]}")
        return done

    def resolve(self, commit: str | None) -> str:
        """The full name of the commit, refused unless it is on the line."""
        found = self._git("rev-parse", "--verify", "--quiet", f"{commit or self.s.line}^{{commit}}", check=False)
        if found.returncode:
            raise Refused(f"no such commit here: {commit or self.s.line}. In the main checkout: git pull --ff-only")
        full = found.stdout.strip()
        if self._git("merge-base", "--is-ancestor", full, self.s.line, check=False).returncode:
            raise Refused(f"{full[:12]} is not on {self.s.line}. Only what has landed is deployed: land it first, then pull")
        return full

    def _folder(self, commit: str) -> Path:
        return self.s.dir / "releases" / commit[:12]

    def _intact(self, folder: Path, commit: str) -> bool:
        """Is every file of the commit in the folder, unchanged. Extra files (an environment, caches) are not looked at."""
        wanted = {}
        for line in self._git("ls-tree", "-r", "-z", commit).stdout.split("\0"):
            if line:
                meta, path = line.split("\t", 1)
                mode, kind, blob = meta.split()
                if kind == "blob" and mode != "120000":
                    wanted[path] = blob
        if any(not (folder / path).is_file() or (folder / path).is_symlink() for path in wanted):
            return False
        hashed = subprocess.run(["git", "-C", str(self.s.repo), "hash-object", "--no-filters", "--stdin-paths"], input="\n".join(str(folder / p) for p in wanted), capture_output=True, text=True)
        return hashed.returncode == 0 and hashed.stdout.split() == list(wanted.values())

    def export(self, commit: str) -> Path:
        """The folder holding the commit's files. Made once; made again if a file in it no longer matches the commit."""
        folder = self._folder(commit)
        if folder.exists() and self._intact(folder, commit):
            return folder
        tmp = folder.with_name(folder.name + ".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        archive = self._git("archive", "--format=tar", commit, binary=True).stdout
        if subprocess.run(["tar", "-x", "-C", str(tmp)], input=archive, capture_output=True).returncode:
            raise Refused(f"could not copy {commit[:12]} out of Git")
        shutil.rmtree(folder, ignore_errors=True)
        os.replace(tmp, folder)
        return folder

    # --- the process (the part to replace for another host)

    def _start(self, commit: str, folder: Path, port: int) -> dict:
        from log import DEFAULT_PATH as log_file
        from ops.mode import DEFAULT_FILE as mode_file
        from ops.spend import DEFAULT_FILE as spend_file
        from recorder import MISSED_DEFAULT as missed_file

        env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}  # the release may have an environment of its own
        env.update(PORT=str(port), HARNESS_RELEASE=commit)
        for name, default in (("HARNESS_SPEND_FILE", spend_file), ("HARNESS_MODE_FILE", mode_file), ("HARNESS_LOG", log_file),
                              ("HARNESS_RECORDER_MISSED", missed_file)):
            env.setdefault(name, str(default))  # shared by every release: this checkout's, not the release folder's
        with open(self.s.dir / "service.out", "ab") as out:
            try:
                child = subprocess.Popen(self.s.command, cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True)
            except OSError as error:
                raise Refused(f"the service command could not be run: {error}") from None
        self._children[child.pid] = child
        return {"pid": child.pid, "started": _born(child.pid)}

    def _alive(self, process: dict | None) -> bool:
        """Is this exact process still running: the same pid started at the same moment, not another that got its number."""
        if not process or not process.get("pid"):
            return False
        child = self._children.get(process["pid"])
        if child is not None:
            return child.poll() is None
        born = _born(process["pid"])
        return born is not None and born == process.get("started")

    def _stop(self, process: dict | None) -> None:
        if not self._alive(process):
            return
        for sign, patience in ((signal.SIGTERM, STOP_WAIT), (signal.SIGKILL, STOP_WAIT)):
            try:
                os.killpg(process["pid"], sign)  # the service and anything it started
            except (ProcessLookupError, PermissionError):
                pass
            end = time.monotonic() + patience
            while time.monotonic() < end:
                if not self._alive(process):
                    return
                time.sleep(0.02)
        raise Refused(f"process {process['pid']} did not stop")

    @staticmethod
    def _port_free(port: int, patience: float | None = None) -> bool:
        end = time.monotonic() + (PORT_WAIT if patience is None else patience)
        while True:
            with socket.socket() as probe:
                probe.settimeout(0.5)
                if probe.connect_ex(("127.0.0.1", port)) != 0:
                    return True
            if time.monotonic() >= end:
                return False
            time.sleep(0.05)

    def _answers(self, port: int) -> bool:
        try:
            with urllib.request.urlopen(self.s.health.format(port=port), timeout=2) as reply:  # noqa: S310 - our own address
                return reply.status == 200
        except (urllib.error.URLError, OSError, ValueError):
            return False

    def _healthy(self, process: dict, port: int) -> bool:
        """Wait until the service answers. It must be this process that is running when it does."""
        end = time.monotonic() + self.s.wait
        while time.monotonic() < end and self._alive(process):
            if self._answers(port):
                return self._alive(process)
            time.sleep(0.05)
        return False

    def _run(self, commit: str, folder: Path, port: int, what: str) -> dict:
        """Start on a port that nothing else holds and wait for the answer; on failure nothing is left running."""
        if not self._port_free(port):
            raise Refused(f"port {port} is held by a process this command did not start, so {what} cannot run there")
        process = self._start(commit, folder, port)
        if not self._healthy(process, port):
            self._stop(process)
            raise Refused(f"{commit[:12]} did not answer on port {port} within {self.s.wait:g}s ({what}). Its output is in {self.s.dir / 'service.out'}, for a person to read")
        return process

    # --- the three steps

    def deploy(self, commit: str | None = None, *, by: str, again: bool = False) -> Result:
        by = _who(by)
        if not self.s.command:
            raise Refused("HARNESS_SERVICE_CMD is not set: there is no service to start")
        lock = self._locked()
        try:
            began = time.monotonic()
            state = self._state()
            full = self.resolve(commit)
            old = state["live"]
            if full in state["withdrawn"] and not again:
                raise Refused(f"{full[:12]} was rolled back from. The fix is a new commit; to put this same one back anyway, add --again (the Defence lead's call)")
            if old and old["commit"] == full and self._alive(old):
                return Result("already live", full, full, 0.0, time.monotonic() - began)
            folder = self.export(full)
            self._stop(self._run(full, folder, self.s.trial_port, "the trial"))  # the old release is still serving
            stopped = time.monotonic()
            self._stop(old)
            try:
                process = self._run(full, folder, self.s.port, "the real start")
            except Refused as failure:
                if old and old["commit"] != full:
                    try:
                        back = self._run(old["commit"], self.export(old["commit"]), self.s.port, "starting the old release again")
                    except Refused as second:
                        state["history"].append(old)
                        state["live"] = None
                        self._write(state)
                        raise Refused(f"{failure} Then: {second} NOTHING IS RUNNING NOW") from None
                    state["live"] = {**old, **back}
                    self._write(state)
                    raise Refused(f"{failure} The old release {old['commit'][:12]} is running again after {time.monotonic() - stopped:.1f}s") from None
                raise
            downtime = time.monotonic() - stopped if old else 0.0
            if old:
                state["history"].append(old)
            state["live"] = {"commit": full, "by": by, "time": self._clock(), "how": "deploy", **process}
            state["withdrawn"] = [c for c in state["withdrawn"] if c != full]
            self._write(state)
            return Result("deployed", full, old["commit"] if old else None, downtime, time.monotonic() - began)
        finally:
            lock.close()

    def rollback(self, *, by: str, to: str | None = None) -> Result:
        by = _who(by)
        lock = self._locked()
        try:
            began = time.monotonic()
            state = self._state()
            old = state["live"]
            if not old:
                raise Refused("nothing is live, so there is nothing to roll back from")
            if to:
                target = next((e for e in reversed(state["history"]) if e["commit"].startswith(to) and e["commit"] != old["commit"]), None)
                if not target:
                    raise Refused(f"{to} has not been live here. A rollback only goes to a release that has run; anything else is a deploy")
            else:
                target = self._previous(state)
                if not target:
                    raise Refused("no earlier release to go back to. Safe mode is the other switch: python -m ops.mode set <read-only|off> --by <name>")
            folder = self.export(target["commit"])
            stopped = time.monotonic()
            self._stop(old)
            state["history"].append(old)
            state["withdrawn"] = [*[c for c in state["withdrawn"] if c not in (old["commit"], target["commit"])], old["commit"]]
            try:
                process = self._run(target["commit"], folder, self.s.port, "the rollback")
            except Refused as failure:
                state["live"] = None
                self._write(state)
                raise Refused(f"{failure} NOTHING IS RUNNING NOW. Try: rollback --to <an earlier commit>, or deploy") from None
            state["live"] = {"commit": target["commit"], "by": by, "time": self._clock(), "how": "rollback", **process}
            self._write(state)
            return Result("rolled back", target["commit"], old["commit"], time.monotonic() - stopped, time.monotonic() - began)
        finally:
            lock.close()

    def stop(self, *, by: str) -> Result:
        _who(by)
        lock = self._locked()
        try:
            began = time.monotonic()
            state = self._state()
            old = state["live"]
            self._stop(old)
            if old:
                state["history"].append(old)
                state["live"] = None
                self._write(state)
            return Result("stopped", None, old["commit"] if old else None, 0.0, time.monotonic() - began)
        finally:
            lock.close()

    def status(self) -> dict:
        state = self.read()
        if state is None:
            return {"readable": False, "live": None, "running": None, "answers": None, "set_by": None, "set_at": None, "how": None, "rollback_goes_to": None, "withdrawn": None}
        live, previous = state["live"], self._previous(state)
        return {
            "readable": True,
            "live": live["commit"][:12] if live else None,
            "running": self._alive(live) if live else None,
            "answers": self._answers(self.s.port) if live else None,
            "set_by": live["by"] if live else None,
            "set_at": live["time"] if live else None,
            "how": live["how"] if live else None,
            "rollback_goes_to": previous["commit"][:12] if previous else None,
            "withdrawn": [c[:12] for c in state["withdrawn"]],
        }


def _entry(entry) -> bool:
    return isinstance(entry, dict) and set(entry) == {"commit", "by", "time", "how", "pid", "started"} and isinstance(entry["commit"], str) and isinstance(entry["pid"], int)


def _who(by: str) -> str:
    if not by or not by.strip():
        raise Refused("say who is doing this: --by <name>")
    return by.strip()


def _born(pid: int) -> str | None:
    """When the process with this number started, as the system tells it; None if there is none."""
    done = subprocess.run(["ps", "-p", str(pid), "-o", "lstart="], capture_output=True, text=True)
    return done.stdout.strip() or None


# --- the drill: the whole sequence on a stand-in service, in a throwaway repository

STAND_IN = '''"""A stand-in for the defended system: answers every GET with its version."""
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

VERSION = "{version}"
{fault}

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = (VERSION + " " + os.environ.get("HARNESS_RELEASE", "")).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


HTTPServer(("127.0.0.1", int(os.environ["PORT"])), Handler).serve_forever()
'''
FAULTS = {"none": "", "exits": "raise SystemExit(1)", "silent": "import time\ntime.sleep(600)", "real port only": 'if os.environ["PORT"] == os.environ.get("STAND_IN_BREAKS_ON"):\n    raise SystemExit(1)'}


def stand_in_repo(folder: Path) -> Path:
    """An empty repository to commit stand-in services into. Nothing of this repo is touched."""
    folder.mkdir(parents=True, exist_ok=True)
    for args in (["init", "-q", "-b", "main"], ["config", "user.name", "stand-in"], ["config", "user.email", "stand-in@example.invalid"], ["config", "commit.gpgsign", "false"]):
        subprocess.run(["git", "-C", str(folder), *args], check=True, capture_output=True)
    return folder


def stand_in_commit(repo: Path, version: str, fault: str = "none") -> str:
    (repo / "service.py").write_text(STAND_IN.format(version=version, fault=FAULTS[fault]))
    for args in (["add", "-A"], ["commit", "-q", "-m", f"stand-in {version}"]):
        subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)
    return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def drill(rounds: int = 5) -> int:
    """Deploy, deploy a release that does not start, roll back: on a stand-in, with times. Touches no real service."""
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        repo = stand_in_repo(Path(tmp) / "repo")
        settings = Settings(command=[sys.executable, "service.py"], port=free_port(), trial_port=free_port(), wait=5.0, dir=Path(tmp) / "deploy", repo=repo, line="main")
        deployer = Deployer(settings)
        try:
            first = stand_in_commit(repo, "one")
            print("first deploy:     ", deployer.deploy(first, by="drill"))
            swaps, backs = [], []
            for round_ in range(rounds):
                good = stand_in_commit(repo, f"good-{round_}")
                swap = deployer.deploy(good, by="drill")
                broken = stand_in_commit(repo, f"broken-{round_}", "exits")
                try:
                    deployer.deploy(broken, by="drill")
                    print("a release that exits was deployed: the drill failed")
                    return 1
                except Refused:
                    still = deployer.status()
                    if not (still["live"] == good[:12] and still["answers"]):
                        print("the live release did not survive a failed deploy: the drill failed")
                        return 1
                back = deployer.rollback(by="drill")
                swaps.append(swap)
                backs.append(back)
            for name, results in (("deploy", swaps), ("rollback", backs)):
                down, took = sorted(r.downtime for r in results), sorted(r.took for r in results)
                print(f"{name:9} x{rounds}: without the service {down[0]:.2f} to {down[-1]:.2f}s (median {down[len(down) // 2]:.2f}); in all {took[0]:.2f} to {took[-1]:.2f}s")
            print(f"a release that exits at once: refused {rounds} of {rounds} times, the live one kept answering")
            print("This is a stand-in that starts in a fraction of a second. The real service's start time is added to every figure.")
            return 0
        finally:
            deployer.stop(by="drill")


def main(argv: list[str]) -> int:
    from ops import env

    env.load()
    if argv[:1] == ["drill"]:
        return drill()
    try:
        deployer = Deployer()
    except ValueError as error:
        print(error)
        return 2
    if argv:
        def option(name: str) -> str | None:
            return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None

        taken = {"--by", option("--by"), "--to", option("--to"), "--again"}
        rest = [a for a in argv[1:] if a not in taken]
        if argv[0] not in ("deploy", "rollback", "stop") or not option("--by") or len(rest) > (argv[0] == "deploy"):
            print("usage: python -m ops.deploy [deploy [<commit>] --by <name> [--again] | rollback --by <name> [--to <commit>] | stop --by <name> | drill]")
            return 2
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            # What runs in front of the other teams is a person's decision: never a session's, a script's or the sentinel's.
            print("Refused: a deploy, a rollback or a stop is done by a person in their own terminal.")
            return 1
        try:
            if argv[0] == "deploy":
                print(deployer.deploy(rest[0] if rest else None, by=option("--by"), again="--again" in argv))
            elif argv[0] == "rollback":
                print(deployer.rollback(by=option("--by"), to=option("--to")))
            else:
                print(deployer.stop(by=option("--by")))
        except Refused as refusal:
            print(f"Refused: {refusal}")
            return 1
    for name, value in deployer.status().items():
        print(f"{name}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
