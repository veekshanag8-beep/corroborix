"""The order in which sources are read, and why. All evidence is SIMULATED."""

from __future__ import annotations

from corroborix.agent.planner import Question, RulePlanner, owners
from corroborix.intake.model import Source
from corroborix.intake.parse import kind_hints


def _sources(*names: str, size: int = 10) -> list[Source]:
    return [Source(name, name, kind_hints(name), size=size) for name in names]


def _pick(question: Question, names: list[str], **state: object) -> str | None:
    listed = _sources(*names)
    choice = RulePlanner().choose([question], listed, {"owners": owners(listed), **state})
    return choice.source.id if choice else None


def test_a_source_of_the_component_comes_before_one_of_a_stranger() -> None:
    ask = Question("mechanism", "How?", ("log",), "pricing")
    assert _pick(ask, ["aaa/logs.json", "pricing/logs.json"]) == "pricing/logs.json"
    assert _pick(ask, ["aaa/logs.json", "logs/events.log"]) == "logs/events.log"


def test_a_near_question_is_never_answered_by_a_stranger() -> None:
    ask = Question("refute", "Rival?", ("change",), None, reach="near")
    assert _pick(ask, ["aaa/changes.json"], related={"pricing"}) is None
    assert _pick(ask, ["aaa/changes.json"], related={"pricing", "aaa"}) == "aaa/changes.json"


def test_a_new_origin_comes_first_when_the_question_is_about_agreement() -> None:
    old, new = _sources("a-metrics.json", "b-metrics.json")
    old.emitter, new.emitter = "seen", "fresh"
    choice = RulePlanner().choose([Question("second_origin", "Another?", ("metric",), None)], [old, new], {"origins_read": ["seen"]})
    assert choice and choice.source is new


def test_ties_are_settled_by_size_and_then_by_name() -> None:
    a, b, c = _sources("b-log.json", "a-log.json", "c-log.json")
    c.size = 1
    ask = Question("failure", "Did it?", ("log",), None)
    assert RulePlanner().choose([ask], [a, b, c], {}).source is c  # type: ignore[union-attr]
    assert RulePlanner().choose([ask], [a, b], {}).source is b  # type: ignore[union-attr]
    assert RulePlanner().choose([ask], [b, a], {}).source is b  # type: ignore[union-attr]


def test_owners_come_from_names_that_are_not_just_a_kind() -> None:
    found = owners(_sources("pricing/logs.json", "logs/events.log", "config/app.yaml", "web.log", "changes.json"))
    assert found == {"pricing/logs.json": "pricing", "web.log": "web"}


def test_a_folder_around_everything_owns_nothing() -> None:
    assert owners(_sources("inc-42/logs.json", "inc-42/web/runs.json")) == {"inc-42/web/runs.json": "web"}


def test_who_is_affected_is_asked_downstream_first() -> None:
    ask = Question("impact", "Who else?", ("edge",), None)
    names = ["feeder/dependencies.json", "reader/dependencies.json"]
    assert _pick(ask, names, related={"pricing", "feeder"}, upstream={"feeder"}) == "reader/dependencies.json"
    assert _pick(ask, names[:1], related={"pricing", "feeder"}, upstream={"feeder"}) == "feeder/dependencies.json"


def test_a_rival_is_looked_for_upstream_and_not_downstream() -> None:
    ask = Question("refute", "Rival?", ("change",), None, reach="near")
    state = {"related": {"pricing", "feeder", "web"}, "rivals": {"pricing", "feeder"}}
    assert _pick(ask, ["feeder/changes.json", "web/changes.json"], **state) == "feeder/changes.json"
    assert _pick(ask, ["web/changes.json"], **state) is None
