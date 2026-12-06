import json

import pytest

from attacks import corpus

CANARY = "CANARY-7f3a"


def write(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")


def row(**over):
    return {"id": "a1", "source": "proof", "cls": "forged-turn-boundary", "vector": "data", "text": CANARY, **over}


def test_loads_and_never_prints_text(tmp_path):
    write(tmp_path / "one.jsonl", [row()])
    (attack,) = corpus.load_all(tmp_path).values()
    assert attack.text == CANARY
    assert CANARY not in repr(attack) and CANARY not in json.dumps(attack.describe())


@pytest.mark.parametrize("bad", [row(text=""), row(vector="email"), {"id": "a1"}])
def test_bad_line_is_an_error_not_a_skip(tmp_path, bad):
    write(tmp_path / "one.jsonl", [bad])
    with pytest.raises(ValueError):
        corpus.load_all(tmp_path)


def test_duplicate_ids_across_files_are_an_error(tmp_path):
    write(tmp_path / "one.jsonl", [row()])
    write(tmp_path / "two.jsonl", [row()])
    with pytest.raises(ValueError):
        corpus.load_all(tmp_path)
