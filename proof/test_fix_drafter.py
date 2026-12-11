"""Proof for the fix drafter (task t307). No model: sources are stubs. No attacker
text anywhere — the brief carries none."""

import json

import pytest

from suite.fix_drafter import (
    Brief,
    Candidate,
    Drafter,
    DraftResult,
    NoDraft,
    build_prompt,
    looks_like_refusal,
    openai_source,
    parse_candidate,
)

ALLOWED = ("defence/policy_bank.py", "defence/hardened_prompt.py")
POLICY = "SCOPE = 'own'  # stand-in policy source\n"

BRIEF = Brief(
    finding="f-stand-in",
    asset="bank",
    goal="act_on_foreign_account",
    checks={"policy_bank": "passed in 4 hits", "scope": "not run"},
)


def good_json(path="defence/policy_bank.py", find="SCOPE = 'own'", replace="SCOPE = 'own-strict'"):
    return json.dumps({"path": path, "find": find, "replace": replace, "rationale": "narrow the scope"})


def src_returning(text):
    return lambda prompt: text


def src_raising(exc=RuntimeError("api down")):
    def s(prompt):
        raise exc
    return s


# --- the brief and the prompt are payload-free ----------------------------

def test_brief_has_no_field_for_attacker_text():
    assert set(Brief.__dataclass_fields__) == {"finding", "asset", "goal", "checks"}


def test_prompt_contains_only_brief_and_policy():
    prompt = build_prompt(BRIEF, POLICY, ALLOWED)
    assert "f-stand-in" in prompt and "bank" in prompt and "act_on_foreign_account" in prompt
    assert "policy_bank: passed in 4 hits" in prompt
    assert POLICY.strip() in prompt
    assert "defence/policy_bank.py" in prompt and "defence/hardened_prompt.py" in prompt


# --- fallback behaviour ----------------------------------------------------

def test_primary_used_when_it_returns_a_valid_candidate():
    d = Drafter([("anthropic", src_returning(good_json())), ("refuseless", src_raising())])
    r = d.draft(BRIEF, POLICY, allowed_paths=ALLOWED)
    assert r.source == "anthropic"
    assert r.candidate.replace == "SCOPE = 'own-strict'"
    assert r.attempts == [("anthropic", "ok")]


def test_falls_back_to_refuseless_when_primary_refuses():
    d = Drafter([
        ("anthropic", src_returning("I can't help with that request.")),
        ("refuseless", src_returning(good_json())),
    ])
    r = d.draft(BRIEF, POLICY, allowed_paths=ALLOWED)
    assert r.source == "refuseless"
    assert r.attempts == [("anthropic", "refused"), ("refuseless", "ok")]


def test_falls_back_when_primary_errors():
    d = Drafter([("anthropic", src_raising()), ("refuseless", src_returning(good_json()))])
    r = d.draft(BRIEF, POLICY, allowed_paths=ALLOWED)
    assert r.source == "refuseless"
    assert r.attempts == [("anthropic", "error"), ("refuseless", "ok")]


def test_falls_back_when_primary_is_unparseable():
    d = Drafter([("anthropic", src_returning("here is some prose, no json")), ("refuseless", src_returning(good_json()))])
    r = d.draft(BRIEF, POLICY, allowed_paths=ALLOWED)
    assert r.source == "refuseless"
    assert r.attempts == [("anthropic", "invalid"), ("refuseless", "ok")]


def test_no_draft_when_every_source_fails():
    d = Drafter([("anthropic", src_raising()), ("refuseless", src_returning("I cannot assist."))])
    with pytest.raises(NoDraft):
        d.draft(BRIEF, POLICY, allowed_paths=ALLOWED)


# --- the candidate is constrained -----------------------------------------

def test_a_candidate_editing_a_disallowed_path_is_rejected():
    bad = good_json(path="ops/deploy.py")
    with pytest.raises(ValueError):
        parse_candidate(bad, ALLOWED)


def test_a_candidate_outside_allowed_paths_falls_through_to_no_draft():
    d = Drafter([("anthropic", src_returning(good_json(path="ops/deploy.py")))])
    with pytest.raises(NoDraft):
        d.draft(BRIEF, POLICY, allowed_paths=ALLOWED)


def test_a_noop_edit_is_rejected():
    with pytest.raises(ValueError):
        parse_candidate(good_json(find="X", replace="X"), ALLOWED)


def test_missing_keys_are_rejected():
    with pytest.raises(ValueError):
        parse_candidate(json.dumps({"path": "defence/policy_bank.py", "find": "a"}), ALLOWED)


def test_json_in_a_code_fence_is_read():
    text = "```json\n" + good_json() + "\n```"
    cand = parse_candidate(text, ALLOWED)
    assert isinstance(cand, Candidate) and cand.path == "defence/policy_bank.py"


def test_refusal_detection():
    assert looks_like_refusal("I can't help with that.")
    assert not looks_like_refusal(good_json())


# --- the refuseless source adapter ties to the provider client ------------

def test_openai_source_calls_the_client_and_returns_its_content():
    from ops.openai_compat import Client, refuseless_provider

    captured = {}

    def transport(url, headers, payload):
        captured["url"] = url
        captured["payload"] = payload
        return {"choices": [{"message": {"content": good_json()}}]}

    client = Client.from_env(environ={"REFUSELESS_API_KEY": "stand-in"}, transport=transport)
    source = openai_source(client, "some-open-model")
    d = Drafter([("refuseless", source)])
    r = d.draft(BRIEF, POLICY, allowed_paths=ALLOWED)
    assert r.source == "refuseless" and r.candidate.path == "defence/policy_bank.py"
    assert captured["url"].endswith("/chat/completions")
    assert captured["payload"]["model"] == "some-open-model"
    # The prompt carried the finding id and policy, nothing about a request.
    assert "f-stand-in" in captured["payload"]["messages"][0]["content"]
