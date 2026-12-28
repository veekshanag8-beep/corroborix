"""Is the refused service reached through the gateway whose credential was replaced?

Written before the change it tests. All evidence is SIMULATED and none of it is taken from an evaluation set.
"""

from __future__ import annotations

from typing import Any

import pytest
from test_episode_attribution import case, change, crash, log  # noqa: F401
from test_false_attribution import clears, convicts, judge, typed

REFUSED = "401 Unauthorized calling tariffs"
ROTATED = "Rotated the key for the partner gateway"
ADDRESS = {"services": {"tariffs": {"base_url": "https://partner-gateway/v2"}}}


def edges(*pairs: tuple[str, ...]) -> dict[str, Any]:
    return {"dependencies": {"edges": [{"from": pair[0], "to": pair[1], **({"relation": pair[2]} if len(pair) > 2 else {})} for pair in pairs]}}


ROUTE = edges(("tariffs", "partner-gateway"), ("partner-gateway", "pricing"))


def refusal(summary: str = ROTATED, *said: str, message: str = REFUSED, by: str = "pricing", changes: tuple[dict[str, Any], ...] = (), **files: Any) -> dict[str, Any]:
    """``said`` are log lines of ``by``, written before the change."""

    evidence = crash(message, typed(summary, "secret"), *changes)
    evidence["logs"] += [log(4 + i, "INFO", line, by) for i, line in enumerate(said)]
    return {**evidence, **files}


def suspects(package: dict[str, Any]) -> None:
    clears(package)
    assert judge(package)[0] == "SUSPECTED"


def test_the_miss_of_the_locked_batch(case: Any) -> None:  # noqa: F811
    """The same records as incident C11: the address is filed under the service that refused the call."""

    package = case(**crash("401 Unauthorized calling weather", typed("Rotated the key for the weather gateway", "secret")), services={"weather": {"base_url": "https://weather-gateway/v2"}})
    convicts(package)
    assert "services.json#1" in str(package["findings"][0]["cause_checks"])


@pytest.mark.parametrize("files", [
    refusal(**ADDRESS), refusal(services={"tariffs": {"endpoint": "partner-gateway:8443"}}), refusal(services={"tariffs": {"base_url": "https://partner-gateway.internal.example/v1"}}),
    refusal(ROTATED, "tariffs is reached via partner-gateway", by="tariffs"), refusal(ROTATED, "requests to tariffs are routed by this proxy", by="partner-gateway"),
    refusal(services={"partner-gateway": {"upstream": "https://tariffs/v1"}}), refusal("Rotated the partner gateway API key", **ADDRESS), refusal(**ROUTE)],
    ids=["address", "address with port", "full host name", "log of the service", "log of the gateway", "route of the gateway", "other wording", "dependencies"])
def test_a_shown_route_connects_the_key_of_the_gateway(case: Any, files: dict[str, Any]) -> None:  # noqa: F811
    convicts(case(**files))


def test_a_key_filed_under_the_gateway_counts_when_the_route_is_shown(case: Any) -> None:  # noqa: F811
    changed = {**typed("Rotated the key for the partner gateway", "secret"), "component": "partner-gateway"}
    convicts(case(**crash(REFUSED, changed), **ROUTE))
    clears_or_silent(case(**crash(REFUSED, changed)))


def clears_or_silent(package: dict[str, Any]) -> None:
    assert judge(package)[0] != "IDENTIFIED" and judge(package)[2] != "PROPOSED_CHANGE"


@pytest.mark.parametrize("files", [
    refusal(services={"tariffs": {"base_url": "https://partner-gateway-eu/v2"}}), refusal(services={"tariffs": {"base_url": "https://old-partner-gateway/v2"}}),
    refusal(services={"tariffs": {"base_url": "https://files.example/partner-gateway/v2"}}), refusal(services={"tariffs-archive": {"base_url": "https://partner-gateway/v2"}}),
    refusal(services={"tariffsv2": {"base_url": "https://partner-gateway/v2"}}), refusal(config={"tariffs-archive": {"base_url": "https://partner-gateway/v2"}}),
    refusal(**edges(("tariffs-archive", "partner-gateway"), ("partner-gateway", "pricing"))), refusal(**edges(("tariffs", "partner-gateway-eu"), ("partner-gateway-eu", "pricing"))),
    refusal(ROTATED, "tariffs is reached via partner-gateway-eu"), refusal("Rotated the key for the gateway", **ADDRESS), refusal("Rotated the partner key", **ADDRESS)],
    ids=["longer gateway", "other prefix", "only in the path", "longer service", "service without a separator", "longer service in a config", "longer service in the dependencies",
         "longer gateway in the dependencies", "longer gateway in a log", "only the word gateway", "only the word partner"])
def test_a_similar_name_is_another_service_or_gateway(case: Any, files: dict[str, Any]) -> None:  # noqa: F811
    suspects(case(**files))


@pytest.mark.parametrize("files", [
    refusal(services={"partner-gateway": {"base_url": "https://partner-gateway/v2"}}), refusal(services={"tariffs": {"owner": "partner-gateway"}}),
    refusal(ROTATED, "partner-gateway is healthy", by="partner-gateway"), refusal(ROTATED, "checked tariffs and partner-gateway"), refusal(services={"geocoder": {"base_url": "https://partner-gateway/v2"}})],
    ids=["its own address", "not an address", "its health", "named together", "route of another service"])
def test_a_record_of_the_gateway_without_a_route_connects_nothing(case: Any, files: dict[str, Any]) -> None:  # noqa: F811
    suspects(case(**files))


MOVED = {**change("MOVE", 8, "tariffs.base_url", "https://partner-gateway/v2", "https://tariffs.example/v2")}


@pytest.mark.parametrize("files", [
    refusal(ROTATED, "tariffs is no longer routed through partner-gateway", **ADDRESS), refusal(ROTATED, "tariffs no longer goes through the partner gateway", **ROUTE),
    refusal(ROTATED, "tariffs was disconnected from partner-gateway", **ADDRESS), refusal(ROTATED, "tariffs is reached via partner-gateway", "calls to tariffs now bypass partner-gateway"),
    refusal(changes=(MOVED,), **ADDRESS), refusal(**edges(("tariffs", "partner-gateway", "removed"), ("partner-gateway", "pricing")))],
    ids=["log against address", "log against dependencies", "disconnected", "later log", "the address was changed", "dependency marked as removed"])
def test_a_removed_route_connects_nothing_whatever_else_is_on_record(case: Any, files: dict[str, Any]) -> None:  # noqa: F811
    suspects(case(**files))


def test_the_end_of_another_route_changes_nothing(case: Any) -> None:  # noqa: F811
    convicts(case(**refusal(ROTATED, "geocoder is no longer routed through partner-gateway", "tariffs no longer goes through old-gateway", **ADDRESS)))


@pytest.mark.parametrize("summary", ["Rotated the admin password for the partner gateway", "Rotated the partner gateway billing key", "Rotated the key for the partner gateway dashboard", "Rotated the key for the partner portal"])
def test_a_credential_for_something_else_at_the_gateway_does_not_connect(case: Any, summary: str) -> None:  # noqa: F811
    suspects(case(**refusal(summary, **ADDRESS)))


TWO = edges(("tariffs", "partner-gateway"), ("tariffs", "edge-gateway"), ("partner-gateway", "pricing"), ("edge-gateway", "pricing"))


@pytest.mark.parametrize(("files", "found"), [
    (refusal(**TWO), False), (refusal(ROTATED, "tariffs is reached via edge-gateway", **ADDRESS), False), (refusal(ROTATED, "tariffs is reached via partner-gateway or edge-gateway"), False),
    (refusal(message=f"{REFUSED} via partner-gateway", **TWO), True), (refusal(message=f"{REFUSED} via edge-gateway", **TWO), False),
    (refusal(services={"tariffs": {"base_url": "https://partner-gateway/v2"}, "geocoder": {"base_url": "https://edge-gateway/v1"}}), True),
    (refusal("Rotated the key for the edge gateway", services={"tariffs": {"base_url": "https://partner-gateway/v2"}, "geocoder": {"base_url": "https://edge-gateway/v1"}}), False)],
    ids=["two routes", "two routes in two records", "two routes in one record", "the error names this one", "the error names the other", "one gateway each, the right key", "one gateway each, the other key"])
def test_with_several_gateways_the_records_have_to_say_which(case: Any, files: dict[str, Any], found: bool) -> None:  # noqa: F811
    (convicts if found else suspects)(case(**files))


@pytest.mark.parametrize("message", ["HTTP 503 Service Unavailable from tariffs", "could not connect to tariffs: Connection timed out", "403 Forbidden: caller may not read bucket rates",
                                     "401 Unauthorized calling tariffs: key billing-key-7 was rejected"], ids=["outage", "timeout", "another refusal", "another key"])
def test_the_route_alone_explains_no_failure(case: Any, message: str) -> None:  # noqa: F811
    clears_or_silent(case(**refusal(message=message, **ADDRESS)))
