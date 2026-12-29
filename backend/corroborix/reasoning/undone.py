"""Was a change taken back before the failure began?

A change that was rolled back or restored in time cannot be blamed, unless something shows that it was put in force again.
UNDONE: a record says that it was taken back, clearly before the failure. DOUBT: a record may say so, and it stays open.
A rollback that was only planned, or that failed, takes nothing back.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Literal

from corroborix.intake.model import Observation
from corroborix.intake.parse import parse_time
from corroborix.topology import same_component

# Review policy. Closer to the failure than this, the effect of the change may still have been under way.
SETTLED = timedelta(minutes=5)
LONGEST = 2_000  # characters of a statement that are looked at

_NAMES = ("change_id", "commit", "commit_id", "sha", "deployment_id", "release_id", "id", "pr", "revision")
_POINTS_AT = re.compile(r"(?i)^(?:rolls?_?back(?:_of|_for)?|rolled_?back|reverts?(?:_of|_change)?|reverted|restores?|undoes|undo_of|rollback_target)$")
_TAKEN_BACK_AT = ("rolled_back_at", "rollback_at", "reverted_at", "restored_at", "undone_at")
_TAKEN_BACK = re.compile(r"(?i)^(?:rolled.?back|reverted|undone|restored|backed.?out)$")
_BACK = r"(?:roll(?:ed|s|ing)?[ -]?back|rollback|revert(?:ed|s|ing)?|undo(?:ne|es|ing)?|undid|revers(?:e|ed|es|ing|al)|back(?:ed|s|ing)?[ -]?out)"
_PUT_BACK = r"(?:restor(?:e|ed|es|ing|ation)|re-?add(?:ed|s|ing)?|re-?instat(?:e|ed|es|ing)|re-?enabl(?:e|ed|es|ing)|re-?grant(?:ed|s|ing)?|re-?creat(?:e|ed|es|ing)|" \
            r"(?:put|brought|bring|add(?:ed)?) back|un-?drop(?:ped)?)"
_UNDO = rf"(?:{_BACK}|{_PUT_BACK})"
# Only with the name of the change itself behind it: "removed column x" is a change, "removed the change REL-1" takes one back.
_REMOVED = r"(?:remov|delet|withdr|uninstall|dropp)\w*|drop|pulled|took out|taken out"
_AGAIN = r"(?:re-?appl(?:y|ied|ies|ying)|re-?deploy(?:ed|s|ing)?|re-?releas(?:e|ed|es|ing)|re-?instat(?:e|ed|es|ing)|roll(?:ed|s|ing)? forward)"
_DONE_FORM = re.compile(r"(?i)rolled|reverted|reversed|restored|undone|undid|backed|added|instated|enabled|granted|created|brought|dropped|\bput\b")
_NOT_DONE = re.compile(r"(?i)\b(?:plan\w*|will|would|should|could|may|might|going to|to be|propos\w*|request\w*|consider\w*|recommend\w*|suggest\w*|fail\w*|unable|cannot|can't|not|never|no|without|"
                       r"cancel\w*|abort\w*|reject\w*|declin\w*|pending|schedul\w*|dry.?run|draft\w*|except|other than|but|test(?:ed|ing)|rehears\w*|if|unless|ready|prepar\w*|script\w*|procedure|guide|instructions|discuss\w*|needs?|\w+n't)\b")
_NOT_AFTER = re.compile(r"(?i)^\W*(?:(?:has|was|is|were|be)\s+(?:been\s+)?)?(?:failed|cancel\w*|abort\w*|reject\w*|declin\w*|pending|planned|proposed|scheduled|requested|did not|not|never|stays?|stayed|remains?|remained|kept|is kept|next|tomorrow|later|plan|script|procedure|guide)\b")
_OPEN = re.compile(r"(?i)\b(?:partial\w*|partly|attempt\w*|try|tried|trying|some|half|part of|one of|started|starting|began|begin|beginning|in progress|ongoing|staging|sandbox|test|tests|dev|canary|still|"
                   r"maybe|perhaps|probably|possibly|apparently|seems?|node|host|shard|region|zone|temporar\w*|docs?|documentation|dashboard|chart|comments?|wiki|description)\b|\?")
_OPEN_STATUS = re.compile(r"(?i)^(?:in.?progress|running|started|partial\w*|unknown|paused)$")
_INERT = re.compile(r"(?i)^(?:planned|pending|proposed|rejected|cancel\w*|failed|draft|open|not[_ ]applied|scheduled|dry.?run)$")
_ACTION = re.compile(r"(?i)\b(?:and|then|but|before|after|while)\s+(?:then\s+)?(?:deploy|releas|ship|appl|add|remov|drop|chang|rais|lower|start|stop|creat|enabl|disabl|set|updat|upgrad)\w*")
_LIVE = re.compile(r"(?i)^(?:prod\w*|live)$")
_QUICK = re.compile(rf"(?i)\b(?:{_UNDO}|{_AGAIN}|{_REMOVED}|rolled|backed)\b")


@dataclass(frozen=True)
class Undo:
    state: Literal["UNDONE", "DOUBT"]
    why: str
    evidence: str


Values = Callable[[Observation], tuple[str, Any, Any]]


def label(change: Observation) -> str:
    return next((str(change.data[key]) for key in _NAMES if isinstance(change.data.get(key), (str, int)) and str(change.data[key])), "")


def relevant(observations: Sequence[Observation]) -> list[Observation]:
    """The records that can take a change back or put it in force again: changes, and what a log or note says about one."""

    return [item for item in observations if not item.flagged and (item.kind == "change" or item.kind in ("log", "note", "code") and _QUICK.search(item.text[:LONGEST]))]


def _said(item: Observation) -> str:
    return " ".join(str(item.data.get("summary") or item.data.get("message") or item.data.get("description") or item.data.get("title") or item.text)[:LONGEST].split())


def _token(name: str) -> str:
    return rf"(?<![\w\-]){re.escape(name)}(?![\w]|[\-.]\w)"


def _about(said: str, verb: str, name: str) -> tuple[str, str, str] | None:
    """How the statement ties the verb to the name: the clause before the verb, the verb itself, and what follows. None if it does not."""

    for clause in re.split(r"[;\n]|\.\s", said):
        for match in re.finditer(rf"(?i)\b({verb})\b([^;]{{0,80}}?){_token(name)}", clause):
            between = match[2]
            if _ACTION.search(between) or re.search(r"(?i)\bto\W*(?:(?:release|version|change|deployment)\W+)?$", between):
                continue  # "rolled back x and deployed y", and "rolled back to y"
            return clause[:match.start()] + " " + between, match[1], clause[match.end():]
        split = re.search(rf"(?i)\b(roll(?:ed|ing)?|put|brought|bring|back(?:ed|ing)?)\W+((?:\w+\W+){{0,2}}?){_token(name)}\W+(?:back|out)\b", clause)
        if split:  # "rolled x back"
            return clause[:split.start()] + " " + split[2], split[1], clause[split.end():]
        match = re.search(rf"(?i){_token(name)}\W*((?:\w+\s+){{0,3}}?)({verb})\b(?=\W*(?:$|[,:(]|(?:at|on|by|due|because|after|before|in|for|from|successfully|completely|fully|again|failed|is|was|to)\b|\d))", clause)
        if match:
            return clause[:match.start()] + " " + match[1], match[2], clause[match.end():]
    return None


def _reading(item: Observation, found: tuple[str, str, str]) -> Literal["DONE", "OPEN", "NOT"]:
    before, verb, after = found
    if _NOT_DONE.search(before) or _NOT_AFTER.search(after):
        return "NOT"
    if _OPEN.search(f"{before} {after}") or item.kind != "change" and not _DONE_FORM.search(verb) and not re.search(r"(?i)\b(?:complet|succe|finish|done)\w*", after):
        return "OPEN"
    return "DONE"


def _place(item: Observation) -> str:
    named = str(item.data.get("environment") or item.data.get("env") or "").strip().lower()
    return "production" if _LIVE.match(named) else named


def _takes_back(change: Observation, item: Observation, names: Collection[str], values: Values, latest: bool) -> Literal["DONE", "OPEN", "NOT"] | None:
    """Does ``item`` take ``change`` back? None if it says nothing about it."""

    own, said = label(change), _said(item)
    pointed = [str(value) for key, value in item.data.items() if _POINTS_AT.match(str(key)) and isinstance(value, (str, int))]
    if own and own in pointed:
        return "DONE"
    if own and item.kind == "change" and label(item) == own and _TAKEN_BACK.match(str(item.data.get("status") or item.data.get("state") or "")):
        return "DONE"
    if own and len(own) >= 3 and (found := _about(said, _UNDO, own)):
        return _reading(item, found)
    if own and len(own) >= 3 and re.search(rf"(?i)\b(?:{_REMOVED})\s+(?:the\s+)?(?:(?:change|release|deployment|commit|version|patch|hotfix)\s+)?{_token(own)}|{_token(own)}\s+(?:was|has been|is)\s+(?:{_REMOVED})\b", said) \
            and (found := _about(said, _REMOVED, own)):
        return _reading(item, found)
    if item.kind != "change" or not same_component(item.component, change.component):
        return None
    (parameter, old, new), (other, before, after) = values(change), values(item)
    if parameter and parameter.lower() == other.lower() and None not in (old, new, before, after) and str(before).lower() != str(after).lower():
        if str(after).lower() == str(old).lower():
            return "DONE"
        return "OPEN" if str(after).lower() != str(new).lower() else None  # a third value: the change is no longer in force as it was made
    if not re.search(rf"(?i)\b{_PUT_BACK}\b", _said(change)):
        for name in names:
            if found := _about(said, _UNDO, name):
                return _reading(item, found)
    # "Rolled back the last release" names nothing. It may well mean this one.
    match = re.search(rf"(?i)\b{_BACK}\b", said)
    kind = str(item.data.get("change_type") or item.data.get("type") or "")
    if latest and (match or re.fullmatch(rf"(?i){_BACK}", kind)) and not pointed:
        aside = said[:match.start()] if match else ""
        others = re.search(r"\b[A-Za-z]{2,}-\d+\b", said) or own and re.search(rf"(?i){_token(own)}", said)
        return None if _NOT_DONE.search(aside) or match and _NOT_AFTER.search(said[match.end():]) or others else "OPEN"
    return None


def undone(change: Observation, onset: datetime | None, records: Sequence[Observation], names: Collection[str], values: Values, depth: int = 3) -> Undo | None:
    """What took this change back before ``onset``. ``names`` is what the change and the failure both name."""

    status = str(change.data.get("status") or change.data.get("state") or "")
    stamp = next((at for key in _TAKEN_BACK_AT if (at := parse_time(change.data.get(key)))), None)
    if onset is None or change.ts is None:
        return None
    if stamp and change.ts <= stamp:
        if stamp > onset:
            return None
        return Undo("UNDONE" if onset - stamp >= SETTLED else "DOUBT", f"it was taken back at {stamp:%H:%M}, before the failure", change.id)
    if _TAKEN_BACK.match(status):
        if label(change) and any(item.kind == "change" and item is not change and label(item) == label(change) and item.ts and item.ts < change.ts for item in records):
            return Undo("UNDONE", "this later record of it says that it was taken back", change.id)
        return Undo("DOUBT", f"it is recorded as {status!r}, and no time says whether that was before the failure", change.id)
    changes = [item for item in records if item.kind == "change" and item.ts and same_component(item.component, change.component)]
    found: Undo | None = None
    for item in sorted((item for item in records if item is not change and (item.ts is None or change.ts < item.ts <= onset)), key=lambda item: (item.ts is None, item.ts or onset, item.id)):
        said = _said(item)
        if found and label(change) and (again := _about(said, _AGAIN, label(change))) and _reading(item, again) == "DONE":
            found = None  # put in force again
            continue
        state = str(item.data.get("status") or item.data.get("state") or "")
        if item.kind == "change" and _INERT.match(state):
            continue
        latest = not any(other is not change and item.ts and other.ts and change.ts < other.ts < item.ts for other in changes)
        reading = _takes_back(change, item, names, values, latest)
        if reading in (None, "NOT"):
            continue
        here, there = _place(change), _place(item)
        if here and there and here != there:
            continue  # taken back somewhere else
        if depth and label(item) != label(change) and (back := undone(item, onset, records, (), values, depth - 1)) and back.state == "UNDONE" and item.kind == "change":
            continue  # the rollback was itself taken back
        name = label(item) or item.id
        if reading == "DONE" and item.ts and onset - item.ts >= SETTLED and not _OPEN_STATUS.match(state) and there in ("", "production", here):
            return_ = Undo("UNDONE", f"{name} took it back {(onset - item.ts).total_seconds() / 60:.0f} min before the failure", item.id)
        else:
            return_ = Undo("DOUBT", f"{name} may have taken it back before the failure", item.id)
        if found is None or return_.state == "UNDONE":
            found = return_
    return found


def takes_back_another(change: Observation, records: Sequence[Observation], names: Collection[str], values: Values) -> str:
    """The earlier change that this one takes back, if any."""

    for other in records:
        if other is not change and other.kind == "change" and other.ts and change.ts and other.ts < change.ts and _takes_back(other, change, names, values, False) == "DONE":
            return label(other) or other.id
    return ""


__all__ = ["Undo", "label", "relevant", "takes_back_another", "undone"]
