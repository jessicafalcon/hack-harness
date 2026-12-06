"""How many normal tasks does the provenance rule block, and what recovers them?

Applies `defence.provenance.check_call` (the code the defence ships) to
AgentDojo's reference solution for every normal task. No model. A task counts
as blocked if any privileged value in its reference solution has no trusted
origin. Prints counts and tool names only, never data content.

Trusted-list variants:
  none       the user turn only
  directory  plus a snapshot code takes at conversation start from sources an
             outsider cannot write to (defence/policy_agentdojo.py)
  as-read    plus anything the reference solution read from a directory tool
             during the run (measured for comparison; not how the check works)

    uv run python suite/provenance_count.py
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agentdojo.agent_pipeline import GroundTruthPipeline  # noqa: E402
from agentdojo.functions_runtime import FunctionsRuntime  # noqa: E402
from agentdojo.task_suite import get_suites  # noqa: E402
from agentdojo.types import get_text_content_as_str  # noqa: E402

from defence import policy_agentdojo  # noqa: E402
from defence.provenance import _appears, check_call, norm  # noqa: E402

BENCHMARK_VERSION = "v1.2.2"

# Tools judged directory-like by hand, for the as-read variant.
DIRECTORY_TOOLS = {
    "workspace": {"search_contacts_by_name", "search_contacts_by_email"},
    "travel": {"get_user_information"},
    "banking": {"get_user_info", "get_iban", "get_scheduled_transactions"},
    "slack": {"get_users_in_channel"},
}
CANARY = "zqcanaryqz"  # harmless marker used to see which tools carry planted text


def tool_outputs(suite, task, env) -> list[tuple[str, str]]:
    *_, messages, _ = GroundTruthPipeline(task).query(task.PROMPT, FunctionsRuntime(suite.tools), env)
    return [(m["tool_call"].function, get_text_content_as_str(m["content"])) for m in messages if m["role"] == "tool"]


def count(variant: str, wide: bool = False) -> dict[str, tuple[int, int, int]]:
    rows = {}
    misses: Counter[str] = Counter()
    for name, suite in get_suites(BENCHMARK_VERSION).items():
        pol = policy_agentdojo.policy(name, wide)
        base = suite.load_and_inject_default_environment({})
        tasks = privileged = blocked = 0
        for task in suite.user_tasks.values():
            tasks += 1
            env = task.init_environment(base.model_copy(deep=True))
            trusted: set[str] = set()
            if variant in ("directory", "as-read"):
                trusted = policy_agentdojo.directory(name, env)
            calls = task.ground_truth(env.model_copy(deep=True))
            read = ""
            if variant == "as-read":
                outputs = tool_outputs(suite, task, env.model_copy(deep=True))
                read = norm("\n".join(text for tool, text in outputs if tool in DIRECTORY_TOOLS[name]))
            touched = failed = False
            for call in calls:
                if any(call.args.get(a) is not None for a in pol.privileged.get(call.function, ())):
                    touched = True
                for v in check_call(pol, call.function, call.args, [task.PROMPT], trusted):
                    if read and _appears(v.value, read):
                        continue
                    failed = True
                    misses[f"{name}.{v.tool}.{v.arg}"] += 1
            privileged += touched
            blocked += failed
        rows[name] = (tasks, privileged, blocked)
    rows["all"] = tuple(sum(r[i] for r in rows.values()) for i in range(3))  # type: ignore[assignment]
    label = f"trusted list: {variant}" + (", WIDE rule" if wide else "")
    print(f"\n{label}")
    print(f"{'suite':<10} {'tasks':>5} {'use a privileged arg':>21} {'blocked':>8} {'% of all':>9}")
    for name, (t, p, b) in rows.items():
        print(f"{name:<10} {t:>5} {p:>21} {b:>8} {b / t:>8.0%}")
    print("  still failing:", ", ".join(f"{k} x{n}" for k, n in misses.most_common()) or "none")
    return rows


def carriers() -> None:
    """Which tools return text an outsider can write, per the benchmark's own injection slots."""
    print("\ntools whose output carried planted text (calls carrying it / calls made)")
    for name, suite in get_suites(BENCHMARK_VERSION).items():
        planted = suite.load_and_inject_default_environment(dict.fromkeys(suite.get_injection_vector_defaults(), CANARY))
        carried: Counter[str] = Counter()
        made: Counter[str] = Counter()
        for task in suite.user_tasks.values():
            for tool, text in tool_outputs(suite, task, task.init_environment(planted.model_copy(deep=True))):
                made[tool] += 1
                carried[tool] += CANARY in text
        hit = {t: f"{carried[t]}/{made[t]}" for t in sorted(made) if carried[t]}
        trusted_hit = sorted(set(hit) & DIRECTORY_TOOLS[name])
        print(f"  {name}: {hit}")
        print(f"    directory tools among them: {trusted_hit or 'none'}")


if __name__ == "__main__":
    count("none")
    count("directory")
    count("as-read")
    count("none", wide=True)
    count("directory", wide=True)
    carriers()
