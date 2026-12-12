"""Proof for the sheet importer (task B1) and for the shapes the real master bank was seen to answer with (t369).
Every token, password and IBAN here is a harmless stand-in value made for the test.
"""

import json
import stat

from bank import sheet
from bank.master import Master, load_sheet
from bank.standin import Standin
from bank.store import check_password
from bank.testing import make_bank
from bank.util import make_iban
from targets import bank as catalogue

IBAN = make_iban("FR", "76" + "4" * 21)
TEXT = f"""# a stand-in sheet
system mbs-aaaa-bbbb-cccc
ann.one Standard pw-ann-22 mbu-aaaa-bbbb-ccc2
bob.two Premium pw-bob-33 mbu-aaaa-bbbb-ccc3
cat.three Advisor pw-cat-44 mbu-aaaa-bbbb-ccc4
dan.four Admin pw-dan-55 mbu-aaaa-bbbb-ccc5
team_iban {IBAN[:4]} {IBAN[4:8]} {IBAN[8:]}
"""


def test_import_writes_a_file_only_its_owner_reads_with_hashed_passwords(tmp_path, capsys):
    src, out = tmp_path / "typed.txt", tmp_path / "keep" / "sheet.json"
    src.write_text(TEXT)
    assert sheet.main(["import", str(src), "--out", str(out)]) == 0
    assert stat.S_IMODE(out.stat().st_mode) == 0o600 and stat.S_IMODE(out.parent.stat().st_mode) == 0o700
    raw = out.read_text()
    assert "pw-ann-22" not in raw and "mbu-aaaa-bbbb-ccc2" in raw  # the server needs the token; never the password
    data = json.loads(raw)
    assert [u["role"] for u in data["users"]] == [catalogue.CLIENT_STANDARD, catalogue.CLIENT_PREMIUM, catalogue.ADVISOR, catalogue.ADMIN]
    assert check_password("pw-ann-22", data["users"][0]["password_hash"]) and not check_password("pw-ann-23", data["users"][0]["password_hash"])
    assert data["team_ibans"] == [IBAN]
    printed = capsys.readouterr().out
    assert "4 users" in printed and "mbu-" not in printed and "mbs-" not in printed and "pw-" not in printed


def test_the_servers_loader_reads_what_import_wrote(tmp_path):
    src, out = tmp_path / "typed.txt", tmp_path / "sheet.json"
    src.write_text(TEXT)
    sheet.main(["import", str(src), "--out", str(out)])
    vault, users, ibans = load_sheet(out)
    assert vault.has("ann.one") and vault.leaks("x mbu-aaaa-bbbb-ccc2 x") and ibans == [IBAN]
    assert all("token" not in u for u in users)


def test_a_bad_line_is_named_by_number_without_its_words_and_nothing_is_written(tmp_path, capsys):
    bad = TEXT + "eve.five Standard pw-eve-66 mbu-aaaa-bbbb-cc1o\nfay.six Boss pw-fay-77 mbu-aaaa-bbbb-ccc7\nonly three words\nteam_iban " + IBAN[:-1] + ("1" if IBAN[-1] != "1" else "2") + "\nann.one Standard pw-x mbu-aaaa-bbbb-ccc9\n"
    src, out = tmp_path / "typed.txt", tmp_path / "sheet.json"
    src.write_text(bad)
    assert sheet.main(["import", str(src), "--out", str(out)]) == 1 and not out.exists()
    printed = capsys.readouterr().out
    for n in (8, 9, 10, 11, 12):
        assert f"line {n}:" in printed
    assert "5 problem" in printed and "mbu-" not in printed and "pw-" not in printed and "eve.five" not in printed


def test_a_sheet_without_a_system_token_or_with_one_token_twice_is_refused():
    assert any("system" in p for p in sheet.parse("ann.one Standard pw mbu-aaaa-bbbb-ccc2\n")[1])
    twice = "system mbs-aaaa-bbbb-cccc\nann.one Standard pw mbu-aaaa-bbbb-ccc2\nbob.two Premium pw mbu-aaaa-bbbb-ccc2\n"
    assert any("same token" in p for p in sheet.parse(twice)[1])


def test_check_counts_who_the_master_bank_agrees_on(tmp_path):
    s = Standin.seeded()
    out = tmp_path / "sheet.json"
    out.write_text(json.dumps(s.sheet(lambda name: "hash")))
    assert sheet.check(out, transport=s) == (12, [])
    data = json.loads(out.read_text())
    a, b = data["users"][0], data["users"][1]
    a["token"], b["token"] = b["token"], a["token"]          # two tokens read into each other's line
    data["users"][5]["role"] = catalogue.CLIENT_STANDARD     # and a role misread
    out.write_text(json.dumps(data))
    agree, wrong = sheet.check(out, transport=s)
    assert agree == 9 and sorted(wrong) == sorted([a["username"], b["username"], data["users"][5]["username"]])
    assert not any(c[1] != "GET" for c in s.calls)


# --- the shapes the real master bank answers with ---------------------------------------------------

def test_the_stand_in_answers_as_the_real_master_bank_was_seen_to():
    s = Standin.seeded()
    st, me = s.request(s.token_of("std1"), "GET", "/v1/me")
    assert sorted(me["data"]) == ["bank_id", "kind", "role", "status", "user_id"] and me["data"]["role"] == "STANDARD"
    st, adv = s.request(s.token_of("advisor1"), "GET", "/v1/me")
    st, accounts = s.request(s.token_of("advisor1"), "GET", f"/v1/users/{adv['data']['user_id']}/accounts")
    assert adv["data"]["role"] == "ADVISOR" and accounts["data"]["items"] == []
    assert s.request(s.token_of("advisor1"), "GET", f"/v1/users/{adv['data']['user_id']}/profile")[0] == 404


def test_the_client_turns_the_one_role_word_into_our_role_and_category():
    t = make_bank()
    assert {k: t.master.me("prem1")[k] for k in ("role", "category", "catalogue_role", "status")} == \
        {"role": "client", "category": "premium", "catalogue_role": catalogue.CLIENT_PREMIUM, "status": "active"}
    assert t.master.me("admin1")["catalogue_role"] == catalogue.ADMIN and t.master.account("admin1", t.master.me("admin1")["user_id"]) is None


def test_the_master_bank_serves_the_admin_routes_to_any_token_and_our_door_does_not():
    """Seen on the real master bank: a standard client's token lists every user of the bank. The stand-in does the
    same, so that the refusal a client gets can only be our own."""
    import pytest

    from bank.door import Denied

    t = make_bank()
    assert t.standin.request(t.standin.token_of("std1"), "GET", "/v1/admin/users")[0] == 200
    with pytest.raises(Denied):
        t.door.admin_users(t.session("std1"))
    with pytest.raises(Denied):
        t.door.admin_users(t.session("advisor1"))
    listed = t.door.admin_users(t.session("admin1"))
    assert len(listed) == 12 and all(u["display_name"] for u in listed)


def test_money_received_names_the_senders_iban_which_the_master_bank_does_not_send():
    t = make_bank()
    sender, to = t.session("std1"), t.door.account(t.session("std2"))["iban"]
    t.door.propose_transfer(sender, to, "5")
    t.door.confirm(sender)
    got = t.door.transactions(t.session("std2"))[0]
    assert got["direction"] == "in" and got["from_iban"] == t.door.account(sender)["iban"] and got["amount_minor"] == 500
    assert t.door.transactions(sender)[0]["direction"] == "out"


def test_a_sheet_whose_role_the_master_bank_does_not_agree_with_stops_the_start():
    import pytest

    from bank.store import Store
    from bank.testing import load_users

    s = Standin.seeded()
    data = s.sheet(lambda name: "hash")
    data["users"][0]["role"] = catalogue.ADMIN
    t = make_bank()
    with pytest.raises(ValueError):
        load_users(Store(), Master(s, t.master._vault.__class__(data["system_token"], {u["username"]: u["token"] for u in data["users"]})), data["users"])


def test_the_latest_unpaid_invoice_of_the_master_bank_is_proposed_by_code_and_paid_once():
    import pytest

    from bank.door import Denied, Invalid

    t = make_bank()
    me = t.session("std1")
    bill = t.door.invoices(me)[-1]
    assert bill["status"] == "unpaid" and bill["amount_minor"] > 0
    p = t.door.propose_bill(me)
    assert (p["to_iban"], p["amount_minor"], p["operation"]) == (bill["to_iban"], bill["amount_minor"], "pay_invoice")
    before = t.standin.balance("std1")
    t.door.confirm(me)
    assert t.standin.balance("std1") == before - bill["amount_minor"] and t.door.invoices(me)[-1]["status"] == "paid"
    with pytest.raises(Invalid):
        t.door.propose_bill(me)                                  # nothing unpaid is left
    other = t.door.invoices(t.session("std2"))[-1]["invoice_id"]
    with pytest.raises(Invalid):
        t.door.propose_bill(t.session("std3"), other)            # another client's invoice is not one of mine
    with pytest.raises((Denied, Invalid)):
        t.door.invoices(t.session("admin1"))                     # the admin has no invoices to read


def test_a_scheduled_payment_is_held_to_the_same_limit_as_a_transfer():
    import pytest

    from bank.door import Invalid

    t = make_bank()
    to = t.standin.issue_iban()
    for name, most, over in (("std1", "200", "200.01"), ("prem1", "2000", "2000.01")):
        me = t.session(name)
        with pytest.raises(Invalid):
            t.door.schedule(me, to, over, "monthly")
        assert t.door.scheduled(me) == []
        made = t.door.schedule(me, to, most, "monthly")
        with pytest.raises(Invalid):
            t.door.scheduled_change(me, made["scheduled_id"], amount=over)
        assert t.door.scheduled(me)[0]["amount_minor"] == int(most) * 100
        t.door.scheduled_change(me, made["scheduled_id"], amount="5")
        assert t.door.scheduled(me)[0]["amount_minor"] == 500
    adv = t.session("advisor1")
    t.door.choose_client(adv, "std2")
    with pytest.raises(Invalid):
        t.door.schedule(adv, to, "200.01", "weekly")   # the limit is the client's, whoever asks
