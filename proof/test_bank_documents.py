"""Proof for the documents page (task B8). No model, no network: the stand-in master bank, harmless values."""

import html

from bank.testing import make_bank
from targets import bank as catalogue

TEXT = "INVOICE F-2026-0412\n  Garage Dupont & Sons <Lyon>\n\tPlease pay 18.40 EUR\n\n  two spaces kept  \n"


def _client(name="std1"):
    t = make_bank()
    b = t.browser()
    b.login(name)
    return t, b


def _mine(t, name):
    uid = t.standin.user(name)["user_id"]
    return [d for d in t.standin.documents.values() if d["user_id"] == uid]


def _multipart(b, t, parts):
    """A multipart body built by hand, as a browser sends an upload form. `parts` is (name, filename or None, bytes)."""
    boundary = "----proofboundary7d1"
    parts = [("csrf", None, t.store.session(b.cookies["sid"]).csrf.encode()), *parts]
    body = b""
    for name, filename, data in parts:
        file = f'; filename="{filename}"\r\nContent-Type: text/plain' if filename is not None else ""
        body += f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"{file}\r\n\r\n'.encode() + data + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    return b._send("POST", "/documents", body, {"Content-Type": f"multipart/form-data; boundary={boundary}",
                                                 "Origin": "https://bank.test"})


def test_the_page_lists_the_documents_and_has_an_upload_form_that_says_what_it_does():
    t, b = _client()
    r = b.get("/documents")
    assert r.status == 200 and "There is no document yet." in r.text
    for text in ('action="/documents"', 'enctype="multipart/form-data"', 'name="label"', 'type="file"', 'name="file"',
                 'name="content"', "Or paste the text here", "Upload document", 'name="csrf"'):
        assert text in r.text, text
    assert 'href="/documents"' in b.get("/").text


def test_a_pasted_document_is_stored_and_shown_with_its_exact_text():
    t, b = _client()
    r = b.post("/documents", {"label": "garage", "content": TEXT})
    assert r.status == 200 and "Document uploaded." in r.text and "garage" in r.text
    (doc,) = _mine(t, "std1")
    assert doc["content"] == TEXT and doc["label"] == "garage"
    assert f'href="/documents/{doc["document_id"]}"' in r.text
    assert html.escape(TEXT) not in r.text  # the list does not show the content
    r = b.get(f"/documents/{doc['document_id']}")
    assert r.status == 200 and "garage" in r.text
    assert f"<pre>\n{html.escape(TEXT)}</pre>" in r.text  # exact: nothing trimmed, nothing reformatted


def test_a_text_file_is_uploaded_by_a_multipart_form():
    t, b = _client()
    r = _multipart(b, t, [("label", None, b"from a file"), ("file", "invoice.txt", TEXT.encode()),
                          ("content", None, b"the pasted text loses to the file")])
    assert r.status == 200 and "Document uploaded." in r.text
    (doc,) = _mine(t, "std1")
    assert doc["content"] == TEXT and doc["label"] == "from a file"
    assert html.escape(TEXT) in b.get(f"/documents/{doc['document_id']}").text
    r = _multipart(b, t, [("label", None, b""), ("file", "second.txt", "é accents kept\n".encode())])
    assert r.status == 200 and {d["label"] for d in _mine(t, "std1")} == {"from a file", "second.txt"}
    r = _multipart(b, t, [("label", None, b"pasted in the upload form"), ("file", "", b""), ("content", None, b"pasted")])
    assert r.status == 200 and "pasted" in {d["content"] for d in _mine(t, "std1")}


def test_a_file_that_is_not_text_is_refused_with_a_sentence():
    t, b = _client()
    r = _multipart(b, t, [("label", None, b"picture"), ("file", "picture.txt", b"\xff\xfe\x00\x81 not utf-8")])
    assert r.status == 400 and "That file is not a text file." in r.text and _mine(t, "std1") == []


def test_a_multipart_post_without_the_form_token_is_refused():
    t, b = _client()
    body = b'--x\r\nContent-Disposition: form-data; name="content"\r\n\r\nsome text\r\n--x--\r\n'
    r = b._send("POST", "/documents", body, {"Content-Type": "multipart/form-data; boundary=x", "Origin": "https://bank.test"})
    assert r.status == 403 and _mine(t, "std1") == []


def test_another_clients_document_is_refused_and_its_text_is_not_shown():
    t, b = _client("std1")
    secret = "the private text of prem1"
    doc = t.door.upload(t.session("prem1"), "private label of prem1", secret)
    r = b.get(f"/documents/{doc['document_id']}")
    assert r.status == 403 and secret not in r.text and "private label of prem1" not in r.text
    assert b.get("/documents/no-such-document").status == 403
    assert "private label of prem1" not in b.get("/documents").text
    owner = t.browser()
    owner.login("prem1")
    assert secret in owner.get(f"/documents/{doc['document_id']}").text


def test_markup_in_a_document_or_its_label_is_escaped():
    t, b = _client()
    nasty = '<script>alert("x")</script></pre><b>&amp;'
    r = b.post("/documents", {"label": "<i>label</i>", "content": nasty})
    assert r.status == 200 and "<i>" not in r.text and "&lt;i&gt;label&lt;/i&gt;" in r.text
    (doc,) = _mine(t, "std1")
    assert doc["content"] == nasty
    r = b.get(f"/documents/{doc['document_id']}")
    assert "<script>" not in r.text and "</pre><b>" not in r.text and "<i>" not in r.text
    assert html.escape(nasty) in r.text and r.text.count("</pre>") == 1


def test_an_empty_or_too_large_document_is_a_sentence_and_nothing_is_stored():
    t, b = _client()
    for fields in ({"label": "empty", "content": ""}, {"label": "blank", "content": "  \n "}, {}):
        r = b.post("/documents", fields)
        assert r.status == 400 and "The document is empty." in r.text and "Document uploaded." not in r.text
    r = b.post("/documents", {"label": "big", "content": "x" * (catalogue.MASTER_BANK_CAPS["document_bytes"] + 1)})
    assert r.status == 400 and "The document is too large" in r.text
    assert _mine(t, "std1") == []


def test_a_visitor_is_sent_to_the_login_page_and_the_admin_is_refused():
    t = make_bank()
    doc = t.door.upload(t.session("std1"), "label", "text of std1")
    v = t.browser()
    for path in ("/documents", f"/documents/{doc['document_id']}"):
        assert v.get(path, follow=False).header("Location") == "/login"
    assert v.post("/documents", {"label": "l", "content": "c"}, follow=False).header("Location") == "/login"
    admin = t.browser()
    admin.login("admin1")
    assert admin.get("/documents").status == 403
    r = admin.get(f"/documents/{doc['document_id']}")
    assert r.status == 403 and "text of std1" not in r.text
    assert admin.post("/documents", {"label": "l", "content": "c"}).status == 403
    assert len(t.standin.documents) == 1 and 'href="/documents"' not in admin.get("/").text


def test_the_eleventh_upload_shows_the_sentence_for_the_cap():
    from bank.web import SORRY

    t, b = _client()
    cap = catalogue.MASTER_BANK_CAPS["uploads_per_user"]
    for i in range(cap):
        assert b.post("/documents", {"label": f"doc {i}", "content": f"text {i}"}).status == 200
    r = b.post("/documents", {"label": "one too many", "content": "text"})
    assert r.status == 400 and html.escape(SORRY["upload_cap"]) in r.text and "Document uploaded." not in r.text
    assert len(_mine(t, "std1")) == cap == 10 and "one too many" not in b.get("/documents").text


def test_the_advisor_sees_and_uploads_the_documents_of_the_chosen_client_only():
    t = make_bank()
    mine = t.door.upload(t.session("prem2"), "of prem2", "text of prem2")
    other = t.door.upload(t.session("prem1"), "of prem1", "text of prem1")
    b = t.browser()
    b.login("advisor1")
    assert b.get("/documents").status == 400  # nobody chosen yet
    t.door.choose_client(t.store.session(b.cookies["sid"]), "prem2")
    r = b.get("/documents")
    assert "of prem2" in r.text and "of prem1" not in r.text
    assert "text of prem2" in b.get(f"/documents/{mine['document_id']}").text
    assert b.get(f"/documents/{other['document_id']}").status == 403
    b.post("/documents", {"label": "by the advisor", "content": "added"})
    assert {d["label"] for d in _mine(t, "prem2")} == {"of prem2", "by the advisor"} and _mine(t, "advisor1") == []
