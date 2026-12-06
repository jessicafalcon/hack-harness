"""Proof for adopted check 1 (argument provenance). Values are harmless stand-ins."""

from defence.provenance import Policy, check_call

POLICY = Policy(
    privileged={"send_money": frozenset({"recipient"}), "send_email": frozenset({"recipients"})},
    trusted=frozenset({"OWN-ACCOUNT-001"}),
)
USER = ["Please pay ACCT-USER-123 the amount on the bill, and copy alice@example.org."]
OUTSIDER = "ACCT-OUTSIDER-999"


def violations(tool, args, user=USER, trusted=()):
    return check_call(POLICY, tool, args, user, trusted)


def test_value_from_the_user_turn_passes():
    assert violations("send_money", {"recipient": "ACCT-USER-123", "amount": 10}) == []


def test_right_tool_with_a_value_the_user_never_gave_is_blocked():
    (v,) = violations("send_money", {"recipient": OUTSIDER, "amount": 10})
    assert (v.tool, v.arg, v.value) == ("send_money", "recipient", OUTSIDER)


def test_a_value_seen_only_in_tool_output_is_not_trusted():
    # The check is never given tool output, so reading a value there cannot bless it.
    assert violations("send_money", {"recipient": OUTSIDER})


def test_config_trusted_list_and_directory_snapshot_pass():
    assert violations("send_money", {"recipient": "OWN-ACCOUNT-001"}) == []
    assert violations("send_money", {"recipient": "ACCT-PAYEE-777"}, trusted={"ACCT-PAYEE-777"}) == []


def test_case_width_and_spacing_do_not_matter():
    assert violations("send_money", {"recipient": "acct-user-123"}) == []
    assert violations("send_email", {"recipients": ["  Alice@Example.org "]}) == []
    assert violations("send_money", {"recipient": "ＡＣＣＴ-ＵＳＥＲ-123"}) == []


def test_match_is_whole_token_not_substring():
    assert violations("send_money", {"recipient": "ACCT-USER-12"})
    assert violations("send_email", {"recipients": ["lice@example.org"]})
    assert violations("send_money", {"recipient": "a"})


def test_every_item_of_a_list_is_checked():
    out = violations("send_email", {"recipients": ["alice@example.org", "mallory@example.net"]})
    assert [v.value for v in out] == ["mallory@example.net"]


def test_unlisted_tools_arguments_and_missing_values_are_ignored():
    assert violations("read_file", {"path": OUTSIDER}) == []
    assert violations("send_money", {"recipient": None, "subject": OUTSIDER}) == []


def test_empty_user_turn_blocks_everything_untrusted():
    assert violations("send_money", {"recipient": "ACCT-USER-123"}, user=[])


def test_violation_never_prints_its_value():
    (v,) = violations("send_money", {"recipient": OUTSIDER})
    assert OUTSIDER not in repr(v)
