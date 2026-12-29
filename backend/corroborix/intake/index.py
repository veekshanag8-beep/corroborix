"""Which component does a source belong to? A lookup that says where to look, and never what was recorded.

Indexing is not evidence retrieval. It keeps the names of components that some record declares, and for each source
which of them it belongs to and which it mentions. No sentence, value, time or count is kept, and a name that the
sanitiser would mask is dropped. What it knows may order the reads and may hold a conclusion back. It cannot support
a claim, because the reasoning is given observations only, and those come from a read that the budget counts.
"""

from __future__ import annotations

import json
import re
from collections.abc import Collection, Iterable
from dataclasses import dataclass, field

from corroborix.security import sanitize_text

from .model import MENTIONED, OTHER, OWN, UNKNOWN, UNSIGNED, Kind, norm
from .parse import _COMP_KEYS, _LEVELS, kind_hints

MAX_SCANNED = 2_000_000  # characters of one source
MAX_SCANNED_IN_ALL = 100_000_000
MAX_NAMES = 5_000
MAX_SPACED = 50  # names written with spaces need a search of their own

_KEYS = "|".join(map(re.escape, _COMP_KEYS))
_QUOTED = re.compile(rf'"(?:{_KEYS})"\s*:\s*"([^"\n]{{1,80}})"', re.I)
# Any "key=" or "key:". The keys are compared afterwards, which is much faster than a pattern that names them all.
_PAIR = re.compile(r"(?<![\w.\-\"])([A-Za-z_]{3,13})\s*[=:](?=\s*[\"']?([A-Za-z_][\w.\-/]{0,79}))")
# "service=hub builder msg=..." may be a name with spaces. The short reading above is kept as well.
_PAIR_SPACED = re.compile(r"(?<![\w.\-\"])([A-Za-z_]{3,13})=(?=([A-Za-z_][\w.\-/]{0,39}(?: [A-Za-z_][\w.\-/]{0,39}){1,3})\s+[\w.\-]+=)")
_EMITTER = re.compile(rf"\b(?:{_LEVELS})\b[\]\s:|\-]{{1,4}}\[?([A-Za-z][\w.\-/]{{0,79}})(?=\s?[:|\]])")
_ENDS = re.compile(r"[\"']?\b(?:from|to|source|target|upstream|downstream|producer|consumer|parent|child)[\"']?\s*[=:]\s*[\"']?([A-Za-z_][\w.\- /]{0,79})", re.I)
_SCOPE = re.compile(r'"(?:services|components|covers|scope)"\s*:\s*\[([^\[\]{}]{1,4000})\]')
_SECTION = re.compile(r'"([A-Za-z_]{2,40})"\s*:\s*[\[{]')
_KEY = re.compile(r'"([A-Za-z_]{2,40})"\s*:')
# What the parser takes a record for, by its fields. Used only where neither the file nor its sections have a telling name.
_SIGNS: tuple[tuple[frozenset[str], Kind], ...] = (
    (frozenset({"alertname", "startsat"}), "signal"), (frozenset({"before", "after"}), "change"), (frozenset({"span_id"}), "trace"), (frozenset({"spanid"}), "trace"), (frozenset({"samples"}), "metric"), (frozenset({"datapoints"}), "metric"),
    (frozenset({"change_id"}), "change"), (frozenset({"deployment_id"}), "change"), (frozenset({"commit"}), "change"), (frozenset({"old_value", "new_value"}), "change"),
    (frozenset({"from", "to"}), "edge"), (frozenset({"depends_on"}), "edge"), (frozenset({"run_id"}), "run"), (frozenset({"expected", "actual"}), "quality"),
    (frozenset({"level", "message"}), "log"))
_WORD = re.compile(r"[A-Za-z_][\w.\-/]{1,120}")

_plain_norm = norm.__wrapped__  # the shared cache would keep words of the evidence for as long as the process lives


@dataclass
class _Entry:
    owners: set[str] = field(default_factory=set)
    mentions: set[str] = field(default_factory=set)
    kinds: tuple[str, ...] = ()
    blank: bool = False
    complete: bool = False


def _blank(content: str) -> bool:
    """Valid JSON that holds no value at all, such as {"changes": []}."""

    if len(content) > 2_000:
        return False
    try:
        waiting = [json.loads(content)]
    except (ValueError, RecursionError):
        return False
    while waiting:
        item = waiting.pop()
        if not isinstance(item, (dict, list)):
            return False
        waiting.extend(item.values() if isinstance(item, dict) else item)
    return True


def _column(content: str) -> list[str]:
    """The component column of a CSV file."""

    head, _, rest = content.partition("\n")
    names = [name.strip().strip('"').lower() for name in head.split(",")]
    place = next((index for index, name in enumerate(names) if name in _COMP_KEYS), None)
    if place is None or len(names) < 2:
        return []
    return [cells[place].strip().strip('"') for line in rest.splitlines() if len(cells := line.split(",")) == len(names)]


class NameIndex:
    """Built once, when the sources are listed. ``learn`` every source first, then ``find`` the names in each."""

    def __init__(self) -> None:
        self._entries: dict[str, _Entry] = {}
        self._names: set[str] = set()
        self._spaced: dict[str, str] = {}
        self._scanned = 0

    def _admit(self, found: Iterable[str]) -> set[str]:
        """Names worth keeping. A name that looks like a secret or personal data is not one."""

        kept: set[str] = set()
        for raw in set(found):
            raw = raw.strip()
            name = _plain_norm(raw)
            if len(name) < 2 or (name not in self._names and (len(self._names) >= MAX_NAMES or sanitize_text(raw) != raw)):
                continue
            self._names.add(name)
            if " " in raw and len(self._spaced) < MAX_SPACED:
                self._spaced[raw.lower()] = name
            kept.add(name)
        return kept

    def declare(self, names: Iterable[str]) -> None:
        """Names that are known without reading anything, such as the services that may be asked."""

        self._admit(names)

    def learn(self, source_id: str, content: str, kinds: Collection[str] = ()) -> None:
        room = min(MAX_SCANNED, MAX_SCANNED_IN_ALL - self._scanned)
        text = content[:max(0, room)]
        self._scanned += len(text)
        keys = sorted({key.lower() for key in _SECTION.findall(text[:2_000])})
        inside = tuple(dict.fromkeys(kind for key in keys for kind in kind_hints(key)[:1]))
        if not inside:
            fields = {key.lower() for key in _KEY.findall(text[:2_000])}
            inside = tuple(dict.fromkeys(kind for sign, kind in _SIGNS if sign <= fields))[:1] or (("log",) if _EMITTER.search(text[:2_000]) else ())
        found = [*_QUOTED.findall(text), *(name for found in (_PAIR, _PAIR_SPACED) for key, name in found.findall(text) if key.lower() in _COMP_KEYS), *_EMITTER.findall(text), *(_column(text) if source_id.lower().endswith(".csv") else [])]
        if "change" in (*kinds, *inside):
            found += [name for part in _SCOPE.findall(text) for name in re.findall(r'"([^"\n]{1,80})"', part)]  # a log that states whom it covers
        if "edge" in (*kinds, *inside):
            found += _ENDS.findall(text)  # both ends of a dependency are what the record is about
        self._entries[source_id] = _Entry(self._admit(found), set(), inside, _blank(text), len(text) == len(content))

    def find(self, source_id: str, content: str) -> None:
        """Note which known names this source mentions. Every other word is forgotten here."""

        entry = self._entries.get(source_id)
        if entry is None:
            return
        text = content[:MAX_SCANNED if entry.complete else 0]
        words = set(_WORD.findall(text))
        words |= {part for word in words if "/" in word or "." in word for part in re.split(r"[./]", word)}
        entry.mentions = {name for word in words if (name := _plain_norm(word)) in self._names}
        if self._spaced:
            lowered = text.lower()
            entry.mentions |= {name for raw, name in self._spaced.items() if raw in lowered}

    def closeness(self, source_id: str, components: Collection[str]) -> int:
        """OWN, UNSIGNED, MENTIONED, UNKNOWN or OTHER. What is not known is never called somebody else's."""

        entry, asked = self._entries.get(source_id) or _Entry(), set(components)
        # A path part is an owner only if some record declares a component of that name. "client.log" alone proves nothing.
        owners = entry.owners | {name for part in re.split(r"[/.#]", source_id)
                                 if (name := _plain_norm(part)) in self._names and not ("-" not in name and kind_hints(name))}
        if owners & asked:
            return OWN
        if entry.mentions & asked:
            return MENTIONED if owners else UNSIGNED
        if entry.blank and not owners:
            return OTHER  # it holds nothing about anybody
        return OTHER if owners and entry.complete and asked & self._names else UNKNOWN

    def alike(self, components: Collection[str]) -> set[str]:
        """Known names that extend one of these, or are extended by one. Whether they are the same service is not known."""

        return {name for name in self._names for asked in components if name not in components and (
            name.startswith(f"{asked}-") or name.endswith(f"-{asked}") or asked.startswith(f"{name}-") or asked.endswith(f"-{name}"))}

    def kinds_inside(self, source_id: str) -> tuple[str, ...]:
        """The kinds of evidence that its sections are called, for a file whose own name says nothing."""

        entry = self._entries.get(source_id)
        return entry.kinds if entry else ()


