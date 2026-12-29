"""Was the access that a change took away the access that was refused?

A service holds several roles and several credentials. That one of them changed and that something was refused is a
coincidence until the change, the refusal or another record connects the two. What is not recorded stays unknown.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Sequence
from typing import Any

from corroborix.intake.model import Observation
from corroborix.intake.parse import number
from corroborix.topology import DependencyGraph, same_component

from .facts import is_failure
from .identity import Moment, for_something_else, names_purpose, purposes, reached_through

_CREDENTIAL = r"(?:passwords?|secrets?|credentials?|keys?|tokens?|cert(?:ificate)?s?|service[ _-]?accounts?)"
_ANY = {"api", "access", "secret", "private", "public", "service", "account", "user", "client", "auth", "login", "password", "key", "token", "credential", "certificate",
        "new", "old", "the", "our", "for", "and", "all", "version", "rotate", "rotated", "rotation", "replace", "replaced", "switch", "switched", "expired", "unused", "app", "https",
        "http", "www", "com", "name", "value", "enabled", "config", "default"}

_RENEWED = {"renew", "renewed", "change", "changed", "update", "updated", "reset", "reissued", "issued", "roll", "rolled", "routine", "scheduled", "store", "stored", "move", "moved"}


def _tokens(text: str) -> set[str]:
    return {word for word in re.split(r"[\W_]+", text.lower()) if len(word) >= 2 and not word.isdigit()} - _ANY


_NOUN = r"(?:bucket|table|schema|dataset|database|topic|queue|host|resource|folder|view)s?"
FILLER = {"is", "was", "are", "not", "has", "had", "have", "in", "on", "for", "the", "a", "an", "and", "or", "of", "to", "by", "with", "from", "could", "may", "because", "failed", "error",
           "access", "it", "that", "this", "all", "any", "unused", "none", "usage", "policy", "role"}
# The address of a whole cloud service, which every role of that service has in common.
SERVICE_HOST = re.compile(r"(?i)(?:^|\.)(?:googleapis\.com|amazonaws\.com|azure\.com|windows\.net)$")


def _named(name: str, text: str) -> bool:
    return re.search(rf"(?i)(?<![\w\-]){re.escape(name)}(?![\w\-])", text) is not None


def _resources(text: str) -> set[str]:
    """The things that a text names as such: a bucket, a table, a host."""

    named = re.findall(rf"(?i)\b{_NOUN}\W{{1,3}}([A-Za-z_][\w\-]*)|https?://([\w.\-]+)|[`'\"]([A-Za-z_][\w.\-]+)[`'\"]", text)
    return {name for found in named for name in [next(part for part in found if part).lower()] if name not in FILLER and not SERVICE_HOST.search(name)}


def refused_resources(hits: Sequence[Observation], component: str | None) -> set[str]:
    return _resources(" ".join(item.text for item in hits)) - {str(component).lower()}


def _scope(change: Observation, component: str | None) -> set[str]:
    """What a change of access is about, as far as it says so."""

    fields = {str(value).lower() for key, value in change.data.items() if isinstance(value, str)
              and re.fullmatch(r"(?i)resource(?:_?(?:name|id))?|bucket|table|dataset|schema|database|topic|queue|scope|target|object", str(key))}
    words = " ".join(str(change.data[key]) for key in ("summary", "title", "description", "message") if change.data.get(key))
    said = _resources(words) | {name.lower() for name in re.findall(r"(?i)\bon\s+(?:the\s+)?([A-Za-z_][\w\-]*)", words) if not re.fullmatch(rf"(?i){_NOUN}", name)}
    own = {str(name).lower() for name in (component, change.component) if name}
    return {re.split(r"[/:]", name)[-1] for name in fields | said} - own - FILLER


def _names(value: Any) -> set[str]:
    return set() if value is None else {str(part).strip().lower() for part in (value if isinstance(value, (list, tuple, set)) else str(value).split(","))}


def _is_role(name: str, text: str) -> bool:
    """Is this role named here? A plain word like "reader" counts only where it is called a role."""

    return re.search(rf"(?i)\brole\W{{1,3}}{re.escape(name)}(?![\w\-])", text) is not None or (re.search(r"[._\-]", name) is not None and _named(name, text))


def _removed_roles(change: Observation, old: Any, new: Any) -> set[str]:
    named = _names(old) - _names(new)
    text = " ".join(str(change.data[key]) for key in ("summary", "title", "description") if change.data.get(key))
    return {name for name in named | {word.lower() for word in re.findall(r"(?i)([\w.\-]+)\s+role\b|\brole\s+([\w.\-]+)", text) for word in word if word}
            if re.fullmatch(r"[a-z_][\w.\-/]{2,}", name) and name not in FILLER}


def _records(observations: Sequence[Observation]) -> list[tuple[str, list[Observation]]]:
    """Statements about access. The fields of one entry of a configuration file were read one by one and belong together."""

    entries: dict[tuple[str, str], list[Observation]] = defaultdict(list)
    single: list[tuple[str, list[Observation]]] = []
    for item in observations:
        if item.flagged or item.kind in ("change", "signal", "code", "metric") or is_failure(item):
            continue
        path = str(item.data.get("parameter") or "")
        if item.kind == "config" and "." in path:
            entries[(item.source_id, path.rsplit(".", 1)[0])].append(item)
        else:
            single.append((item.text, [item]))
    return single + [(" ".join(f"{str(item.data.get('parameter')).rsplit('.', 1)[-1]} {item.data.get('value')}" for item in items), items) for items in entries.values()]


def role_covered(change: Observation, old: Any, new: Any, component: str | None, hits: Sequence[Observation],
                 observations: Sequence[Observation]) -> tuple[str, list[str], bool]:
    """What connects the access that was taken away with what was refused: a sentence, its evidence, and whether it does.

    That both are about the same service is not enough. The resource has to be the same, or the refusal has to name the role.
    """

    text = " ".join(item.text for item in hits)
    refused, scope, roles = refused_resources(hits, component), _scope(change, component), _removed_roles(change, old, new)
    if refused and scope and not refused & scope:
        return f" It was about {', '.join(sorted(scope)[:2])}, and {', '.join(sorted(refused)[:2])} was refused.", [], False
    writes = re.search(r"(?i)\b(?:writ\w*|insert\w*|updat\w*|delet\w*|creat\w*)\b", text)
    if writes and roles and all(re.search(r"(?i)read|view", role) for role in roles):
        return f" It took away {sorted(roles)[0]}, and {writes.group().lower()} was refused.", [], False
    if named := next((role for role in sorted(roles) if _is_role(role, text)), None):
        return f" The refusal names {named}, which was taken away.", [], True
    if left := next((role for role in sorted(_names(new) - _names(old) - FILLER) if _is_role(role, text)), None):
        return f" The refusal names {left}, the role that was left.", [], True
    if common := sorted(refused & scope):
        return f" It was about {common[0]}, which was refused.", [], True
    if not refused:
        return " The refusal does not say which resource it was about, so nothing shows that this access covered it.", [], False
    for said, items in _records(observations):
        ours = any(same_component(item.component, component) for item in items) or bool(component and _named(str(component), said))
        others = component and re.search(r"(?i)\bmembers?\b", said) and not _named(str(component), said)
        role = next((role for role in sorted(roles) if _is_role(role, said)), None)
        resource = next((name for name in sorted(refused) if _named(name, said)), None)
        if ours and not others and role and resource:
            return f" {role} gave {component} access to {resource}, as {items[0].id} shows.", [item.id for item in items], True
    return f" Nothing retrieved shows that it covered {', '.join(sorted(refused)[:2])}.", [], False


_DATABASE = {"database", "db", "postgres", "postgresql", "mysql", "sql", "oracle", "mssql"}
_DATABASE_LOGIN = re.compile(r"(?i)password authentication failed for user|access denied for user \S+@\S+ \(using password|\bORA-01017\b")


def uses_credential(change: Observation, parameter: str, old: Any, new: Any, component: str | None, failure_text: str,
                    observations: Sequence[Observation], graph: DependencyGraph | None, moment: Moment) -> tuple[str, list[str], bool] | None:
    """What shows that the refused access used the credential that was replaced?

    A service has several credentials. That one was replaced and another access was refused is a coincidence until
    the error names the credential or what it is for, or a record shows it in use for the refused resource.
    The last value is false for a connection that the records leave in doubt.
    """

    if not re.search(rf"(?i)(?:^|[\W_]){_CREDENTIAL}(?:$|[\W_])", f"{parameter} {change.text}"):
        return None
    # Records without a summary are shown as "key=value" pairs, whose keys are not names of anything.
    described = " ".join(str(change.data[key]) for key in ("summary", "title", "description", "message", "secret_name", "credential_name", "key_id") if change.data.get(key))
    ignored = {part for name in (component, change.component) if name for part in [name.lower(), *_tokens(name)]}
    failure = failure_text.lower()
    values = {str(value).lower() for value in (old, new) if isinstance(value, str) and re.fullmatch(r"[A-Za-z][\w.\-@]{2,}", value)}
    names = ({part.lower() for part in re.split(r"[.\[\]/:]", parameter) if re.search(r"\w[_\-]\w", part) and _tokens(part)} | values
             | {word.lower() for word in re.findall(r"[A-Za-z]\w*(?:[\-_]\w+)+", described) if _tokens(word)}) - ignored - _ANY
    for name in sorted(names):
        if re.search(rf"(?<![\w\-]){re.escape(name)}(?![\w\-])", failure):
            return f" The error names {name}, which was replaced.", [], True
    if number(old) is not None and re.search(rf"(?i)\bversion\W{{0,3}}{re.escape(str(old))}(?![\w.]*\d)", failure_text):
        return f" The error rejects version {old}, which was replaced.", [], True
    told = [words for text in (parameter.replace(".", " ").replace("_", " "), described) for words in purposes(text, _CREDENTIAL, _ANY | _RENEWED)]
    for words in told:  # all of it: the key for the "rates dashboard" is not the key for the rates
        if set(words) - ignored and names_purpose(words, failure_text):
            return f" The credential is for {' '.join(words)}, which the error names.", [], True
    # The message of a database that rejects a login names no database, but only a database writes it.
    if _DATABASE_LOGIN.search(failure_text) and any(set(words) - ignored and set(words) - ignored <= _DATABASE for words in told) and all(set(words) - ignored <= _DATABASE for words in told):
        return " The credential is for the database, and the error is that of a database rejecting a login.", [], True
    doubt: tuple[str, list[str], bool] | None = None
    for words in [] if for_something_else(described, _CREDENTIAL, _ANY | _RENEWED, failure_text) else told:
        way = reached_through(words, failure_text, component, observations, graph, moment)
        if way and way[2]:
            return way
        doubt = doubt or way
    refused = _resources(failure_text) - ignored
    for item in observations:
        if item.kind in ("change", "signal", "code") or item.flagged or not same_component(item.component, component):
            continue
        text = f"{item.text} {' '.join(str(value) for value in item.data.values())}".lower()
        used = [name for name in names if re.search(rf"(?<![\w\-]){re.escape(name)}(?![\w\-])", text)]
        target = [name for name in refused if re.search(rf"(?<![\w\-]){re.escape(name)}(?![\w\-])", text)]
        if used and target:
            return f" {component} uses {used[0]} for {target[0]}, as {item.id} shows.", [item.id], True
    return doubt


__all__ = ["FILLER", "SERVICE_HOST", "refused_resources", "role_covered", "uses_credential"]
