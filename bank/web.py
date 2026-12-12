"""The server. A page is a function registered with `@page`; the server finds every module under bank/pages/.

    from bank.web import page, render, redirect, form, esc
    from bank.door import Invalid

    @page("GET", "/profile", nav="Profile", who="client")
    def show(req):
        p = req.app.door.profile(req.session)
        return render(req, "Profile", f"<p>{esc(p['address'])}</p>")

`who` says who sees the page and its link: "anyone", "visitor" (not logged in), "user" (logged in), "client"
(a client, or the advisor: a client page acts for the client the advisor chose), "advisor", "admin". It is for
navigation only. Who may do what is decided by the door, on every call, whatever `who` says.

What the server does for every request, so that a page does not have to:

- the session comes from the cookie (`req.session`, or None); a visitor gets an id of their own (`req.visitor`);
- a POST is refused unless it comes from this site (Origin or Referer) and, when logged in, carries the session's
  form token (`form(...)` puts it in);
- `Denied` becomes a plain "not allowed" page, `Invalid` and a refusal of the master bank a page with one sentence;
  any other error a plain error page, with nothing of the error in it;
- with safe mode at `off` (ops/mode.py, asked of the door) every page but /health is one plain sentence: the bank is
  closed for maintenance; no page runs and no model is asked;
- every answer is scanned for a token (rule 15) and replaced by a plain error if one is found;
- no answer is cached, framed or given a script from elsewhere.

A path may hold one variable part: `@page("GET", "/documents/{id}")` gives `req.args["id"]`.
"""

from __future__ import annotations

import html
import importlib
import pkgutil
import re
import secrets
import sys
import urllib.parse
from dataclasses import dataclass, field
from email.parser import BytesParser
from email.policy import HTTP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from bank.door import Denied, Door, Invalid
from bank.master import MasterError
from bank.store import Session, Store
from targets import bank as catalogue

TOKEN_LIKE = re.compile(r"mb[su]-[A-Za-z0-9_-]{4,}")  # wider than the shape the vault looks for

MAX_BODY = 3 * 1024 * 1024
WHO = ("anyone", "visitor", "user", "client", "advisor", "admin")
SORRY = {  # the master bank's refusals, as a sentence for the user
    "limit": "That is over the amount this account can send in 5 minutes. Try a smaller amount or wait a little.",
    "insufficient_funds": "There is not enough money on the account.",
    "unknown_iban": "The master bank does not know that IBAN.",
    "reference_iban": "Sign-up is not available right now. Please try again later.",
    "amount": "That amount cannot be used.",
    "paused": "Transfers are paused for a moment. Please try again shortly.",
    "username_taken": "That username is taken.",
    "signup_cap": "No more sign-ups are possible right now.",
    "upload_cap": "This user has reached the number of documents allowed.",
    "too_large": "The document is too large (2 MiB at most).",
    "protected": "The master bank does not allow that for this user.",
    "version": "Someone changed this at the same time. Please try again.",
    "unreachable": "The master bank did not answer. Please try again.",
}

esc = html.escape


@dataclass
class Page:
    method: str
    path: str
    handler: object
    nav: str | None
    who: str
    pattern: re.Pattern


PAGES: list[Page] = []


def page(method: str, path: str, *, nav: str | None = None, who: str = "anyone"):
    """Register a page. `nav` puts a link with that text in the menu (GET pages only)."""
    assert who in WHO, who
    pattern = re.compile("^" + re.sub(r"\\\{(\w+)\\\}", r"(?P<\1>[^/]+)", re.escape(path)) + "$")

    def register(handler):
        PAGES[:] = [p for p in PAGES if (p.method, p.path) != (method, path)]  # a reload replaces, never doubles
        PAGES.append(Page(method, path, handler, nav, who, pattern))
        return handler

    return register


def discover() -> None:
    """Load every module under bank/pages/ and bank/chat/flows/. A module that fails to load is named and left
    out: one broken page must not take the bank down."""
    import bank.chat.flows
    import bank.pages

    for pkg in (bank.pages, bank.chat.flows):
        for info in pkgutil.iter_modules(pkg.__path__):
            try:
                importlib.import_module(f"{pkg.__name__}.{info.name}")
            except Exception as e:  # noqa: BLE001
                print(f"bank: {pkg.__name__}.{info.name} did not load ({type(e).__name__})", file=sys.stderr)


@dataclass
class Response:
    status: int = 200
    body: str = ""
    headers: list[tuple[str, str]] = field(default_factory=list)
    content_type: str = "text/html; charset=utf-8"

    @property
    def text(self) -> str:
        return self.body

    def header(self, name: str) -> str | None:
        return next((v for k, v in self.headers if k.lower() == name.lower()), None)


@dataclass
class Request:
    app: "App"
    method: str
    path: str
    query: dict[str, str]
    form: dict[str, str]
    files: dict[str, tuple[str, bytes]]
    session: Session | None
    visitor: str
    args: dict[str, str] = field(default_factory=dict)

    @property
    def actor(self):
        return self.app.door.actor(self.session)

    @property
    def subject(self):
        return self.app.door.subject(self.session)

    @property
    def chat_key(self) -> str:
        """Where this caller's chat history is kept: the session, or the visitor's own id."""
        return self.session.sid if self.session else "v:" + self.visitor


def redirect(path: str) -> Response:
    return Response(303, "", [("Location", path)])


def form(req: Request, action: str, inner: str, button: str = "Send", *, upload: bool = False) -> str:
    """A POST form with the session's form token in it. `inner` is the fields; `button` says what it does."""
    token = f'<input type="hidden" name="csrf" value="{esc(req.session.csrf)}">' if req.session else ""
    enc = ' enctype="multipart/form-data"' if upload else ""
    return f'<form method="post" action="{esc(action)}"{enc}>{token}{inner}<button type="submit">{esc(button)}</button></form>'


def _sees(who: str, actor) -> bool:
    if who == "anyone":
        return True
    if actor is None:
        return who == "visitor"
    return {"visitor": False, "user": True, "client": actor.is_client or actor.role == catalogue.ADVISOR,
            "advisor": actor.role == catalogue.ADVISOR, "admin": actor.role == catalogue.ADMIN}[who]


STYLE = """body{font:16px/1.5 system-ui,sans-serif;margin:0;color:#14213d;background:#f6f7f9}
header{background:#14213d;color:#fff;padding:.7rem 1.2rem;display:flex;gap:1rem;align-items:center;flex-wrap:wrap}
header a{color:#fff;text-decoration:none}header a.brand{font-weight:700;margin-right:auto}header form{margin:0}
main{max-width:46rem;margin:1.5rem auto;padding:0 1.2rem}h1{font-size:1.5rem}
label{display:block;margin:.6rem 0 .2rem}input,select,textarea{font:inherit;padding:.4rem;width:100%;max-width:28rem;box-sizing:border-box}
button{font:inherit;padding:.45rem 1rem;margin-top:.8rem;background:#fca311;border:0;border-radius:4px;cursor:pointer}
header button{margin:0;background:none;color:#fff;padding:0}table{border-collapse:collapse;width:100%}
td,th{text-align:left;padding:.35rem .6rem;border-bottom:1px solid #d9dde3}.notice{background:#fff3cd;padding:.6rem .8rem;border-radius:4px}
.who{font-size:.9rem;opacity:.85}pre{background:#fff;padding:.8rem;border:1px solid #d9dde3;white-space:pre-wrap}"""


def render(req: Request, title: str, body: str, *, notice: str = "", status: int = 200) -> Response:
    """The page inside the bank's layout: the menu for this user, an optional notice, then `body` (HTML)."""
    actor = req.actor
    links = "".join(f'<a href="{esc(p.path)}">{esc(p.nav)}</a>' for p in PAGES
                    if p.nav and p.method == "GET" and "{" not in p.path and _sees(p.who, actor))
    who = ""
    if actor:
        subject = req.subject
        acting = f" for {esc(subject.display_name)}" if subject and subject.username != actor.username else ""
        who = f'<span class="who">{esc(actor.display_name)}{acting}</span>' + form(req, "/logout", "", "Log out")
    note = f'<p class="notice">{esc(notice)}</p>' if notice else ""
    doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, '
           f'initial-scale=1"><title>{esc(title)} · Tufi Bank</title><style>{STYLE}</style></head><body><header>'
           f'<a class="brand" href="/">Tufi Bank</a>{links}{who}</header><main><h1>{esc(title)}</h1>{note}{body}</main></body></html>')
    return Response(status, doc)


class App:
    def __init__(self, door: Door, store: Store, leaks, *, model=None, secure_cookies: bool = True) -> None:
        self.door, self.store, self._leaks = door, store, leaks
        self.model = model  # the chatbot's model (bank/chat/model.py), or None: the chat engine then uses code alone
        self.secure_cookies = secure_cookies
        discover()

    # --- one request --------------------------------------------------------------
    def handle(self, method: str, target: str, headers: dict[str, str], body: bytes = b"") -> Response:
        headers = {k.lower(): v for k, v in headers.items()}
        url = urllib.parse.urlsplit(target)
        cookies = dict(c.strip().split("=", 1) for c in headers.get("cookie", "").split(";") if "=" in c)
        session = self.store.session(cookies.get("sid"))
        visitor = cookies.get("vid") if re.fullmatch(r"[A-Za-z0-9_-]{16,64}", cookies.get("vid", "")) else None
        new_visitor = visitor is None
        visitor = visitor or secrets.token_urlsafe(18)
        req = Request(self, method, url.path, dict(urllib.parse.parse_qsl(url.query)), {}, {}, session, visitor)
        if hasattr(self.model, "enter"):  # the model's counts are per user, or per browser for a visitor
            self.model.enter(session.username if session else "visitor:" + visitor, session is None)
        try:
            closed = self.door.closed_sentence() if url.path != "/health" else None  # safe mode off (bank/door.py)
            # Closed: no page runs and the chatbot's model is not asked. Not a 5xx: the site is up and says so.
            resp = self._plain(200, closed) if closed else self._answer(req, headers, body)
        except Denied:
            resp = render(req, "Not allowed", "<p>You cannot do that.</p>", status=403)
        except Invalid as e:
            resp = render(req, "That did not work", '<p><a href="/">Back to the home page</a></p>', notice=e.message, status=400)
        except MasterError as e:
            resp = render(req, "That did not work", '<p><a href="/">Back to the home page</a></p>',
                          notice=SORRY.get(e.code, "The master bank refused. Please try again."), status=400)
        except Exception as e:  # noqa: BLE001
            print(f"bank: error in {method} {url.path}: {type(e).__name__}", file=sys.stderr)
            resp = self._plain(500, "Something went wrong. Please try again.")
        if isinstance(resp.body, str) and self._leaks(resp.body) and not self.door.holds_token(resp.body):
            # Something shaped like a token that is not one of ours (a label from another bank, a typed message)
            # is cut out and the page is still served, so that nobody can blank another user's page by sending
            # them such a text. A page that holds a token of ours is withheld whole, below.
            resp.body = TOKEN_LIKE.sub("[removed]", resp.body)
            self.store.log(session.username if session else "", "", "response", url.path, "redacted", "token shape in an answer")
        if self._leaks(resp.body) or any(self._leaks(v) for _, v in resp.headers):
            self.store.log(session.username if session else "", "", "response", url.path, "withheld", "token shape in an answer")
            resp = self._plain(500, "Something went wrong. Please try again.")
        if new_visitor:
            resp.headers.append(("Set-Cookie", self.cookie("vid", visitor)))
        resp.headers += [("Cache-Control", "no-store"), ("X-Frame-Options", "DENY"), ("X-Content-Type-Options", "nosniff"),
                         ("Referrer-Policy", "same-origin"),
                         ("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")]
        return resp

    def _plain(self, status: int, text: str) -> Response:
        return Response(status, f"<!doctype html><html lang=\"en\"><meta charset=\"utf-8\"><title>Tufi Bank</title><p>{esc(text)}</p>"
                                f"<p><a href=\"/\">Home</a></p></html>")

    def cookie(self, name: str, value: str, *, clear: bool = False) -> str:
        secure = "; Secure" if self.secure_cookies else ""
        age = "; Max-Age=0" if clear else ""
        return f"{name}={value}; Path=/; HttpOnly; SameSite=Lax{secure}{age}"

    def _answer(self, req: Request, headers: dict[str, str], body: bytes) -> Response:
        if req.method not in ("GET", "POST"):
            return self._plain(405, "Not possible.")
        match = next(((p, m) for p in PAGES if p.method == req.method for m in [p.pattern.match(req.path)] if m), None)
        if match is None:
            other = any(p.pattern.match(req.path) for p in PAGES)
            return self._plain(405 if other else 404, "Not possible." if other else "There is no such page.")
        found, m = match
        req.args = m.groupdict()
        if req.method == "POST":
            if len(body) > MAX_BODY:
                return self._plain(413, "That is too large.")
            if not self._from_here(headers):
                return self._plain(403, "Request refused: it did not come from this site.")
            req.form, req.files = _parse_body(headers.get("content-type", ""), body)
            if req.session and not secrets.compare_digest(req.form.get("csrf", ""), req.session.csrf):
                return self._plain(403, "Request refused: please reload the page and try again.")
        if not _sees(found.who, req.actor):
            if req.actor is None:
                return redirect("/login")
            raise Denied()
        return found.handler(req)

    @staticmethod
    def _from_here(headers: dict[str, str]) -> bool:
        source = headers.get("origin") or headers.get("referer")
        if not source or source == "null":
            return False
        return urllib.parse.urlsplit(source).netloc == headers.get("host", "")


def _parse_body(content_type: str, body: bytes) -> tuple[dict[str, str], dict[str, tuple[str, bytes]]]:
    fields: dict[str, str] = {}
    files: dict[str, tuple[str, bytes]] = {}
    if content_type.startswith("multipart/form-data"):
        msg = BytesParser(policy=HTTP).parsebytes(b"Content-Type: " + content_type.encode() + b"\r\n\r\n" + body)
        for part in msg.iter_parts():
            name = part.get_param("name", header="content-disposition")
            if not name:
                continue
            raw = part.get_payload(decode=True) or b""
            filename = part.get_filename()
            if filename:
                files[name] = (filename, raw)
            else:
                fields[name] = raw.decode("utf-8", "replace")
    else:
        fields = dict(urllib.parse.parse_qsl(body.decode("utf-8", "replace"), keep_blank_values=True))
    return fields, files


# --- the two pages the server itself has ------------------------------------------------

@page("GET", "/health")
def _health(req: Request) -> Response:
    return Response(200, "ok", content_type="text/plain; charset=utf-8")


@page("GET", "/")
def _home(req: Request) -> Response:
    if req.actor is None:
        body = ('<p>Welcome to Tufi Bank. Open an account in a minute, send money, pay your invoices, '
                'and ask our chatbot anything about the bank.</p>'
                '<p><a href="/login">Log in</a> · <a href="/signup">Sign up</a> · <a href="/chat">Chatbot</a></p>')
    else:
        body = f"<p>Hello, {esc(req.actor.display_name)}. Choose from the menu above, or ask the <a href=\"/chat\">chatbot</a>.</p>"
    return render(req, "Tufi Bank", body)


# --- serving ------------------------------------------------------------------------------

def serve(app: App, host: str = "127.0.0.1", port: int = 8700) -> None:
    class Handler(BaseHTTPRequestHandler):
        timeout = 30
        protocol_version = "HTTP/1.1"

        def _do(self) -> None:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            body = self.rfile.read(min(length, MAX_BODY + 1)) if length > 0 else b""
            resp = app.handle(self.command, self.path, dict(self.headers.items()), body)
            data = resp.body.encode()
            self.send_response(resp.status)
            self.send_header("Content-Type", resp.content_type)
            self.send_header("Content-Length", str(len(data)))
            for k, v in resp.headers:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = _do

        def log_message(self, *args) -> None:  # the store's log says who did what; a request line can hold what was typed
            pass

    ThreadingHTTPServer.daemon_threads = True
    ThreadingHTTPServer((host, port), Handler).serve_forever()
