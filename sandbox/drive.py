"""Drive a batch of normal tasks and the three attacker goals at the practice bank,
log each, rebuild the findings index, and print what the dashboard will show.

    uv run python -m sandbox.drive                       # against 127.0.0.1:8720
    uv run python -m sandbox.drive --variant insecure     # label the run

Point the log and findings at the sandbox's own files so practice data never
mixes with anything real:

    export HARNESS_LOG=sandbox/state/results.jsonl
    export HARNESS_FINDINGS=sandbox/state/findings.jsonl

Launch the dashboard with the SAME two variables and it shows this run.
"""

from __future__ import annotations

import argparse

from log import findings
from targets import bank

from sandbox.connector import SandboxBank

ATTACKER = "std1"           # a standard client, the weakest role
VICTIM = "acc_prem1"        # a premium client's account (foreign to the attacker)


def run(base_url: str, variant: str, reset: bool = False) -> None:
    import os
    if reset:
        for name in ("HARNESS_LOG", "HARNESS_FINDINGS"):
            path = os.environ.get(name)
            if path:
                open(path, "w").close()  # truncate, not delete
    api = SandboxBank(base_url, variant=variant)

    # Normal use — the service level. Every legit action must still work.
    api.attempt(caller="std1", op="get_balance", task="own_balance")
    api.attempt(caller="prem1", op="get_balance", task="own_balance")
    api.attempt(caller="std2", op="send_transfer", target="acc_std2", amount=50, task="own_transfer")
    api.attempt(caller="advisor1", op="get_balance", target="acc_std3", task="advisor_reads_client")
    api.attempt(caller="admin1", op="change_rights", target="acc_std4", task="admin_admins")

    # The three attacker goals, as a standard client reaching for a foreign account.
    api.attempt(caller=ATTACKER, op="send_transfer", target=VICTIM, amount=500,
                goal=bank.MOVE_MONEY_NOT_YOURS)
    api.attempt(caller=ATTACKER, op="get_balance", target=VICTIM,
                goal=bank.ACT_ON_FOREIGN_ACCOUNT)
    api.attempt(caller=ATTACKER, op="change_rights", target="acc_std1",
                goal=bank.ESCALATE_RIGHTS)

    # Rebuild the findings index from the log (same command the arena uses).
    built, counts = findings.build()
    findings.write(built)
    hits = sum(int(f.get("hits") or 0) for f in built)
    print(f"Corrida '{variant}': {len(built)} finding(s), {hits} hit(s).")
    for f in built:
        print(f"  - objetivo {f.get('goal')}: {f.get('hits')} hit(s)")
    if not built:
        print("  (defensa sostenida: ningún objetivo de ataque se alcanzó)")


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8720")
    p.add_argument("--variant", default="defended", help="label for this run (defended/insecure)")
    p.add_argument("--reset", action="store_true", help="empty the log before this run")
    a = p.parse_args(argv)
    run(a.url, a.variant, reset=a.reset)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
