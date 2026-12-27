"""The optional model planner, against a stand-in client. No request leaves the machine."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from corroborix.agent import investigate
from corroborix.agent.model_planner import ClaudePlanner, planner_from_env
from corroborix.agent.planner import RulePlanner
from corroborix.intake import open_bundle

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "mvp_incident"


class Stand_in:
    def __init__(self, pick: Any, stop_reason: str = "end_turn") -> None:
        self.pick, self.stop_reason = pick, stop_reason
        self.requests: list[dict[str, Any]] = []
        self.messages = self

    def create(self, **request: Any) -> Any:
        self.requests.append(request)
        labels = request["output_config"]["format"]["schema"]["properties"]["option"]["enum"]
        answer = self.pick(labels) if callable(self.pick) else self.pick
        return SimpleNamespace(stop_reason=self.stop_reason, usage=SimpleNamespace(input_tokens=100, output_tokens=10),
                               content=[SimpleNamespace(type="text", text=answer if isinstance(answer, str) else json.dumps(answer))])


def _run(planner: Any) -> Any:
    with open_bundle(FIXTURE) as evidence:
        return investigate(evidence, planner=planner)


def test_the_model_chooses_the_order_but_the_diagnosis_is_the_same() -> None:
    client = Stand_in(lambda labels: {"option": labels[-1], "reason": "It could disprove the current explanation."})
    result, rules = _run(ClaudePlanner(client=client)), _run(RulePlanner())
    assert any(step.planner == "claude" for step in result.steps)
    assert [s.source for s in result.steps] != [s.source for s in rules.steps]
    assert result.assessment.primary.key == rules.assessment.primary.key
    assert result.usage["calls"] == len(client.requests) and result.usage["input_tokens"] == 100 * len(client.requests)


def test_raw_records_are_never_sent() -> None:
    client = Stand_in(lambda labels: {"option": labels[0], "reason": "Next."})
    result = _run(ClaudePlanner(client=client))
    sent = json.dumps([request["messages"] for request in client.requests])
    logs = [item.text for item in result.observations if item.kind == "log" and len(item.text) > 30]
    assert logs and not any(text in sent for text in logs)


@pytest.mark.parametrize("client", [
    Stand_in({"option": "option_99", "reason": "Invented."}), Stand_in({"option": "delete the database", "reason": "x"}),
    Stand_in("not json"), Stand_in(lambda labels: {"option": labels[0], "reason": "x"}, "refusal"),
    Stand_in(lambda labels: {"option": labels[0], "reason": "x"}, "schema_enforcement_failed"), Stand_in(lambda labels: 1 / 0)],
    ids=["unknown option", "free text", "not json", "refusal", "schema failure", "service error"])
def test_anything_unexpected_returns_to_the_rules(client: Stand_in) -> None:
    result, rules = _run(ClaudePlanner(client=client)), _run(RulePlanner())
    assert [s.source for s in result.steps] == [s.source for s in rules.steps]
    assert {s.planner for s in result.steps} == {"rules"}
    assert len(client.requests) == 2  # then it stops asking


def test_the_reason_is_masked() -> None:
    client = Stand_in(lambda labels: {"option": labels[0], "reason": "Ask ops@example.com about it."})
    assert "ops@example.com" not in " ".join(step.why for step in _run(ClaudePlanner(client=client)).steps)


def test_rules_are_the_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CORROBORIX_PLANNER", raising=False)
    assert isinstance(planner_from_env(), RulePlanner)
    monkeypatch.setenv("CORROBORIX_PLANNER", "claude")
    assert isinstance(planner_from_env(), ClaudePlanner)
