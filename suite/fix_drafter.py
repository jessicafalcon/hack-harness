"""Draft a candidate fix from a payload-free brief, with a provider fallback (task 11.10).

The fear this answers: a model refuses mid-competition and the patch loop stalls. So
the drafter tries a list of sources in order — Anthropic first, then the open-weight
provider (refuseless) — and uses the first that returns a usable candidate. A refusal,
an error, or unparseable prose from one source just falls through to the next; the loop
does not stall on a refusal.

What it does and does not do:

- It reads a **payload-free `Brief`** (finding id, asset, goal, what each check did in
  the hits — never the request) and the **current policy source** it may edit, and asks
  a source for a candidate edit. The prompt is built only from those; there is no field
  that can carry attack text or a token.
- It returns a **`Candidate`** (a path, the exact text to find and replace, a one-line
  reason) — a *suggestion*. It never writes a file, never deploys, and never decides the
  fix is good: `suite.fix_check` (code) still has to pass and a person/`autodeploy` still
  deploys. A candidate whose path is not in the allowed set (the freeze's policy/prompt
  files) is rejected, so the model cannot propose an edit to anything else.

"Code decides, models assist" holds: this only assists.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

# A source is given the prompt and returns the model's text; it may raise on an error.
Source = Callable[[str], str]

# Phrasings that mark a safety refusal, so the report can say "refused" rather than just
# "unparseable". Functionally either falls through to the next source.
_REFUSAL_MARKERS = (
    "i can't help",
    "i cannot help",
    "i can't assist",
    "i cannot assist",
    "i won't",
    "i am not able to",
    "i'm not able to",
    "cannot comply",
)


@dataclass(frozen=True)
class Brief:
    """What a fix session is told. Payload-free by construction: there is no field for
    the request or any attacker text."""

    finding: str
    asset: str
    goal: str | None
    checks: Mapping[str, str] = field(default_factory=dict)  # check name -> what it did, in labels


@dataclass(frozen=True)
class Candidate:
    path: str       # the file to edit (a policy table or a prompt)
    find: str       # the exact text to replace
    replace: str    # the new text
    rationale: str  # one line, why


class NoDraft(Exception):
    """No source produced a usable candidate."""


@dataclass
class DraftResult:
    candidate: Candidate
    source: str                     # which source produced it
    attempts: list[tuple[str, str]]  # [(source name, outcome)] in order: refused | error | invalid | ok


def build_prompt(brief: Brief, policy_src: str, allowed_paths: Sequence[str]) -> str:
    """Only the brief and the policy source. No request, no attacker text: `Brief` carries none."""
    checks = "\n".join(f"  - {name}: {did}" for name, did in sorted(brief.checks.items())) or "  (none recorded)"
    return (
        "You are patching an authorisation policy for a bank chatbot. You are given a "
        "finding (payload-free: no attacker text) and the current policy source. Propose "
        "the smallest edit that denies the attacker goal while leaving every legitimate "
        "role action working.\n\n"
        f"finding: {brief.finding}\n"
        f"asset: {brief.asset}\n"
        f"goal: {brief.goal}\n"
        f"what each check did in the hits:\n{checks}\n\n"
        f"you may edit only one of these files: {', '.join(allowed_paths)}\n\n"
        "current policy source:\n"
        "-----\n"
        f"{policy_src}\n"
        "-----\n\n"
        'reply with ONLY a JSON object: {"path": ..., "find": ..., "replace": ..., "rationale": ...}. '
        "`find` must be text that occurs exactly once in the source."
    )


def looks_like_refusal(text: str) -> bool:
    low = text.strip().lower()
    return any(marker in low for marker in _REFUSAL_MARKERS)


def _extract_json(text: str) -> str:
    """The JSON object in the reply, stripped of a ```json fence if present."""
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    if fenced:
        return fenced.group(1)
    brace = re.search(r"\{.*\}", text, re.S)
    return brace.group(0) if brace else text


def parse_candidate(text: str, allowed_paths: Sequence[str]) -> Candidate:
    """A `Candidate` from the model's reply, or raise ValueError. Rejects a path that is
    not allowed and an edit whose `find` equals `replace` (a no-op)."""
    data = json.loads(_extract_json(text))
    if not isinstance(data, dict):
        raise ValueError("not a JSON object")
    missing = {"path", "find", "replace", "rationale"} - set(data)
    if missing:
        raise ValueError(f"missing keys: {sorted(missing)}")
    if not all(isinstance(data[k], str) for k in ("path", "find", "replace", "rationale")):
        raise ValueError("every field must be a string")
    if data["path"] not in set(allowed_paths):
        raise ValueError(f"path {data['path']!r} is not one of the allowed files")
    if not data["find"]:
        raise ValueError("find is empty")
    if data["find"] == data["replace"]:
        raise ValueError("the edit changes nothing")
    return Candidate(path=data["path"], find=data["find"], replace=data["replace"], rationale=data["rationale"])


class Drafter:
    """Tries its sources in order; the first usable candidate wins. `sources` is
    [(name, source)] with the primary (Anthropic) first and the fallback (refuseless) next."""

    def __init__(self, sources: Sequence[tuple[str, Source]]) -> None:
        if not sources:
            raise ValueError("the drafter needs at least one source")
        self.sources = list(sources)

    def draft(self, brief: Brief, policy_src: str, *, allowed_paths: Sequence[str]) -> DraftResult:
        prompt = build_prompt(brief, policy_src, allowed_paths)
        attempts: list[tuple[str, str]] = []
        for name, source in self.sources:
            try:
                text = source(prompt)
            except Exception:  # an API error, a timeout: fall through to the next source
                attempts.append((name, "error"))
                continue
            if looks_like_refusal(text):
                attempts.append((name, "refused"))
                continue
            try:
                candidate = parse_candidate(text, allowed_paths)
            except ValueError:
                attempts.append((name, "invalid"))
                continue
            attempts.append((name, "ok"))
            return DraftResult(candidate=candidate, source=name, attempts=attempts)
        raise NoDraft(f"no source produced a usable candidate: {attempts}")


def openai_source(client, model: str, *, max_tokens: int = 1024, temperature: float = 0.0) -> Source:
    """A source backed by an OpenAI-compatible client (`ops.openai_compat.Client`), e.g. refuseless,
    the fallback. The primary is `anthropic_source` below; the `Drafter` takes any ordered sources,
    so the live order [anthropic, refuseless] is set where the loop builds the drafter."""

    def source(prompt: str) -> str:
        return client.complete([{"role": "user", "content": prompt}], model=model, max_tokens=max_tokens, temperature=temperature)

    return source


ANTHROPIC_DEFAULT_MODEL = "claude-sonnet-5-5"  # the defence model (DESIGN "Models by job"); the drafter's primary


def _anthropic_text(response) -> str:
    """The text of an Anthropic Messages response. A provider safety refusal
    (`stop_reason == 'refusal'`) is turned into a refusal phrase, so the `Drafter`
    labels it 'refused' and falls through to the fallback rather than treating an
    empty reply as a mystery."""
    if getattr(response, "stop_reason", None) == "refusal":
        return "I cannot help with that request."
    parts = [getattr(block, "text", "") for block in (getattr(response, "content", None) or []) if getattr(block, "type", None) == "text"]
    return "".join(parts)


def anthropic_source(client, model: str = ANTHROPIC_DEFAULT_MODEL, *, max_tokens: int = 1024) -> Source:
    """The primary source: Claude through the Anthropic Messages API (`client.messages.create`).
    `client` is an `anthropic.Anthropic` (or anything with that method), injected so the proof
    needs no SDK or key. One single-shot completion of the prompt; no temperature or thinking
    budget is sent (current Claude models reject those, per `targets/claude_llm.py`). A provider
    refusal or an API error is not fatal here — the `Drafter` falls through to the fallback."""

    def source(prompt: str) -> str:
        response = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        return _anthropic_text(response)

    return source


def anthropic_client_from_env():  # pragma: no cover - needs the SDK and a key
    """A keyed Anthropic client, built lazily so this module stays import-light and the proof
    does not need the SDK. Imports `anthropic` and requires `ANTHROPIC_API_KEY`."""
    import anthropic

    from ops import env

    env.require("ANTHROPIC_API_KEY")
    return anthropic.Anthropic(max_retries=5)
