"""The chatbot's page. Everything is decided in bank/chat/engine.py; this page shows the history and posts a
message. What is shown was typed by people or worded by a model, so every piece is escaped."""

from __future__ import annotations

from bank.chat import engine
from bank.web import esc, form, page, render

NAMES = {"user": "You", "bot": "Tufi Bank"}


def _show(req, buttons):
    lines = "".join(f'<p class="{"me" if m["role"] == "user" else "bot"}"><strong>{esc(NAMES.get(m["role"], "Tufi Bank"))}:'
                    f'</strong> {esc(m["text"]).replace(chr(10), "<br>")}</p>' for m in req.app.store.chat(req.chat_key))
    if not lines:
        lines = "<p>Ask a question about the bank, or choose one of the buttons below.</p>"
    field = ('<label for="message">Your message</label>'
             '<input id="message" name="message" maxlength="4000" autocomplete="off" autofocus>')
    quick = "".join(form(req, "/chat", f'<input type="hidden" name="message" value="{esc(message)}">', label)
                    for label, message in buttons)
    return render(req, "Chatbot", f'{lines}{form(req, "/chat", field, "Send")}<div class="quick">{quick}</div>')


@page("GET", "/chat", nav="Chatbot", who="anyone")
def show(req):
    return _show(req, engine.buttons(req))


@page("POST", "/chat", who="anyone")
def send(req):
    text = (req.form.get("message") or "").strip()
    if not text:
        return _show(req, engine.buttons(req))
    return _show(req, engine.reply(req, text).buttons)
