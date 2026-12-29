"""Is it the same thing? Whole names are compared, never parts of them.

``raw-images`` and ``raw-invoices`` share a word and are two buckets. What a name does not say, such as which table an
index belongs to or which service sits behind a gateway, has to be shown by a record that names both.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from corroborix.intake.model import Observation, norm
from corroborix.topology import DependencyGraph, same_component

from .facts import is_failure

NAME = r"[A-Za-z_]\w*(?:[.\-/:]\w+)*"


def whole(name: str, text: str) -> bool:
    """Does the text name exactly this, and not something that only contains it?"""

    return re.search(rf"(?i)(?<![\w\-])(?<!\w[.])(?<!\w/){re.escape(name)}(?![\w\-])(?![./:]\w)", text) is not None


def _records(observations: Sequence[Observation]) -> list[Observation]:
    return [item for item in observations if not item.flagged and item.kind not in ("change", "signal", "code", "metric") and not is_failure(item)]


def _said(change: Observation) -> str:
    return " ".join(str(change.data[key]) for key in ("summary", "title", "description", "message") if change.data.get(key))


# -- what the records show at one moment -------------------------------------------------------
INERT = re.compile(r"(?i)^(?:planned|pending|proposed|rejected|cancel\w*|failed|draft|open|not[_ ]applied|scheduled|dry.?run)$")


@dataclass(frozen=True)
class Moment:
    """The first sign of the failure, on the clock of ``recorder``. Other clocks may differ by up to ``skew``."""

    at: datetime | None
    recorder: str
    skew: timedelta

    def place(self, item: Observation | None) -> str:
        """``before``, ``after``, ``unsure`` or ``undated``."""

        if item is None or item.ts is None:
            return "undated"
        if self.at is None:
            return "before"
        if item.origin != self.recorder and abs(item.ts - self.at) <= self.skew:
            return "unsure"
        return "before" if item.ts < self.at else "after"


@dataclass(frozen=True)
class _Said:
    """One record that says what was the case, with the records to cite for it."""

    state: str
    item: Observation | None
    cited: tuple[str, ...]


_UNKNOWN = "?"


def _standing(said: Sequence[_Said], moment: Moment) -> tuple[str, list[str], bool]:
    """The state at that moment, the records that show it, and whether they are dated. ``?`` if they do not settle it, empty if nothing is said.

    The last dated record before the moment decides. What was recorded later says nothing about it. Undated records
    count only if no dated one does. Records that contradict each other within the skew of two clocks settle nothing.
    """

    placed = {name: [record for record in said if moment.place(record.item) == name] for name in ("before", "unsure", "undated")}
    if before := placed["before"]:
        last = max(before, key=lambda record: record.item.ts)  # type: ignore[union-attr]
        for record in before:
            close = last.item.ts - record.item.ts <= (moment.skew if record.item.origin != last.item.origin else timedelta(0))  # type: ignore[union-attr, operator]
            if record.state != last.state and close:
                return _UNKNOWN, [*last.cited, *record.cited], True
        if against := next((record for record in placed["unsure"] if record.state != last.state), None):
            return _UNKNOWN, [*last.cited, *against.cited], True
        return last.state, list(last.cited), True
    if undated := placed["undated"]:
        cited = list(dict.fromkeys(key for record in [*undated, *placed["unsure"]] for key in record.cited))
        if len({record.state for record in [*undated, *placed["unsure"]]}) > 1:
            return _UNKNOWN, cited, bool(placed["unsure"])
        return undated[0].state, list(dict.fromkeys(key for record in undated for key in record.cited)), False
    if placed["unsure"]:
        return _UNKNOWN, [key for record in placed["unsure"] for key in record.cited], True
    return "", [], False


# -- what a credential is for ------------------------------------------------------------------
_STOP = r"(?:in|on|at|and|or|to|after|before|of|from|by|because|since|with|as|is|was|for|the|our|its|a|an|this|that|until|every|due)"
_CALLED = re.compile(rf"(?i)\b(?:from|calling|calls?\s+to|request\s+to|by|to|at|reaching|contacting)\s+(?:the\s+)?({NAME})")
_THROUGH = re.compile(r"(?i)\b(?:through|via|behind|by way of|fronts?|fronted|prox(?:y|ies|ied)|routed|forwards?|served)\b")
_ADDRESS = re.compile(r"(?i)url|uri|host|endpoint|address|proxy|gateway")
_NOT = re.compile(r"(?i)\b(?:not|no longer|never|instead of|without|stopped|formerly|previously|used to)\b|n't\b")

_ASIDE = re.compile(r"(?i)doc|health|status|metric|console|dashboard")  # addresses that no call of the service uses
_FORWARDS = re.compile(r"(?i)(?:^|[._\-])(?:upstreams?|backends?|targets?|routes?|forward_?to)(?:$|[._\-\[])")
_OVER = re.compile(r"(?i)remov|disconnect|former|disabled|retired|inactive|deleted")
_ENDED = re.compile(r"(?i)\b(?:not|no longer|never|instead of|stopped|formerly|previously|used to)\s+(?:\w+\s+){0,3}?(?:through|via|behind|by way of|proxied|routed|reached|served)\b"
                    r"|n't\s+(?:\w+\s+){0,3}?(?:through|via|behind)\b|\b(?:disconnect|detach|bypass|unrout)\w*")


def _last_phrase(words: Sequence[str]) -> Sequence[str]:
    """What follows the last preposition or article: "a rotation of the payments API" ends in "payments API"."""

    return words[max((i + 1 for i, word in enumerate(words) if re.fullmatch(rf"(?i){_STOP}", word)), default=0):]


def _telling(phrase: Sequence[str], generic: set[str]) -> list[str]:
    """The words of a phrase that say what something is for, without those that every credential has."""

    return [word for word in re.split(r"[\W_]+", " ".join(phrase).lower()) if len(word) >= 2 and word not in generic]


def purposes(described: str, credential: str, generic: set[str]) -> list[list[str]]:
    """The words that say what a credential is for, in order. "The SFTP password for the vendor drop" is for the vendor drop."""

    found: list[list[str]] = []
    for match in re.finditer(rf"(?i)((?:[\w\-]+\s+){{0,5}}){credential}(?![\w\-])((?:\s+[\w\-]+){{0,7}})", described):
        before, after = match.group(1).split(), match.group(2).split()
        behind: list[str] = []
        if after and re.fullmatch(r"(?i)for|of|to", after[0]):
            rest = after[1:]
            while rest and re.fullmatch(r"(?i)the|our|its|a|an", rest[0]):
                rest = rest[1:]
            behind = rest[:next((i for i, word in enumerate(rest) if re.fullmatch(rf"(?i){_STOP}", word)), len(rest))]
        if words := _telling(behind or _last_phrase(before), generic):
            found.append(words)
    return found


def names_purpose(words: Sequence[str], text: str) -> bool:
    """Is the whole purpose named, as one name or one phrase?"""

    hosts = {part for host in re.findall(r"(?i)https?://([\w.\-]+)", text) for part in host.lower().split(".")}
    if "-".join(words) in hosts:  # each part of an address is a name of its own
        return True
    phrase = r"[ _\-]".join(re.escape(word) for word in words)
    return re.search(rf"(?i)(?<![\w\-]){phrase}(?![\w\-])(?!\.\w)", text) is not None


def _hosts(value: Any) -> list[str]:
    """The host names in an address. What stands in its path is not a host."""

    if value is None:
        return []
    return [host.lower() for host in re.findall(r"(?i)(?:https?://|^\s*)([A-Za-z][\w.\-]*)(?=[:/\s]|$)", str(value))]


def _is_host(name: str, value: Any) -> bool:
    return any(norm(name) in {norm(part) for part in host.split(".")} for host in _hosts(value))


def _addresses(item: Observation) -> list[tuple[str, Any]]:
    """What a record says about where something is reached, with the name of the field."""

    if item.data.get("parameter"):
        path = str(item.data["parameter"])
        return [(path, item.data.get("new_value") if item.kind == "change" else item.data.get("value"))]
    return [(str(key), value) for key, value in item.data.items() if isinstance(value, str)]


def _about(service: str, item: Observation, key: str) -> bool:
    """Is this field about exactly this service? It says so itself, or the record is filed under the service."""

    return norm(service) in {norm(part) for part in re.split(r"[.\[\]/]", key)} or (norm(item.component) == norm(service) and "." not in key)


def _statements(service: str, gateway: str, words: Sequence[str], component: str | None, observations: Sequence[Observation],
                graph: DependencyGraph | None) -> tuple[list[_Said], dict[str, list[_Said]], bool]:
    """What is on record about the way to the service: through this gateway (``on`` or ``off``), and through each other one.

    The last value says whether the dependencies show another way as well.
    """

    ours: list[_Said] = []
    others: dict[str, list[_Said]] = {}
    beside = False
    if graph is not None and norm(service) in graph.names:  # names are compared exactly here, the graph itself also accepts longer ones
        if norm(gateway) in graph.names and (first := graph.path(service, gateway)) and (second := graph.path(gateway, component)):
            cited = (*first, *second)
            dated = [item for item in observations if item.id in cited and item.ts]
            ours.append(_Said("on", max(dated, key=lambda item: item.ts, default=None), cited))  # type: ignore[arg-type, return-value]
        for edge in graph.edges():
            step = edge["to"]
            if norm(edge["from"]) == norm(service) and norm(step) not in (norm(gateway), norm(component)) and graph.path(step, component) \
                    and not (ours and graph.path(step, gateway)):
                beside = True
    recorded = {item.id for item in _records(observations)}
    for item in observations:
        if item.flagged or item.kind in ("signal", "code", "metric") or INERT.match(str(item.data.get("status") or item.data.get("state") or "")) and item.kind == "change":
            continue
        filed = norm(item.component) == norm(gateway)
        about = whole(service, item.text) or norm(item.component) == norm(service)
        cite = (item.id,)
        if item.kind == "edge":
            ends = (norm(item.data.get("from")), norm(item.data.get("to")))
            if _OVER.search(str(item.data.get("relation") or "")) and norm(gateway) in ends and norm(service) in ends:
                ours.append(_Said("off", item, cite))
            continue
        ended = about and _ENDED.search(item.text) is not None
        if ended and (filed or names_purpose(words, item.text)):
            ours.append(_Said("off", item, cite))
        elif ended:
            for name in _other_gateways(item.text, words):
                others.setdefault(name, []).append(_Said("off", item, cite))
        if item.kind != "change" and (item.id not in recorded or item.component and not filed and norm(item.component) != norm(service) and not same_component(item.component, component)):
            continue
        for key, value in _addresses(item):
            if _about(service, item, key) and _ADDRESS.search(key) and not _ASIDE.search(key) and _hosts(value):
                ours.append(_Said("on" if _is_host(gateway, value) else "off", item, cite))
            elif item.kind != "change" and _FORWARDS.search(key) and (filed or norm(gateway) in {norm(part) for part in re.split(r"[.\[\]/]", key)}) and _is_host(service, value):
                ours.append(_Said("on", item, cite))
        if item.kind not in ("config", "change") and about and _THROUGH.search(item.text) and not _NOT.search(item.text):
            if filed or names_purpose(words, item.text):
                ours.append(_Said("on", item, cite))
            for name in _other_gateways(item.text, words):
                others.setdefault(name, []).append(_Said("on", item, cite))
    # An address leads to one place. Once it was changed to this gateway, it no longer leads to another.
    moved = [_Said("off", record.item, record.cited) for record in ours if record.state == "on" and record.item is not None and record.item.kind == "change"]
    return ours, {name: [*said, *moved] for name, said in others.items()}, beside


def _was_elsewhere(service: str, gateway: str, observations: Sequence[Observation], moment: Moment) -> bool:
    """Does a change that came later, or may have, show that the address led somewhere else until then?"""

    return any(item.kind == "change" and not item.flagged and moment.place(item) in ("after", "unsure") and _hosts(item.data.get("old_value")) and not _is_host(gateway, item.data["old_value"])
               and any(_about(service, item, key) and _ADDRESS.search(key) for key, _ in _addresses(item)) for item in observations)


def _other_gateways(text: str, words: Sequence[str]) -> set[str]:
    """Gateways that are named besides this one."""

    rest = re.sub(r"(?i)" + r"[ _\-]".join(re.escape(word) for word in words) + r"(?![\w\-])", " ", text)
    rest = re.sub(r"(?i)\b(?:the|a|this|its|via|through|behind|by|or|and)\s+", ". ", rest)
    # One word before it is enough to look at. Trying every way to split a long name takes time that doubles with each part.
    return {norm(f"{before}-{kind}") for before, kind in re.findall(r"(?i)\b([a-z]\w*)[ _\-](gateway|proxy|broker|relay|load[ _\-]?balancer)(?=_\w|\W|$)", rest)}


def _names_another(text: str, words: Sequence[str]) -> bool:
    return bool(_other_gateways(text, words))


def reached_through(words: Sequence[str], failure_text: str, component: str | None, observations: Sequence[Observation],
                    graph: DependencyGraph | None, moment: Moment) -> tuple[str, list[str], bool] | None:
    """Was the refused service reached through what the credential is for, such as a gateway, when it failed?

    A sentence, the records it rests on, and whether they show it. Names are compared whole. With a second gateway on
    record nothing shows which of the two the refused call took.
    """

    gateway, label = "-".join(words), " ".join(words)
    doubt: tuple[str, list[str], bool] | None = None
    for service in sorted({name.lower() for name in _CALLED.findall(failure_text)} - {str(component).lower(), gateway}):
        ours, others, beside = _statements(service, gateway, words, component, observations, graph)
        state, cited, dated = _standing(ours, moment)
        if state == "on" and not dated and _was_elsewhere(service, gateway, observations, moment):
            state = _UNKNOWN
        if state == _UNKNOWN:
            doubt = doubt or (f" Whether {service} was reached through {label} when it failed is not known: the records disagree, or their order rests on two clocks.", cited, False)
        elif state == "on" and not _names_another(failure_text, words):
            if beside or any(_standing(said, moment)[0] in ("on", _UNKNOWN) for said in others.values()):
                doubt = doubt or (f" {service} is reached through {label} and through another gateway, so which one the call took is not known.", cited, False)
            else:
                return f" The credential is for {label}, through which {service} is reached, as {cited[0]} shows.", cited, True
    return doubt


def for_something_else(described: str, credential: str, generic: set[str], failure_text: str) -> bool:
    """Does the credential have a purpose of its own at the gateway, or does the error blame another credential?

    The admin password for a gateway is not what a call through it uses.
    """

    for match in re.finditer(rf"(?i)((?:[\w\-]+\s+){{1,5}}){credential}\s+(?:for|of|to)\s", described):
        if any(not whole(word, failure_text) for word in _telling(_last_phrase(match.group(1).split()), generic)):
            return True
    blamed = re.findall(rf"(?i)\b{credential}\s+[`'\"]?([A-Za-z]\w*(?:[\-_]\w+)+)", failure_text)
    return any(not whole(name, described) for name in blamed)


# -- which table an index belongs to -----------------------------------------------------------
_NO_NAME = {"on", "of", "from", "for", "in", "the", "table", "view", "scan", "scans", "to", "and", "is", "was", "took", "with", "using", "by", "a", "an", "off", "hints", "usage"}


def slow_tables(text: str) -> set[str]:
    found = re.findall(rf"(?i)\b(?:scan(?:s|ned|ning)?\s+(?:on|of|over)|using\s+{NAME}\s+on|table|relation)\s+(?:the\s+)?(?:table\s+)?[`'\"]?({NAME})", text)
    return {name.lower() for name in found} - _NO_NAME


def index_owner(change: Observation, parameter: str, hits: Sequence[Observation], observations: Sequence[Observation],
                moment: Moment) -> tuple[str, list[str], bool] | None:
    """Did the slow table lose this index? A sentence, its evidence, and whether that is shown. Nothing if the failure names no table."""

    failure, said = " ".join(item.text for item in hits), _said(change)
    slow = slow_tables(failure)
    if not slow or not re.search(r"(?i)index", f"{parameter} {said}"):
        return None
    table = {str(value).lower() for key, value in change.data.items() if isinstance(value, str) and re.fullmatch(r"(?i)table(?:_?name)?|relation|view", str(key))}
    on = {name.lower() for name in re.findall(rf"(?i)\bindex(?:es)?(?:\s+{NAME})?\s+(?:on|of|from)\s+(?:the\s+)?(?:(?:table|view|column)\s+)?({NAME})", said)} - _NO_NAME
    names = {str(value).lower() for key, value in change.data.items() if isinstance(value, str) and re.fullmatch(r"(?i)index(?:_?name)?", str(key))}
    names |= {name.lower() for name in re.findall(rf"(?i)\bindex\s+({NAME})", said)} - _NO_NAME
    first = sorted(slow)[0]
    if (table | on) & slow:
        return f" It was about {sorted((table | on) & slow)[0]}, the table of the slow lookup.", [], True
    if table:
        return f" It was about {sorted(table)[0]}, and the slow lookup reads {first}.", [], False
    if used := next((name for name in sorted(on | names) if whole(name, failure)), None):
        return f" The slow lookup names {used}, whose index was taken away.", [], True
    for name in [*sorted(names), *sorted(on)]:
        said_owner: list[_Said] = []
        for item in _records(observations):
            path = f"{item.data.get('path') or ''} {item.data.get('parameter') or ''} {item.text}"
            if re.search(rf"(?i)(?<![\w\-]){re.escape(name)}(?![\w\-])", path):
                of = {part.lower() for part in re.findall(rf"(?i)\btables?\[({NAME})\]", path)} or (slow_tables(path) if name in names else set())
                said_owner += [_Said(owner, item, (item.id,)) for owner in sorted(of)]
        if name not in names:  # several tables may have a column of that name at the same time
            said_owner = [record for record in said_owner if moment.place(record.item) in ("before", "undated")]
        parallel = len({record.state for record in said_owner}) > 1 and (name not in names or all(moment.place(record.item) == "undated" for record in said_owner))
        owner, cited, _ = _standing(said_owner, moment)
        if parallel:
            return f" More than one table has {name}, so nothing shows whose index it was.", [], False
        if owner == _UNKNOWN:
            return f" Which table had {name} when it failed is not known: the records disagree, or their order rests on two clocks.", cited, False
        if owner in slow:
            return f" {name} belongs to {owner}, the table of the slow lookup, as {cited[0]} shows.", cited[:1], True
        if owner:
            return f" It was about {owner}, as {cited[0]} shows, and the slow lookup reads {first}.", cited[:1], False
    if on:
        return f" It was about {sorted(on)[0]}, and nothing shows that this belongs to {first}, which the slow lookup reads.", [], False
    return f" No record shows which table this index belongs to. The slow lookup reads {first}.", [], False


__all__ = ["INERT", "Moment", "NAME", "for_something_else", "index_owner", "names_purpose", "purposes", "reached_through", "whole"]
