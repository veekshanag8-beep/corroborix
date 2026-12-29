"""Which evidence does the diagnosis depend on? Remove each origin and diagnose again."""

from __future__ import annotations

from collections.abc import Collection, Sequence
from typing import Any

from corroborix.intake.model import Observation

from .assess import Assessment, Finding, assess

MAX_OBSERVATIONS = 8_000


def _matching(result: Assessment, finding: Finding) -> Finding | None:
    return next((item for item in result.findings if item.key == finding.key), None)


def stability(observations: Sequence[Observation], result: Assessment, *, independent: bool = True, incomplete: Collection[str] = ()) -> dict[str, Any]:
    """Replay the diagnosis without each cited origin. Sets ``finding.stable``."""

    primary = result.primary
    if primary is None or result.triage != "CONFIRMED_INCIDENT":
        return {"tested": False, "reason": "There is no diagnosis to test.", "removals": [], "load_bearing": []}
    if len(observations) > MAX_OBSERVATIONS:
        return {"tested": False, "reason": f"More than {MAX_OBSERVATIONS} records; the replay was skipped.", "removals": [],
                "load_bearing": []}
    by_id = {item.id: item for item in observations}
    cited = set(primary.cited())
    origins = sorted({by_id[i].origin or by_id[i].source_id for i in cited if i in by_id and by_id[i].kind != "signal"})
    removals: list[dict[str, Any]] = []
    for origin in origins:
        kept = [item for item in observations if (item.origin or item.source_id) != origin or item.kind == "signal"]
        replay = assess(kept, independent=independent, incomplete=incomplete)
        match = _matching(replay, primary)
        if match:
            effect = "UNCHANGED" if match.grade == primary.grade else "WEAKER"
            detail = f"Same cause, {primary.grade} to {match.grade}." if effect == "WEAKER" else "Same cause and grade."
        elif replay.primary is None or replay.primary.root_status in ("UNDETERMINED", "MECHANISM_ONLY"):
            effect, detail = "ABSTAINS", "The cause could no longer be established."
        else:
            effect, detail = "CHANGES", f"A different answer would be given: {replay.primary.root_cause[:160]}"
        removals.append({"origin": origin, "records_removed": len(observations) - len(kept), "effect": effect, "detail": detail})
    bearing = [item["origin"] for item in removals if item["effect"] in ("ABSTAINS", "CHANGES")]
    primary.stable = not any(item["effect"] == "CHANGES" for item in removals)
    return {"tested": True, "reason": "", "removals": removals, "load_bearing": bearing}
