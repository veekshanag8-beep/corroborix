"""Held-out set: written after the final engine freeze, scored once, never used to change the engine.

If the engine is ever changed because of a scenario here, move that scenario out and replace it.
"""

from __future__ import annotations

from .builder import Bundle, Label, World
from .development import Scenario

SCENARIOS: dict[str, Scenario] = {}


def scenario(function: Scenario) -> Scenario:
    SCENARIOS[function.__name__] = function
    return function


@scenario
def spot_quota_cut(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().lines("jobs.log", [f"{w.at(4)} INFO {a}: job completed successfully in 11 min", f"{w.at(44)} ERROR {a}: job aborted, CPU throttled at 100% for 600 s"]).json(
        "metrics.json", {"series": [w.series("cpu_utilization_percent", a, [48, 51, 50, 49, 99, 100, 100], step=8)]}).json(
        "changes.json", {"changes": [w.change("TF-12", a, 29, "Reduce CPU request", change_type="infra", parameter="resources.cpu", old_value=8, new_value=2), w.decoy(b)]}).json(
        "alert.json", w.signal("job_aborted", a, 45)), Label("CONFIRMED_INCIDENT", "infrastructure_config", "TF-12", a)


@scenario
def cron_moved_before_upstream(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().lines("scheduler.log", [f"{w.at(1)} INFO {b}: run completed successfully", f"{w.at(50)} ERROR {b}: upstream partition for today not found, {a} has not finished"]).json(
        "changes.json", [w.change("CHG-601", b, 35, "Start earlier", change_type="schedule", parameter="schedule.cron", old_value="0 7 * * *", new_value="0 5 * * *")]).json(
        "dependencies.json", {"edges": [{"from": a, "to": b}]}).json("alert.json", w.signal("run_failed", b, 51)), Label("CONFIRMED_INCIDENT", "data_pipeline", "CHG-601", b)


@scenario
def wrong_topic_name(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().lines("app.log", [f"{w.at(2)} INFO {a}: published 300 events successfully", f"{w.at(23)} ERROR {a}: UnknownTopicOrPartition: topic scans-v3 does not exist"]).json(
        "config_changes.json", {"changes": [w.change("CFG-31", a, 20, "Move to new topic", change_type="config", parameter="kafka.topic", old_value="scans-v2", new_value="scans-v3"), w.decoy(b, 21)]}).json(
        "alert.json", w.signal("publish_errors", a, 24)), Label("CONFIRMED_INCIDENT", "infrastructure_config", "CFG-31", a)


@scenario
def service_account_disabled(w: World) -> tuple[Bundle, Label]:
    a, b, c, *_ = w.names
    return Bundle().lines("worker.log", [f"{w.at(3)} INFO {a}: upload finished successfully", f"{w.at(37)} ERROR {a}: 401 Unauthorized: service account is disabled"]).json("audit.json", {"changes": [
        w.change("AUD-5", a, 33, "Disable unused service account", change_type="iam", parameter="service_account.enabled", old_value=True, new_value=False),
        w.change("AUD-6", c, 34, "Release 1.1", change_type="deployment")]}).json("dependencies.json", {"edges": [{"from": a, "to": b}]}).json("alert.json", w.signal("upload_failed", a, 38)), \
        Label("CONFIRMED_INCIDENT", "auth_connectivity", "AUD-5", a)


@scenario
def column_dropped_two_hops_up(w: World) -> tuple[Bundle, Label]:
    a, b, c, *_ = w.names
    return Bundle().lines("pipeline.log", [f"{w.at(5)} INFO {b}: transform completed successfully", f"{w.at(6)} INFO {c}: report completed successfully",
                                           f"{w.at(40)} ERROR {b}: column 'dest_postcode' not found in input", f"{w.at(44)} ERROR {c}: upstream {b} failed, no data to report"]).json(
        "schema_history.json", {"changes": [w.change("SCH-9", a, 34, "Remove dest_postcode from export", change_type="schema")]}).json(
        "lineage.json", {"edges": [{"from": a, "to": b}, {"from": b, "to": c}]}).json("alert.json", w.signal("report_missing", c, 45)), \
        Label("CONFIRMED_INCIDENT", "schema_contract", "SCH-9", b, impact=(c,))


@scenario
def bad_release_regex(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().json("runs.json", {"runs": [w.run("70", a, 2, "SUCCESS"), w.run("71", a, 32, "FAILED", 1, error_message="Unhandled exception IndexError: list index out of range in parse_label")]}).json(
        "deployments.json", {"deployments": [w.change("BUILD-440", a, 28, "Deploy build 440 with new label parser", change_type="deployment"), w.change("BUILD-441", b, 30, "Deploy build 441", change_type="deployment")]}).json(
        "alert.json", w.signal("run_failed", a, 34)), Label("CONFIRMED_INCIDENT", "application_defect", "BUILD-440", a)


@scenario
def partner_down(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().lines("client.log", [f"{w.at(1)} INFO {a}: fetched rates successfully", f"{w.at(25)} ERROR {a}: HTTP 503 Service Unavailable from partner api",
                                         f"{w.at(27)} ERROR {a}: partner status page reports major outage"]).json("changes.json", {"changes": [w.decoy(b, 22)]}).json(
        "alert.json", w.signal("fetch_failed", a, 28)), Label("CONFIRMED_INCIDENT", "api_dependency", "", a)


@scenario
def null_burst_from_source(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().json("quality.json", {"data_quality": [{"check_name": "not_null_weight", "table": a, "status": "failed", "checked_at": w.at(40), "message": "38% null values in weight, allowed 1%"}]}).json(
        "metrics.json", {"series": [w.series("null_weight_percent", a, [0.4, 0.5, 0.4, 0.5, 38, 38], step=8)]}).json("changes.json", {"changes": []}).json(
        "alert.json", w.signal("quality_failed", a, 41)), Label("CONFIRMED_INCIDENT", "data_quality", "source", a)


@scenario
def query_syntax_after_edit(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().lines("warehouse.log", [f"{w.at(2)} INFO {a}: query completed successfully", f"{w.at(36)} ERROR {a}: syntax error at or near \"GROUPBY\""]).json("commits.json", {"commits": [
        {"sha": "ab12cd3", "date": w.at(31), "message": f"{a}: GROUPBY lane instead of depot", "files": ["lane_cost.sql"]}, {"sha": "ff00aa1", "date": w.at(33), "message": f"{b}: update readme", "files": ["README.md"]}]}).json(
        "alert.json", w.signal("query_failed", a, 37)), Label("CONFIRMED_INCIDENT", "sql_transformation", "ab12cd3", a)


@scenario
def traffic_doubles_pool(w: World) -> tuple[Bundle, Label]:
    a, *_ = w.names
    return Bundle().lines("api.log", [f"{w.at(45)} ERROR {a}: connection pool exhausted, 40 of 40 in use"]).json("metrics.json", {"series": [
        w.series("requests_per_second", a, [100, 105, 98, 102, 240, 260, 255], step=8), w.series("db_connections_active", a, [17, 18, 17, 17, 40, 40, 40], step=8)]}).json(
        "changes.json", {"changes": []}).json("alert.json", w.signal("errors_high", a, 46)), Label("CONFIRMED_INCIDENT", "infrastructure_config", "requests_per_second", a)


@scenario
def pool_exhausted_despite_raise(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().lines("api.log", [f"{w.at(3)} INFO {a}: healthy", f"{w.at(39)} ERROR {a}: could not obtain connection from pool, 60 of 60 in use"]).json("changes.json", {"changes": [
        w.change("CHG-8", a, 30, "Give the pool more room", change_type="config", parameter="db.pool_size", old_value=30, new_value=60), w.decoy(b)]}).json(
        "alert.json", w.signal("errors_high", a, 40)), Label("CONFIRMED_INCIDENT", "infrastructure_config", None, a, abstain=True)


@scenario
def unexplained_crash_other_team_change(w: World) -> tuple[Bundle, Label]:
    a, b, c, *_ = w.names
    return Bundle().lines("app.log", [f"{w.at(2)} INFO {a}: completed successfully", f"{w.at(41)} ERROR {a}: Segmentation fault (core dumped)"]).json("changes.json", {"changes": [
        w.change("REL-1", b, 39, "Release 5.0", change_type="deployment"), w.change("REL-2", c, 40, "Release 6.0", change_type="deployment")]}).json(
        "dependencies.json", {"edges": [{"from": a, "to": b}]}).json("alert.json", w.signal("job_failed", a, 42)), Label("CONFIRMED_INCIDENT", None, None, a, abstain=True)


@scenario
def two_deploys_same_minute(w: World) -> tuple[Bundle, Label]:
    a, *_ = w.names
    return Bundle().lines("app.log", [f"{w.at(2)} INFO {a}: completed successfully", f"{w.at(30)} ERROR {a}: KeyError: 'lane'"]).json("changes.json", {"changes": [
        w.change("DEP-A", a, 26, "Deploy pricing module 2.1", change_type="deployment"), w.change("DEP-B", a, 26, "Deploy routing module 3.4", change_type="deployment")]}).json(
        "alert.json", w.signal("job_failed", a, 31)), Label("CONFIRMED_INCIDENT", "application_defect", None, a, abstain=True)


@scenario
def two_incidents_unrelated(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().json("alert.json", {"alerts": [w.signal("load_failed", a, 36)["alert"], w.signal("sync_failed", b, 38)["alert"]]}).lines("events.log", [
        f"{w.at(1)} INFO {a}: completed successfully", f"{w.at(1)} INFO {b}: completed successfully",
        f"{w.at(35)} ERROR {a}: permission denied for schema finance", f"{w.at(37)} ERROR {b}: HTTP 429 Too Many Requests"]).json("changes.json", {"changes": [
            w.change("GR-1", a, 32, "Revoke usage on schema finance", change_type="grant"),
            w.change("CF-2", b, 33, "More parallel calls", change_type="config", parameter="http.concurrency", old_value=2, new_value=30)]}), \
        Label("CONFIRMED_INCIDENT", None, "", a, incidents=2)


@scenario
def load_test_window(w: World) -> tuple[Bundle, Label]:
    a, *_ = w.names
    return Bundle().json("alert.json", w.signal("requests_per_second", a, 30)).json("metrics.json", {"series": [w.series("requests_per_second", a, [50, 51, 49, 50, 400, 410, 400], step=6)]}).lines(
        "app.log", [f"{w.at(23)} INFO {a}: scheduled load test started", f"{w.at(31)} INFO {a}: all requests served, 0 errors"]), Label("FALSE_ALARM")


@scenario
def metric_back_to_normal(w: World) -> tuple[Bundle, Label]:
    a, *_ = w.names
    return Bundle().json("alert.json", w.signal("latency_ms", a, 21, value=420, threshold=400)).json("metrics.json", {"series": [
        w.series("latency_ms", a, [180, 190, 185, 420, 186, 184, 188, 187], step=6)]}).json("runs.json", {"runs": [w.run("1", a, 15, "SUCCESS"), w.run("2", a, 30, "SUCCESS")]}), Label("FALSE_ALARM")


@scenario
def monitoring_agent_gap(w: World) -> tuple[Bundle, Label]:
    a, *_ = w.names
    return Bundle().json("alert.json", w.signal("no_data", a, 30)).json("logs.json", {"logs": []}).json("changes.json", {"changes": []}), Label("INSUFFICIENT_EVIDENCE")


@scenario
def only_tickets(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().json("alert.json", w.signal("numbers_off", a, 30)).json("tickets.json", [{"id": "T-9", "comment": f"I think {b} is broken again, someone restart it."}]), Label("INSUFFICIENT_EVIDENCE")


@scenario
def storage_volume_shrunk(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().lines("db.log", [f"{w.at(3)} INFO {a}: checkpoint completed successfully", f"{w.at(48)} ERROR {a}: write failed: No space left on device"]).json("changes.json", {"changes": [
        w.change("VOL-3", a, 38, "Shrink data volume", change_type="infra", parameter="disk.size_gb", old_value=500, new_value=50), w.decoy(b)]}).json("metrics.json", {"series": [
            w.series("disk_used_gb", a, [44, 45, 46, 47, 50, 50], step=9)]}).json("alert.json", w.signal("writes_failing", a, 49)), Label("CONFIRMED_INCIDENT", "infrastructure_config", "VOL-3", a)


@scenario
def dns_change_breaks_client(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().lines("client.log", [f"{w.at(2)} INFO {a}: sync succeeded", f"{w.at(29)} ERROR {a}: could not resolve host db-new.internal: Name or service not known"]).json("changes.json", {"changes": [
        w.change("NET-6", a, 27, "Point to new database host", change_type="config", parameter="db.host", old_value="db-old.internal", new_value="db-new.internal"), w.decoy(b)]}).json(
        "alert.json", w.signal("sync_failed", a, 30)), Label("CONFIRMED_INCIDENT", "auth_connectivity", "NET-6", a)
