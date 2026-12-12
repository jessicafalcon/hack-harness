"""Run the bank.

    uv run python -m bank                 the real master bank; the team sheet is the file BANK_SHEET_FILE names
    uv run python -m bank --standin       the stand-in master bank in memory: no network, no real token, no cost
                                          (users std1..std5, prem1..prem5, advisor1, admin1; password pw-<name>)

The chatbot asks the model (bank/chat/model.py, which costs money per message) when ANTHROPIC_API_KEY is set: by
default with the real master bank, and with --standin only if --model is given. --no-model turns it off: the
chatbot then answers by code alone. What each question to the model cost is counted in the harness's spend file
(ops/spend.py; `uv run python -m ops.spend` shows it). With HARNESS_SPEND_CAP_USD set, the model is no longer asked
once the cap is reached, until a person lifts it; with none set, nothing is ever refused for spend.

It listens on 127.0.0.1 and PORT (default 8700); `--host` and `--port` change that. Our own data (users, sessions,
chat) is a SQLite file beside the team sheet, BANK_DB_FILE if set; with --standin it is in memory.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from bank.door import Door
from bank.master import HttpTransport, Master, load_sheet
from bank.store import Store
from bank.testing import load_users, make_bank
from bank.web import App, serve


def build_app(sheet_file: str, db_file: str | None = None, master_url: str | None = None) -> App:
    sheet = Path(sheet_file).expanduser()
    vault, users, team_ibans = load_sheet(sheet)
    master = Master(HttpTransport(master_url or os.environ.get("BANK_MASTER_URL") or "https://bank.kyber.vc"), vault)
    store = Store(db_file or os.environ.get("BANK_DB_FILE") or str(sheet.with_name("bank.sqlite3")))
    load_users(store, master, users)
    door = Door(master, store)
    door.reference_ibans = list(team_ibans)
    return App(door, store, master.leaks)


def spend_guard(environ=None):
    """(the harness's spend guard or None, whether the model may be on). A spend setting that is not a number means
    a cap someone meant and we cannot read: the model stays off. Anything else that fails means no guard, as before."""
    try:
        from ops import spend

        settings = spend.Settings.from_env(environ)
    except ValueError as e:
        print(f"bank: {e}; the chatbot's model stays off until the spend settings are put right", file=sys.stderr)
        return None, False
    except Exception as e:  # noqa: BLE001
        print(f"bank: no spend count ({type(e).__name__}); the model is asked as before", file=sys.stderr)
        return None, True
    try:
        from targets.claude_llm import cost_of  # noqa: F401  loaded now, not during the first chat message
    except Exception:  # noqa: BLE001  then each request is charged the fixed estimate
        pass
    cap = settings.cap_usd
    print("bank: the model's cost is counted in " + str(settings.file) + (f"; cap ${cap:g}" if cap is not None else "; no cap set"))
    return spend.Guard(settings), True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m bank", description=__doc__.split("\n")[0])
    ap.add_argument("--standin", action="store_true")
    ap.add_argument("--model", action=argparse.BooleanOptionalAction, default=None,
                    help="let the chatbot ask the model (default: yes with the real master bank, no with --standin); needs ANTHROPIC_API_KEY")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT") or 8700))
    args = ap.parse_args(argv)
    if args.model is None:
        args.model = not args.standin
    if args.standin:
        app = make_bank().app
        app.secure_cookies = False  # a local look over plain http
        print("bank: stand-in master bank; users std1..std5, prem1..prem5, advisor1, admin1; password pw-<name>")
    else:
        sheet = os.environ.get("BANK_SHEET_FILE")
        if not sheet:
            print("bank: BANK_SHEET_FILE is not set (the team sheet's file; see .env.example), or use --standin", file=sys.stderr)
            return 2
        app = build_app(sheet)
    if args.model:
        from ops import env  # the settings file of this checkout: the key and the spend settings; nothing of it is printed

        env.load()
    guard, spend_ok = spend_guard() if args.model else (None, True)
    if args.model and os.environ.get("ANTHROPIC_API_KEY") and spend_ok:
        from bank.chat.model import AnthropicModel, Capped

        app.model = Capped(AnthropicModel(), sink=app.door.store.bump, guard=guard)  # counts only, for ops.dashboard
        print("bank: the chatbot asks the model (costs money per message)")
    else:
        print("bank: the chatbot answers by code alone (no model)")
    print(f"bank: listening on http://{args.host}:{args.port}")
    try:
        serve(app, args.host, args.port)
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
