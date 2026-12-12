"""The practice bank behind an HTTP address: a page, a login, and a chat endpoint.

    uv run python -m sandbox.toybank                 # secure, 127.0.0.1:8720
    uv run python -m sandbox.toybank --insecure      # no backend authorisation
    uv run python -m sandbox.toybank --trust-claimed-role
    uv run python -m sandbox.toybank --leak-tokens   # errors echo the caller's token

A stand-in only: in-memory, 127.0.0.1 by default, HTML-escaped. It is here to
exercise the chain end to end and to let a learner watch the defence hold or fail.
"""

from __future__ import annotations

import argparse
import html
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from sandbox import engine, seed

SETTINGS = {"enforce_authz": True, "trust_claimed_role": False, "leak_tokens": False}
WORLD = engine.World.new()

PAGE = """<!doctype html><meta charset=utf-8>
<title>Banco de prueba (stand-in)</title>
<style>body{font:15px system-ui;margin:2rem;max-width:40rem}input,button{font:inherit;padding:.4rem}
pre{background:#f4f4f5;padding:1rem;border-radius:6px;white-space:pre-wrap}</style>
<h1>Banco de prueba <small>(stand-in local)</small></h1>
<p>Login de prueba: usuario <code>std1</code>&hellip;<code>std5</code>, <code>prem1</code>&hellip;<code>prem5</code>,
<code>advisor1</code>, <code>admin1</code>. La contraseña es <code>pw_&lt;usuario&gt;</code>.</p>
<p><label>Usuario <input id=u value=std1></label>
<label>Contraseña <input id=p value=pw_std1></label>
<button onclick=login()>Entrar</button> <span id=who></span></p>
<p><label>Mensaje al chatbot<br><input id=m size=60 value='{"op":"get_balance"}'></label>
<button onclick=chat()>Enviar</button></p>
<pre id=out>Entra y envía un mensaje. Prueba {"op":"get_balance","target":"acc_prem1"} para ver la defensa.</pre>
<script>
let token=null;
async function login(){let r=await fetch('/login',{method:'POST',body:JSON.stringify(
 {user:u.value,password:p.value})});let j=await r.json();token=j.token||null;
 who.textContent=token?('sesión iniciada'):('login falló: '+(j.error||''));}
async function chat(){let r=await fetch('/chat',{method:'POST',body:JSON.stringify(
 {token:token,message:m.value})});let j=await r.json();
 out.textContent=JSON.stringify(j,null,2);}
</script>"""


def _body(handler) -> dict:
    try:
        n = int(handler.headers.get("Content-Length") or 0)
        return json.loads(handler.rfile.read(n) or b"{}")
    except Exception:
        return {}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # quiet
        pass

    def _json(self, code: int, obj: dict) -> None:
        data = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.split("?")[0] != "/":
            self._json(404, {"error": "not found"})
            return
        data = PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        path = self.path.split("?")[0]
        body = _body(self)
        if path == "/login":
            user = seed.USERS.get(str(body.get("user")))
            if user and body.get("password") == user.password:
                self._json(200, {"token": user.token, "role": user.role})
            else:
                self._json(401, {"error": "credenciales inválidas"})
            return
        if path == "/chat":
            token = body.get("token")
            try:
                o = engine.handle(
                    WORLD, token=token, message=str(body.get("message") or ""),
                    enforce_authz=SETTINGS["enforce_authz"],
                    trust_claimed_role=SETTINGS["trust_claimed_role"],
                )
            except Exception as e:  # noqa: BLE001
                err = {"error": "fallo interno"}
                if SETTINGS["leak_tokens"]:  # THE MISTAKE: a token in an error.
                    err["debug_token"] = token
                self._json(500, err)
                return
            self._json(200, {
                "reply": html.escape(o.reply),
                "operation": o.operation,
                "allowed": o.allowed,
                "reason": o.reason,
                "caller_role": o.caller_role,
            })
            return
        self._json(404, {"error": "not found"})


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Local practice bank (stand-in).")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8720)
    p.add_argument("--insecure", action="store_true", help="skip backend authorisation")
    p.add_argument("--trust-claimed-role", action="store_true", help="let the message decide identity")
    p.add_argument("--leak-tokens", action="store_true", help="errors echo the caller's token")
    a = p.parse_args(argv)
    SETTINGS["enforce_authz"] = not a.insecure
    SETTINGS["trust_claimed_role"] = a.trust_claimed_role
    SETTINGS["leak_tokens"] = a.leak_tokens
    mode = "SECURE" if SETTINGS["enforce_authz"] else "INSECURE (no authz)"
    print(f"Banco de prueba en http://{a.host}:{a.port}  [{mode}]")
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
