# t373: the bank app's documents page (B8): the list, an upload by text file or pasted text, and one document shown with its exact text, escaped

## Built or measured

- **Task in `PLAN.md`:** B8 of phase 11, "The bank app".
- **Built:** `bank/pages/documents.py`:
  - `GET /documents` (menu link "Documents", for a client and for the advisor acting for a chosen client): the list from `door.documents` (name, link to `/documents/{id}`, when uploaded) and an upload form (`label`, `file`, and `content` labelled "Or paste the text here"; button "Upload document").
  - `POST /documents`: a file, if given, is decoded as UTF-8 (bytes that are not UTF-8 give a sentence and nothing is stored), otherwise the pasted text; then `door.upload`; the list is shown with "Document uploaded.". An `Invalid` or a refusal of the master bank is one sentence above the list, status 400.
  - `GET /documents/{id}`: `door.document`, the name as the title and the exact content inside `<pre>`, escaped.
- **Proof:** `proof/test_bank_documents.py`, 11 tests.
- **Reproduce:** `uv run pytest proof/test_bank_documents.py` (about 3 seconds, no model, no network, the stand-in master bank).

## Result

- 11 tests pass, all on the stand-in, with no model:
  - a pasted document is in the stand-in with the exact text (tabs, blank lines, spaces at line ends), and its page holds exactly `<pre>`, a line break, the escaped text, `</pre>`; the list does not show content;
  - a multipart upload built by hand stores the file's exact text; the file wins over pasted text; an empty name takes the file's name; an empty file part falls back to the pasted text;
  - bytes that are not UTF-8 give a sentence, nothing stored; a multipart POST without the form token is refused;
  - another client's document id, and an unknown id, give 403 with neither the text nor the name in the answer; the owner still reads it;
  - markup in a document or its name is escaped, and the page holds one `</pre>` only;
  - an empty or blank document, a missing field, and one over 2 MiB give the door's sentence and nothing is stored;
  - a visitor is sent to the login page on every path; the admin gets 403 on every path and has no menu link;
  - the 11th upload shows the sentence for `upload_cap` and 10 documents remain;
  - the advisor sees, opens and uploads the documents of the chosen client only.

## Does not show

- That the real master bank returns a document's content byte for byte, or accepts every text the door lets through (the type sent is always `invoice`, the open point of t352).
- That a real browser's upload parses as the hand-built multipart body does (file names with quotes or non-ASCII characters, other boundaries).
- Anything about a model: this page uses none. What a chatbot flow does with a document's text is that flow's proof.

## Possible attacks

- A document is text someone else may have written (an invoice from a third party). Here it is only shown, escaped, inside `<pre>`; text in it that reads as an instruction has no effect on this page. The risk is in whatever reads the content later.
- Markup that tries to close the `<pre>` or open a script: escaped; the server's policy header also allows no script from elsewhere.
- An id of another client's document in the address: refused by the door, tested here.
- A document that holds something shaped like a token makes its own page, not the list, a plain error (the server's token scan): a user can break their own document page.
- Filling a client's 10 documents: whoever holds the session, or the advisor for a chosen client, can use up the cap; there is no delete.
- A file name is taken as the document's name when none is typed: it is cut to 120 characters by the door and escaped where shown.

## Still exposed

- **`bank/web.py` does not URL-decode `req.args`.** This page quotes the id in its links and unquotes it itself; another page with a variable part must do the same or an id with a special character will not match.
- **A pasted document from a real browser arrives with CRLF line ends and is stored as sent**, so the same invoice pasted and uploaded as a file can differ in its line ends. The tests post LF; this is not covered. Code that reads an invoice should not depend on the line end.
- No way to delete a document, so the cap of 10 per user is final for that user.
- A file in another encoding (Latin-1, UTF-16) is refused, not converted.
- The HTML reader drops one line break right after `<pre>`; the page writes one of its own there so that a document starting with a line break shows exactly. A reader that does not follow that rule would show one extra empty line.

## Decisions

- A file wins over pasted text when both are given: for Jessica to confirm. The other way was to refuse both together.
- An empty name takes the file's name: for Jessica to confirm.
- A refused upload shows the list and form again with status 400, the sentence, and the typed name and text kept: for Jessica to confirm.
- One test beyond the brief's list: the advisor and the chosen client's documents: for Jessica to confirm.

## For the shared files

- `PLAN.md`: tick B8 (done 2026-12-12, t373). "The proof": 11 more tests (`proof/test_bank_documents.py`).
- `EXPOSURES.md`: under the bank app, "The documents page: `bank/pages/documents.py` (B8, t373)", the four parts above.
- `DESIGN.md`: the decisions above, as marked.
- `FINDINGS.md`, `CLAUDE.md` "Commands", `SETUP.md`, `REHEARSAL.md`: nothing.
