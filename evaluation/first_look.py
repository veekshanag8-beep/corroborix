"""First-look set: written in one sitting and scored once before the engine was changed for it.

Messages imitate the wording of real tools. ``RESULTS.md`` records the first score and
every later score separately, because after the first run this is no longer unseen data.

On 29 December 2026 more evidence was added to ``pubsub_backlog`` and ``currency_feed_values``, because the approved
evidence rules ask for a record that the original evidence did not hold. Both are easier than before, so a score from before
that date cannot be compared with a later one. Labels, thresholds and the gate did not change. See docs/EVALUATION.md.
"""

from __future__ import annotations

from .builder import Bundle, Label, World
from .development import Scenario

SCENARIOS: dict[str, Scenario] = {}


def scenario(function: Scenario) -> Scenario:
    SCENARIOS[function.__name__] = function
    return function


@scenario
def airflow_sensor_timeout(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().json("incident.json", {
        "incident_id": "I-1", "title": f"{b} DAG failed", "service": b, "triggered_at": w.at(60), "severity": "P2",
        "logs": [w.log(58, "ERROR", b, f"airflow.exceptions.AirflowSensorTimeout: Sensor has timed out; run duration of 3600 seconds. Waiting for partition from {a}"),
                 w.log(20, "ERROR", a, "psycopg2.errors.InsufficientPrivilege: permission denied for table raw_events")],
        "deployments": [w.change("D-5", a, 12, "REVOKE SELECT ON raw_events", change_type="database_grant")],
        "job_runs": [w.run("x1", a, -60, "success"), w.run("x2", a, 19, "failed"), w.run("y1", b, -30, "success"), w.run("y2", b, 0, "failed", 60)],
        "dependencies": [{"service": b, "depends_on": [a]}]}), Label("CONFIRMED_INCIDENT", "auth_connectivity", "D-5", a, impact=(b,))


@scenario
def spark_shuffle_oom(w: World) -> tuple[Bundle, Label]:
    a, *_ = w.names
    log = [f"{w.at(1)[:-1].replace('T', ' ')},120 INFO [{a}] Job 12 finished: success", f"{w.at(40)[:-1].replace('T', ' ')},431 ERROR [{a}] ExecutorLostFailure (executor 7 exited caused by one of the running tasks) "
           "Reason: Container killed by YARN for exceeding memory limits. 5.6 GB of 5.5 GB physical memory used."]
    return Bundle().lines("spark-driver.log", log).json("alerts.json", [{"alertname": "SparkJobFailed", "job": a, "startsAt": w.at(42)}]).json(
        "config_changes.json", [{"id": "tf-331", "service": a, "changed_at": w.at(30), "key": "spark.executor.memory", "before": "10g", "after": "5g", "author": "x@y.com"}]), \
        Label("CONFIRMED_INCIDENT", "infrastructure_config", "tf-331", a)


@scenario
def dbt_unique_test(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().lines("dbt.log", [
        f"{w.at(1)} INFO {a}: PASS unique_order_id", f"{w.at(50)} ERROR {a}: Failure in test unique_order_id: Got 4812 results, configured to fail if != 0. Duplicate keys found in order_id"]).json(
        "git_log.json", {"commits": [{"sha": "c0ffee1", "date": w.at(33), "message": f"{a}: drop dedup step on order_id to speed up the model", "files": ["models/orders.sql"]},
                                     {"sha": "beef002", "date": w.at(10), "message": "docs: fix typo in readme"}]}).json(
        "alert.json", w.signal("dbt_test_failure", a, 51)), Label("CONFIRMED_INCIDENT", "data_quality", "c0ffee1", a)


@scenario
def snowflake_missing_column(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().lines("events.log", [f"{w.at(44)} level=error service={b} msg=\"SQL compilation error: invalid identifier 'CARRIER_SCAC'\""]).json(
        "changes.json", [w.change("PR-882", a, 25, "Drop unused column carrier_scac from dim_carrier", change_type="migration")]).json(
        "service_map.json", {"nodes": [a, b], "edges": [{"source": a, "target": b}]}).json("runs.json", [
            w.run("1", b, 5, "succeeded"), w.run("2", b, 43, "failed")]).json("signal.json", {"name": "refresh_failed", "service": b, "time": w.at(45)}), \
        Label("CONFIRMED_INCIDENT", "sql_transformation", "PR-882", b)


@scenario
def pubsub_backlog(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().json("monitoring/metrics.json", {"timeSeries": [
        w.series("num_undelivered_messages", a, [120, 110, 130, 125, 9000, 26000, 51000], step=10), w.series("worker_count", a, [20, 20, 20, 20, 2, 2, 2], step=10),
        # What the same monitoring records about the queue. It adds up: what arrived less what was processed is what the queue grew by.
        w.series("messages_received_per_minute", a, [2600, 1950, 2780, 2300, 2029, 1954, 2754], step=10), w.series("messages_processed_per_minute", a, [2600, 1951, 2778, 2300, 254, 254, 254], step=10)]}).json(
        "alert.json", w.signal("num_undelivered_messages", a, 60)).json("changes.json", {"changes": [w.change(
            "CHG-5", a, 35, "Cost saving", change_type="autoscaling", parameter="max_workers", old_value=20, new_value=2)]}), \
        Label("CONFIRMED_INCIDENT", "data_pipeline", "CHG-5", a)


@scenario
def tls_rotation(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().lines("app.log", [f"{w.at(2)} INFO {a} - sync finished: success", f"{w.at(41)} ERROR {a} - requests.exceptions.HTTPError: 401 Client Error: Unauthorized for url: https://api.partner.example/v2/rates"]).json(
        "audit_log.json", [{"id": "sec-19", "resource": a, "time": w.at(38), "action": "secret_rotation", "summary": "Rotated partner API key; new version 7 in vault"}]).json(
        "alert.json", w.signal("sync_failed", a, 42)), Label("CONFIRMED_INCIDENT", "auth_connectivity", "sec-19", a)


@scenario
def statement_timeout(w: World) -> tuple[Bundle, Label]:
    a, *_ = w.names
    return Bundle().lines("db.log", [f"{w.at(31)} ERROR {a} canceling statement due to statement timeout: timed out after 30s"]).json(
        "job_history.json", {"runs": [w.run("1", a, 0, "SUCCESS", 2, duration_s=110), w.run("2", a, 30, "FAILED", 1, duration_s=30)]}).json(
        "config_history.json", {"changes": [{"change_id": "cfg-8", "component": a, "timestamp": w.at(20), "setting": "statement_timeout", "old": "300s", "new": "30s"}]}).json(
        "alert.json", w.signal("job_failed", a, 32)), Label("CONFIRMED_INCIDENT", "infrastructure_config", "cfg-8", a)


@scenario
def currency_feed_values(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().json("incident.json", {"alert": w.signal("dq_failure", b, 50)["alert"], "logs": [
        w.log(48, "ERROR", b, "Expectation failed: values in column fx_rate must be between 0.001 and 1000; 312 rows out of range")],
        # The change log says whom and which time it covers, and the lineage names what the service feeds. No internal service feeds it.
        "changes": {"services": [b], "from": w.at(-720), "to": w.at(50), "changes": []}, "lineage": {"edges": [{"from": b, "to": w.names[2]}]}, "past_incidents": [{"id": "OLD-1", "summary": "Vendor sent rates multiplied by 10000", "resolution": "Vendor resent file"}],
        "data_quality": [{"check_name": "range_fx_rate", "table": b, "status": "failed", "checked_at": w.at(48)}]}), \
        Label("CONFIRMED_INCIDENT", "data_quality", "source", b)


@scenario
def python_import_error(w: World) -> tuple[Bundle, Label]:
    a, *_ = w.names
    return Bundle().lines("stderr.log", [f"{w.at(1)} INFO {a}: completed successfully", f"{w.at(26)} ERROR {a}: Traceback (most recent call last):", "  File \"/app/main.py\", line 3, in <module>",
                                         "ImportError: cannot import name 'soft_unicode' from 'markupsafe'"]).json("releases.json", [
        {"release_id": "img-20270304", "service": a, "released_at": w.at(20), "summary": "Rebuild image; markupsafe 2.0.1 -> 2.1.1"}]).json(
        "alert.json", w.signal("crashloop", a, 27)), Label("CONFIRMED_INCIDENT", "application_defect", "img-20270304", a)


@scenario
def bigquery_quota_growth(w: World) -> tuple[Bundle, Label]:
    a, *_ = w.names
    return Bundle().lines("jobs.jsonl", [w.log(40, "ERROR", a, "Quota exceeded: Your project exceeded quota for concurrent queries. For more information, see https://cloud.google.com/bigquery")]).json(
        "metrics.json", {"series": [w.series("jobs_in_flight", a, [40, 42, 38, 41, 99, 100, 100], step=8)]}).json("changes.json", {"changes": []}).json(
        "alert.json", w.signal("query_errors", a, 42)), Label("CONFIRMED_INCIDENT", "gcp_service", "jobs_in_flight", a)


@scenario
def firewall_rule(w: World) -> tuple[Bundle, Label]:
    a, b, c, *_ = w.names
    return Bundle().lines("logs.txt", [f"[{w.at(3)}] [INFO] {a}: heartbeat healthy", f"[{w.at(41)}] [ERROR] {a}: could not connect to server: Connection timed out (10.2.0.7:5432)"]).json(
        "network_changes.json", {"changes": [w.change("FW-4", a, 39, "Tightened egress firewall allow-list", change_type="firewall"), w.change("FW-3", c, 5, "Added health check rule", change_type="firewall")]}).json(
        "alert.json", w.signal("db_unreachable", a, 43)), Label("CONFIRMED_INCIDENT", "auth_connectivity", "FW-4", a)


@scenario
def planned_backfill(w: World) -> tuple[Bundle, Label]:
    a, *_ = w.names
    return Bundle().json("alert.json", w.signal("rows_written", a, 30)).json("metrics.json", {"series": [w.series("rows_written", a, [1000, 1010, 990, 1005, 9000, 9100, 9050], step=6)]}).json(
        "runs.json", {"runs": [w.run("bf-1", a, 24, "SUCCESS", 20)]}).json("calendar.json", {"events": [w.log(20, "INFO", a, "Planned backfill of February window started")]}), Label("FALSE_ALARM")


@scenario
def healthy_noise(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().json("alert.json", w.signal("consumer_lag", a, 30, value=40, threshold=1000)).json("metrics.json", {"series": [
        w.series("consumer_lag", a, [40, 42, 39, 41, 40, 43], step=6)]}).lines("app.log", [f"{w.at(29)} INFO {a}: processed batch, no errors"]), Label("FALSE_ALARM")


@scenario
def change_after_failure(w: World) -> tuple[Bundle, Label]:
    a, *_ = w.names
    return Bundle().json("alert.json", w.signal("job_failed", a, 20)).lines("app.log", [f"{w.at(18)} ERROR {a}: java.lang.IllegalStateException: route table empty"]).json(
        "deploys.json", {"deployments": [{"deployment_id": "rel-9", "service": a, "deployed_at": w.at(35), "summary": "Hotfix route table loader"}]}), \
        Label("CONFIRMED_INCIDENT", "application_defect", None, a, abstain=True)


@scenario
def unknown_failure_kind(w: World) -> tuple[Bundle, Label]:
    a, *_ = w.names
    return Bundle().json("alert.json", w.signal("robot_arm_stalled", a, 30)).lines("plc.log", [f"{w.at(28)} ERROR {a}: servo torque interlock engaged on lane 4"]), \
        Label("CONFIRMED_INCIDENT", "unknown", None, a, abstain=True)


@scenario
def tickets_blame_wrong_thing(w: World) -> tuple[Bundle, Label]:
    a, b, *_ = w.names
    return Bundle().json("alert.json", w.signal("load_failed", a, 33)).lines("app.log", [
        f"{w.at(1)} INFO {a}: load completed successfully", f"{w.at(30)} ERROR {a}: NoSuchBucket: The specified bucket landing-eu-2 does not exist"]).json("tickets.json", [
            {"id": "T-1", "comment": f"Pretty sure {b} broke this with its deploy, please roll back {b}."}]).json("changes.json", {"changes": [
                w.change("CHG-20", b, 25, "Deploy release 2.2", change_type="deployment"),
                w.change("CHG-21", a, 24, "Point to new landing zone", change_type="config", parameter="landing.bucket", old_value="landing-eu-1", new_value="landing-eu-2")]}), \
        Label("CONFIRMED_INCIDENT", "infrastructure_config", "CHG-21", a)
