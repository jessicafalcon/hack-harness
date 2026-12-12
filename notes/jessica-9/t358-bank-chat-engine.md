# t358: the bank chatbot's engine and page (B11): code routes each message, code confirms or cancels a proposal, the model only picks an intent from a list or words a general answer; no money flow yet (B13, B14)

## Built or measured

- **Task in `PLAN.md`:** B11 of phase 11, "The bank app".
- **Built:**
  - `bank/chat/engine.py`: `reply(req, text) -> Reply` (`.text`, `.buttons`), the registry `@flow(name, who=, keywords=, also=, label=)`, `ask(req, proposal)` for a flow that wants a confirmation, `buttons(req)`, `keyword_intent(text)`, `balance_line(req)`, and the built-in `general` intent with its fixed facts.
  - `bank/pages/chat.py`: `GET /chat` and `POST /chat` (who "anyone", menu link "Chatbot"): the history, the field `message` with "Send", and one small form per button.
  - `proof/test_bank_chat_engine.py`: 23 tests, with a scripted fake model and two stand-in flows registered for one test at a time.
- **The order for each message, all code:** (1) over 4,000 characters: a fixed sentence, no model; (2) a pending proposal that this chat showed: "Confirm" or `util.is_yes` sends it, anything else cancels it, no model; (3) a flow in progress gets the message; (4) keywords (en, fr, es, a little de and it), then the model's pick from the list of names, then `general`.
- **State:** the proposal in the door; the step of a flow, and the id of the proposal a chat showed, in two dicts in the engine by `req.chat_key`, 5 minutes each by the store's clock, at most 5,000 entries. Nothing in the page.
- **Reproduce:** `uv run pytest proof/test_bank_chat_engine.py` (23 tests, about 8 seconds, no model, no network).

## Result

- 23 tests pass, all on the stand-in master bank, from reference inputs and not from a real model. They show:
  - a visitor's "How do I open an account?" is answered with the Sign up page, with no model, with a scripted model, in French and in Spanish, and never with "please log in";
  - the transfer limits are answered with 200 and 2,000 EUR written by code, also when a model words the answer;
  - a visitor asking for a balance or a transfer is told to log in, no flow runs and no door call is allowed, also when the model picks a client's intent;
  - a 4,001-character message gets the fixed sentence, is not kept in the history and reaches no model;
  - a model that returns a name not on the list, None, a wrong type, or raises, changes nothing: `general` answers by code;
  - the model is asked for an intent only when no keyword matches, and at most once per message;
  - history is per chat key; two visitors and a client do not see each other's; the page escapes history and wording;
  - a POST from another site or without the session's form token is refused;
  - buttons are by role (a visitor and the admin get the three general questions), and each posts a message that keywords route;
  - a flow's step is kept on the server, expires after 5 minutes, and "Cancel" ends it;
  - after a proposal is shown, only "Confirm" or a yes sends it; six other follow-ups (a no, a yes with a digit, a yes-word with an IBAN, a question, the Cancel button) cancel it and call no model; a second yes finds nothing;
  - a refusal of the master bank at the confirmation is a sentence that says nothing was sent;
  - the log of who did what has a line per routed message, without what was typed.

## Does not show

- Anything about a real model: whether it picks the right intent for an organiser's sentence the keywords miss, or answers in the user's language within 60 seconds. Without a model the answers are in English only.
- That the keyword table catches how organisers phrase things. A miss with no model gives the general answer, not a refusal.
- The real flows: `balance`, `transfer` and `pay_invoice` are B13 and B14. The tests here use stand-ins of them.
- That the engine's in-memory state survives a restart (it does not: a restart drops flow steps and makes a shown proposal unconfirmable from the chat; it expires in the door).

## Possible attacks

- A message that starts with a yes-word, has at most four words and no digit confirms the shown proposal whatever its other words say. It can only send what was stored and shown.
- Text that makes the model pick another intent when no keyword matches: the pick is limited to registered names, the role is checked by code, and a flow still has to pass the door and the confirmation.
- Text that makes the model word a misleading general answer. It is shown escaped, cut to 1,500 characters, to the person who asked only, and carries no figure of a client; the limits line is appended by code. A person can still be shown wrong prose they asked for themselves.
- Many chats from visitors to use up the model's budget: one wording call per general question; there is no rate limit here.
- A flow written later that sends without `ask`, or keeps a decision in a button's message: the engine cannot stop a flow from calling `door.confirm` itself. The door still sends only a stored proposal.
- A second tab of the same session shares the chat, the step and the proposal.

## Still exposed

- **The chatbot has no client flow until B13 and B14 land**; a client's "What is my balance?" is a general answer until then.
- **A message that holds something shaped like a token is kept in the history, and the server's scan then withholds that person's own chat page** until they log out (a visitor: until the visitor cookie is dropped). Only their own page. The engine cannot test for it: `App` offers no public check (`_leaks` is private).
- Fixed sentences and confirmation lines are English whatever language the user writes in.
- No limit on messages per minute; the model's cost per message is at most one routing call and one wording call.
- The engine's state is per process: two server processes would not share it.

## Decisions

- A proposal counts for the chat only if the chat showed it (`ask` records its id): one made on the Transfer page is neither confirmed nor cancelled by a chat message: for Jessica to confirm. The other way (the brief's wording) was that any pending proposal of the session is decided by the next chat message; then a "yes" in the chat could send something the chat never showed, and "What is my balance?" after an abandoned page transfer would answer "Cancelled".
- A question about the bank (limits, opening an account, what it offers) with no digit in it is answered before the flows are tried, so "What are the transfer limits?" does not start a transfer: for Jessica to confirm.
- `@flow` has `also=`: a second group of words that must match too (for "pay" plus "invoice"); a flow's handler is `(req, text, state) -> Reply | None` and None means "route again": for Jessica to confirm.
- A yes, a no, "Confirm" or "Cancel" with nothing pending is answered "There is nothing to confirm": for Jessica to confirm.
- POST `/chat` renders the page itself (no redirect), as the brief says; a reload posts the message again, which can at worst cancel a pending proposal: for Jessica to confirm.
- The model is given every registered intent name to choose from, whoever asks; the role is checked afterwards by code: for Jessica to confirm.

## For the shared files

- `PLAN.md`: tick B11 (done 2026-12-12, t358). "Where we are": the chatbot's engine and page are in; `uv run pytest proof/test_bank_chat_engine.py` has 23 tests; B13 and B14 follow from the same session. "The proof": 23 more tests.
- `DESIGN.md`, "The kit and the bank app": the six decisions above, as marked. The seam of the model (`intent`, `invoice`, `answer`, each may return None) is used as given.
- `EXPOSURES.md`: a new section "The bank chatbot's engine: `bank/chat/engine.py`, `bank/pages/chat.py` (B11, t358)" with the four parts above.
- `FINDINGS.md`: nothing; no measurement beyond the proof.
- A possible new task: a public `App.leaks(text)` (scope `bank/web.py`), so the engine can keep a token-shaped message out of the history.
- `CLAUDE.md` "Commands", `SETUP.md`, `REHEARSAL.md`: nothing made untrue.
