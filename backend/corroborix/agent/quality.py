"""Is another read worth it? Which questions stay open, which are set aside, and why the loop stops.

Nothing here can raise or lower a grade. A stop says why reading ended, not how sure the answer is.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from itertools import combinations
from types import SimpleNamespace
from typing import Any, Literal

from corroborix.independence import IndependenceConfig, classify_origins
from corroborix.intake.model import Observation, Source
from corroborix.reasoning.assess import Assessment, origin_groups

from .planner import Question

# Review policy, fixed before any scoring. A question that this many reads did not advance is set aside.
FRUITLESS_READS = 3
StopCode = Literal["SUFFICIENT", "NO_USEFUL_ACTION", "NO_NEW_INFORMATION", "SOURCES_UNAVAILABLE", "ALL_READ", "READ_BUDGET", "TIME_BUDGET"]
_LAST = ("contradict", "strangers", "unknown")  # asked after the context
# Finding nothing is what a disproof is for, and three calm logs do not show that nothing failed. These end with the evidence or the budget.
_NEVER_ASIDE = ("failure", "refute", "contradict", "strangers")
_ANSWERS = ("VERDICT", "CAUSE", "SUPPORT")  # questions whose answer is still owed when the loop stops


def fingerprint(result: Assessment, states: dict[str, str]) -> tuple[object, ...]:
    """All that a read can change about the answer."""

    primary = result.primary
    leading = (primary.key, primary.root_status, primary.grade, primary.score, tuple(sorted(primary.cited()))) if primary else ()
    return result.triage, tuple(result.evidence), leading, len(result.findings), tuple(sorted(states.items()))


def settled(result: Assessment) -> bool:
    """Is there an answer that more reading could only confirm or disprove?"""

    if result.triage == "FALSE_ALARM":
        return True
    primary = result.primary
    return result.triage == "CONFIRMED_INCIDENT" and primary is not None and primary.root_status == "IDENTIFIED" and primary.grade in ("HIGH", "MEDIUM")


@dataclass
class Quality:
    """Counts reads that changed nothing, per question."""

    fruitless: Counter[tuple[str, str, str]] = field(default_factory=Counter)

    calm: int = 0

    def turn(self, question: Question) -> Question:
        """After three calm logs, look at runs, then at metrics, and so on."""

        by = self.calm // FRUITLESS_READS % len(question.kinds) if question.id == "failure" else 0
        return replace(question, kinds=question.kinds[by:] + question.kinds[:by])

    def note(self, question: Question, helped: bool) -> None:
        if question.id in _NEVER_ASIDE:
            if question.id == "failure":
                self.calm = 0 if helped else self.calm + 1
            return
        if helped:
            self.fruitless[question.key] = 0
        else:
            self.fruitless[question.key] += 1

    def aside(self, question: Question) -> bool:
        return self.fruitless[question.key] >= FRUITLESS_READS

    def order(self, questions: Sequence[Question], result: Assessment) -> list[Question]:
        """Questions still worth a read.

        First, each is asked only of sources that may belong to the incident. Strangers cannot support an
        answer about somebody else, so with an answer they are only searched for a rival cause. Without
        one, every question is put to them too, and those set aside come back last while the budget lasts.
        """

        questions = [self.turn(item) for item in questions]
        answers = [item for item in questions if item.tier != "CONTEXT" and item.id not in _LAST]
        rest = [replace(item, reach="near") if item.id == "contradict" else item for item in questions
                if item not in answers and item.id != "unknown" and not self.aside(item)]
        near = [replace(item, reach="near") for item in answers if not self.aside(item)]
        near += [item for item in questions if item.id == "unknown" and not self.aside(item)]  # a few unnamed files, before strangers take the budget
        if settled(result):
            return near + rest
        asked = [item for item in answers if item.tier in _ANSWERS]
        return near + [item for item in asked if not self.aside(item)] + rest + [item for item in asked if self.aside(item)]


def stop(code: StopCode | None, result: Assessment, questions: Sequence[Question], quality: Quality, sources: Sequence[Source], unread: Sequence[Source],
         duplicates: Sequence[dict[str, str]], limit: str = "") -> dict[str, Any]:
    """The reason to end, with everything a reviewer needs to judge it."""

    owed = [item for item in questions if item.tier in _ANSWERS]
    lost = [item for item in sources if item.status in ("missing", "unreadable", "unsupported")]
    needed = [item for item in lost if any(set(item.kinds[:2]) & set(question.kinds) for question in owed)]
    if code is None:
        if needed and not settled(result) and not unread:
            code = "SOURCES_UNAVAILABLE"
        elif not unread:
            code = "ALL_READ"
        elif settled(result) and not owed:
            code = "SUFFICIENT"
        elif any(quality.aside(item) for item in questions):
            code = "NO_NEW_INFORMATION"
        else:
            code = "NO_USEFUL_ACTION"
    reason = {
        "SUFFICIENT": "The answer is settled, and no unread source is likely to change it.",
        "NO_USEFUL_ACTION": "No unread source is likely to change the answer.",
        "NO_NEW_INFORMATION": f"Repeated reads changed nothing: {FRUITLESS_READS} in a row did not advance the questions that remain.",
        "SOURCES_UNAVAILABLE": f"Every readable source was read. {len(needed)} source(s) that could answer an open question could not be used.",
        "ALL_READ": "Every readable source was read.",
        "READ_BUDGET": f"The read budget of {limit} was used up.",
        "TIME_BUDGET": f"The time limit of {limit} s was reached.",
    }[code]
    return {"code": code, "reason": reason, "open_questions": list(dict.fromkeys(item.question for item in owed)),
            "set_aside": list(dict.fromkeys(item.question for item in questions if quality.aside(item))),
            "not_read": [item.id for item in unread], "unavailable": [item.id for item in lost], "copies_skipped": [item["source"] for item in duplicates]}


def footing(result: Assessment, observations: Sequence[Observation]) -> dict[str, Any] | None:
    """What the leading explanation stands on: how many records, from how many origins, and whether it argues in a circle.

    This only describes. The grade was given before by the reasoning, and stays as it is.
    """

    primary = result.primary
    if primary is None or result.triage != "CONFIRMED_INCIDENT":
        return None
    index = {item.id: item for item in observations}
    records = [index[key] for key in primary.cited() if key in index and index[key].kind != "signal"]
    origins = sorted(set(origin_groups(records)))
    as_reference = [SimpleNamespace(source_id=name, emitter_id=name, lineage_id=name) for name in origins]
    relations = {classify_origins(a, b, IndependenceConfig())[0] for a, b in combinations(as_reference, 2)}
    cause = {key for link in primary.chain if link.role == "trigger" for key in link.evidence}
    failure = {key for link in primary.chain if link.role == "mechanism" for key in link.evidence}
    return {"records": len(records), "origins": origins, "independence": sorted(relations) or ["SINGLE_ORIGIN"],
            "circular": bool(cause) and cause == failure, "note": "Records of one origin are one witness, however many there are."}
