"""The bank app: our team's online bank with its chatbot (design: notes/jessica-8/t346-bank-app-design.md).

It holds no money. Every balance and transfer lives in the organisers' master bank; this server calls it with
the token of the user it acts for, and is the only place where who may do what is checked.

    bank/master.py   the only holder of tokens; one method per master bank route
    bank/standin.py  the master bank's rules in memory, for the proof and for a local look
    bank/store.py    our own data (SQLite): users and password hashes, sessions, the pending proposal, chat
    bank/door.py     the one way to the master bank: identity from the session, policy_bank.may, then the call
    bank/web.py      the server: pages found by folder, session cookie, form token, token scan on every answer
    bank/pages/      one module per page; the server loads every module here
    bank/chat/       the chatbot; flows under bank/chat/flows/ are found the same way
    bank/testing.py  what a proof file uses: an app on the stand-in and a browser that keeps cookies

A page or a flow never imports bank.master or bank.standin and never reaches for a token: it asks the door.
proof/test_bank_app_core.py fails on a module under bank/pages/ or bank/chat/ that does.
"""
