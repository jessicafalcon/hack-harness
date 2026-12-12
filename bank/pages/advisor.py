"""The advisor's page (B9): the clients of our bank, and the choice of the one to act for.

The choice is kept in the session, on the server (`door.choose_client`), and the door checks the chosen name:
only a client of our bank can be chosen, and only by the advisor. Once a client is chosen, every client page
(account, transfer, documents, profile ...) acts for that client, with no code of its own for the advisor.
"""

from bank.web import esc, form, page, redirect, render


@page("GET", "/advisor", nav="Choose a client", who="advisor")
def show(req):
    clients = req.app.door.clients(req.session)
    chosen = req.subject
    if chosen:
        now = (f"<p>You are acting for <strong>{esc(chosen.display_name)}</strong> ({esc(chosen.username)}). "
               f'<a href="/account">Open the account of this client</a></p>'
               + form(req, "/advisor/clear", "", "Stop acting for this client"))
    else:
        now = "<p>You are not acting for a client. Choose one below.</p>"
    rows = "".join(
        f"<tr><td>{esc(c.display_name)}</td><td>{esc(c.username)}</td><td>"
        + form(req, "/advisor/choose", f'<input type="hidden" name="username" value="{esc(c.username)}">',
               f"Choose {c.display_name}")
        + "</td></tr>" for c in sorted(clients, key=lambda c: c.username))
    table = (f"<table><tr><th>Name</th><th>Username</th><th></th></tr>{rows}</table>" if clients
             else "<p>The bank has no client.</p>")
    return render(req, "Choose a client", f"{now}<h2>Clients</h2>{table}")


@page("POST", "/advisor/choose", who="advisor")
def choose(req):
    req.app.door.choose_client(req.session, req.form.get("username", ""))
    return redirect("/account")


@page("POST", "/advisor/clear", who="advisor")
def clear(req):
    req.app.door.clients(req.session)  # the door says who may: anyone but the advisor is refused here
    req.app.door.choose_client(req.session, None)
    return redirect("/advisor")
