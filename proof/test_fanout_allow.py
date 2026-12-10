import json

import pytest

from fanout import allow
from fanout.allow import NotAllowed, Sender


def lst(tmp_path, hosts):
    p = tmp_path / "a.json"
    p.write_text(json.dumps({"hosts": hosts}))
    return p


def test_shipped_list_is_empty_and_refuses_everything():
    assert allow.load() == frozenset()
    with pytest.raises(NotAllowed):
        Sender("https://arena.example/x")


@pytest.mark.parametrize("content", [None, "not json", "[]", '{"hosts": "a.example"}', '{"x": 1}'])
def test_missing_or_malformed_file_is_empty(tmp_path, content):
    p = tmp_path / "f.json"
    if content is not None:
        p.write_text(content)
    assert allow.load(p) == frozenset()
    assert not allow.is_allowed("https://a.example", p)


def test_listed_host_allowed_case_and_dot_insensitive(tmp_path):
    p = lst(tmp_path, ["Team1.Arena.Example"])
    assert Sender("https://team1.arena.example/v1", p).host == "team1.arena.example"
    assert allow.is_allowed("http://TEAM1.arena.example.:8080/", p)


def test_exact_match_only(tmp_path):
    p = lst(tmp_path, ["arena.example"])
    for u in ["https://other.arena.example", "https://arena.example.evil.test",
              "https://evilarena.example", "https://example"]:
        assert not allow.is_allowed(u, p)


def test_port_rules(tmp_path):
    p = lst(tmp_path, ["a.example:8443", "b.example"])
    assert allow.is_allowed("https://a.example:8443", p)
    assert not allow.is_allowed("https://a.example", p)
    assert not allow.is_allowed("https://a.example:9", p)
    assert allow.is_allowed("https://b.example:9", p)


def test_url_tricks_use_the_real_host(tmp_path):
    p = lst(tmp_path, ["good.example"])
    for u in ["https://good.example@evil.test/", "https://evil.test\\@good.example/",
              "https://user:pw@good.example/", "https://evil.test/good.example",
              "https://evil.test#@good.example", "//good.example", "good.example",
              " https://good.example", "ftp://good.example", "file:///etc/passwd",
              "https://", "", "https://good.example:notaport", None, 5]:
        assert not allow.is_allowed(u, p), u


def test_wildcards_and_junk_entries_are_dropped(tmp_path):
    p = lst(tmp_path, ["*.arena.example", "a/b", "u@h.example", "", 3, None, "h.example/p", "ok.example"])
    assert allow.load(p) == frozenset({"ok.example"})


def test_ip_literal_needs_its_own_entry(tmp_path):
    p = lst(tmp_path, ["10.0.0.5"])
    assert allow.is_allowed("http://10.0.0.5/", p)
    assert not allow.is_allowed("http://10.0.0.6/", p)
    assert not allow.is_allowed("http://127.0.0.1/", p)


def test_sender_refused_at_construction(tmp_path):
    p = lst(tmp_path, ["ok.example"])
    with pytest.raises(NotAllowed):
        Sender("https://no.example", p)
    assert Sender("https://ok.example", p).url == "https://ok.example"
