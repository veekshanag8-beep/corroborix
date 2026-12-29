"""Does the growth of one thing explain that a shared disk filled up?

Both amounts are what was added beyond the earlier pace, in bytes, over the same stretch of time. A reading whose
unit or interval is not recorded cannot be compared, and is said to be so.
"""

from __future__ import annotations

import re
import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from corroborix.intake.model import Observation

from .facts import Series

Reading = tuple[Observation, float]
_SIZE = re.compile(r"(?i)(?:^|[^a-z0-9])(?:(bytes?|by)|([kmgt])(i?)b)(?![a-z0-9])")
_RATE = re.compile(r"(?i)(?:per[_ ]|/ ?)(s|sec|second|m|min|minute|h|hour|day)(?![a-z])")
_SHARE = re.compile(r"(?i)percent|pct|%|ratio")
_AMOUNT = re.compile(r"(?i)used|usage|size|stored|occupied|folder|dir")
_RUNNING = re.compile(r"(?i)total|written|cumulative|counter")
_SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400}


@dataclass(frozen=True)
class Growth:
    """What one line of readings added after the change, beyond its earlier pace."""

    name: str
    readings: list[Reading]
    curve: list[tuple[float, float]]  # seconds since the change, bytes so far

    def beyond_its_pace(self, end: float) -> tuple[float, bool]:
        """Bytes added by ``end``, and whether that stands out from the scatter of the earlier readings."""

        before, after = [p for p in self.curve if p[0] <= 0], [p for p in self.curve if 0 < p[0] <= end]
        slope = statistics.median((b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(before, before[1:]) if b[0] > a[0])
        level = statistics.median(value - slope * at for at, value in before)
        scatter = max(abs(value - level - slope * at) for at, value in before)
        extra = [value - level - slope * at for at, value in after]
        later = next((p for p in self.curve if p[0] > end), None)
        at, value = after[-1]
        if later and at < end:  # the two lines are read at different moments
            value += (later[1] - value) * (end - at) / (later[0] - at)
        return value - level - slope * end, all(item > max(3 * scatter, 1e-9 * abs(level)) for item in extra[1:])

    def cited(self, end: float) -> list[str]:
        before = [item for (item, _), (at, _) in zip(self.readings, self.curve) if at <= 0]
        after = [item for (item, _), (at, _) in zip(self.readings, self.curve) if 0 < at <= end]
        return [before[-1].id, after[-1].id]


def _words(line: Series) -> str:
    first = line.points[0].data
    return " ".join(str(part) for part in (line.name, first.get("unit"), first.get("description")) if part)


def _scale(words: str) -> float | None:
    found = _SIZE.search(words.replace("_", " "))
    if not found:
        return None
    return 1.0 if found.group(1) else (1024.0 if found.group(3) else 1000.0) ** (" kmgt".index(found.group(2).lower()))


def in_bytes(line: Series, value: float) -> float | None:
    scale = _scale(_words(line))
    return value * scale if scale else None


def growth(line: Series, readings: list[Reading], changed_at: datetime, whole: float | None = None) -> Growth | None:
    """The line as bytes over time, or nothing if its name and values do not say how to read it.

    ``whole`` is the size of the disk, which a share of it needs.
    """

    words, values = _words(line), [value for _, value in readings]
    scale = _scale(words)
    if _SHARE.search(words):
        if whole is None:
            return None
        scale = whole * (0.01 if re.search(r"(?i)percent|pct|%", words) else 1.0)
    if scale is None or len(readings) < 2:
        return None
    seconds = [(item.ts - changed_at).total_seconds() for item, _ in readings if item.ts]
    if len(seconds) != len(readings):
        return None
    if rate := _RATE.search(words.replace("_", " ")):  # each reading speaks for the time since the one before it
        per, so_far, curve = _SECONDS[rate.group(1).lower()[0]], 0.0, [(seconds[0], 0.0)]
        for at, last, value in zip(seconds[1:], seconds, values[1:]):
            so_far += value * scale * (at - last) / per
            curve.append((at, so_far))
        return Growth(line.name, readings, curve)
    if (_RUNNING.search(words) and values == sorted(values)) or (_AMOUNT.search(words) and not _RUNNING.search(words)) or _SHARE.search(words):
        return Growth(line.name, readings, [(at, value * scale) for at, value in zip(seconds, values)])
    return None  # an amount per interval, and nobody says which


def _size(value: float) -> str:
    return next((f"{value / size:.3g} {unit}" for size, unit in ((1e12, "TB"), (1e9, "GB"), (1e6, "MB"), (1e3, "KB")) if abs(value) >= size), f"{value:.0f} bytes")


def explains(part: Growth | None, whole: Growth | None, others: Sequence[Growth], names: tuple[str, str], onset: datetime,
             changed_at: datetime) -> tuple[str, list[str], bool]:
    """Compare the growth of ``part`` with that of the ``whole`` disk: a sentence, what it rests on, and whether it explains it.

    It does when the gap between the two is smaller than either of them. So no share has to be chosen: a log that
    grew by less than what remains unexplained does not explain it, nor does one that outgrew the disk by far.
    """

    unreadable = [name for name, item in zip(names, (part, whole)) if item is None]
    if part is None or whole is None:
        return f"{names[0]} and {names[1]} cannot be compared: the unit or interval of {' and '.join(unreadable)} is not recorded.", [], False
    end = min((onset - changed_at).total_seconds(), part.curve[-1][0], whole.curve[-1][0])
    for item in (part, whole):
        if sum(1 for at, _ in item.curve if at <= 0) < 4 or sum(1 for at, _ in item.curve if 0 < at <= end) < 3:
            return f"{names[0]} and {names[1]} cannot be compared: {item.name} was not read often enough around the change.", [], False
    (grew, stands_out), (filled, faster) = part.beyond_its_pace(end), whole.beyond_its_pace(end)
    cited = [*part.cited(end), *whole.cited(end)]
    for item, fine in ((whole, faster), (part, stands_out)):
        if not fine:
            return f"{item.name} did not grow faster after it than before.", cited, False
    told = f"In the {end / 60:.0f} minutes after it, {part.name} grew by {_size(grew)} and {whole.name} by {_size(filled)} more than at their earlier pace"

    def fits(amount: float) -> bool:
        return abs(filled - amount) < min(filled, amount)
    if not fits(grew):
        return f"{told}. That does not explain the disk.", cited, False
    for other in others:
        if sum(1 for at, _ in other.curve if at <= 0) >= 4 and sum(1 for at, _ in other.curve if 0 < at <= end) >= 3 and fits(other.beyond_its_pace(end)[0]):
            return f"{told}. But {other.name} of another source grew by about as much.", [*cited, *other.cited(end)], False
    return f"{told}: both faster than before, and by about as much.", cited, True


__all__ = ["Growth", "Reading", "explains", "growth", "in_bytes"]
