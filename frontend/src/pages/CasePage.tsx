import { ArrowLeft, Download, FileText } from 'lucide-react';
import { useEffect, useState, type ReactNode } from 'react';
import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom';
import { DATA_MODE } from '../services/api';
import { review, type CaseView, type Check, type Confidence as Grading, type Finding, type Package } from '../services/api/review';
import { usePoll } from '../hooks/usePoll';
import { Card, CONTROL_CLS, SectionHead } from '../components/common/Card';
import { TabBar } from '../components/common/TabBar';
import { EmptyState, ErrorState, LoadingState } from '../components/common/States';
import { ConfidenceBadge, SeverityBadge, toSeverity } from '../components/common/Badges';
import { Cite, ModeBadge, ReadOnlyNote, StateBadge, VerdictBadge } from '../components/cases/bits';
import { DecisionPanel, type Notice } from '../components/cases/DecisionPanel';
import { EventOrder } from '../components/cases/EventOrder';
import { HypothesisEvolution } from '../components/cases/HypothesisEvolution';
import { InvestigationTrace } from '../components/cases/InvestigationTrace';
import { PlanBadge, PlanCheck, planState } from '../components/cases/PlanCheck';
import { Rounds } from '../components/cases/Rounds';
import { SourceExplorer } from '../components/cases/SourceExplorer';
import { Known, Workflow } from '../components/cases/Reasoning';
import { EventTimeline, Rubric, ScoreRing, SymptomToCause } from '../components/cases/Insight';
import { ImpactGraph } from '../components/cases/ImpactGraph';
import { BeliefAndDoubt, HypothesisBoard } from '../components/cases/HypothesisBoard';
import { EvidenceIntegrity } from '../components/cases/Provenance';
import { CaseAudit, ReadOnly } from '../components/cases/ReadOnly';
import { RecordDialog } from '../components/cases/RecordDialog';
import { CouldChange, Robustness } from '../components/cases/Robustness';
import { FlowRail, InvestigationFlow } from '../components/cases/InvestigationFlow';
import { SignalWorkbench } from '../components/cases/SignalWorkbench';
import { beganAt } from '../utils/investigation';
import { headlineOf, type StepId } from '../utils/flow';
import { cx, downloadJson, fmtDateTime } from '../utils/format';

const ROLE = { trigger: ['Trigger', 'bg-accent'], mechanism: ['Mechanism', 'bg-danger'], symptom: ['Symptom', 'bg-warn'], impact: ['Impact', 'bg-info'] } as const;
const CHECK: Record<string, string> = { order: 'Did it come first?', place: 'Is it in the right place?', compatibility: 'Can it cause this kind of failure?', counterfactual: 'Would it have failed anyway?' };
const RESULT: Record<Check['result'], [string, string]> = { PASS: ['Passed', 'text-ok'], SUPPORTED: ['Supported', 'text-info'], UNKNOWN: ['Unknown', 'text-warn'], FAIL: ['Failed', 'text-danger'] };
const show = (v: unknown) => (v === undefined || v === null ? 'not recorded' : String(v));

export function CasePage() {
  const { caseId = '' } = useParams();
  const [query, setQuery] = useSearchParams();
  const revision = Number(query.get('revision')) || undefined;
  const view = usePoll(() => review.one(caseId, revision), `${caseId}:${revision}`, 0);
  const list = usePoll(review.cases, 'token', 0);
  const [notice, setNotice] = useState<Notice | null>(null); // kept here, because sending back replaces the package below
  if (DATA_MODE === 'mock') return <EmptyState title="Cases need the backend" description="Mock mode has no case records." />;
  if (view.error) return <ErrorState error={view.error} what="this case" />;
  if (!view.data) return <LoadingState label="Loading the case…" />;
  return <Case key={view.data.package.package_sha256} view={view.data} tokenRequired={!!list.data?.token_required} notice={notice} setNotice={setNotice} reload={() => { setQuery({}); void view.reload(); }} pick={(r) => { setNotice(null); setQuery({ revision: String(r) }); }} asked={query.get('tab')} step={query.get('step')} setTab={(t) => setQuery((old) => { const next = new URLSearchParams(old); next.set('tab', t); next.delete('step'); return next; }, { replace: true })} />;
}

function Case({ view, tokenRequired, notice, setNotice, reload, pick, asked, step, setTab }: { view: CaseView; tokenRequired: boolean; notice: Notice | null; setNotice: (n: Notice | null) => void; reload: () => void; pick: (r: number) => void; asked: string | null; step: string | null; setTab: (id: string) => void }) {
  const pkg = view.package;
  const [index, setIndex] = useState(0);
  const [record, setRecord] = useState<string | null>(null);
  const finding = pkg.findings[index] as Finding | undefined;
  const confirmed = pkg.verdict === 'CONFIRMED_INCIDENT';
  const { hash, key } = useLocation();
  // The progress steps link to a place on this page.
  useEffect(() => { if (hash) document.getElementById(hash.slice(1))?.scrollIntoView?.({ block: 'start' }); }, [hash, key]);
  const tabs = TABS.filter(([, , needsFinding]) => !needsFinding || (confirmed && finding));
  const tab = tabs.find(([id]) => id === asked)?.[0] ?? 'summary';
  return (
    <>
      <header className="mb-5">
        <div className="flex flex-wrap items-center gap-2">
          <Link to="/cases" className="mr-1 inline-flex items-center gap-1 text-[13px] text-muted hover:text-fg"><ArrowLeft className="h-3.5 w-3.5" aria-hidden />All cases</Link>
          <VerdictBadge value={pkg.verdict} />
          <ModeBadge mode={pkg.input.mode} />
          <StateBadge value={view.state} />
          {view.latest_revision > 1 && (
            <select aria-label="Revision" className={CONTROL_CLS} value={pkg.revision} onChange={(e) => pick(Number(e.target.value))}>
              {Array.from({ length: view.latest_revision }, (_, i) => <option key={i} value={i + 1}>Revision {i + 1}</option>)}
            </select>
          )}
          <a href={review.reportUrl(pkg)} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 text-[13px] text-accent hover:underline sm:ml-auto"><FileText className="h-3.5 w-3.5" aria-hidden />Open the full report</a>
          <button type="button" onClick={() => downloadJson(`${pkg.package_id}.json`, pkg)} className="inline-flex items-center gap-1.5 text-[13px] text-accent hover:underline"><Download className="h-3.5 w-3.5" aria-hidden />Download the package</button>
        </div>
        <h1 className="ui-page-title mt-4 break-words">{finding ? finding.component : pkg.input.name}</h1>
        {pkg.findings.length > 1 && (
          <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Incidents in this case">
            {pkg.findings.map((f, i) => <button key={i} type="button" aria-pressed={i === index} onClick={() => setIndex(i)} className={cx('rounded-md px-3 py-1 text-[13px] ring-1', i === index ? 'bg-raised text-fg ring-accent' : 'text-muted ring-line')}>{f.component}{pkg.findings.some((o) => o !== f && o.component === f.component) ? `: ${f.failure_domain_title}` : ''}</button>)}
          </div>
        )}
      </header>

      <Verdict view={view} finding={confirmed ? finding : undefined} step={(s) => `?${new URLSearchParams({ ...(pkg.revision !== view.latest_revision ? { revision: String(pkg.revision) } : {}), ...(s === 'decision' ? { tab } : { tab: 'investigation', step: s }) })}#${s === 'decision' ? 'decision' : 'case-parts'}`} />
      <ReadOnlyNote mode={pkg.input.mode} />
      <span id="case-parts" />
      <TabBar label="Parts of this case" prefix="case" tabs={tabs} tab={tab} set={setTab} className="sticky top-0 z-10 -mx-4 mb-5 bg-canvas px-4 lg:-mx-8 lg:px-8" />
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_340px]">
        <div className="min-w-0">
          <Panel id="summary" tab={tab}>
            {pkg.reviewer_question && (
              <Card title="Answer to the reviewer">
                <p className="text-[13px] text-muted">{pkg.reviewer_question.question}</p>
                <p className="mt-2 text-sm leading-relaxed">{pkg.reviewer_question.answer}</p>
                {pkg.reviewer_question.sources_withdrawn.length > 0 && <p className="mt-2 text-xs text-faint">Left out: {pkg.reviewer_question.sources_withdrawn.join(', ')}</p>}
              </Card>
            )}
            {confirmed && finding ? (
              <>
                <SymptomToCause pkg={pkg} finding={finding} open={setRecord} />
                <BeliefAndDoubt pkg={pkg} finding={finding} open={setRecord} />
                <Chain finding={finding} open={setRecord} />
                <Impact pkg={pkg} finding={finding} />
              </>
            ) : (
              <NoDiagnosis pkg={pkg} open={setRecord} />
            )}
          </Panel>
          <Panel id="investigation" tab={tab}>
            <InvestigationFlow key={step ?? 'first'} view={view} finding={confirmed ? finding : undefined} open={setRecord} start={step} goto={setTab} />
            <Rounds view={view} pick={pick} />
            <InvestigationTrace pkg={pkg} open={setRecord} />
            {!(confirmed && finding) && <HypothesisEvolution pkg={pkg} open={setRecord} />}
            <Workflow pkg={pkg} />
          </Panel>
          <Panel id="evidence" tab={tab}>
            <SignalWorkbench pkg={pkg} finding={confirmed ? finding : undefined} open={setRecord} />
            <Card title="Evidence Integrity" subtitle="Where the evidence came from, and whether the witnesses are separate"><EvidenceIntegrity pkg={pkg} finding={confirmed ? finding : undefined} detail /></Card>
            <SourceExplorer pkg={pkg} />
          </Panel>
          {confirmed && finding && (
            <Panel id="hypotheses" tab={tab}>
              <section><SectionHead title="Explanations compared" note="Judged by the same tests. A leading explanation is not a confirmed cause." /><HypothesisBoard finding={finding} open={setRecord} /></section>
              <HypothesisEvolution pkg={pkg} open={setRecord} />
              <Tests finding={finding} />
              <Known finding={finding} />
            </Panel>
          )}
          <Panel id="timeline" tab={tab}><EventTimeline pkg={pkg} view={view} open={setRecord} /><EventOrder pkg={pkg} open={setRecord} /></Panel>
          <Panel id="robustness" tab={tab}>
            <Card title="How robust is this diagnosis?" subtitle="Each origin was removed and the case diagnosed again"><Robustness pkg={pkg} /></Card>
            <Card title="What would test it further"><CouldChange pkg={pkg} /></Card>
          </Panel>
          {confirmed && finding && <Panel id="recommendation" tab={tab}><Advice finding={finding} open={setRecord} /></Panel>}
          <Panel id="audit" tab={tab}>
            <Card title="Read-only investigation"><ReadOnly view={view} gateway={false} /></Card>
            <Card title="Decision record"><CaseAudit view={view} /></Card>
          </Panel>
        </div>
        <aside className="min-w-0 space-y-5">
          <div id="decision"><DecisionPanel view={view} tokenRequired={tokenRequired} message={notice} setMessage={setNotice} onDone={reload} /></div>
          {confirmed && <Score title="Something is wrong" of={pkg.detection_confidence} />}
          {finding && confirmed && <Confidence pkg={pkg} finding={finding} />}
          {pkg.missing_evidence.length > 0 && <Card title="Missing evidence"><List items={pkg.missing_evidence} /></Card>}
          {pkg.untrusted_instructions.length > 0 && (
            <Card title="Instructions found in the evidence">
              <p className="mb-2 text-[13px] text-muted">Kept as data, not followed, and not used as support.</p>
              {pkg.untrusted_instructions.map((u, i) => <p key={i} className="mb-2 break-words rounded bg-raised px-2 py-1.5 font-mono text-xs text-muted">{u.text}</p>)}
            </Card>
          )}
          {Object.keys(pkg.masking.by_class).length > 0 && <Card title="Masked before analysis"><p className="text-[13px] text-muted">{Object.entries(pkg.masking.by_class).map(([k, n]) => `${k.replace(/_/g, ' ')}: ${n}`).join(', ')}</p></Card>}
        </aside>
      </div>
      {record && <RecordDialog pkg={pkg} id={record} close={() => setRecord(null)} />}
    </>
  );
}

/** Every panel stays mounted, so a filter or an opened record is still there when the reader comes back. */
function Panel({ id, tab, children }: { id: string; tab: string; children: ReactNode }) {
  return <div id={`case-${id}`} role="tabpanel" aria-labelledby={`case-tab-${id}`} hidden={tab !== id} className="space-y-5">{children}</div>;
}

const TABS: [string, string, boolean][] = [['summary', 'Summary', false], ['investigation', 'Investigation', false], ['evidence', 'Evidence', false], ['hypotheses', 'Hypotheses', true], ['timeline', 'Timeline', false], ['robustness', 'Robustness', false], ['recommendation', 'Recommendation', true], ['audit', 'Audit trail', false]];
const List = ({ items }: { items: ReactNode[] }) => <ul className="list-disc space-y-1 pl-4 text-[13px] leading-relaxed text-muted">{items.map((x, i) => <li key={i}>{x}</li>)}</ul>;
const Sub = ({ children }: { children: ReactNode }) => <h3 className="mb-1.5 mt-4 text-[13px] font-medium">{children}</h3>;

type Open = (id: string) => void;
/** The backend named no incident. Say so, and why, and never fill the gap. */
function NoDiagnosis({ pkg, open }: { pkg: Package; open: Open }) {
  const alarm = pkg.verdict === 'FALSE_ALARM';
  return (
    <section className="p-5 ui-panel-gold">
      <h2 className="ui-label text-accent">{alarm ? 'No incident, so no diagnosis' : 'No diagnosis was produced'}</h2>
      <p className="mt-2 text-[15px] leading-relaxed">{pkg.summary}</p>
      {pkg.verdict_reasons.length > 0 && <><Sub>Why</Sub><List items={pkg.verdict_reasons} /></>}
      {!!pkg.verdict_evidence?.length && <><Sub>What this rests on</Sub><Cite ids={pkg.verdict_evidence} onOpen={open} /></>}
      <p className="mt-3 text-[13px] text-muted">{alarm ? 'There is nothing to fix.' : 'Corroborix names no cause and recommends no change until the evidence supports one.'}</p>
    </section>
  );
}

function Chain({ finding, open }: { finding: Finding; open: Open }) {
  return (
    <Card title="Causal chain">
      <ol>
        {finding.causal_chain.map((link, i) => (
          <li key={i} className={cx('relative grid grid-cols-[92px_minmax(0,1fr)] gap-3 pb-4 last:pb-0', i < finding.causal_chain.length - 1 && 'before:absolute before:bottom-0 before:left-[3.5px] before:top-3 before:w-px before:bg-line-strong')}>
            <div><span className="flex items-center gap-1.5 text-[13px] font-medium"><span className={cx('relative h-2 w-2 rounded-full ring-4 ring-surface', ROLE[link.role][1])} aria-hidden />{ROLE[link.role][0]}</span><span className="ui-ts pl-3.5 text-[11px] text-faint">{link.at?.slice(11, 19)}</span></div>
            <div className="min-w-0 break-words text-[13.5px] leading-relaxed">{link.statement}<Cite ids={link.evidence} onOpen={open} /></div>
          </li>
        ))}
      </ol>
    </Card>
  );
}

function Tests({ finding }: { finding: Finding }) {
  if (!finding.cause_checks.length) return null;
  return (
    <Card id="evidence" title="Tests of the cause">
      <dl className="space-y-3">
        {finding.cause_checks.map((c) => (
          <div key={c.name} className="grid grid-cols-[84px_minmax(0,1fr)] gap-3 text-[13px]">
            <dt className={RESULT[c.result][1]}>{RESULT[c.result][0]}</dt>
            <dd className="min-w-0 break-words"><span className="font-medium">{CHECK[c.name] ?? c.name}</span> <span className="text-muted">{c.explanation}</span></dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}

function Impact({ pkg, finding }: { pkg: Package; finding: Finding }) {
  const r = finding.recommendation;
  return (
    <Card id="impact" title="Impact and dependencies">
      <ImpactGraph pkg={pkg} finding={finding} />
      <Sub>Observed</Sub><List items={r.impact.observed.statements.map((s) => <>{s.component}: {s.statement}</>)} />
      <Sub>Estimated</Sub><p className="text-[13px] text-muted">{r.impact.estimated.basis} {r.impact.estimated.components_at_risk.length > 0 && `At risk: ${r.impact.estimated.components_at_risk.join(', ')}. `}{r.impact.estimated.user_facing}</p>
    </Card>
  );
}

/** What an engineer could do. Corroborix never does it. */
function Advice({ finding, open }: { finding: Finding; open: Open }) {
  const r = finding.recommendation;
  return (
    <Card id="recommendation" title="Recommendation" actions={<><PlanBadge value={planState(finding)} /><span className="text-xs text-faint">Risk {r.risk.level.toLowerCase()}. Not executed.</span></>}>
      {r.action ? (
        <>
          <p className="break-words text-[15px]">{r.action.summary}</p>
          {r.action.parameter && (
            <dl className="mt-3 grid gap-3 sm:grid-cols-2">
              {[['Now', r.action.current_value], ['Proposed', r.action.proposed_value]].map(([k, v]) => <div key={String(k)} className="min-w-0 rounded-md bg-raised px-3 py-2"><dt className="text-xs text-faint">{String(k)}</dt><dd className="break-words font-mono text-sm">{show(v)}</dd></div>)}
            </dl>
          )}
          <p className="mt-2 text-xs text-faint">{r.action.value_source}</p>
          <Sub>Steps for the engineer</Sub><List items={r.action.steps} />
        </>
      ) : (
        <><p className="text-sm">No change is recommended. {r.reason}</p>{r.checks && <><Sub>Safe checks to run next</Sub><List items={r.checks} /></>}</>
      )}
      <PlanCheck finding={finding} open={open} />
      <Sub>If you act</Sub><p className="text-[13px] text-muted">{r.impact.if_applied}</p>
      <Sub>If you do not</Sub><p className="text-[13px] text-muted">{r.impact.if_not_applied}</p>
      {r.validation && (
        <>
          <Sub>How to check it worked</Sub>
          <div className="overflow-x-auto"><table className="w-full min-w-[480px] text-left text-[13px]">
            <thead className="text-xs text-faint"><tr>{['Measure', 'Now', 'Pass if', 'Fail if'].map((h) => <th key={h} className="pb-1.5 pr-3 font-normal">{h}</th>)}</tr></thead>
            <tbody className="divide-y divide-line text-muted">{r.validation.after.map((a) => <tr key={a.measure} className="align-top">{[a.measure, a.now, a.pass_if, a.fail_if].map((x, i) => <td key={i} className="break-words py-1.5 pr-3">{x}</td>)}</tr>)}</tbody>
          </table></div>
          <p className="mt-1 text-xs text-faint">Watch for {r.validation.watch_for}</p>
        </>
      )}
      {r.rollback && <><Sub>Roll back when</Sub><List items={r.rollback.when} /><Sub>How to roll back</Sub><List items={r.rollback.steps} /><p className="mt-1 text-[13px] text-muted">Last known-good: {r.rollback.known_good.setting && `${r.rollback.known_good.setting} = ${show(r.rollback.known_good.value)}. `}{r.rollback.known_good.note}</p>{r.rollback.limitations.length > 0 && <><Sub>What the rollback cannot do</Sub><List items={r.rollback.limitations} /></>}</>}
      {r.risk.areas.length > 0 && (
        <><Sub>What could go wrong</Sub><div className="overflow-x-auto"><table className="w-full min-w-[520px] text-left text-[13px]">
          <thead className="text-xs text-faint"><tr>{['Area', 'Likelihood', 'Severity', 'Why'].map((h) => <th key={h} className="pb-1.5 pr-3 font-normal">{h}</th>)}</tr></thead>
          <tbody className="divide-y divide-line text-muted">{r.risk.areas.map((a) => <tr key={a.area} className="align-top"><td className="py-1.5 pr-3 text-fg">{a.area}</td><td className="py-1.5 pr-3">{a.likelihood.toLowerCase()}</td><td className="py-1.5 pr-3">{a.severity.toLowerCase()}</td><td className="py-1.5">{a.reason}</td></tr>)}</tbody>
        </table></div></>
      )}
      {r.risk.factors && <details className="mt-4 text-[13px]"><summary className="cursor-pointer text-muted">Why the risk is {r.risk.level.toLowerCase()}</summary><div className="mt-2"><List items={r.risk.factors.map((f) => <>{f.factor}: {f.level.toLowerCase()}. {f.reason}</>)} /></div></details>}
    </Card>
  );
}

/** The answer in one sentence, then what broke, how sure we are and what to do. */
function Verdict({ view, finding, step }: { view: CaseView; finding?: Finding; step: (s: StepId | 'decision') => string }) {
  const pkg = view.package;
  const hit = finding?.recommendation.impact;
  const advice = finding?.recommendation;
  const mapped = pkg.dependency_graph.length > 0;
  const facts: [string, ReactNode, ReactNode][] = finding && hit ? [
    ['What broke', finding.failure_domain_title, `${pkg.anomalies.filter((a) => a.incident !== null).length} abnormal signals`],
    ['Severity', <SeverityBadge key="s" severity={toSeverity(finding.severity)} />, finding.severity_reasons[0]],
    ['Affected', mapped ? `${hit.failing_downstream.length} failing, ${hit.at_risk_downstream.length} at risk` : 'Not known', mapped ? 'services that depend on it' : 'the evidence has no dependency map'],
    ['Suggested step', advice?.action ? 'A change to review' : 'Safe checks only', advice?.action?.summary ?? advice?.checks?.[0] ?? advice?.reason],
    ['How sure', <ConfidenceBadge key="c" grade={finding.confidence.grade} />, 'rules met, not a probability'],
  ] : [];
  return (
    <section className="mb-4 p-5 ui-panel-gold">
      <p className="text-[19px] font-semibold leading-snug tracking-[-0.012em] [font-family:var(--font-display)]">{headlineOf(pkg, finding)}</p>
      <p className="mt-1 text-xs text-muted">{finding && `Began ${fmtDateTime(beganAt(pkg, finding))}. `}Investigated {fmtDateTime(pkg.created_at)}. Nothing was changed.</p>
      {facts.length > 0 && (
        <dl className="mt-4 grid grid-cols-2 gap-2.5 md:grid-cols-3 xl:grid-cols-5">
          {facts.map(([k, v, note], i) => <div key={k} className={cx('min-w-0 rounded-lg border border-line bg-canvas/50 px-3.5 py-3', i === 0 && 'col-span-2 md:col-span-1')}><dt className="text-xs text-faint">{k}</dt><dd className="mt-1 text-[14px] font-medium">{v}</dd><dd className="mt-1 line-clamp-3 break-words text-xs leading-relaxed text-muted">{note}</dd></div>)}
        </dl>
      )}
      <div className="mt-4 border-t border-line pt-3"><FlowRail view={view} finding={finding} to={step} /></div>
    </section>
  );
}

function Score({ title, of, children }: { title: string; of: Grading; children?: ReactNode }) {
  return (
    <Card title={`${title}: ${of.grade.toLowerCase()} confidence`}>
      <div className="mb-4 flex items-center gap-4"><ScoreRing of={of} /><p className="text-xs leading-relaxed text-faint">{of.note}</p></div>
      <Rubric rows={of.rubric} />
      {children}
    </Card>
  );
}

function Confidence({ pkg, finding }: { pkg: Package; finding: Finding }) {
  const origins = [...new Set(Object.values(finding.origins).flat())];
  return (
    <Score title="This is the cause" of={finding.confidence}>
      <p className="mt-3 text-[13px] text-muted">{origins.length === 1 ? `Every key record comes from one origin, ${origins[0]}. Repeats of it do not raise the grade.` : `Supported by ${origins.length} origins: ${origins.join(', ')}. The Evidence tab shows whether they are known to be separate.`}</p>
      {finding === pkg.findings[0] && pkg.stability.load_bearing.length > 0 && <p className="mt-2 text-[13px] text-muted">The diagnosis changes if {pkg.stability.load_bearing.join(' or ')} is wrong.</p>}
    </Score>
  );
}
