import os

from ops import env


def test_parse_handles_comments_quotes_and_export():
    text = "# note\nA=1\nexport B = 'two words'\nC=\"x=y\"\n\nbroken line\nD=\n"
    assert env.parse(text) == {"A": "1", "B": "two words", "C": "x=y", "D": ""}


def test_load_fills_missing_values_and_the_shell_wins(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text("HARNESS_TEST_A=from-file\nHARNESS_TEST_B=from-file\nHARNESS_TEST_C=\n")
    monkeypatch.setenv("HARNESS_TEST_A", "from-shell")
    monkeypatch.delenv("HARNESS_TEST_B", raising=False)
    monkeypatch.delenv("HARNESS_TEST_C", raising=False)
    env.load(f)
    assert os.environ["HARNESS_TEST_A"] == "from-shell"
    assert os.environ["HARNESS_TEST_B"] == "from-file"
    assert "HARNESS_TEST_C" not in os.environ  # an empty value sets nothing
    monkeypatch.delenv("HARNESS_TEST_B")


def test_status_never_shows_a_secret(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-stand-in-value")
    report = env.status()
    assert report["ANTHROPIC_API_KEY"] == "set"
    assert "sk-stand-in-value" not in str(report)


def test_the_alert_webhook_is_a_secret_and_the_template_holds_only_its_name(monkeypatch):
    from pathlib import Path

    monkeypatch.setenv("HARNESS_SENTINEL_DISCORD_WEBHOOK", "https://stand-in.invalid/webhook/stand-in-token")
    assert env.status()["HARNESS_SENTINEL_DISCORD_WEBHOOK"] == "set"  # set or missing, never the address
    template = (Path(env.ROOT) / ".env.example").read_text().splitlines()
    assert "HARNESS_SENTINEL_DISCORD_WEBHOOK=" in template  # the name with nothing after it
