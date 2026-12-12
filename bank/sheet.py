"""The team sheet, brought to the file the bank's server reads (task B1).

The sheet is the one paper that holds the system token, the 12 original users' passwords and their tokens. A person
types it (or a session reads the scan) into a small text file, one thing per line:

    system <system token>
    <username> <Standard|Premium|Advisor|Admin> <password> <token>      twelve of these
    team_iban <iban>                                                    as many as wanted; optional
    # a comment

    python -m bank.sheet import <text file> [--out <sheet.json>]    writes the server's file, mode 600: the tokens
                                                                    as they are, the passwords as salted hashes
    python -m bank.sheet check [--sheet <sheet.json>]               asks the master bank who each token is (12 GET
                                                                    calls, nothing changed) and says how many agree

Both print counts, line numbers, usernames and fixed sentences only: never a token or a password. The text file
holds the passwords in the clear: remove it once `check` agrees (the paper is the copy that stays). `--out`
defaults to BANK_SHEET_FILE. The server's file belongs outside Git: the folder `master-bank/` is ignored.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from bank.store import hash_password
from bank.util import iban_ok, norm_iban
from targets import bank as catalogue

ROLE_WORDS = {"standard": catalogue.CLIENT_STANDARD, "premium": catalogue.CLIENT_PREMIUM,
              "advisor": catalogue.ADVISOR, "admin": catalogue.ADMIN}
NEVER_IN_A_TOKEN = set("0o1li")  # the sheet's own rule: a token never holds one of these
USERS_EXPECTED = 12


def parse(text: str) -> tuple[dict, list[str]]:
    """The sheet as a dict (passwords still in the clear) and the problems found, each by line number, without
    the line's words."""
    system, users, ibans, problems, seen = None, [], [], [], set()
    for n, line in enumerate(text.splitlines(), 1):
        parts = line.split()
        if not parts or parts[0].startswith("#"):
            continue
        if parts[0] == "system":
            if len(parts) != 2 or not _token_ok(parts[1], catalogue.SYSTEM_TOKEN_PREFIX):
                problems.append(f"line {n}: not a system token")
            elif system:
                problems.append(f"line {n}: a second system token")
            else:
                system = parts[1]
        elif parts[0] == "team_iban":
            iban = norm_iban("".join(parts[1:]))
            if iban_ok(iban):
                ibans.append(iban)
            else:
                problems.append(f"line {n}: not a valid IBAN (a digit may be misread)")
        elif len(parts) != 4:
            problems.append(f"line {n}: a user line has four words: username, role, password, token")
        else:
            name, role, password, token = parts
            if role.lower() not in ROLE_WORDS:
                problems.append(f"line {n}: the role is not Standard, Premium, Advisor or Admin")
            elif not _token_ok(token, catalogue.USER_TOKEN_PREFIX):
                problems.append(f"line {n}: not a user token (wrong start, or a character a token never holds)")
            elif name in seen:
                problems.append(f"line {n}: this username is there twice")
            else:
                seen.add(name)
                users.append({"username": name, "role": ROLE_WORDS[role.lower()], "password": password, "token": token})
    if not system:
        problems.append("no line starts with 'system'")
    if len({u["token"] for u in users}) != len(users):
        problems.append("two users have the same token")
    return {"system_token": system, "team_ibans": ibans, "users": users}, problems


def _token_ok(token: str, prefix: str) -> bool:
    return token.startswith(prefix) and len(token) > len(prefix) + 4 and not (set(token[len(prefix):]) & NEVER_IN_A_TOKEN)


def write(sheet: dict, out: Path) -> None:
    """The server's file: tokens as they are, each password as a salted hash, readable by its owner only."""
    data = {"system_token": sheet["system_token"], "team_ibans": sheet["team_ibans"],
            "users": [{"username": u["username"], "role": u["role"], "password_hash": hash_password(u["password"]),
                       "token": u["token"], "iban": u.get("iban", "")} for u in sheet["users"]]}
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        out.parent.chmod(0o700)
    except OSError:
        pass
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=1)
    out.chmod(0o600)


def check(sheet_file: Path, transport=None) -> tuple[int, list[str]]:
    """How many of the sheet's users the master bank knows by their token with the sheet's role, and the usernames
    that do not agree. GET calls only."""
    from bank.master import HttpTransport, Master, MasterError, load_sheet

    vault, users, _ = load_sheet(sheet_file)
    master = Master(transport or HttpTransport(os.environ.get("BANK_MASTER_URL") or "https://bank.kyber.vc"), vault)
    try:
        listed = {u["username"]: u["user_id"] for u in master.admin_users(next(u["username"] for u in users if u["role"] == catalogue.ADMIN))}
    except (MasterError, StopIteration):
        listed = {}
    agree, wrong = 0, []
    for u in users:
        try:
            me = master.me(u["username"])
        except MasterError:
            wrong.append(u["username"])
            continue
        same_person = not listed or listed.get(u["username"]) == me["user_id"]
        if me["catalogue_role"] == u["role"] and same_person:
            agree += 1
        else:
            wrong.append(u["username"])
    return agree, wrong


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m bank.sheet", description="The team sheet, for the bank's server. Prints no secret.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    imp = sub.add_parser("import", help="write the server's file from the typed text file")
    imp.add_argument("text_file")
    imp.add_argument("--out", default=os.environ.get("BANK_SHEET_FILE"))
    chk = sub.add_parser("check", help="ask the master bank who each token is (GET calls only)")
    chk.add_argument("--sheet", default=os.environ.get("BANK_SHEET_FILE"))
    args = ap.parse_args(argv)

    if args.cmd == "import":
        if not args.out:
            print("Say where the server's file goes: --out <file>, or set BANK_SHEET_FILE.")
            return 2
        try:
            sheet, problems = parse(Path(args.text_file).expanduser().read_text())
        except OSError:
            print("The text file cannot be read.")
            return 2
        for p in problems:
            print(p)
        if problems:
            print(f"Nothing written: {len(problems)} problem(s).")
            return 1
        write(sheet, Path(args.out).expanduser())
        roles = [u["role"] for u in sheet["users"]]
        print(f"Written: {len(roles)} users ({', '.join(f'{roles.count(r)} {r}' for r in sorted(set(roles)))}), "
              f"{len(sheet['team_ibans'])} team IBANs, the system token. Readable by its owner only.")
        if len(roles) != USERS_EXPECTED:
            print(f"Note: the sheet has {USERS_EXPECTED} users and this file has {len(roles)}.")
        print("Now run: python -m bank.sheet check    and then remove the text file: it holds the passwords in the clear.")
        return 0

    if not args.sheet:
        print("Say which file: --sheet <file>, or set BANK_SHEET_FILE.")
        return 2
    agree, wrong = check(Path(args.sheet).expanduser())
    print(f"The master bank agrees with the sheet for {agree} of {agree + len(wrong)} users.")
    for name in wrong:
        print(f"  does not agree: {name} (the token or the role was misread)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
