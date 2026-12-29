"""The validation agent: a plan reaches the reviewer as a proposal only if the evidence supports it and it can fail."""

from __future__ import annotations

import ast
import copy
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from corroborix.agent import Investigation, investigate, validator
from corroborix.agent.actions import ActionLog
from corroborix.agent.validator import ValidationAgent
from corroborix.approval import DecisionError, build_package, render_markdown
from corroborix.approval.package import package_hash
from corroborix.casework import CaseService
from corroborix.intake import open_bundle
from corroborix.reasoning.verify import verify
from corroborix.remediation import build, recommend
from corroborix.schemas.package import check
from test_live_retrieval import Server
from test_live_retrieval import investigate as investigate_live

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "mvp_incident"
NONSENSE = {"measure": "banana", "now": "?", "expect": "?", "pass_if": "always", "fail_if": "never", "source": "nowhere", "evidence": ["does/not/exist#9"]}
Change = Callable[[dict[str, Any]], Any]


@pytest.fixture(scope="module")
def run() -> Investigation:
    with open_bundle(FIXTURE) as evidence:
        return investigate(evidence)


@pytest.fixture
def plan(run: Investigation) -> dict[str, Any]:
    finding = run.assessment.findings[0]
    advice = recommend(finding, run.assessment, run.observations, {}, verify(finding, run.assessment, run.observations, run.sources))
    return copy.deepcopy(advice)


@pytest.fixture
def server() -> Iterator[Server]:
    found = Server()
    yield found
    found.http.shutdown()
    found.http.server_close()


def judge(run: Investigation, plan: Any) -> dict[str, Any]:
    return ValidationAgent(ActionLog()).validate(plan, run.assessment.findings[0], run.assessment, run.observations, run.sources)


def reading(plan: dict[str, Any]) -> dict[str, Any]:
    return next(row for row in plan["validation"]["after"] if row["source"] == "Derived from the retrieved samples.")


def share(plan: dict[str, Any]) -> dict[str, Any]:
    return next(row for row in plan["validation"]["after"] if row["source"].startswith("Calculated"))


def test_a_plan_that_the_evidence_supports_passes(run: Investigation, plan: dict[str, Any]) -> None:
    said = judge(run, plan)
    assert said["result"] == "PASS" and not said["failures"] and len(said["checks"]) >= 8
    assert any("85%" in item for item in said["assumptions"]) and any("Watch for" in item for item in said["assumptions"])  # policy is declared, not passed off as evidence


@pytest.mark.parametrize(("change", "why"), [
    (lambda p: reading(p).update(evidence=["does/not/exist#9"]), "do not exist"),
    (lambda p: p["action"]["evidence"].append("invented.json#1"), "do not exist"),
    (lambda p: reading(p).update(evidence=[]), "cites no record"),
    (lambda p: reading(p).update(measure="banana"), "Nothing of this name was measured"),
    (lambda p: reading(p).update(pass_if="banana"), "not a condition that can be tested"),
    (lambda p: reading(p).update(pass_if="always", fail_if="never"), "not a condition that can be tested"),
    (lambda p: reading(p).update(pass_if="", fail_if=""), "not a condition that can be tested"),
    (lambda p: reading(p).update(pass_if="at most 999999", fail_if="above 999999"), "would pass"),
    (lambda p: reading(p).update(expect="near 777, its level before the incident"), "not the"),
    (lambda p: reading(p).update(fail_if="above 123456"), "The opposite is"),
    (lambda p: share(p).pop("assumption"), "not declared as an assumption"),
    (lambda p: share(p).update(assumption="trust me"), "not declared in a way"),
    (lambda p: share(p).update(pass_if="below 100000%", fail_if="100000% or more"), "not a share"),
    (lambda p: share(p).update(pass_if="below 10%", fail_if="10% or more", assumption="10% is not taken from the evidence."), "would not pass"),
    (lambda p: p["validation"].update(after=[]), "no validation criteria"),
    (lambda p: p.update(validation=None), "no validation criteria"),
    (lambda p: p.pop("validation"), "no validation criteria"),
    (lambda p: p["validation"].update(after="banana"), "malformed"),
    (lambda p: p["validation"]["after"].append({}), "malformed"),
    (lambda p: p["validation"].pop("before"), "malformed"),
    (lambda p: p["validation"].update(pass_rule="always"), "every measure"),
    (lambda p: p["validation"].update(watch_for="0 minutes"), "how long to watch"),
    (lambda p: p["validation"]["after"].append(copy.deepcopy(p["validation"]["after"][0])), "listed twice"),
    (lambda p: p.update(rollback=None), "no rollback"),
    (lambda p: p["rollback"].update(restore_to=p["action"]["proposed_value"]), "the state before this plan is"),
    (lambda p: p["rollback"].update(when=[f"{reading(p)['measure']} is {reading(p)['pass_if']}"]), "contradicts the pass condition"),
    (lambda p: p["rollback"].update(when=["banana"]), "not about any criterion"),
    (lambda p: p["rollback"].update(when=[]), "Not every main criterion"),
    (lambda p: p["rollback"]["steps"].__setitem__(0, "Set it to anything."), "do not set"),
    (lambda p: p["rollback"]["known_good"].update(value="7"), "known-good"),
    (lambda p: p["action"].update(proposed_value="500", summary=p["action"]["summary"].replace("50", "500")), "records 500 as the earlier value"),
    (lambda p: p["action"].update(summary="Set everything to 9."), "What it says to do"),
    (lambda p: p.update(executed=True), "nothing was executed"),
    (lambda p: p.update(kind="APPROVED"), "not a kind of recommendation"),
])
def test_anything_else_fails_and_says_why(run: Investigation, plan: dict[str, Any], change: Change, why: str) -> None:
    change(plan)
    said = judge(run, plan)
    assert said["result"] == "FAIL" and why in " ".join(said["failures"]), said["failures"]


@pytest.mark.parametrize("plan_", [None, "banana", [], {}, {"kind": "PROPOSED_CHANGE"}, {"kind": "READ_ONLY_CHECKS"}])
def test_what_is_no_plan_at_all_fails(run: Investigation, plan_: Any) -> None:
    assert judge(run, plan_)["result"] == "FAIL"


@pytest.mark.parametrize("junk", ["banana", "always", None, "at most 999999"])
def test_no_part_of_a_criterion_can_be_replaced(run: Investigation, plan: dict[str, Any], junk: Any) -> None:
    for number, row in enumerate(plan["validation"]["after"]):
        for key in row:
            if key == "assumption" and junk is None:
                continue  # leaving it out is tested above
            broken = copy.deepcopy(plan)
            broken["validation"]["after"][number][key] = [junk] if key == "evidence" else junk
            assert judge(run, broken)["result"] == "FAIL", (row["measure"], key)


def test_a_flagged_record_cannot_support_a_plan(run: Investigation, plan: dict[str, Any]) -> None:
    items = copy.deepcopy(run.observations)
    used = reading(plan)["evidence"][0]
    for item in items:
        if item.id == used:
            object.__setattr__(item, "flagged", True)
    said = ValidationAgent(ActionLog()).validate(plan, run.assessment.findings[0], run.assessment, items, run.sources)
    assert said["result"] == "FAIL" and "may not be used as support" in " ".join(said["failures"])


def test_no_change_is_not_a_pass(run: Investigation, plan: dict[str, Any]) -> None:
    only = build.withdraw(run.assessment.findings[0], run.assessment, run.observations, ["x"])
    said = judge(run, only)
    assert said["result"] == "NOT_APPLICABLE" and not said["checks"]


def test_a_normal_level_above_the_policy_limit_is_not_called_a_failure(run: Investigation) -> None:
    """The planner used to ask for less than 85% also where 99% was normal, so the right fix would have been rolled back. The agent found it."""

    case = copy.deepcopy(run)
    finding = case.assessment.findings[0]
    assert finding.trigger
    sums = finding.trigger.check("counterfactual").calculation
    assert sums
    sums.update(demand=49.5, old_limit=50, new_limit=10, share_of_old_limit=0.99, share_of_new_limit=4.95)
    advice = recommend(finding, case.assessment, case.observations, {}, None)
    assert (share(advice)["pass_if"], share(advice)["fail_if"]) == ("below 100%", "100% or more")
    assert judge(case, advice)["result"] == "PASS"
    share(advice).update(pass_if="below 85%", fail_if="85% or more", assumption="85% is a review policy limit, not taken from the evidence.")
    said = judge(case, advice)
    assert said["result"] == "FAIL" and "The expected 99% would not pass." in " ".join(said["failures"])


def broken_planner(monkeypatch: pytest.MonkeyPatch) -> None:
    real = build._validation
    monkeypatch.setattr(build, "_validation", lambda *args: {**real(*args), "after": [dict(NONSENSE)]})


def refused(package: dict[str, Any]) -> None:
    """Nowhere in the package may the failed plan look like a proposal, or its check like a pass."""

    finding = package["findings"][0]
    said, advice = finding["plan_validation"], finding["recommendation"]
    assert said["result"] == "FAIL" and said["withdrawn"] and any("banana" in item for item in said["failures"]) and any("do not exist" in item for item in said["failures"])
    assert (advice["kind"], advice["action"], advice["validation"], advice["rollback"], advice["executed"]) == ("READ_ONLY_CHECKS", None, None, None, False)
    assert "withdrawn" in advice["reason"] and advice["checks"]
    row = next(row for row in package["investigation"]["actions"] if row["agent"] == "VALIDATION_AGENT")
    assert row["status"] == "FAILED" and row["detail"].startswith("FAIL")
    text = render_markdown(package)
    assert "Result: **fail**" in text and "Withdrawn:" in text and "always" not in text.split("## Check of the plan")[0]
    assert "withdrew" in package["workflow"][4]["did"] and package["package_sha256"] == package_hash(package)
    assert "does/not/exist#9" not in {item["id"] for item in package["evidence"]}
    check(package)


def test_the_nonsense_plan_of_the_audit_is_refused(run: Investigation, monkeypatch: pytest.MonkeyPatch) -> None:
    """The audit put exactly this in place of the criteria, and the package was sealed as a proposed change with verification PASS."""

    good = build_package(run, case_id="audit")
    broken_planner(monkeypatch)
    bad = build_package(run, case_id="audit")
    assert good["findings"][0]["plan_validation"]["result"] == "PASS" and good["findings"][0]["recommendation"]["kind"] == "PROPOSED_CHANGE"
    refused(bad)
    one, two = good["findings"][0], bad["findings"][0]
    for key in ("root_cause", "root_cause_status", "confidence", "verification", "origins", "hypotheses", "causal_chain"):
        assert one[key] == two[key]  # the diagnosis has its own check, and does not change


def test_the_live_investigation_runs_the_agent_after_the_plan_and_before_the_seal(server: Server, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []
    real = ValidationAgent.validate

    def spy(self: ValidationAgent, *args: Any) -> dict[str, Any]:
        calls.append(len(server.seen))
        return real(self, *args)
    monkeypatch.setattr(ValidationAgent, "validate", spy)
    _, package = investigate_live(server, tmp_path, "pricing")
    assert calls == [len(server.seen)]  # once, and it asked the services for nothing
    order = [row["action"] for row in package["investigation"]["actions"]]
    assert order.index("STOP") < order.index("RECOMMEND") < order.index("VALIDATE_PLAN")
    assert package["findings"][0]["plan_validation"]["result"] == "PASS" and package["findings"][0]["recommendation"]["kind"] == "PROPOSED_CHANGE"


def test_a_failed_plan_cannot_be_approved_and_nothing_is_executed(server: Server, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    broken_planner(monkeypatch)
    cases, package = investigate_live(server, tmp_path, "pricing")
    refused(package)
    cases.accounts.add("asha", "Asha Rao", "approver", "Correct-Horse-9-battery")

    def decide(decision: str) -> dict[str, Any]:
        return cases.decide(package["case_id"], 1, decision=decision, username="asha", reason="Looks fine to me", package_sha256=package["package_sha256"])
    sent = len(server.seen)
    with pytest.raises(DecisionError, match="cannot be approved"):
        decide("APPROVED")
    assert any(row["event"] == "DECISION_REFUSED" for row in cases.store.audit_trail(package["case_id"]))
    assert decide("REJECTED")["decision"]["decision"] == "REJECTED"
    assert len(server.seen) == sent and {method for method, _ in server.seen} == {"GET"}


def test_a_package_of_an_earlier_version_can_still_be_read_and_approved(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cases = CaseService(tmp_path / "w")
    real = cases.store.add_package

    def older(package: dict[str, Any]) -> Any:
        for finding in package["findings"]:
            finding.pop("plan_validation", None)
        package["package_sha256"] = package_hash(package)
        return real(package)
    monkeypatch.setattr(cases.store, "add_package", older)
    package = cases.investigate_path(FIXTURE)
    check(package)
    assert "Check of the plan" not in render_markdown(package)
    cases.accounts.add("asha", "Asha Rao", "approver", "Correct-Horse-9-battery")
    assert cases.decide(package["case_id"], 1, decision="APPROVED", username="asha", reason="Checked by hand", package_sha256=package["package_sha256"])["decision"]


def test_the_agent_can_reach_nothing_and_shares_no_code_with_the_planner() -> None:
    tree = ast.parse(Path(validator.__file__).read_text(encoding="utf-8"))
    names = {node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)} | {item.name for node in ast.walk(tree) if isinstance(node, ast.Import) for item in node.names}
    assert not any(word in name for name in names for word in ("remediation", "gateway", "live", "subprocess", "socket", "http", "urllib", "os", "requests", "approval"))
    called = {node.func.id for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    assert not called & {"open", "exec", "eval", "compile", "__import__"}
