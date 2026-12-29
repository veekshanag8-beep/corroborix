"""The same thing, or only a similar name? Whole names, whole purposes, and which table an index belongs to.

Written before the rules they test. All evidence is SIMULATED and none of it is taken from an evaluation set.
"""

from __future__ import annotations

from typing import Any

import pytest
from test_episode_attribution import case, change, crash, log  # noqa: F401
from test_false_attribution import TYPE_ERROR, clears, convicts, judge, typed


def denied(bucket: str) -> str:
    return f"permission denied for bucket {bucket}"


@pytest.mark.parametrize(("message", "summary", "kind"), [
    (denied("img-north"), "Revoke read on bucket img-north", "iam"), ('relation "mart.sales_day" does not exist', "Drop table mart.sales_day", "ddl"),
    ('relation "stg_mart.sales" does not exist', "Drop schema stg_mart", "ddl"), ("column net_kg not found in input", "Drop column loads.net_kg", "schema")])
def test_the_same_whole_name_connects(case: Any, message: str, summary: str, kind: str) -> None:  # noqa: F811
    convicts(case(**crash(message, typed(summary, kind))))


@pytest.mark.parametrize(("message", "summary", "kind"), [
    (denied("img-north"), "Revoke read on bucket img-south", "iam"), (denied("img-north"), "Revoke read on bucket img", "iam"), (denied("north-img"), "Revoke read on bucket south-img", "iam"),
    ('relation "stg_mart.sales" does not exist', "Drop table stg_mart.costs", "ddl"), ('relation "sales" does not exist', "Drop table sales-2025", "ddl"),
    ("table mart.sales not found", "Drop table archive.sales", "ddl")])
def test_a_shared_part_of_two_names_does_not_connect(case: Any, message: str, summary: str, kind: str) -> None:  # noqa: F811
    clears(case(**crash(message, typed(summary, kind))))


LOGIN = "login to supplier inbox failed: authentication failed"
REFUSED = "401 Unauthorized calling routing"


@pytest.mark.parametrize(("message", "summary"), [
    (LOGIN, "Rotated the password for the supplier inbox"), (LOGIN, "Rotated the IMAP password of the supplier inbox"), (LOGIN, "Renewed supplier inbox password"), (REFUSED, "Rotated the routing API key"),
    ("401 Unauthorized from fuel_prices", "Rotated the token for fuel prices")])
def test_the_whole_purpose_of_a_credential_connects(case: Any, message: str, summary: str) -> None:  # noqa: F811
    convicts(case(**crash(message, typed(summary, "secret"))))


@pytest.mark.parametrize(("message", "summary"), [
    (LOGIN, "Rotated the password for the customer inbox"), (LOGIN, "Rotated the password for the supplier portal"), ("IMAP " + LOGIN, "Rotated the IMAP password for the customer inbox"),
    ("inbox scan for supplier 7 failed: 401 Unauthorized", "Rotated the supplier inbox password"), ("401 Unauthorized from routing-beta", "Rotated the routing API key"),
    (REFUSED, "Rotated the test routing key")])
def test_a_part_of_the_purpose_of_a_credential_does_not_connect(case: Any, message: str, summary: str) -> None:  # noqa: F811
    clears(case(**crash(message, typed(summary, "secret"))))


GATEWAY = typed("Rotated the key for the partner gateway", "secret")


@pytest.mark.parametrize(("files", "found"), [
    ({}, False), ({"config": {"routing": {"endpoint": "https://partner-gateway/routes"}}}, True), ({"said": "routing is reached via partner-gateway"}, True),
    ({"dependencies": {"edges": [{"from": "routing", "to": "partner-gateway"}, {"from": "partner-gateway", "to": "pricing"}]}}, True),
    ({"dependencies": {"edges": [{"from": "geocoder", "to": "partner-gateway"}, {"from": "partner-gateway", "to": "pricing"}]}}, False),
    ({"said": "geocoder is reached via partner-gateway"}, False), ({"said": "routing is no longer reached via partner-gateway"}, False), ({"said": "checked routing and partner-gateway"}, False),
    ({"said": "routing is reached via partner-gateway-old"}, False)],
    ids=["nothing", "address", "log", "dependencies", "another dependency", "another service", "not any more", "only named together", "another gateway"])
def test_a_gateway_key_connects_only_if_a_record_shows_the_way(case: Any, files: dict[str, Any], found: bool) -> None:  # noqa: F811
    evidence = crash(REFUSED, GATEWAY)
    if said := files.pop("said", ""):
        evidence["logs"].append(log(4, "INFO", said))
    package = case(**evidence, **files)
    (convicts if found else clears)(package)


@pytest.mark.parametrize(("summary", "found"), [
    ("Delete the picture of the build_label result", False), ("Replace the build_label diagram", False), ("Paste build_label output into the slides", False), ("Film a demo video of build_label", False),
    ("Return an image from build_label", True), ("Change the result of build_label", True), ("Draw the barcode in build_label", True), ("Speed up build_label and replace its diagram", True)])
def test_a_picture_of_a_function_is_not_the_function(case: Any, summary: str, found: bool) -> None:  # noqa: F811
    (convicts if found else clears)(case(**crash(TYPE_ERROR, typed(summary))))


SCAN = "slow query: Seq Scan on visits took 9000 ms"


def lost(summary: str = "", parameter: str = "db.index", **more: Any) -> dict[str, Any]:
    return {**change("SET", 18, parameter, "on", "off"), **({"summary": summary} if summary else {}), **more}


def tables(**found: tuple[list[str], dict[str, list[str]]]) -> dict[str, Any]:
    return {"tables": [{"name": name, "columns": [{"name": column, "type": "text"} for column in columns], "indexes": [{"name": key, "columns": on} for key, on in indexes.items()]}
                       for name, (columns, indexes) in found.items()]}


@pytest.mark.parametrize(("message", "changed", "files"), [
    (SCAN, lost("Drop index on visits"), {}), (SCAN, lost("Drop index idx_day on table visits (day_no)"), {}), (SCAN, lost(table="visits"), {}),
    ("slow query: full table scan on visits, filter day_no = 4, took 9000 ms", lost("Drop index on day_no"), {}),
    (SCAN, lost("Drop index idx_day"), {"schema": tables(visits=(["day_no"], {"idx_day": ["day_no"]}))}), (SCAN, lost("Drop index on day_no"), {"schema": tables(visits=(["day_no"], {}), staff=(["name"], {}))}),
    (SCAN, typed("Drop index idx_day", "ddl"), {"said": "Index Scan using idx_day on visits took 8 ms"}), ("slow query: missing index", lost(), {})],
    ids=["said", "said with columns", "field", "column in the slow query", "schema has the index", "schema has the column", "earlier query plan", "no table named at all"])
def test_an_index_known_to_belong_to_the_slow_table_is_the_cause(case: Any, message: str, changed: dict[str, Any], files: dict[str, Any]) -> None:  # noqa: F811
    evidence = crash(message, changed)
    if said := files.get("said"):
        evidence["logs"].append(log(4, "INFO", said))
    convicts(case(**evidence, **{key: value for key, value in files.items() if key != "said"}))


@pytest.mark.parametrize(("changed", "files", "said"), [
    (lost("Drop index on staff"), {}, "It was about staff"), (lost(table="visits_old"), {}, "It was about visits_old"), (lost(parameter="staff.index"), {}, "which table"), (lost(parameter="visits.index"), {}, "which table"),
    (lost(), {}, "which table"), (lost("Drop index idx_day"), {"schema": tables(visits=([], {}), staff=(["day_no"], {"idx_day": ["day_no"]}))}, "It was about staff"),
    (lost("Drop index on day_no"), {"schema": tables(visits=(["day_no"], {}), staff=(["day_no"], {}))}, "More than one table"), (lost("Drop index on day_no"), {}, "It was about day_no")],
    ids=["another table", "similar table", "setting names another", "setting names the same", "nothing said", "schema says another", "two tables have it", "unknown column"])
def test_an_index_of_another_or_an_unknown_table_leaves_a_suspect(case: Any, changed: dict[str, Any], files: dict[str, Any], said: str) -> None:  # noqa: F811
    package = case(**crash(SCAN, changed), **files)
    clears(package)
    assert judge(package)[0] == "SUSPECTED" and said in str(package["findings"][0]["cause_checks"])
