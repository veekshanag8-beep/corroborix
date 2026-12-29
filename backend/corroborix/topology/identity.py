"""Are two names the same service? A name can suggest it, only a declaration can settle it.

SAME       the names are equal, or one is the generated name of a running copy, or a record declares the link
UNKNOWN    one name extends the other, as orders-archive or orders-prod extend orders, and nothing declares what that means
DIFFERENT  anything else, and two names that the dependency map lists side by side
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Sequence
from dataclasses import replace
from functools import lru_cache
from typing import Any, Literal

from corroborix.intake.model import ALSO, COPY_OF, WHERE, Observation, norm

Relation = Literal["SAME", "UNKNOWN", "DIFFERENT"]

# Kubernetes builds a pod's name from its deployment, a hash and a random part. The alphabet has no vowels, so words do not match.
_GENERATED = re.compile(r"-(?=[a-z\d]*\d)[bcdfghjklmnpqrstvwxz\d]{8,10}-[bcdfghjklmnpqrstvwxz\d]{5}$")


@lru_cache(maxsize=16_384)
def _service(name: str) -> str:
    return _GENERATED.sub("", norm(name))


@lru_cache(maxsize=16_384)
def same_component(left: str | None, right: str | None) -> bool:
    """Equal names, or a service and the generated name of one of its copies. A shared beginning or ending proves nothing."""

    return bool(left and right) and _service(str(left)) == _service(str(right)) != ""


def relation(left: str | None, right: str | None, listed: Collection[str] = ()) -> Relation:
    """``listed`` holds the names that the dependency map knows. Two of them are two components."""

    if same_component(left, right):
        return "SAME"
    a, b = sorted((_service(str(left or "")).split("-"), _service(str(right or "")).split("-")), key=len)
    if a == [""] or not (b[:len(a)] == a or b[-len(a):] == a):
        return "DIFFERENT"
    return "DIFFERENT" if {norm(left), norm(right)} <= set(listed) else "UNKNOWN"


def _values(data: dict[str, Any], keys: Sequence[str]) -> list[str]:
    found: list[str] = []
    for key, value in data.items():
        if str(key).lower() in keys:
            found += [str(item) for item in (value if isinstance(value, list) else [value]) if isinstance(item, (str, int))]
    return found


def declared(observations: Iterable[Observation]) -> dict[str, str]:
    """Which longer name stands for which service, where a record says so: a copy it names, its environment, or an alias.

    Text that reads like an instruction declares nothing. A name declared for two services stands for neither.
    """

    owners: dict[str, set[str]] = {}
    for item in observations:
        if item.flagged or not item.component or not item.comp:
            continue
        holders = [item.data, *(item.data[key] for key in ("labels", "attributes", "resource", "metadata") if isinstance(item.data.get(key), dict))]
        for data in holders:
            names = {norm(value) for value in _values(data, ALSO)}
            names |= {name for value in _values(data, COPY_OF) if relation(name := norm(value), item.comp) == "UNKNOWN"}
            names |= {name for value in _values(data, WHERE) if norm(value) for name in (f"{item.comp}-{norm(value)}", f"{norm(value)}-{item.comp}")}
            for name in names - {"", item.comp}:
                owners.setdefault(name, set()).add(item.comp)
    return {name: next(iter(found)) for name, found in owners.items() if len(found) == 1 and not owners.get(next(iter(found)))}


def unite(observations: Sequence[Observation]) -> tuple[list[Observation], dict[str, str]]:
    """The same records, each under the name of its service. Names that nobody uses are left out of the second part."""

    found = declared(observations)
    if not found:
        return list(observations), {}  # nothing is declared
    spelled: dict[str, str] = {}
    for item in observations:
        if item.component:
            spelled.setdefault(item.comp, item.component)
    united, used = [], {}
    for item in observations:
        changes: dict[str, Any] = {}
        if item.comp in found:
            used[item.comp] = found[item.comp]
            changes["component"] = spelled[found[item.comp]]
        if item.kind == "edge":
            ends = {side: spelled[found[norm(str(item.data[side]))]] for side in ("from", "to") if norm(str(item.data.get(side) or "")) in found}
            if ends:
                used.update({norm(str(item.data[side])): norm(name) for side, name in ends.items()})
                changes["data"] = {**item.data, **ends}
        united.append(replace(item, **changes) if changes else item)
    return united, used


# Words that can stand next to a name in a sentence without being a part of it. Any other word may belong to a longer name.
_BESIDE = re.compile(r"""(?ix)(?: a|an|the|this|that|its|our|their|and|or|but|nor|not|no|only|also|now|then|when|while|if|because|so|as|at|by|for|from|in|into|of|off|on|onto|out|over|
    per|since|than|through|to|toward|towards|until|up|upon|via|with|within|without|after|before|between|during|against|about|is|are|was|were|be|been|being|has|have|had|does|do|did|
    can|cannot|could|may|might|must|shall|should|will|would|down|unavailable|unreachable|offline|unhealthy|ok|healthy|http|https|error|errors|failure|failures|timeout|timeouts|
    gave|sent|got|ran|lost|threw|failed|crashed|started|stopped|restarted|returned|refused|rejected|dropped|exceeded|timed|reported|lowered|raised|reduced|increased|decreased|changed|updated)""")
# Words that introduce a name, but would be a part of it if they followed it, as "2" in "sena zono 2" or "service" in "sena zono service".
_BEFORE = re.compile(r"(?i)service|component|job|pipeline|application|app|host|upstream|downstream|called|named|calling|reaching|contacting|querying|restarting|lowering|raising|reducing|increasing|\d+")
_VERB = re.compile(r"""(?ix)(?:add|adjust|allow|block|bump|change|configure|cut|decrease|deploy|deny|disable|drop|enable|extend|fix|give|grant|halve|increase|limit|lower|migrate|move|patch|pause|
    point|raise|rebuild|reduce|release|remove|replace|reset|resize|restart|restrict|resume|revoke|roll|rotate|scale|set|shorten|shrink|stop|switch|tune|turn|update|upgrade)s?""")
# Kinds of service and places to run one. They are also used for settings or end like a verb, but are the usual second half of a name.
_HALVES = re.compile(r"""(?ix)staging|testing|billing|pricing|routing|reporting|shipping|messaging|scheduling|tracking|monitoring|logging|processing|api|worker|cache|backup|replica|export|exporter|import|importer|
    queue|gateway|proxy|db|database|store|storage|archive|mirror|sync|loader|builder|writer|reader|broker|scheduler|consumer|producer|report|index|indexer|cluster|batch|stream|feed""")

Naming = Literal["NAMED", "UNKNOWN", "NO"]


def spelled(name: str) -> str:
    """The name as a pattern. As in ``norm``, separators do not matter."""

    return r"(?i)(?<![\w-])" + r"[\s_.\-/]+".join(re.escape(part) for part in re.split(r"[\s_.\-/]+", name.strip()) if part) + r"(?![\w-])"


def naming(text: str, name: str | None, own: str | None = None, about: re.Pattern[str] | None = None, known: Iterable[str] = ()) -> Naming:
    """Does the text name this component, and not a longer name that holds it?

    "orders-api pool" names orders-api: a space ends such a name. "sena zono archive" may be another service, because the name itself is
    written with a space, so it is UNKNOWN unless the word beside it cannot belong to a name: a listed word of grammar or verb, or a word that
    ``about`` finds, such as the setting that the sentence is about. ``own`` is a name that the text carries anyway, ``known`` are names on record.
    """

    if not name or not norm(name):
        return "NO"
    rest = re.sub(spelled(own), " | ", text) if own and norm(own) and not same_component(own, name) else text
    for other in known:
        if len(norm(other)) > len(norm(name)) and norm(name) in norm(other):
            rest = re.sub(spelled(other), " | ", rest)
    unsure = False
    for match in re.finditer(spelled(name), rest):
        found = match.group()
        if re.search(r"\S[_.\-/\d]|[a-z][A-Z]", found) and not re.search(r"\s", found):
            return "NAMED"
        before, after = rest[:match.start()], rest[match.end():]
        if before[-1:] and before[-1:] in "'\"`([{<" and after[:1] and after[:1] in "'\"`)]}>":
            return "NAMED"
        left, right = re.search(r"([\w'\-]+)[ \t]+$", before), re.match(r"[ \t]+([\w'\-]+)", after)
        opening = left is not None and not re.search(r"[\w'\-]", re.split(r"[.;:,|()\n]", before[:left.start()])[-1])
        if _apart(left.group(1) if left else "", about) or left and (_BEFORE.fullmatch(left.group(1)) or opening and _VERB.fullmatch(left.group(1))):
            if _apart(right.group(1) if right else "", about):
                return "NAMED"
        unsure = True
    return "UNKNOWN" if unsure else "NO"


def _apart(word: str, about: re.Pattern[str] | None) -> bool:
    return not word or (_HALVES.fullmatch(word) is None and (_BESIDE.fullmatch(word) is not None or about is not None and about.search(word) is not None))


__all__ = ["Naming", "Relation", "declared", "naming", "relation", "same_component", "spelled", "unite"]
