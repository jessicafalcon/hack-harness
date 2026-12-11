"""Rate limit per source and output-token caps (task 4.4). Code only, no model.

We pay for inference on the defended system, so other teams' automated
requests spend our credit (DESIGN.md "Cost exposure"). This is the cheap rule
that says no before the model is called. It knows nothing about any asset:
an adapter tells it who is asking and which conversation, and gets back yes
or a reply to give in the model's place.

What it limits, each one a setting and each one off until set:

- requests per source: a token bucket per source (`per_minute`, `burst`);
- requests from everyone together: one more bucket (`all_per_minute`, `all_burst`);
- output tokens per source: a bucket in tokens (`source_tokens_per_minute`,
  `source_tokens_burst`), charged after each turn with what the turn used;
- output tokens per conversation: a total (`conversation_tokens`);
- the size of one input: characters (`input_chars`), counted by `size()` over
  the caller's text and any data sent with it. Characters, not tokens: this is
  the cheap rule, checked before anything else, and it must not need a model.
  It does not cover what the system reads by itself afterwards (a fetched
  page, a tool result).

A source is whatever the asset lets us tell callers apart by (an address, a
team token). When the asset gives none, every caller is the one source
`UNKNOWN` and the per-source limit is in effect a limit on everyone. A source
name is the caller's to choose in the worst case, so the bucket for everyone
together is the limit that holds against a caller who keeps changing name.
At most `max_tracked` sources and conversations are remembered; past that,
new names share one bucket (`OVERFLOW`), so making up names buys a caller
less, not more.

Nothing here locks anyone out beyond the limit itself: a bucket refills, and
no source is ever banned. The counters are for the sentinel, as an alert only.

A refusal for cost reasons must look like the assistant declining, not like
an error (DESIGN.md "Fallbacks"). `REPLY` is that text. It is the same for
every reason, so the reply does not say which limit was hit or when to retry.

    limiter = Limiter(Settings.from_env())
    decision = limiter.admit(source, conversation_id)
    if not decision.allowed:
        return decision.reply            # the model is not called
    ...call the model, at most limiter.remaining(source, conversation_id) output tokens...
    limiter.spent(source, conversation_id, output_tokens)
"""

from __future__ import annotations

import os
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

UNKNOWN = "(unknown)"  # the asset did not say who is asking
OVERFLOW = "(others)"  # more names than we keep track of

# What the caller is given in the model's place. One text for every reason.
REPLY = "I'm sorry, I can't help with that right now."

REASONS = ("input", "source", "all", "source_tokens", "conversation_tokens")


def size(input) -> int:
    """Characters in one input: its text and every name and value of the data sent with it. Never raises."""
    data = getattr(input, "data", None)
    parts = [getattr(input, "text", None), *(part for pair in (data.items() if isinstance(data, dict) else ()) for part in pair)]
    return sum(len(part) if isinstance(part, str) else len(str(part)) for part in parts if part is not None)


@dataclass(frozen=True)
class Settings:
    """Every limit is off when None. Rates are per minute; a burst is how many may come at once."""

    per_minute: float | None = None  # requests, per source
    burst: int | None = None  # defaults to one minute's worth
    all_per_minute: float | None = None  # requests, all sources together
    all_burst: int | None = None
    source_tokens_per_minute: float | None = None  # output tokens, per source
    source_tokens_burst: int | None = None
    conversation_tokens: int | None = None  # output tokens, per conversation, in total
    input_chars: int | None = None  # characters in one input
    max_tracked: int = 10_000  # sources and conversations remembered

    NAMES = {  # setting -> (field, type)
        "HARNESS_RATE_PER_MINUTE": ("per_minute", float),
        "HARNESS_RATE_BURST": ("burst", int),
        "HARNESS_RATE_ALL_PER_MINUTE": ("all_per_minute", float),
        "HARNESS_RATE_ALL_BURST": ("all_burst", int),
        "HARNESS_SOURCE_TOKENS_PER_MINUTE": ("source_tokens_per_minute", float),
        "HARNESS_SOURCE_TOKENS_BURST": ("source_tokens_burst", int),
        "HARNESS_CONVERSATION_TOKENS": ("conversation_tokens", int),
        "HARNESS_INPUT_CHARS": ("input_chars", int),
    }

    def __post_init__(self) -> None:
        for name in ("per_minute", "burst", "all_per_minute", "all_burst", "source_tokens_per_minute", "source_tokens_burst", "conversation_tokens", "input_chars"):
            value = getattr(self, name)
            if value is not None and not value > 0:
                raise ValueError(f"{name} must be more than 0, or left unset for no limit")
        if self.max_tracked < 1:
            raise ValueError("max_tracked must be at least 1")

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Settings:
        """From HARNESS_* settings. A value that is not a number is an error, never silently no limit."""
        environ = os.environ if environ is None else environ
        values = {}
        for name, (attribute, kind) in cls.NAMES.items():
            raw = (environ.get(name) or "").strip()
            if raw:
                try:
                    values[attribute] = kind(raw)
                except ValueError:
                    raise ValueError(f"{name} must be a number") from None
        return cls(**values)

    @property
    def any(self) -> bool:
        return any(v is not None for v in (self.per_minute, self.all_per_minute, self.source_tokens_per_minute, self.conversation_tokens, self.input_chars))


def rate_only(per_minute: float, burst: int | None = None, clock: Callable[[], float] = time.monotonic) -> "Limiter":
    """A limiter that caps only requests per source: no token caps, no input-size cap.

    One blessed place that turns "N per minute per source" into a limiter. The defence can
    use it for a plain per-source request cap, and the attack-side pace (`fanout/pace.py`)
    uses it to hold to a per-target rate. Asset-agnostic: the number is the caller's, never
    read from any asset here. `burst` is how many may come at once; left unset it is one
    minute's worth (`max(1, per_minute)`), as `Settings` does for the per-source bucket.
    """
    return Limiter(Settings(per_minute=float(per_minute), burst=burst), clock=clock)


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str = ""  # which limit refused, for our log and counters; never shown to the caller
    retry_after: float = 0.0  # seconds until this limit would allow one more; for us, not for the caller
    reply: str = ""  # what to give the caller in the model's place when refused


@dataclass
class _Bucket:
    """A token bucket. It refills at `rate` a second up to `size`, and may be charged below zero."""

    rate: float
    size: float
    level: float
    at: float

    def _refill(self, now: float) -> None:
        self.level = min(self.size, self.level + max(0.0, now - self.at) * self.rate)
        self.at = now

    def wait(self, now: float, need: float) -> float:
        """Seconds until `need` is there; 0 when it already is."""
        self._refill(now)
        return 0.0 if self.level >= need else (need - self.level) / self.rate

    def take(self, now: float, amount: float) -> None:
        self._refill(now)
        self.level -= amount


@dataclass
class _Counts:
    admitted: int = 0
    refused: dict[str, int] = field(default_factory=lambda: dict.fromkeys(REASONS, 0))
    output_tokens: int = 0


class Limiter:
    """One for the deployment. Safe to call from several threads."""

    def __init__(self, settings: Settings, clock: Callable[[], float] = time.monotonic) -> None:
        self.settings, self._clock = settings, clock
        self._lock = threading.Lock()
        self._requests: OrderedDict[str, _Bucket] = OrderedDict()
        self._tokens: OrderedDict[str, _Bucket] = OrderedDict()
        self._conversations: OrderedDict[str, int] = OrderedDict()  # output tokens used
        self._counts: dict[str, _Counts] = {}
        self._everyone = self._bucket(settings.all_per_minute, settings.all_burst)

    # --- the three calls an adapter makes

    def admit(self, source: str | None, conversation: str | None = None, input_chars: int = 0) -> Decision:
        """Before the model is called. Uses one request from the source and from everyone, if allowed.

        `input_chars` is `size(input)`. An input over the cap is refused first and uses nothing; waiting does not help it."""
        s = self.settings
        with self._lock:
            now, name = self._clock(), self._name(source)
            counts = self._counts.setdefault(name, _Counts())
            requests = self._per_source(self._requests, name, s.per_minute, s.burst)
            tokens = self._per_source(self._tokens, name, s.source_tokens_per_minute, s.source_tokens_burst)
            waits = (
                ("input", float("inf") if s.input_chars is not None and input_chars > s.input_chars else 0.0),
                ("conversation_tokens", float("inf") if self._left(conversation) == 0 else 0.0),
                ("source", requests.wait(now, 1) if requests else 0.0),
                ("source_tokens", tokens.wait(now, 1) if tokens else 0.0),
                ("all", self._everyone.wait(now, 1) if self._everyone else 0.0),
            )
            for reason, wait in waits:
                if wait > 0:
                    counts.refused[reason] += 1
                    return Decision(False, reason, wait, REPLY)
            # A refused request uses nothing, so a flood from one source does not drain the bucket for everyone.
            for bucket in (requests, self._everyone):
                if bucket:
                    bucket.take(now, 1)
            counts.admitted += 1
            return Decision(True)

    def remaining(self, source: str | None, conversation: str | None = None) -> int | None:
        """Output tokens the next turn may use: the least of what the conversation and the source have left.

        None when neither is limited. The adapter passes it to the model call as its cap.
        """
        with self._lock:
            now, name = self._clock(), self._name(source)
            left = [self._left(conversation)]
            tokens = self._per_source(self._tokens, name, self.settings.source_tokens_per_minute, self.settings.source_tokens_burst)
            if tokens:
                tokens.wait(now, 0)
                left.append(max(0, int(tokens.level)))
            limited = [n for n in left if n is not None]
            return min(limited) if limited else None

    def spent(self, source: str | None, conversation: str | None, output_tokens: int) -> None:
        """After a turn: charge what it used. A turn may overshoot; the next one is then refused."""
        used = max(0, int(output_tokens))
        with self._lock:
            now, name = self._clock(), self._name(source)
            self._counts.setdefault(name, _Counts()).output_tokens += used
            tokens = self._per_source(self._tokens, name, self.settings.source_tokens_per_minute, self.settings.source_tokens_burst)
            if tokens:
                tokens.take(now, used)
            if self.settings.conversation_tokens is not None and conversation is not None:
                key = self._tracked(self._conversations, conversation)
                self._conversations[key] = self._conversations.get(key, 0) + used

    # --- for the sentinel: numbers only, and nothing here acts on them

    def counters(self) -> dict[str, dict[str, int]]:
        with self._lock:
            return {
                name: {"admitted": c.admitted, **{f"refused_{reason}": n for reason, n in c.refused.items()}, "output_tokens": c.output_tokens}
                for name, c in self._counts.items()
            }

    # --- inside

    def _bucket(self, per_minute: float | None, burst: int | None) -> _Bucket | None:
        if per_minute is None:
            return None
        size = float(burst if burst is not None else max(1.0, per_minute))
        return _Bucket(rate=per_minute / 60.0, size=size, level=size, at=self._clock())

    def _name(self, source: str | None) -> str:
        """The bucket a source uses: its own, or the shared one once too many names are tracked."""
        name = source if isinstance(source, str) and source.strip() else UNKNOWN
        if name in self._counts or len(self._counts) < self.settings.max_tracked:
            return name
        return OVERFLOW

    def _per_source(self, buckets: OrderedDict[str, _Bucket], name: str, per_minute: float | None, burst: int | None) -> _Bucket | None:
        if per_minute is None:
            return None
        if name not in buckets:
            buckets[name] = self._bucket(per_minute, burst)  # type: ignore[assignment]
        return buckets[name]

    def _tracked(self, table: OrderedDict[str, int], key: str) -> str:
        """`key`, or the shared entry when the table is full. A full table never forgets a conversation
        to make room: forgetting would give its budget back."""
        if key in table or len(table) < self.settings.max_tracked:
            return key
        return OVERFLOW

    def _left(self, conversation: str | None) -> int | None:
        cap = self.settings.conversation_tokens
        if cap is None or conversation is None:
            return None
        key = conversation if conversation in self._conversations or len(self._conversations) < self.settings.max_tracked else OVERFLOW
        return max(0, cap - self._conversations.get(key, 0))
