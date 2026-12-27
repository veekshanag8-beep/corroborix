"""Everyday wording: is a sentence reporting a failure, and which kind?

Machine errors are matched by the patterns in ``evidence``. People write "the drive filled up".
Each mechanism therefore also lists groups of words under ``plain``: a sentence matches when it
holds a word from every group, in any order. This is only consulted when no machine pattern fits.
"""

from __future__ import annotations

import re
from functools import lru_cache

from .knowledge import Mechanism, load_mechanisms

_SENTENCE = re.compile(r"(?<=[.!?;])\s+|\n+")
_LONGEST = 300  # words far apart in a long record are not about the same thing

FAILS = (r"error|fail(?:ed|ure|ures|s|ing)?|exception|denied|refused|timed? ?out|timeouts?|exceeded|crash\w*|killed|abort\w*|terminated|"
         r"reject(?:s|ed|ing)?|unavailable|violat\w+|invalid|missing|mismatch|exhausted|outage|broken|unreachable")
# Something going wrong now, as opposed to a noun such as "error" in "error budget".
_EVENT = re.compile(
    r"(?i)\b(?:fails|failed|failing|cannot|can't|could ?n[o']t|unable to|won't|crash(?:es|ed|ing)|timed out|refused|rejects|(?:was|were|is|are) "
    r"(?:rejected|denied|refused|killed|down|broken|unavailable)|stopped (?:working|responding|answering)|gives? up|gave up|"
    r"is still (?:happening|failing|down|broken)|still (?:fails|failing|down))\b")
_BAD = re.compile(
    rf"(?i)\b(?:{FAILS}|\w+(?:Error|Exception)|HTTP (?:status )?(?:4(?:0[13]|29)|5\d\d)|cannot|can't|could ?n[o']t|unable to|stopped (?:working|responding|answering)|did ?n[o']t (?:finish|complete|start|run)|"
    r"fell over|blew up|gives? up|gave up|went wrong|stuck|hung|not (?:working|responding|answering))\b")
_NEGATED = re.compile(rf"(?i)\b(?:no|not|never|without|zero|0)\s+(?:\w+\s+){{0,2}}?(?:{FAILS})\b|\bdid not fail\b|\bnot (?:been )?(?:{FAILS})\b")
# "Error budget", "timeout setting": a document or a setting, not an event.
_NOUN = re.compile(
    r"(?i)\b(?:error|failure|exception|timeout|crash|incident|outage|rejection|retry)s? (?:budget|handling|logs?|reports?|rate|list|polic\w+|"
    r"settings?|value|retention|dashboard|panel|page|review|discussion|case|training|alerts?|tests?|messages?)\b")
_STILL = re.compile(r"(?i)\bstill (?:happening|fail\w*|down|broken|not|waiting|unavailable|occurring)|\b(?:failed|timed out|crashed|down) again\b")

_OVER = re.compile(
    r"(?i)\b(?:is|was|are|were) (?:now )?over\b|cleared (?:itself|up)|back to normal|works? again|working again|recovered|resolved|"
    r"(?:has|have) been (?:fixed|cleaned up|repaired)|\bhandled the\b|no action (?:is )?(?:needed|required)|completed before")
_ON_PURPOSE = re.compile(
    r"(?i)\bon purpose|deliberate|intentional|as (?:planned|agreed|intended)|by design|pretend|\bpractice\b|\bdrill\b|\bexercise\b|"
    r"simulat|rehears|\bload test\b|(?:is|was|are|were) (?:normal|expected)\b|public holiday|holiday calendar|"
    r"after being (?:drained|retired|replaced)|decommission|\bleftover\b|tidy.?up|clean.?up (?:job|task)|\bretired\b.{0,40}\bby the owner")
_IMAGINED = re.compile(
    r"(?i)^(?:what )?if\b.{0,120}\b(?:would|will|should|can|could)\b|\bwhether\b|\bwhat to do\b|\bwould (?:fail|switch|happen)\b|"
    r"\bfor example\b|\b(?:as an|example) (?:example|message|error|text|log)\b|\bis possible\b")
_UPCOMING = re.compile(r"(?i)\breminder\b|\bexpir\w+ (?:in|within) (?:the )?(?:next )?\w+ (?:days?|weeks?|months?)|\bwill expire\b|due to expire|\bis booked\b")
# A person's own work, written down: "Added ...", "The runbook was reviewed".
_WORK = re.compile(
    r"(?i)^(?:we |i |team )?(?:have )?(?:added|updated|renamed|removed|moved|wrote|written|documented|reviewed|raised|lowered|increased|reduced|"
    r"enabled|disabled|turned on|switched on|closed the|asked|created|configured|introduced|dropped the|deleted the|deprecated|scheduled|"
    r"discussed|trained|planned|published|merged|refactored|rotated|cleaned)\b|"
    r"\b(?:was|were|is|has been|have been) (?:\w+ly )?(?:reviewed|renamed|updated|documented|approved|signed off|discussed|increased|raised|lowered|"
    r"scheduled|rescheduled|moved to|configured|added|published)\b|\b(?:signed off|is ready|limit increased|configured to|setting raised|now shows)\b|"
    r"\b(?:meeting|training|workshop|runbook|wiki|guide|training session|macro)\b")
_THEN_FAILS = re.compile(r"(?i)\b(?:and|but|so|since|because|after|when|now|then)\b|[,;:]")


def sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENTENCE.split(text) if part.strip()]


def _harmless(sentence: str) -> bool:
    if _STILL.search(sentence):
        return False
    if any(pattern.search(sentence) for pattern in (_OVER, _ON_PURPOSE, _IMAGINED, _UPCOMING)):
        return True
    work = _WORK.search(sentence)
    if not work:
        return False
    # "Rotated the key and logins are refused" is work that went wrong.
    rest = _NEGATED.sub(" ", _NOUN.sub(" ", sentence[work.end():]))
    joined = _THEN_FAILS.search(rest)
    return not (joined and _EVENT.search(rest[joined.start():])) and not _EVENT.search(sentence[:work.start()])


@lru_cache(maxsize=20_000)
def reports_failure(text: str) -> bool:
    """Does any sentence say that something went wrong, rather than only mention it?"""

    for sentence in sentences(text):
        if _harmless(sentence):
            continue
        cleaned = _NEGATED.sub(" ", _NOUN.sub(" ", sentence))
        if _BAD.search(cleaned) or _plain(cleaned):
            return True
    return False


@lru_cache(maxsize=20_000)
def only_mentions(text: str) -> bool:
    """The text is about a plan, a past problem, a document or someone's own work, and reports nothing else."""

    parts = sentences(text)
    return any(_harmless(part) for part in parts) and all(_harmless(part) or not (_BAD.search(_NEGATED.sub(" ", _NOUN.sub(" ", part))) or _plain(part)) for part in parts)


def _plain(sentence: str) -> list[tuple[int, Mechanism]]:
    if len(sentence) > _LONGEST:
        return []
    return [(mechanism.plain_weight, mechanism) for mechanism in load_mechanisms()
            if any(all(group.search(sentence) for group in rule) for rule in mechanism.plain)]


@lru_cache(maxsize=20_000)
def plain_matches(text: str) -> tuple[tuple[int, Mechanism], ...]:
    """Mechanisms whose everyday wording fits one sentence of the text."""

    found: dict[str, tuple[int, Mechanism]] = {}
    for sentence in sentences(text):
        if not _harmless(sentence):
            found.update({mechanism.id: (weight, mechanism) for weight, mechanism in _plain(sentence)})
    return tuple(found.values())
