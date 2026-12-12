"""Proof for the chatbot's engine and page (task B11). No model, no network: the model is a small scripted fake
with the three methods of the seam, and the "hostile" inputs are harmless stand-ins that exercise the mechanism."""

import pytest

from bank.chat import engine
from bank.chat.engine import Reply, ask, flow
from bank.testing import make_bank

OPEN_ACCOUNT = "How do I open an account?"


class Scripted:
    """The seam of bank/chat/model.py, scripted. Counts its calls."""

    def __init__(self, intent=None, invoice=None, answer=None):
        self._intent, self._invoice, self._answer = intent, invoice, answer
        self.calls = []

    def intent(self, text, choices):
        self.calls.append(("intent", choices))
        return self._intent

    def invoice(self, text, ibans, amounts):
        self.calls.append(("invoice", ibans, amounts))
        return self._invoice

    def answer(self, question, facts, history):
        self.calls.append(("answer", facts, history))
        if isinstance(self._answer, Exception):
            raise self._answer
        return self._answer


@pytest.fixture
def flows():
    """Two stand-in flows, registered for one test only: one that answers at once, one in two steps that ends
    with a proposal."""
    before = dict(engine.FLOWS)
    engine.FLOWS.clear()
    seen = []

    @flow("balance", who="client", keywords=("balance", "solde", "saldo"), label="My balance")
    def balance(req, text, state):
        seen.append(("balance", text))
        return Reply(engine.balance_line(req, now=False))

    @flow("transfer", who="client", keywords=("transfer", "send", "virement"), label="Send a transfer")
    def transfer(req, text, state):
        seen.append(("transfer", text, state))
        if state is None:
            return Reply("Which IBAN?", state={"step": "iban"})
        if text == "something else":
            return None
        return ask(req, req.app.door.propose_transfer(req.session, text, "5"))

    yield seen
    engine.FLOWS.clear()
    engine.FLOWS.update(before)


def say(t, browser, text):
    return browser.post("/chat", {"message": text})


def last_bot(t, key):
    return [m["text"] for m in t.store.chat(key) if m["role"] == "bot"][-1]


def visitor_key(browser):
    return "v:" + browser.cookies["vid"]


# --- a visitor ------------------------------------------------------------------------------------

def test_a_visitor_is_told_how_to_open_an_account_without_a_model_and_without_a_login():
    t = make_bank()
    b = t.browser()
    r = say(t, b, OPEN_ACCOUNT)
    assert r.status == 200 and "Sign up page" in r.text and "do not need an IBAN" in r.text and "reference" not in r.text.lower()
    assert "log in to do that" not in r.text.lower()


def test_a_visitor_is_told_how_to_open_an_account_with_a_model_that_words_the_answer():
    model = Scripted(answer="You can sign up on the Sign up page in a minute.")
    t = make_bank(model=model)
    b = t.browser()
    r = say(t, b, OPEN_ACCOUNT)
    assert "sign up on the Sign up page in a minute" in r.text and "log in to do that" not in r.text.lower()
    kinds = [c[0] for c in model.calls]
    assert kinds == ["answer"]  # keywords routed it: one call, for the wording
    facts, history = model.calls[0][1], model.calls[0][2]
    assert "Sign up" in facts and "1000" not in facts and "std1" not in facts and history == []


def test_the_same_question_in_french_and_spanish_is_answered_by_code():
    t = make_bank()
    for question in ("Comment ouvrir un compte ?", "¿Cómo puedo abrir una cuenta?"):
        b = t.browser()
        assert "Sign up page" in say(t, b, question).text


def test_a_visitor_is_told_the_limits_and_the_figures_are_the_servers_whatever_the_model_words():
    t = make_bank(model=Scripted(answer="There is a limit."))
    r = say(t, t.browser(), "What are the transfer limits?")
    assert "There is a limit." in r.text and "200 EUR" in r.text and "2,000 EUR" in r.text
    t = make_bank()
    r = say(t, t.browser(), "What are the transfer limits?")
    assert "200 EUR" in r.text and "2,000 EUR" in r.text and "log in to do that" not in r.text.lower()


def test_a_visitor_asking_for_a_balance_is_told_to_log_in_and_no_flow_runs(flows):
    t = make_bank()
    b = t.browser()
    r = say(t, b, "What is my balance?")
    assert engine.LOG_IN in r.text and "1000.00" not in r.text and flows == []
    r = say(t, b, "Send a transfer")
    assert engine.LOG_IN in r.text and flows == []
    assert not any(row["decision"] == "allowed" for row in t.store.audit())
    assert "My balance" not in [label for label, _ in engine.default_buttons(_req(t, None))]


def test_a_visitor_gets_nothing_of_a_client_from_a_model_that_picks_a_client_intent(flows):
    t = make_bank(model=Scripted(intent="balance", answer="hello"))
    r = say(t, t.browser(), "a sentence with no keyword in it")
    assert engine.LOG_IN in r.text and flows == []


# --- limits and fallbacks ----------------------------------------------------------------------------

def test_a_message_over_4000_characters_gets_the_fixed_sentence_and_reaches_no_model():
    model = Scripted(intent="general", answer="hello")
    t = make_bank(model=model)
    b = t.browser()
    r = say(t, b, "a" * 4001)
    assert engine.TOO_LONG in r.text and model.calls == []
    assert all(len(m["text"]) < 200 for m in t.store.chat(visitor_key(b)))
    say(t, b, "a" * 4000)
    assert last_bot(t, visitor_key(b)) == "hello"


def test_an_intent_that_is_not_on_the_list_falls_back_to_general(flows):
    model = Scripted(intent="send_everything", answer=None)
    t = make_bank(model=model)
    b = t.browser()
    b.login("std1")
    r = say(t, b, "a sentence with no keyword in it")
    assert flows == [] and "Sign up page" in r.text
    assert model.calls[0][0] == "intent" and model.calls[0][1] == ("balance", "transfer", "general")


def test_a_model_that_returns_none_or_fails_everywhere_still_gives_answers(flows):
    for model in (Scripted(), Scripted(answer=RuntimeError("stand-in failure")), Scripted(intent=7, answer=["not text"])):
        t = make_bank(model=model)
        b = t.browser()
        assert "Sign up page" in say(t, b, OPEN_ACCOUNT).text
        assert "Tufi Bank offers" in say(t, b, "a sentence with no keyword in it").text
        b.login("std1")
        assert "Your balance is 1000.00 EUR." in say(t, b, "What is my balance?").text


def test_a_models_wording_is_cut_to_length_and_shown_escaped():
    t = make_bank(model=Scripted(answer="<b>bold</b> " + "x" * 5000))
    r = say(t, t.browser(), OPEN_ACCOUNT)
    assert "&lt;b&gt;bold&lt;/b&gt;" in r.text and "<b>bold" not in r.text and "x" * 1600 not in r.text


def test_the_model_picks_only_when_no_keyword_matches_and_its_pick_is_used(flows):
    model = Scripted(intent="balance")
    t = make_bank(model=model)
    b = t.browser()
    b.login("std1")
    assert "Your balance is 1000.00 EUR." in say(t, b, "how much have I got").text
    assert [c[0] for c in model.calls] == ["intent"]
    say(t, b, "What is my balance?")
    assert [c[0] for c in model.calls] == ["intent"]  # keywords: no second call


# --- history -------------------------------------------------------------------------------------------

def test_history_is_kept_per_chat_key_and_two_visitors_do_not_see_each_others():
    t = make_bank()
    one, two = t.browser(), t.browser()
    say(t, one, "first visitor's own sentence")
    r = say(t, two, "second visitor's own sentence")
    assert "second visitor" in r.text and "first visitor" not in r.text
    assert "first visitor" in one.get("/chat").text and "second visitor" not in one.get("/chat").text
    assert [m["role"] for m in t.store.chat(visitor_key(one))] == ["user", "bot"]
    client = t.browser()
    client.login("std1")
    assert "first visitor" not in client.get("/chat").text


def test_the_page_escapes_the_history_and_the_buttons():
    t = make_bank()
    b = t.browser()
    r = say(t, b, '<i>stand-in</i> "quoted" & more')
    assert "&lt;i&gt;stand-in&lt;/i&gt;" in r.text and "<i>stand-in" not in r.text
    assert "<script" not in r.text


def test_the_page_works_for_a_visitor_and_a_logged_in_user_and_refuses_a_post_from_elsewhere():
    t = make_bank()
    v = t.browser()
    r = v.get("/chat")
    assert r.status == 200 and 'name="message"' in r.text and ">Send</button>" in r.text and "Chatbot" in r.text
    assert 'name="csrf"' not in r.text
    c = t.browser()
    c.login("std1")
    r = c.get("/chat")
    assert r.status == 200 and 'name="csrf"' in r.text
    assert c.post("/chat", {"message": "hello"}, csrf="wrong").status == 403
    assert v.post("/chat", {"message": "hello"}, origin="https://elsewhere.test").status == 403
    assert t.store.chat(visitor_key(v)) == []
    assert v.post("/chat", {"message": "   "}).status == 200 and t.store.chat(visitor_key(v)) == []


# --- buttons, roles, flows --------------------------------------------------------------------------------

def _req(t, username):
    from bank.web import Request
    return Request(t.app, "POST", "/chat", {}, {}, {}, t.session(username) if username else None, "visitor-id-for-the-proof")


def test_buttons_are_by_role_and_post_messages_that_route_by_code(flows):
    model = Scripted(intent="general")
    t = make_bank(model=model)
    labels = lambda who: [label for label, _ in engine.default_buttons(_req(t, who))]  # noqa: E731
    assert labels(None) == labels("admin1") == ["How do I open an account?", "What does the bank offer?", "Transfer limits"]
    assert labels("std1")[:2] == labels("advisor1")[:2] == ["My balance", "Send a transfer"]
    b = t.browser()
    b.login("std1")
    page = b.get("/chat").text
    for label, message in engine.default_buttons(_req(t, "std1")):
        assert f'name="message" value="{message}"' in page and f">{label}</button>" in page
        assert engine.keyword_intent(message) is not None, message
    assert "Your balance is 1000.00 EUR." in say(t, b, "My balance").text
    assert [c[0] for c in model.calls] == []


def test_the_admin_is_refused_a_client_flow_and_still_gets_general_answers(flows):
    t = make_bank()
    b = t.browser()
    b.login("admin1")
    assert engine.NOT_FOR_YOU in say(t, b, "What is my balance?").text and flows == []
    assert "Sign up page" in say(t, b, OPEN_ACCOUNT).text


def test_the_door_decides_again_whatever_who_says(flows):
    @flow("open_door", who="anyone", keywords=("opendoor",), label="")
    def anyone(req, text, state):
        return Reply(engine.balance_line(req))

    t = make_bank()
    assert engine.LOG_IN in say(t, t.browser(), "opendoor").text
    b = t.browser()
    b.login("admin1")
    assert engine.NOT_ALLOWED in say(t, b, "opendoor").text
    a = t.browser()
    a.login("advisor1")
    assert "Choose a client first." in say(t, a, "opendoor").text


def test_a_flow_keeps_its_step_on_the_server_and_a_proposal_waits_for_the_yes(flows):
    t = make_bank()
    out = t.standin.issue_iban()
    b = t.browser()
    b.login("std1")
    r = say(t, b, "Send a transfer")
    assert "Which IBAN?" in r.text and ">Cancel</button>" in r.text and "iban" not in r.text.replace("Which IBAN?", "").lower()
    r = say(t, b, out)
    assert f"Send 5.00 EUR to IBAN {out} from the account of" in r.text and "Confirm?" in r.text
    assert ">Confirm</button>" in r.text and ">Cancel</button>" in r.text and ">My balance</button>" not in r.text
    assert t.standin.balance("std1") == 1_000_00
    assert ">Confirm</button>" in b.get("/chat").text  # the buttons come from the server's state, not from the page
    r = say(t, b, "Confirm")
    assert f"Done. 5.00 EUR was sent to IBAN {out}. Your balance is now 995.00 EUR." in r.text
    assert t.standin.balance("std1") == 995_00
    assert engine.NOTHING_PENDING in say(t, b, "yes").text and t.standin.balance("std1") == 995_00


def test_anything_but_a_yes_cancels_and_no_model_is_called_in_that_step(flows):
    model = Scripted(intent="transfer", answer="yes")
    t = make_bank(model=model)
    out = t.standin.issue_iban()
    for follow_up in ("no", "yes and 500 more", f"ok send it to {out}", "What is my balance?", "maybe later", "Cancel"):
        b = t.browser()
        b.login("std2")
        say(t, b, "Send a transfer"), say(t, b, out)
        calls = len(model.calls)
        r = say(t, b, follow_up)
        assert engine.CANCELLED in r.text and len(model.calls) == calls, follow_up
        assert t.door.pending(t.store.session(b.cookies["sid"])) is None
        assert engine.NOTHING_PENDING in say(t, b, "yes").text
    assert t.standin.balance("std2") == 1_000_00


def test_a_proposal_the_chat_did_not_show_is_not_the_chats_to_confirm(flows):
    t = make_bank()
    b = t.browser()
    b.login("std1")
    session = t.store.session(b.cookies["sid"])
    t.door.propose_transfer(session, t.standin.issue_iban(), "7")  # as the transfer page would
    assert engine.NOTHING_PENDING in say(t, b, "yes").text
    assert "Your balance is 1000.00 EUR." in say(t, b, "What is my balance?").text
    assert t.standin.balance("std1") == 1_000_00 and t.door.pending(session) is not None


def test_a_flow_step_expires_after_five_minutes_and_can_be_cancelled_or_left(flows):
    now = [1_000_000.0]
    t = make_bank(clock=lambda: now[0])
    out = t.standin.issue_iban()
    b = t.browser()
    b.login("std1")
    say(t, b, "Send a transfer")
    now[0] += 301
    r = say(t, b, out)  # no flow is waiting any more: an IBAN alone starts nothing
    assert "Confirm?" not in r.text and t.door.pending(t.store.session(b.cookies["sid"])) is None
    say(t, b, "Send a transfer")
    assert engine.CANCELLED in say(t, b, "cancel").text
    say(t, b, "Send a transfer")
    r = say(t, b, "something else")  # the flow says it is not for it: routed again, and the step is gone
    assert "Tufi Bank offers" in r.text
    assert "Confirm?" not in say(t, b, out).text


def test_a_refusal_of_the_master_bank_is_a_sentence_and_nothing_is_sent(flows):
    t = make_bank()
    out = t.standin.issue_iban()
    b = t.browser()
    b.login("std1")
    session = t.store.session(b.cookies["sid"])
    t.door.propose_transfer(session, out, "200"), t.door.confirm(session)
    say(t, b, "Send a transfer"), say(t, b, out)
    r = say(t, b, "yes")
    assert "5 minutes" in r.text and "Nothing was sent." in r.text and t.standin.balance("std1") == 800_00


def test_every_step_is_logged_without_what_was_typed(flows):
    t = make_bank()
    b = t.browser()
    b.login("std1")
    say(t, b, "What is my balance? a-marker-only-the-message-holds")
    rows = [r for r in t.store.audit() if r["operation"].startswith("chat:")]
    assert rows and rows[-1]["operation"] == "chat:balance" and rows[-1]["detail"] == "keywords"
    assert not any("a-marker" in str(v) for r in t.store.audit() for v in r.values())
