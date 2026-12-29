"""What did a change do to the thing that the error names?

A description that shares a name with the error may be about the thing itself, or about its documentation, its test or
its picture on a screen. The verb alone does not tell: "load order_id by append" and "load order_id into the help page".
So the sentence is read in parts, and what the verb acts on decides together with the verb.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from .occurrence import completed_parts

# How rows get written, where values come from, and what a name stands for. Each failure class lists in its YAML file (``acts``) which of them can bring it about.
_ACTS = {
    "writes": r"append|insert|upsert|merg|writ|wrote|rewr|load|reload|import|cop(?:y|ie)|re-?send|re-?run|re-?process|retr(?:y|ie)|replay|overwr|batch|ingest|backfill|skip|stop|allow",
    "reads": r"read|re-?read|tak|fetch|get|pull|load|sourc|import|map|pars|extract|deriv|comput|calculat|fill|default|send|receiv|deliver|convert|cast|trim|truncat|split|make|stop|skip|allow|switch|replac|mov",
    "defines": r"us(?:e|ing)|select|referenc|quer(?:y|ie)|join|split|combin|mov|replac|switch|renam|drop|remov|delet|convert|alter|make|retyp|rebuild",
}
_DESCRIBED = (r"docs?|documentation|docstrings?|readme|read-me|wiki|guides?|runbooks?|manuals?|handbooks?|articles?|paragraphs?|tutorials?|comments?|changelogs?|notes?|descriptions?|typos?|spelling|wording"
              r"|tests?|testing|benchmarks?|fixtures?|mocks?|coverage|logs?|logging|log\W+(?:levels?|lines?|messages?|entries)|metrics?|alerts?|alarms?|monitoring|traces?|tracing")
_SHOWN = (r"charts?|graphs?|plots?|diagrams?|dashboards?|panels?|widgets?|tooltips?|labels?|legends?|captions?|footers?|banners?|icons?|images?|pictures?|screenshots?|screens?|pages?|colou?rs?|fonts?|styles?"
          r"|layouts?|buttons?|translations?|print-?outs?|reports?")
# A picture of a function. "Return a diagram from build_label" is its work, "delete the diagram of build_label" is not.
_DEPICTS = r"screenshots?|images?|pictures?|diagrams?|slides?|videos?|recordings?|illustrations?|drawings?|figures?|sketch(?:es)?|mock-?ups?|flow-?charts?"
_DESCRIBES = r"document|describ|explain|mention|clarif|annotat|comment|test|cover|benchmark|lint|reformat|log|trac|monitor|alert|count|measur"
_SHOWS = r"show|display|render|highlight|colou?r|print|translat|locali[sz]|visuali[sz]|plot|draw|styl|sort"
# Work that leaves what a thing does as it is, or puts it back.
_NEUTRAL = r"tidy|tidied|tidies|tidying|reformat\w*|polish\w*|organi[sz]\w*|lint\w*|beautif\w*|restor\w*|reinstat\w*|keep\w*|kept|leav\w*|left|retain\w*|announc\w*|mark(?:s|ed|ing)?"
_SKIPS = r"skip\w*|stop\w*|bypass\w*|omit\w*|disabl\w*|drop\w*|remov\w*"
_CHECKS = r"checks?|checking|validations?|reviews?|tests?|audits?|inspections?|verifications?|assertions?|sign-?offs?"
_PREPOSITION = r"for|of|from|in|into|on|onto|to|with|without|by|as|at|about|via|when|where|while|after|before|instead|using|per|what|how|that|which"
_OPENING = re.compile(r"(?i)^\W*(?:(?:then|also|now|please|and|to|we|new release|release|version|build|hotfix|patch|v?\d[\w.]*)\b[\s:,\-]*)+")
_PREFIX = re.compile(r"(?i)^\s*([a-z\-]+)(?:\([^)]*\))?!?:\s*")


def _is(words: str, word: str) -> bool:
    return re.fullmatch(rf"(?i)(?:{words})", word) is not None


def _begins(stems: str, word: str) -> bool:
    return re.match(rf"(?i)(?:{stems})(?:e|es|ed|d|ing|s|ten|te|tes|ting|ped|ping|ped|y|ies|ied|at\w*)?$", word) is not None


def _part(clause: str, names: Sequence[str], code: bool, own: re.Pattern[str] | None, acts: Sequence[str]) -> str:
    """One part of the sentence: ``alters``, ``describes`` or ``mentions``."""

    clause = re.sub(r"\([^)]*\)", " ", _OPENING.sub("", clause)).strip()
    words = re.findall(r"[\w\-]+(?:\.[\w\-]+)*", clause)
    if not words:
        return "mentions"
    described = _DESCRIBED if code else f"{_DESCRIBED}|{_SHOWN}"  # what a function shows is its work, what a page shows is not that of a table
    if _begins(_DESCRIBES if code else f"{_DESCRIBES}|{_SHOWS}", words[0]) and not _is(_PREPOSITION, words[1] if len(words) > 1 else ""):
        return "describes"
    if not code and (_is(_NEUTRAL, words[0]) or words[0].lower() in ("clean", "cleaned") and _is("up", words[1] if len(words) > 1 else "")):
        return "mentions"
    if not code and _is(_SKIPS, words[0]) and (checked := next((i for i, word in enumerate(words[1:6], 1) if _is(_CHECKS, word)), None)):
        # Without a check a fault is noticed later. It brings the fault about only if it kept out what failed, as a null check does.
        return "alters" if own is not None and any(re.match(rf"(?i)(?:{own.pattern})", word) and word.lower() not in ("column", "field", "table", "schema", "type") for word in words[1:checked + 1]) else "mentions"
    # What the verb acts on ends at the first preposition, and its last word says what it is: "the order_id screenshot".
    end = next((i for i, word in enumerate(words) if i and _is(_PREPOSITION, word)), len(words))
    if _is(described, words[end - 1]) or any(_is(described, word) for word in words[1:end] if word.lower() not in names):
        return "describes"
    follows = words[end].lower() if end < len(words) else ""
    if code and _is(_DEPICTS, words[end - 1]) and not _is("in|from|by|inside|within", follows):
        return "describes"
    target = re.search(rf"(?i)\b(?:to|into|in|onto|on)\s+(?:(?:the|a|an|our|its)\s+)?(?:[\w\-]+\s+){{0,2}}?(?:{described}|{_DEPICTS})\b", clause)
    if target and not (code and _is("in|on", target.group().split()[0])):
        return "describes"
    if code:
        return "alters" if any(name in clause.lower() for name in names) else "mentions"
    rest = clause
    for name in sorted(names, key=len, reverse=True):
        rest = re.sub(rf"(?<![\w\-]){re.escape(name)}(?![\w\-])", " ", rest, flags=re.I)
    if own is not None and re.search(rf"(?i)(?<![a-z])(?:{own.pattern})", rest):
        return "alters"
    named = any(re.search(rf"(?i)(?<![\w\-]){re.escape(name)}(?![\w\-])", clause) for name in names)
    return "alters" if named and any(_begins(_ACTS[act], words[0]) for act in acts) else "mentions"


def leaves_alone(said: str) -> bool:
    """Is it only about work that changes nothing in how a thing behaves, as in "tidy the grants"?"""

    parts = [re.findall(r"[\w\-]+", _OPENING.sub("", part)) for part in re.split(r"\s*;\s*", said) if part.strip()]
    return bool(parts) and all(words and _is(_NEUTRAL, words[0]) for words in parts)


def gives_access(said: str) -> bool:
    """Does it only give access? That takes none away, so it cannot be why access was refused."""

    parts = [part for part in re.split(r"\s*;\s*", said) if part.strip()]
    return bool(parts) and all(re.match(r"(?i)\W*(?:grant|gave|give|got|get|add|assign|attach|allow|extend|obtain|receiv)\w*\b", part) for part in parts)


def what_was_done(said: str, names: Sequence[str], *, code: bool, own: re.Pattern[str] | None, acts: Sequence[str]) -> str:
    """The strongest thing that the description says about ``names``.

    ``alters``     it changed how the named thing works, or something this kind of failure depends on
    ``describes``  only its documentation, tests, logging or display
    ``mentions``   the name occurs, and nothing says what was done that could lead to this failure, or it only speaks of a change that did not take place
    """

    if (prefix := _PREFIX.match(said)) and _is(r"docs?|documentation|tests?|style|readme|read-me", prefix.group(1)):
        return "describes"
    if prefix and _is(r"feat|feature|fix|perf|refactor|chore|build|ci|hotfix|revert", prefix.group(1)):
        said = said[prefix.end():]
    # "Add benchmarks and tests for x" is one act on two things, "document and rewrite x" are two acts.
    said = re.sub(rf"(?i)\b({_DESCRIBED}|{_SHOWN})\s+and\s+({_DESCRIBED}|{_SHOWN})\b", r"\1", said)
    kept = completed_parts(said, names)
    if any(name.lower() in said.lower() for name in names) and not any(name.lower() in part.lower() for name in names for part in kept):
        return "mentions"  # "drop a; do not drop x" did something, but not to x
    parts = [part for done in kept for part in re.split(r"(?i)\s*[;,:]\s+|\s+(?:and|but)\s+(?:then\s+)?", done) if part.strip()]
    found = {_part(part, names, code, own, acts) for part in parts}
    return next((kind for kind in ("alters", "describes", "mentions") if kind in found), "mentions")


__all__ = ["gives_access", "leaves_alone", "what_was_done"]
