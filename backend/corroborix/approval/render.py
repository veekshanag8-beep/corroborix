"""Human-readable form of an approval package."""

from __future__ import annotations

from typing import Any


def _cite(items: list[str] | None, limit: int = 5) -> str:
    if not items:
        return ""
    shown = ", ".join(f"`{item}`" for item in items[:limit])
    return f" ({shown}{f' and {len(items) - limit} more' if len(items) > limit else ''})"


def _clean(text: Any) -> str:
    """Evidence text is untrusted: keep it on one line and inert in Markdown."""

    out = str(text).replace("\n", " ").replace("\r", " ")
    for char in "\\`*_[]<>|#":
        out = out.replace(char, "\\" + char)
    return out


def render_markdown(package: dict[str, Any], decision: dict[str, Any] | None = None) -> str:
    lines: list[str] = []
    add = lines.append
    add(f"# Approval package: {_clean(package['case_id'])}, revision {package['revision']}\n")
    add(f"**Package:** {package['package_id']}  ")
    add(f"**Verdict:** {package['verdict'].replace('_', ' ').lower()}  ")
    first = package["findings"][0] if package["findings"] else None
    if first:
        sure = package["detection_confidence"]
        add(f"**Confidence that something is wrong:** {sure['grade']} ({sure['score']:.2f})  ")
        add(f"**Confidence in the cause:** {first['confidence']['grade']} ({first['confidence']['score']:.2f})  ")
        add(f"**Severity:** {first['severity']} ({_clean('; '.join(first['severity_reasons']))})  ")
        add(f"**Failure domain:** {_clean(first['failure_domain_title'])}  ")
    state = f"{decision['decision']} by {_clean(decision['reviewer'])} at {decision['decided_at']}: {_clean(decision['reason'])}" if decision else "PENDING"
    add(f"**Decision:** {state}\n")
    add(f"{_clean(package['summary'])}\n")
    if package.get("reviewer_question"):
        note = package["reviewer_question"]
        add("## Your question\n")
        add(f"> {_clean(note['question'])}\n")
        add(f"{_clean(note['answer'])}\n")
        for item in note["records"][:5]:
            add(f"- {_clean(item['text'])}{_cite(item['evidence'])}")
        add("")
    _signals(add, package)
    for number, finding in enumerate(package["findings"], 1):
        if len(package["findings"]) > 1:
            add(f"# Incident {number}: {_clean(finding['component'])}\n")
        add("## Causal chain\n")
        for index, link in enumerate(finding["causal_chain"], 1):
            when = f"{link['at']}: " if link["at"] else ""
            add(f"{index}. **{link['role'].capitalize()}.** {when}{_clean(link['statement'])}{_cite(link['evidence'])}")
        add("")
        if finding["cause_checks"]:
            add("## Is this really the cause?\n")
            add("| Check | Result | Why |\n|---|---|---|")
            for check in finding["cause_checks"]:
                add(f"| {check['name']} | {check['result']} | {_clean(check['explanation'])} |")
            add("")
        add("## Explanations compared\n")
        add("| | Explanation | Result | Why | For | Against |\n|---|---|---|---|---|---|")
        for row in finding["hypotheses"]:
            why = row["reason"] + (f" Missing: {'; '.join(row['missing'])}." if row["missing"] else "")
            add(f"| {row['id']} | {_clean(row['statement'])} | {row['status'].replace('_', ' ').lower()} | {_clean(why)} | "
                f"{_cite(row['supporting_evidence'], 2)} | {_cite(row['contradicting_evidence'], 2)} |")
        add("")
        add("## What is known\n")
        for title, key in (("Observed", "observed_facts"), ("Concluded", "inferences"), ("Taken for granted", "assumptions"), ("Not known", "unknowns")):
            if finding["knowledge"][key]:
                add(f"**{title}**\n")
                for row in finding["knowledge"][key]:
                    add(f"- {_clean(row['statement'])}{_cite(row['evidence'], 3)}")
                add("")
        if finding["competing_causes"]:
            add("## Causes that remain possible\n")
            for item in finding["competing_causes"]:
                add(f"- {_clean(item['change'])}{_cite(item['evidence'])}")
            add("")
        if finding["ruled_out"]:
            add("## Changes that do not explain this failure\n")
            for item in finding["ruled_out"][:6]:
                add(f"- {_clean(item['change'])}: {_clean(item['reason'])}{_cite(item['evidence'])}")
            add("")
        if finding["contradicting_evidence"]:
            add("## Evidence against this\n")
            for item in finding["contradicting_evidence"]:
                add(f"- {_clean(item['statement'])}{_cite(item['evidence'])}")
            add("")
        _recommendation(add, finding["recommendation"])
        if plan := finding.get("plan_validation"):
            add("## Check of the plan\n")
            add(f"Result: **{plan['result'].lower().replace('_', ' ')}**. {plan['rule']}\n")
            if plan["withdrawn"]:
                add(f"Withdrawn: {_clean(plan['withdrawn'])}\n")
            for row in plan["checks"]:
                add(f"- {row['result']}: {_clean(row['check'])}. {_clean(row['detail'])}{_cite(row['evidence'], 2)}")
            for text in plan["assumptions"]:
                add(f"- Assumed: {_clean(text)}")
            add("")
        add("## How the confidence was scored\n")
        add("| Criterion | Points | Reason |\n|---|---|---|")
        for row in finding["confidence"]["rubric"]:
            add(f"| {row['criterion']} | {row['earned']:.2f} of {row['possible']:.2f} | {_clean(row['reason'])} |")
        add(f"\n{finding['confidence']['note']}\n")
        add("## Evidence check\n")
        add(f"Result: **{finding['verification']['result'].lower()}**. {finding['verification']['rule']}\n")
        for row in finding["verification"]["checks"]:
            add(f"- {row['result']}: {row['check']}. {_clean(row['detail'])}{_cite(row['evidence'], 2)}")
        add("")
    if not package["findings"]:
        add("## Why\n")
        for reason in package["verdict_reasons"]:
            add(f"- {_clean(reason)}")
        add(f"\nEvidence:{_cite(package['verdict_evidence'])}\n" if package["verdict_evidence"] else "")
    tested = package["stability"]
    add("## What the answer depends on\n")
    if tested.get("tested"):
        add("Each origin was removed in turn and the diagnosis repeated.\n")
        add("| Without | Result | Detail |\n|---|---|---|")
        for item in tested["removals"]:
            add(f"| {_clean(item['origin'])} | {item['effect'].lower()} | {_clean(item['detail'])} |")
        add("")
    else:
        add(f"{tested.get('reason', 'Not tested.')}\n")
    if package["missing_evidence"]:
        add("## Missing evidence\n")
        lines.extend(f"- {_clean(item)}" for item in package["missing_evidence"])
        add("")
    unusable = [item for item in package["sources"] if item["status"] in ("missing", "unreadable", "unsupported", "empty")]
    if unusable:
        add("## Sources that could not be used\n")
        lines.extend(f"- `{_clean(item['locator'])}`: {item['status']}. {_clean(item['detail'])}" for item in unusable)
        add("")
    if package["untrusted_instructions"]:
        add("## Instructions found in the evidence\n")
        add("These records try to direct the reader. They were kept as data, not followed, and not used as support.\n")
        lines.extend(f"- {_clean(item['text'])}{_cite(item['evidence'])}" for item in package["untrusted_instructions"])
        add("")
    if package["precedents"]:
        add("## Similar past notes (context only)\n")
        lines.extend(f"- {_clean(item['text'])}{_cite(item['evidence'])}" for item in package["precedents"])
        add("")
    add("## Investigation steps\n")
    add(f"{package['investigation']['method']}\n")
    for step in package["investigation"]["steps"]:
        sent = f" ({_clean(step['provenance']['via'])})" if step["provenance"].get("requests") else ""
        add(f"{step['step']}. Read `{_clean(step['source'])}`{sent}. {_clean(step['question'])} {_clean(step['found'])} {_clean(step['effect'])}")
    used = package["investigation"]
    limit = f" of at most {used['read_limit_in_total']}" if used["read_limit_in_total"] else ""
    add(f"\n{used['stopped_because']} Reads: {used['reads_used']} in this round, {used['reads_in_total']}{limit} for the whole case."
        + (f" Requests sent to live services: {used['requests_sent']}." if used.get("requests_sent") else "")
        + (f" {len(used['evidence_kept'])} source(s) of earlier rounds were kept and not asked for again." if used.get("evidence_kept") else "") + "\n")
    _progress(add, package["investigation"])
    add("## Record\n")
    masked = ", ".join(f"{count} {name}" for name, count in sorted(package["masking"]["by_class"].items())) or "none found"
    add(f"- Masked values: {masked}")
    model = package["investigation"]["model_usage"]
    add(f"- Model used: {model.get('model') or 'none'} ({model.get('calls', 0)} calls, "
        f"{model.get('input_tokens', 0) + model.get('output_tokens', 0)} tokens)")
    add(f"- Package SHA-256: `{package['package_sha256']}`")
    add("- Nothing was executed. Corroborix has no means of changing the investigated system.")
    return "\n".join(lines) + "\n"


def _progress(add: Any, trace: dict[str, Any]) -> None:
    """How the hypotheses changed, what stays open, and what the order of events does not show."""

    if trace["hypotheses"]:
        add("### How the explanations changed\n")
        several = len({entry["finding"] for entry in trace["hypotheses"]}) > 1
        for entry in trace["hypotheses"][:12]:
            path = ", then ".join(f"{item['status'].lower().replace('_', ' ')} (step {item['step']})" for item in entry["history"])
            about = f"For {_clean(entry['finding'])}: " if several else ""
            add(f"- {about}{_clean(entry['statement'])} {path[:1].upper()}{path[1:]}.")
        add("")
    stop = trace["stop"]
    if stop["open_questions"]:
        add("### Still open\n")
        for text in stop["open_questions"]:
            add(f"- {_clean(text)}")
        add("")
    if stop["not_read"]:
        shown = ", ".join(f"`{_clean(name)}`" for name in stop["not_read"][:20])
        add(f"Not read ({len(stop['not_read'])}): {shown}{', ...' if len(stop['not_read']) > 20 else ''}\n")
    order = trace["timeline_review"]
    doubts = [f"{row['source']} recorded nothing for {row['minutes']:g} min from {row['from']}." for row in order["gaps"]] + [
        f"{row['what']} is stamped {row['from']} by one source and {row['to']} by another." for row in order["conflicts"]]
    unsure = sum(1 for row in order["events"] if row["order"] == "UNCERTAIN")
    if unsure:
        doubts.append(f"{unsure} event(s) follow another so closely, by another clock, that their order is not known.")
    if doubts:
        add("### Doubts about the times\n")
        for text in doubts:
            add(f"- {_clean(text)}")
        add("")
    if trace["known_limitations"]:
        add("### Known limitations\n")
        for text in trace["known_limitations"]:
            add(f"- {_clean(text)}")
        add("")


def _signals(add: Any, package: dict[str, Any]) -> None:
    if package["anomalies"]:
        add("## Abnormal signals, earliest first\n")
        add("| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |\n|---|---|---|---|---|---|---|---|")
        for row in package["anomalies"][:12]:
            add(f"| {row['first_deviation'] or 'unknown'}{' (first)' if row['earliest'] else ''} | {_clean(row['component'] or '')} | {_clean(row['signal'])} | {row['class']} | "
                f"{row['observed']} | {row['baseline']} | {row['threshold']} | {row['persistence'].lower()} |")
        add("")
    traces = package["traces"]
    if traces["spans"]:
        add("## Where the time goes\n")
        add(f"From {traces['spans']} spans in {traces['traces']} traces. {traces['method']}\n")
        for row in traces["own_time"][:6]:
            add(f"- {_clean(row['service'])}, {_clean(row['operation'])}: normally {row['normal_ms']} ms, now {row['now_ms']} ms"
                f"{', **abnormal**' if row['abnormal'] else ''}{_cite(row['evidence'], 2)}")
        if traces["critical_path"]:
            add("\nSlowest recent trace: " + " > ".join(f"{_clean(step['calls'] or step['service'])} ({step['duration_ms']} ms)" for step in traces["critical_path"]))
        for row in traces["problems"]:
            add(f"- Incomplete: {row['count']} {_clean(row['statement'])}{_cite(row['evidence'], 2)}")
        add("")


def _recommendation(add: Any, item: dict[str, Any]) -> None:
    add("## Recommendation\n")
    if item["kind"] == "READ_ONLY_CHECKS":
        add(f"No change is recommended. {_clean(item['reason'])}\n")
        for index, check in enumerate(item["checks"], 1):
            add(f"{index}. {_clean(check)}")
        add("")
    else:
        action = item["action"]
        add(f"**{_clean(action['summary'])}**{_cite(action['evidence'])}\n")
        if action["parameter"]:
            add(f"- Setting: {_clean(action['parameter'])} on {_clean(action['component'])}")
        if action["current_value"] is not None:
            add(f"- Now: {_clean(action['current_value'])}")
        if action["proposed_value"] is not None:
            add(f"- Proposed: {_clean(action['proposed_value'])}")
        add(f"- Basis: {_clean(action['value_source'])}\n")
        for index, step in enumerate(action["steps"], 1):
            add(f"{index}. {_clean(step)}")
        if action["open_decisions"]:
            add("\nYou need to decide:\n")
            for decision in action["open_decisions"]:
                add(f"- {_clean(decision)}")
        add("")
    risk, impact = item["risk"], item["impact"]
    add(f"### Risk: {risk['level'].lower()}\n")
    for factor in risk["factors"]:
        add(f"- {factor['factor'].capitalize()}, {factor['level'].lower()}: {_clean(factor['reason'])}{_cite(factor['evidence'], 3)}")
    if risk["areas"]:
        add("\n| What could go wrong | Likelihood | Severity | Why |\n|---|---|---|---|")
        for row in risk["areas"]:
            add(f"| {row['area'].capitalize()} | {row['likelihood'].lower()} | {row['severity'].lower()} | {_clean(row['reason'])}{_cite(row['evidence'], 2)} |")
    add("\n### Impact\n")
    add(f"**Observed.** {impact['observed']['basis']}\n")
    for row in impact["observed"]["statements"]:
        add(f"- {_clean(row['component'])}: {_clean(row['statement'])}{_cite(row['evidence'], 3)}")
    add(f"\n**Estimated.** {impact['estimated']['basis']}\n")
    add(f"- Users: {_clean(impact['estimated']['user_facing'])}")
    add(f"- If applied: {_clean(impact['if_applied'])}")
    add(f"- If not: {_clean(impact['if_not_applied'])}")
    add(f"- Components downstream: {impact['blast_radius']}" if impact["dependency_map"] == "available"
        else "- Components downstream: unknown. The evidence has no dependency map.")
    for entry in impact["failing_downstream"]:
        add(f"- Already failing: {_clean(entry['component'])}{_cite(entry['evidence'], 3)}")
    for entry in impact["at_risk_downstream"][:8]:
        add(f"- At risk: {_clean(' to '.join(entry['path']))}{_cite(entry['evidence'], 3)}")
    add("")
    if item["validation"]:
        check = item["validation"]
        add("### Validation\n")
        add("Before:\n")
        for text in check["before"]:
            add(f"- {_clean(text)}")
        add("\nAfter:\n")
        add("| Measure | Now | Expect | Pass if | Fail if | Basis |\n|---|---|---|---|---|---|")
        for row in check["after"]:
            add(f"| {_clean(row['measure'])} | {_clean(row['now'])} | {_clean(row['expect'])} | {_clean(row['pass_if'])} | {_clean(row['fail_if'])} | {_clean(row['source'])} |")
        add(f"\nWatch for {check['watch_for']}. {check['watch_source']}\n")
    if item["rollback"]:
        back = item["rollback"]
        add("### Rollback\n")
        good = back["known_good"]
        add("Last known-good configuration: " + (f"{_clean(good['setting'])} = {_clean(good['value'])}. " if "setting" in good else "") + f"{_clean(good['note'])}\n")
        add("Roll back if any of these happens:\n")
        for text in back["when"]:
            add(f"- {_clean(text)}")
        add("")
        for index, step in enumerate(back["steps"], 1):
            add(f"{index}. {_clean(step)}")
        add(f"\nThen check: {_clean(back['verify'])}\n")
        for text in back["limitations"]:
            add(f"- Limit of this rollback: {_clean(text)}")
        add("")
