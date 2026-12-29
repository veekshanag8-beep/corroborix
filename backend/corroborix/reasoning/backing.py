"""What on record shows that a change was made, in production, before the failure?

A description alone is one sentence by one author. It may carry a diagnosis only if every word of it is understood and it says nothing about where, for whom
or by what means, because such a phrase can narrow what was done. Anything less needs a fact that was
recorded apart from the sentence: the old and the new value, the changed lines or files, or a deployment status. Each fact is asked for its

provenance    a field or a diff of this very change. Numbers that were read out of the sentence are not a second fact, and a diff that is merely near is not its diff
completeness  both values, and they differ; a diff that touches what the failure names
timing        a day of deployment on record counts, not the day on which the change was written or merged
relevance     the environment of the failure. What was recorded for staging or for a branch did not happen in production

This says only whether the change was in effect. Whether it could cause the failure, and reached what failed, is judged by the checks in ``causal``.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from corroborix.intake.model import WHERE, Observation
from corroborix.intake.parse import parse_time

from .occurrence import doubted, judge, limited, outside, plain, qualified, recorded_status

# RECORDED: a fact of its own shows it. PLAIN: only a description, but one that leaves nothing to guess. OPEN: a description that needs a fact, also because it says where or for whom. DENIED: the record speaks against it.
Level = Literal["RECORDED", "PLAIN", "OPEN", "DENIED"]
TEXTS = ("summary", "title", "message", "description")
_OLD = ("old_value", "previous_value", "old", "before", "from", "from_value", "previous", "previous_version", "from_version")
_NEW = ("new_value", "current_value", "new", "after", "to", "to_value", "current", "value", "version", "new_version", "to_version")
_IN_FORCE = ("deployed_at", "applied_at", "released_at", "effective_at", "effective_from", "rolled_out_at", "live_at", "scheduled_for", "scheduled_at", "planned_for", "planned_at", "deploy_after")
_PRODUCTION = re.compile(r"(?i)(?:.*[\W_])?(?:prod|prd|production|live)(?:[\W_].*)?$")
_OTHER_PLACE = re.compile(r"(?i)(?:.*[\W_])?(?:non-?prod\w*|pre-?prod\w*|stag(?:e|ing)|stg|dev|devel\w*|tests?|testing|qa|uat|sandbox|demo|preview|local|simulat\w+|pilot|canary|lab|training|ci|integration|int|perf)\d*(?:[\W_].*)?$")
_TRUNK = re.compile(r"(?i)(?:refs/heads/|origin/)?(?:main|master|trunk|prod|production|live|release(?:[/_-].*)?|stable|hotfix[/_-].*|v?\d+(?:\.\d+)*)$")


@dataclass
class Backing:
    level: Level
    facts: list[str] = field(default_factory=list)  # VALUES, DIFF, FILES, STATUS, ENVIRONMENT
    why: str = ""  # what speaks against it, or what is missing

    @property
    def shown(self) -> bool:
        return self.level in ("RECORDED", "PLAIN")


def _first(data: Mapping[str, Any], names: Iterable[str]) -> Any:
    return next((data[name] for name in names if data.get(name) not in (None, "")), None)


def recorded_values(change: Observation) -> tuple[Any, Any]:
    """The old and the new value as fields of the record. What a sentence says about them is left out."""

    data = {str(key).lower(): value for key, value in change.data.items()}
    old, new = _first(data, _OLD), _first(data, _NEW)
    if isinstance(data.get("diff"), dict):
        old, new = old if old is not None else _first(data["diff"], _OLD), new if new is not None else _first(data["diff"], _NEW)
    return old, new


def place(item: Observation) -> str:
    """The environment that the record states, as it is written, with every way to say production as "production". Empty if it states none."""

    holders = [item.data, *(item.data[key] for key in ("labels", "metadata", "attributes", "resource", "target") if isinstance(item.data.get(key), dict))]
    said = [str(value) for data in holders for key, value in data.items() if str(key).lower() in (*WHERE, "target_environment", "target_env") and isinstance(value, str) and value.strip()]
    other = next((value.strip().lower() for value in said if _OTHER_PLACE.match(value.strip())), "")
    return other or ("production" if any(_PRODUCTION.match(value.strip()) for value in said) else "")


def _lines(change: Observation, code: Sequence[Observation]) -> str:
    """The added and removed lines of the diffs that carry the identity of this change."""

    own = {str(change.data.get(key)) for key in ("commit", "commit_id", "sha", "change_id") if change.data.get(key)}
    texts = [str(change.data[key]) for key in ("diff", "patch") if isinstance(change.data.get(key), str)]
    texts += [str(item.data.get("diff") or item.data.get("patch") or item.data.get("snippet") or item.text) for item in code
              if own & {str(item.data.get(key)) for key in ("commit", "commit_id", "sha", "change_id") if item.data.get(key)}]
    return "\n".join(line[1:] for text in texts for line in text.splitlines() if re.match(r"[+-](?![+-]{2})", line))


def _against(change: Observation, onset: datetime | None, places: Collection[str]) -> str:
    """What the record itself holds against the change having been in effect where and when it failed."""

    data = {str(key).lower(): value for key, value in change.data.items()}
    status = recorded_status(change.data)
    if status == "NOT_COMPLETED":
        return "The record states that the change was not carried out."
    if status == "UNDONE":
        return "The record states that the change was taken back. Nothing retrieved shows that it was in effect at the failure."
    if status == "UNCERTAIN":
        return "The record leaves open whether the change was carried out."
    if any(data.get(key) in (True, 1) or str(data.get(key)).strip().lower() in ("true", "yes") for key in ("dry_run", "dryrun", "simulated", "simulation", "draft", "planned")):
        return "The record marks the change as a trial or a plan."
    if (where := place(change)) and where not in places and (places or where != "production"):
        return f"The change is recorded for {where}, and " + (f"the failure for {' and '.join(sorted(places))}." if places else "nothing shows that the failure was there.")
    branch = next((str(data[key]).strip() for key in ("branch", "ref", "target_branch") if isinstance(data.get(key), str) and data[key].strip()), "")
    if branch and not _TRUNK.match(branch) and status != "COMPLETED":
        return f"The change is recorded on the branch {branch[:60]}. Nothing retrieved shows that it was deployed."
    for key in ("rollout", "rollout_percent", "rollout_percentage", "traffic_percent", "percentage"):
        share = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*%?\s*", str(data.get(key, "")))
        if share and float(share.group(1)) < 100:
            return f"The change is recorded as rolled out to {share.group(1)}% only. Nothing retrieved shows that the failure was in that part."
    for key in _IN_FORCE:
        moment = parse_time(data.get(key))
        if moment and onset and moment > onset:
            return f"The record dates the change to {moment.isoformat()}, after the first failure."
    return ""


def backing(change: Observation, code: Sequence[Observation], names: Sequence[str], shared: Sequence[str], known: Collection[str], onset: datetime | None, places: Collection[str],
            anchors: Collection[str] = ()) -> Backing:
    """``shared`` is what the change and the failure both name, ``names`` adds the components, ``known`` are words of the evidence, ``places`` the environments of the failure,
    ``anchors`` the names of components and of what the failure blames."""

    if reason := _against(change, onset, places):
        return Backing("DENIED", why=reason)
    said = next((str(change.data[key]) for key in TEXTS if change.data.get(key)), "")
    found = judge(said, names, recorded=change.ts) if said else None
    old, new = recorded_values(change)
    facts = ["VALUES"] if old is not None and new is not None and str(old) != str(new) else []
    lines = _lines(change, code)
    if lines and (not shared or any(re.search(rf"(?i)(?<![\w\-]){re.escape(name)}(?![\w\-])", lines) for name in shared)):
        facts.append("DIFF")
    files = " ".join(str(value) for key, value in change.data.items() if re.fullmatch(r"(?i)files?|changed_files|filename", str(key)))
    if any(name.lower() in files.lower() for name in shared):
        facts.append("FILES")  # it changed the very file that the failure names
    if recorded_status(change.data) == "COMPLETED":
        facts.append("STATUS")
    if place(change) == "production" or place(change) and place(change) in places:
        facts.append("ENVIRONMENT")
    if said and outside(said, names) and not (places and "production" not in places):
        return Backing("DENIED", facts, "The description places the change outside production.")
    if found and (found.undone or found.label == "NOT_COMPLETED") and not ("DIFF" in facts and re.match(r"(?i)\W*(?:[\w()\-]+:\s*)?(?:do\s+not|don't|never|avoid|stop|skip|no)\b", said)):
        return Backing("DENIED", facts, "The description says that the change was taken back. Nothing retrieved shows that it was in effect at the failure." if found.undone else
                       "The description says that the change did not take place, or not yet.")
    what, whether = {"VALUES", "DIFF", "FILES"} & set(facts), {"STATUS", "ENVIRONMENT"} & set(facts)
    if found is None:
        return Backing("RECORDED", facts)
    # A log of old and new values records what was done. A diff can also belong to a proposal, so a doubtful sentence needs a deployment as well.
    # Words that place it elsewhere contradict even both, and words that limit it need both.
    limit = limited(said, names)
    if what and whether and limit != "PLACED" or "VALUES" in what and not doubted(said, names):
        return Backing("RECORDED", facts)
    # "From the feed", "on host 7" or "for the owners" may narrow what was done. A status or a diff does not say where. The environment on record does.
    scoped = qualified(said, names, anchors)
    if found.shown and not limit and ("ENVIRONMENT" in facts or not scoped and (what or whether)):
        return Backing("RECORDED", facts)
    if found.shown and not scoped and plain(said, names, known):
        return Backing("PLAIN", facts)
    return Backing("OPEN", facts, "The description does not show that the change was carried out." if not found.shown else
                   "Only a description says where or for whom the change was made. The environment on record, the old and the new value, or its diff together with a deployment status would settle that." if scoped and plain(said, names, known) else
                   "Only a description shows the change, and not all of it is understood. A deployment status, the old and the new value, or its diff would settle that.")


__all__ = ["Backing", "backing", "place", "recorded_values"]
