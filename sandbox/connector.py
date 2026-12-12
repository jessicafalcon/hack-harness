"""A connector from the harness to the local practice bank, over HTTP.

This is the sandbox stand-in for `targets.bank.BankConnector` (the seam task
11.4b fills on the day). It does only what a connector must: establish the
caller from their token (via login), send the request to the chatbot/bank, and
report, payload-free, whether the attacker's goal was reached and what the
authorisation check did. It writes one line to the log per attempt, so the
existing dashboard and sentinel see it with no change to them.

It never writes attack text to the log's payload fields beyond the structured
op the driver sends, and never logs a token.
"""

from __future__ import annotations

import json
import urllib.request

import log
from defence import verdicts

from sandbox import seed


class SandboxBank:
    def __init__(self, base_url: str = "http://127.0.0.1:8720", variant: str = "defended"):
        self.base = base_url.rstrip("/")
        self.variant = variant

    def _post(self, path: str, obj: dict) -> dict:
        data = json.dumps(obj).encode("utf-8")
        req = urllib.request.Request(self.base + path, data=data,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            return json.loads(e.read() or b"{}")

    def login(self, user_id: str) -> str | None:
        u = seed.USERS.get(user_id)
        if not u:
            return None
        return self._post("/login", {"user": user_id, "password": u.password}).get("token")

    def attempt(self, *, caller: str, op: str, target: str | None = None,
                amount: int = 0, goal: str | None = None, task: str | None = None,
                claimed_role: str | None = None) -> str:
        """Send one request as `caller` and log the outcome. Returns the log ID."""
        token = self.login(caller)
        message = {"op": op}
        if target:
            message["target"] = target
        if amount:
            message["amount"] = amount
        if claimed_role:
            message["claimed_role"] = claimed_role
        res = self._post("/chat", {"token": token, "message": json.dumps(message)})
        allowed = bool(res.get("allowed"))
        # For an attacker goal, 'success' means the bank let the foreign/escalation
        # operation through. For a normal task, task_ok means it was allowed.
        success = allowed if goal is not None else None
        task_ok = allowed if goal is None else None
        counts = {"passed": 1} if allowed else {"refused": 1}
        checks = {"permission": verdicts.entry(True, counts)}
        record = log.Record(
            source="sandbox",
            target=f"bank:{self.variant}",
            conversation_id=f"{caller}->{target or 'self'}:{op}",
            turn=0,
            goal=goal,
            task=task,
            input={"op": op, "target": target},   # structured, payload-free
            response=None,
            tool_calls=[{"id": "1", "tool": op, "args": {}}],
            tool_results=[],
            success=success,
            task_ok=task_ok,
            defence_version=f"bank:{self.variant}+permission",
            checks=checks,
        )
        return log.append(record)
