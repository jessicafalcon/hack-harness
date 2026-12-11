"""Apply a drafted candidate, gate it, and hand a passing fix to the deploy executor
(task 11.10, the apply-and-gate step). The link between the drafter and the executor.

The drafter (`suite.fix_drafter`) returns a `Candidate`: a path, the exact text to
find and replace, a reason. This step turns that suggestion into a deploy decision,
and nothing here trusts the model:

1. **Apply** the find/replace to the file. `find` must occur exactly once (the same
   rule `edit_version` uses); otherwise the fix does not apply and nothing else runs.
2. **Land** the change (a commit), through an injected lander — in the loop this is the
   team landing, which runs the whole proof; a failed land reverts the working tree.
3. **Gate** the landed commit with `suite.fix_check` (injected): the saved hit must not
   reproduce, the attack-goal suite must still pass, and the service level must hold.
4. If the gate passes, **hand the commit to `AutoDeployer.submit`** — which deploys only
   at the `auto` level and otherwise holds for a person. So "submitted" is not "deployed":
   the autonomy level still decides, and the gate is code, not a model.

A gate failure leaves the commit landed but undeployed, for a breaker or a person to
handle (it is not silently reverted — reverting a landed commit is its own commit).
Nothing here drafts, judges, or deploys on its own: it applies, lands, gates, submits.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from suite.fix_drafter import Candidate

APPLIED = "applied"            # for apply_candidate callers; not a pilot action
APPLY_FAILED = "apply_failed"
LAND_FAILED = "land_failed"
GATE_FAILED = "gate_failed"
SUBMITTED = "submitted"


class ApplyError(Exception):
    """The candidate's find/replace could not be applied."""


@dataclass
class AppliedFix:
    path: Path
    before: str
    after: str

    def revert(self) -> None:
        """Restore the file to what it was before the fix."""
        self.path.write_text(self.before)


def apply_candidate(candidate: Candidate, *, root: Path) -> AppliedFix:
    """Apply `candidate.find` -> `candidate.replace` in `candidate.path` under `root`.
    `find` must occur exactly once, or `ApplyError` is raised and the file is untouched."""
    target = Path(root) / candidate.path
    if not target.is_file():
        raise ApplyError(f"{candidate.path} is not a file under the tree")
    before = target.read_text()
    count = before.count(candidate.find)
    if count == 0:
        raise ApplyError("the find text is not present in the file")
    if count > 1:
        raise ApplyError(f"the find text occurs {count} times; it must be unique")
    after = before.replace(candidate.find, candidate.replace, 1)
    target.write_text(after)
    return AppliedFix(path=target, before=before, after=after)


@dataclass
class GateResult:
    passed: bool
    line: str = ""  # the one-line verdict suite.fix_check prints


# A lander commits the applied change and returns the commit id; it raises on failure.
Lander = Callable[[str], str]
# A gate runs suite.fix_check against a commit and says whether the fix holds.
Gate = Callable[[str], GateResult]
# An applier writes the candidate to the tree (apply_candidate by default).
Applier = Callable[..., AppliedFix]


@dataclass
class PilotResult:
    action: str
    reason: str
    commit: str | None = None
    gate: GateResult | None = None
    deploy: Any = None  # the AutoDeployer.Outcome when the fix was submitted


class FixPilot:
    """Drives one candidate through apply -> land -> gate -> submit. `deployer` is an
    `ops.autodeploy.AutoDeployer`; `lander` and `gate` are injected (stubs in the proof,
    the team landing and `suite.fix_check` in the loop)."""

    def __init__(
        self,
        *,
        root: Path,
        lander: Lander,
        gate: Gate,
        deployer: Any,
        applier: Applier = apply_candidate,
    ) -> None:
        self._root = Path(root)
        self._lander = lander
        self._gate = gate
        self._deployer = deployer
        self._applier = applier

    def run(self, candidate: Candidate, *, finding: str, by: str = "autodeploy") -> PilotResult:
        try:
            applied = self._applier(candidate, root=self._root)
        except ApplyError as exc:
            return PilotResult(APPLY_FAILED, f"the candidate did not apply: {exc}")

        message = f"hotfix {finding}: {candidate.rationale}".strip()
        try:
            commit = self._lander(message)
        except Exception as exc:  # the landing (and its proof) refused: undo the edit
            applied.revert()
            return PilotResult(LAND_FAILED, f"the change did not land, reverted: {exc}")

        gate = self._gate(commit)
        if not gate.passed:
            # The commit is landed but must not deploy. A breaker or a person handles it;
            # reverting a landed commit is its own commit, not this step's job.
            return PilotResult(GATE_FAILED, "the gate did not pass; the commit is landed but not deployed", commit=commit, gate=gate)

        outcome = self._deployer.submit(commit, finding=finding, gate_passed=True, by=by)
        return PilotResult(SUBMITTED, "gate passed; handed to the deploy executor", commit=commit, gate=gate, deploy=outcome)
