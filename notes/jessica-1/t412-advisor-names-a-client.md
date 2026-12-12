# t412: the advisor's "pay the latest invoice of <client>" no longer picks a newcomer whose name is the request's own words, an original client's username goes before a look-alike full name, and colliding names get buttons that tell them apart

## Built or measured

No `PLAN.md` number (asked for by the lead session, 2026-12-12). Measured, then changed, how `named_clients` in `bank/chat/flows/invoice.py` matches the advisor's message against the clients, when a visitor has signed up under a username or full name close to another client's. 8 new model-free tests in `proof/test_bank_chat_invoice.py` (section "a new client whose name is close to another client's"), on the stand-in bank, sign-up through `door.sign_up`. The door is not changed.

Reproduce: `uv run pytest proof/test_bank_chat_invoice.py` (31 tests, about 12 seconds, no model, no network, no cost).

## Result

Before the change (the 7 tests written first all failed; the eighth was written with the change; measured on the stand-in, one run each, deterministic code):

- **A lone wrong pick, t412a:** a newcomer whose username or full name is made of words every request holds (the flow's own keywords, an article, a preposition) was picked ALONE when the advisor named nobody: the advisor was shown a proposal from the newcomer's account for the newcomer's own document, and the session was set to act for the newcomer. Four forms measured: such a username; a second such username; a full name equal to the whole request; a full name that is one preposition.
- **No lone wrong pick, but the named client could not be reached by typing, t412b:** a newcomer with the same full name as an original client (any case, spacing), or a full name equal to that client's username, made the chatbot ask "which client" every time the advisor typed that username. The two buttons carried the same label. The same when the newcomer's username was a request word and the advisor named a real client. Rule (a) was not met.
- **Asked, as it should:** same full name on two clients with neither username typed; usernames differing by case only; a username that is one word of another's full name; a username whose words, once punctuation is taken out, are another's full name (asked before; now the full-name client alone).
- **Already right:** a username that contains another (a digit or letter added before or after) was never matched: matching was already on whole words. But a username with a dash, dot or underscore after another's username, typed in full, was read as two clients and asked.
- In every case, before and after, the proposal's paying account was the matched client's own (`pending["from"]`), and the IBAN came from that client's own document.

After the change, all 31 pass:
(a) a username written as a whole word names its client alone when the others matched only by a full name that is that same word, and that client is one of the bank's original ones;
(b) two or more clients and no such username: the question, nothing proposed, nobody acted for;
(c) whole words only; a username is looked for as written, so it is not found inside a longer username that continues with a dot, dash or underscore;
(d) asserted in every new test by `only()`: paying account, IBAN of that client's own document, `acting_for`, and the door's confirmation line; one test goes on to the yes and checks only that client's balance moved.
New: a name made only of the request's words names nobody (such a client is chosen with the button). A button posts the username, or `@` and the username when the username alone would not name that client alone; the label shows the username beside the full name when two buttons would look the same or the `@` form is used. `@username` is matched letter for letter and only as the whole message.

## Does not show

Not a real model, not the live bank, not a person's typing: fixed sentences in English. It does not show that the list of the request's words (`FILLER` plus the flow's keywords) is complete. It does not show anything about the Transfer page or the client chooser on the pages, which do not use this function. It does not show that an advisor reads the confirmation line.

## Possible attacks

- Signing up under a common word that is not in the list and that an advisor may type in a request (a greeting, a day, a month, a currency word): with nobody else named, that newcomer is still picked alone, paying from their own account for their own document; with another client named it is a question, or the named original client by username.
- Signing up with the same full name as a client and waiting for the advisor to press the wrong one of two buttons: the label now carries the username, the confirmation line does not (it is the door's and says the full name only).
- Signing up with a username equal to a one-word full name of a client who signed up (not an original): a question each time that name is typed (a nuisance, not a pick).
- Many sign-ups with one full name: the question lists at most 12 buttons, so the real client's button may not be among them; typing the username still names an original client.
- Changing a full name after sign-up, if the profile allows it, to any of the above: same outcomes as at sign-up.

## Still exposed

- The confirmation line names the paying account by full name only; two clients with one full name read the same there. It is the door's sentence, outside this task.
- The list of request words is a list: a word not on it, used as a username, is picked alone when the advisor names nobody.
- Rule (a) holds in full for the 12 original clients only. A signed-up client named by username is asked about when another client's full name is that same word.
- When the message holds a username inside another client's longer full name, written out in full, the chatbot asks; it does not take the username.
- More than 12 matches: only the first 12 get a button.

## Decisions

- A username goes before an equal full name only when its client is an original one (`origin` in the store); for a signed-up client the chatbot asks. Reason: otherwise anyone signs up under a username that is somebody's one-word full name and is picked alone when the advisor types that name; before this task that case was a question. The other way: (a) for every client, as the task's words say. For Jessica to confirm.
- A message that holds a client's username and also another client's longer full name (which contains that word) is a question, not the username's client. The other way: the username always. For Jessica to confirm.
- A name made only of the request's own words names nobody, even as the whole message; such a client is reached by the `@` button. For Jessica to confirm.
- Buttons post `@username` only when the plain username would not name that client alone, so the existing buttons and tests are as they were. For Jessica to confirm.
- The flow reads `origin` from the store (`req.app.store.user`), since the door's `Who` does not carry it and the door was not to be changed. For Jessica to confirm.

## For the shared files

- `PLAN.md`: no task to tick. "Where we are" may say: the advisor's naming of a client was measured against look-alike sign-ups (t412a, t412b) and fixed in the flow; note `notes/jessica-1/t412-advisor-names-a-client.md`. The proof gains 8 tests.
- `EXPOSURES.md`: the four parts under the bank chatbot's invoice flow (where t371 is).
- `FINDINGS.md`: t412a and t412b as above, command `uv run pytest proof/test_bank_chat_invoice.py`, stand-in only, no model.
- `DESIGN.md`: the five decisions above, as "for Jessica to confirm".
- A task I think is needed: the door's confirmation line for an advisor names the username beside the full name. Scope: `bank/door.py proof/test_bank_door.py` and the chat tests that quote the line.
- No line of "Commands", `SETUP.md` or `REHEARSAL.md` is made untrue.
