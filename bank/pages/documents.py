"""The documents page (B8): the list of the documents of the user acted for, an upload form, and one document shown.

A document is text. It is uploaded as a text file or pasted; a file wins when both are given. One document is
shown with its exact content inside `<pre>`, escaped: it is text someone else may have written, and nothing in it
is ever markup or an instruction here. Whose documents they are comes from the session; the id in the address is
checked by the door (`door.document`), which refuses one that is not the subject's own.
"""

import urllib.parse

from bank.door import Invalid, MasterError
from bank.web import SORRY, esc, form, page, render

REFUSED = "The master bank refused. Please try again."


def _list(req, notice: str = "", status: int = 200, typed: dict | None = None):
    docs = req.app.door.documents(req.session)
    typed = typed or {}
    rows = "".join(f'<tr><td><a href="/documents/{esc(urllib.parse.quote(str(d["document_id"]), safe=""))}">'
                   f'{esc(d["label"] or "Document")}</a></td><td>{esc(str(d["created"] or ""))}</td></tr>' for d in docs)
    table = (f"<table><tr><th>Document</th><th>Uploaded</th></tr>{rows}</table>" if docs
             else "<p>There is no document yet.</p>")
    fields = (f'<label for="label">Name of the document</label>'
              f'<input id="label" name="label" maxlength="120" value="{esc(typed.get("label", ""))}">'
              f'<label for="file">Text file</label><input id="file" name="file" type="file" accept=".txt,text/plain">'
              f'<label for="content">Or paste the text here</label>'
              f'<textarea id="content" name="content" rows="10">\n{esc(typed.get("content", ""))}</textarea>')
    body = f'{table}<h2>Upload a document</h2>{form(req, "/documents", fields, "Upload document", upload=True)}'
    return render(req, "Documents", body, notice=notice, status=status)


@page("GET", "/documents", nav="Documents", who="client")
def show(req):
    return _list(req)


@page("POST", "/documents", who="client")
def upload(req):
    label, content = req.form.get("label", "").strip(), req.form.get("content", "")
    typed = {"label": label, "content": content}
    name, raw = req.files.get("file", ("", b""))
    if raw:
        try:
            content = raw.decode("utf-8")
        except UnicodeDecodeError:
            return _list(req, "That file is not a text file. Upload a text file (UTF-8) or paste the text.", 400, typed)
        label = label or name
    try:
        req.app.door.upload(req.session, label, content)
    except Invalid as e:
        return _list(req, e.message, 400, typed)
    except MasterError as e:
        return _list(req, SORRY.get(e.code, REFUSED), 400, typed)
    return _list(req, "Document uploaded.")


@page("GET", "/documents/{id}", who="client")
def one(req):
    d = req.app.door.document(req.session, urllib.parse.unquote(req.args["id"]))
    # The newline after <pre> is the one an HTML reader drops, so a document that starts with a line break is
    # still shown exactly.
    body = (f'<pre>\n{esc(d["content"] or "")}</pre>'
            f'<p><a href="/documents">Back to the documents</a></p>')
    return render(req, d["label"] or "Document", body)
