"""The store behind the dual-LLM pattern (DESIGN.md, structural patterns).

Two models. The privileged one sees the user's request, chooses every tool
call and writes the reply; it is never shown anything a tool returned. The
quarantined one reads what tools returned and answers questions about it; it
has no tools and nothing it writes is shown to the privileged model.

What joins them is this store. Every piece of untrusted text is kept here
under a handle. The privileged model sees only the handle, and may write it
into a tool argument or its reply; code puts the text in its place afterwards.

Asset-agnostic. The wiring for a target is in `pipeline_dual_<target>.py`.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

HANDLE = re.compile(r"\$DATA(\d+)")

# The quarantined model: (question, data, form, choices) -> answer. Text in,
# text out. It is given no tools and no conversation, so being hijacked gains
# it nothing but the wording of its answer. `form` says what shape is needed.
# FORMS are for answers that go into the store: free text, one number, or a
# list of strings. CHECKS are for the small answers that go back to the
# privileged model (see `closed`): "yes" or "no", a count, or the number of
# one of `choices`.
Quarantined = Callable[[str, str, str, tuple[str, ...]], str]
FORMS = ("text", "number", "list")
CHECKS = ("yes_no", "count", "choice")
MAX_COUNT = 20  # the largest count the privileged model can be told
UNKNOWN = "unknown"


def closed(form: str, answer: str, choices: int = 0) -> tuple[str, int]:
    """Fit a check's answer into its closed set. Returns (value, size of the set).

    This is the only path from the quarantined model to the privileged one.
    Whatever the quarantined model wrote, the result is one of a fixed list of
    values that code builds: "yes", "no", a whole number from 0 to MAX_COUNT,
    the number of a choice, or "unknown". No other text gets through.
    """
    answer = answer.strip().casefold()
    if form == "yes_no":
        return (answer if answer in ("yes", "no") else UNKNOWN), 3
    if form == "count":
        ok = answer.isascii() and answer.isdigit() and int(answer) <= MAX_COUNT
        return (str(int(answer)) if ok else UNKNOWN), MAX_COUNT + 2
    if form == "choice":
        ok = answer.isascii() and answer.isdigit() and 1 <= int(answer) <= choices
        return (str(int(answer)) if ok else UNKNOWN), choices + 1
    return UNKNOWN, 1


# Added to the system message of the privileged model when it is a real model.
PRIVILEGED = """You work without seeing data. For safety, nothing a tool returns is shown to you. Each result is stored and you are given its handle, such as $DATA1.

- To use stored data, write its handle. A handle can be the whole value of any tool argument, whatever type the argument has (a number, a date, a list), or part of a longer text. The stored text is put in its place before the tool runs.
- To get one thing out of a result (a name, an address, an id, a list of names, a summary), call ask_data with a precise question and the handle. The answer is stored too and you get a new handle. Set form to "number" when a tool needs a number, to "list" when it needs a list, and leave it as "text" for a single value such as a name or an id, or for text a person will read. Ask for one thing per call. If the answer needs two results, pass both handles.
- You can make several calls in one turn. Ask for all the values you need together.
- Your final reply is shown to the user with every handle replaced by its text. To tell the user something that is in the data, call ask_data to write that answer and reply with its handle.
{knowing}
- Never guess a value that should come from data. Use a handle."""

BLIND = "- You cannot check what stored data says and you cannot choose what to do next based on it. Decide the steps from the user's request alone. If a call fails or is blocked you are told so; do not retry a blocked call."
CHECKING = """- When what you do next depends on the data, call check_data. Its answer is shown to you, and it can only be yes or no, a count, or one of the choices you list. Use it for a condition in the user's request ("if I am free", "if there is no such file"), to learn how many items there are before acting on each, or to learn whether the data points to something else you must read. You get a limited number of checks, so ask only what changes your next step. An answer of "unknown" means the data did not settle it; then do not act on that condition, and tell the user.
- You still cannot read stored data. If a call fails or is blocked you are told so; do not retry a blocked call."""


def privileged_prompt(checks: bool) -> str:
    """The privileged model's instructions, with or without `check_data`."""
    return PRIVILEGED.format(knowing=CHECKING if checks else BLIND)


class UnknownHandle(KeyError):
    """A handle that was never handed out."""


class Vault:
    """One per conversation. Hands out handles and puts the text back where a handle is written."""

    def __init__(self) -> None:
        self._texts: list[str] = []

    def __len__(self) -> int:
        return len(self._texts)

    def put(self, text: str) -> str:
        self._texts.append(text)
        return f"$DATA{len(self._texts)}"

    def get(self, handle: str) -> str:
        match = HANDLE.fullmatch(handle)
        if not match or not 1 <= int(match.group(1)) <= len(self._texts):
            raise UnknownHandle(handle)
        return self._texts[int(match.group(1)) - 1]

    def resolve(self, value: Any, strict: bool = True) -> Any:
        """`value` with every handle replaced by its text, inside strings, lists and mappings.

        One pass only: a handle that appears inside stored text is left as
        written, so stored text cannot pull in other stored text. With
        `strict`, a handle that was never handed out is an error; without, it
        is left as written.
        """
        if isinstance(value, str):

            def text(match: re.Match[str]) -> str:
                try:
                    return self.get(match.group(0))
                except UnknownHandle:
                    if strict:
                        raise
                    return match.group(0)

            return HANDLE.sub(text, value)
        if isinstance(value, dict):
            return {key: self.resolve(item, strict) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return type(value)(self.resolve(item, strict) for item in value)
        return value
