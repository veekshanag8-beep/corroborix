import { useState, type ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, BellRing, CircleCheckBig, FolderSearch, HeartPulse, Radar, Siren, Timer, UserRoundCheck } from 'lucide-react';
import { review, type CaseRow, type CaseView, type Finding, type Package } from '../../services/api/review';
import { usePackages } from '../../hooks/packages';
import { usePoll } from '../../hooks/usePoll';
import { activeAnomalies, fmtSeconds, investigationSeconds, isRecovered } from '../../utils/flow';
import { isConfirmed, perPeriod, priorityCase, severityOf, sortCases } from '../../utils/cases';
import { beganAt, detectedAt } from '../../utils/investigation';
import { fmtDateTime } from '../../utils/format';
import { ModeBadge } from '../cases/bits';
import { BeliefAndDoubt, HypothesisBoard } from '../cases/HypothesisBoard';
import { CAUSE_TITLE, EventTimeline, ScoreRing } from '../cases/Insight';
import { EvidenceIntegrity } from '../cases/Provenance';
import { ReadOnly } from '../cases/ReadOnly';
import { RecordDialog } from '../cases/RecordDialog';
import { Robustness } from '../cases/Robustness';
import { FlowRail } from '../cases/InvestigationFlow';
import { liveService } from '../cases/LivePlatform';
import { Sparkline } from '../charts/Sparkline';
import { ConfidenceBadge, SeverityBadge, toSeverity } from '../common/Badges';
import { BUTTON_CLS, Card, SectionHead } from '../common/Card';
import { Reveal } from '../common/Motion';
import { EmptyState, ErrorState } from '../common/States';
import { TabBar } from '../common/TabBar';
import { IncidentMonitor } from './IncidentMonitor';
import { StatTile } from './StatTile';

const More = ({ to, children }: { to: string; children: string }) => <Link to={to} className="inline-flex shrink-0 items-center gap-1 text-[13px] text-accent hover:underline">{children}<ArrowRight className="h-3.5 w-3.5" aria-hidden /></Link>;

/** The incident to look at now, and everything needed to judge its explanation. */
export function CommandCentre() {
  const cases = usePoll(review.cases, 'cases', 5);
  const live = usePoll(review.live, 'live', 5);
  const rows = cases.data?.cases ?? [];
  const recent = sortCases(rows, 'newest');
  const { of, ready } = usePackages(recent);
  const loading = !cases.data && !cases.error;
  const open = rows.filter((r) => isConfirmed(r) && r.state === 'PENDING');
  const first = priorityCase(rows);
  const count = (n: number) => (cases.data ? n : '—');
  const state = (s: CaseRow['state']) => rows.filter((r) => r.state === s).length;
  const critical = open.filter((r) => severityOf(r) <= 2).length;
  // These three need the full packages, so they wait for them instead of showing a passing zero.
  const known = cases.data && (ready || !rows.length);
  const packages = recent.map(of).filter((p): p is Package => !!p);
  const part = known && packages.length < rows.length ? `, in ${packages.length} of ${rows.length} cases` : '';
  const recovered = packages.filter(isRecovered).length;
  const times = packages.map(investigationSeconds).filter((t): t is number => t !== null);
  const mean = times.length ? times.reduce((a, b) => a + b, 0) / times.length : null;
  const services = live.data?.configured ? live.data.services ?? [] : null;
  const states = services?.map((n) => liveService(live.data!, n).state) ?? [];
  const healthy = states.filter((s) => s === 'healthy').length;
  const bad = states.filter((s) => s === 'critical').length;
  const { buckets } = perPeriod(rows, 16);
  const icon = 'h-4 w-4';
  return (
    <>
      <div className="ui-stagger mb-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatTile label="Active incidents" value={count(open.length)} tone={open.length ? 'danger' : 'default'} icon={<Siren className={icon} />} to="/cases?verdict=CONFIRMED_INCIDENT&state=PENDING" loading={loading} hint={cases.data ? 'confirmed, not yet decided' : 'cases unavailable'} />
        <StatTile label="Critical alerts" value={count(critical)} tone={critical ? 'danger' : 'default'} icon={<BellRing className={icon} />} to="/cases?verdict=CONFIRMED_INCIDENT&state=PENDING&sort=severity" loading={loading} hint="active at SEV-1 or SEV-2" />
        <StatTile label="Active anomalies" value={known ? activeAnomalies(recent, of) : '—'} icon={<Radar className={icon} />} to="/cases?state=PENDING&health=ACTIVE" loading={!known && !cases.error} hint={`signals still outside their normal range${part}`} />
        <StatTile label="Awaiting decision" value={count(state('PENDING'))} tone={state('PENDING') ? 'warn' : 'default'} icon={<UserRoundCheck className={icon} />} to="/cases?state=PENDING" loading={loading} hint={`${count(state('APPROVED'))} approved, ${count(state('REJECTED'))} rejected, ${count(state('SENT_BACK'))} sent back`} />
        <StatTile label="Incidents investigated" value={count(rows.length)} icon={<FolderSearch className={icon} />} to="/reports" loading={loading} hint={`false alarms: ${count(rows.filter((r) => r.verdict === 'FALSE_ALARM').length)}, too little evidence: ${count(rows.filter((r) => r.verdict === 'INSUFFICIENT_EVIDENCE').length)}`} trend={rows.length > 4 && buckets.length > 2 && <Sparkline values={buckets.map((b) => b.confirmed + b.falseAlarm + b.insufficient)} label="Cases opened over time" />} />
        <StatTile label="Resolved incidents" value={known ? recovered : '—'} tone={recovered ? 'ok' : 'default'} icon={<CircleCheckBig className={icon} />} to="/cases?health=RECOVERED" loading={!known && !cases.error} hint={`every signal is back to normal${part}`} />
        <StatTile label="Average investigation time" value={known && mean !== null ? fmtSeconds(mean) : '—'} icon={<Timer className={icon} />} loading={!known && !cases.error} hint={known && mean === null ? 'no case could be timed' : 'from the first read to the sealed report'} />
        <StatTile label="System health" value={services ? `${healthy}/${services.length}` : <span className="text-[20px]">Not connected</span>} tone={!services || !states.length ? 'default' : bad ? 'danger' : healthy < services.length ? 'warn' : 'ok'} icon={<HeartPulse className={icon} />} to="/services" loading={!live.data && !live.error} hint={services ? 'live services working normally' : 'no live platform on this server'} />
      </div>
      {cases.error && <div className="mb-6"><ErrorState error={cases.error} what="incident cases" /></div>}
      {first ? <Spotlight key={first.case_id} row={first}><IncidentMonitor rows={rows} of={of} /></Spotlight> : cases.data ? <Card className="mb-8"><EmptyState title="No cases yet" description="Nothing needs your attention. Upload an incident file on the Incidents page, or connect a live platform." /></Card> : loading && <div className="mb-8 h-64 animate-pulse ui-panel" />}
    </>
  );
}

function Spotlight({ row, children }: { row: CaseRow; children: ReactNode }) {
  const view = usePoll(() => review.one(row.case_id), `${row.case_id}:${row.revision}:${row.state}`, 0);
  const finding = isConfirmed(row) ? view.data?.package.findings[0] : undefined;
  return (
    <>
      <section className="ui-spot mb-6 p-5 ui-panel-gold" aria-labelledby="spotlight">
        <div className="flex flex-wrap items-center gap-2">
          <p className="mr-1 text-[13px] font-medium text-accent">{row.state !== 'PENDING' ? 'Most serious recorded case' : isConfirmed(row) ? 'Look at this first' : 'Waiting for your decision'}</p>
          {row.severity && <SeverityBadge severity={toSeverity(row.severity)} />}
          <ModeBadge mode={row.mode} />
          <Link to={`/cases/${row.case_id}`} className={`group inline-flex h-9 items-center gap-1.5 rounded-lg transition active:scale-[0.98] px-3.5 text-[13px] font-medium sm:ml-auto ${BUTTON_CLS.primary}`}>Open investigation <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-1" aria-hidden /></Link>
        </div>
        {view.error ? <div className="mt-4"><ErrorState error={view.error} what="this case" /></div> : !view.data ? <div className="mt-4 h-40 animate-pulse rounded-md bg-raised" /> : <Head view={view.data} finding={finding} name={row.component ?? row.name} />}
      </section>
      <Reveal>{children}</Reveal>
      {view.data && <Reveal><Workspace view={view.data} finding={finding} /></Reveal>}
    </>
  );
}

function Head({ view, finding, name }: { view: CaseView; finding?: Finding; name: string }) {
  const pkg = view.package;
  return (
    <>
      <div className="mt-3 grid items-start gap-x-8 gap-y-4 md:grid-cols-[minmax(0,1fr)_auto]">
        <div className="min-w-0">
          <h2 id="spotlight" className="ui-page-title break-words"><Link to={`/cases/${pkg.case_id}`} className="hover:text-accent-strong">{name}</Link></h2>
          <p className="mt-2 max-w-[85ch] break-words text-[15.5px] leading-relaxed">{finding ? finding.root_cause : pkg.summary}</p>
          <p className="mt-2.5 flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted"><span>Began {fmtDateTime(beganAt(pkg, finding))}</span><span>Detected {fmtDateTime(detectedAt(pkg))}</span><span className="break-all">Case {pkg.case_id}</span></p>
        </div>
        {finding && <div className="flex items-center gap-3"><ScoreRing of={finding.confidence} size={92} /><div className="max-w-[170px]"><p className="text-[13px] font-medium">{CAUSE_TITLE[finding.root_cause_status] ?? 'Finding'}</p><p className="mt-1.5"><ConfidenceBadge grade={finding.confidence.grade} /></p></div></div>}
      </div>
      <div className="mt-4 border-t border-line pt-3"><FlowRail view={view} finding={finding} to={(s) => (s === 'decision' ? `/cases/${pkg.case_id}#decision` : `/cases/${pkg.case_id}?tab=investigation&step=${s}#case-parts`)} /></div>
    </>
  );
}

const VIEWS = [['why', 'Why, and why not'], ['integrity', 'Evidence Integrity'], ['robust', 'Robustness'], ['story', 'Timeline'], ['readonly', 'Read-only proof']] as const;
function Workspace({ view, finding }: { view: CaseView; finding?: Finding }) {
  const [record, setRecord] = useState<string | null>(null);
  const [tab, setTab] = useState<string>(finding ? 'why' : 'integrity');
  const pkg = view.package;
  const id = pkg.case_id;
  const views = VIEWS.filter(([k]) => finding || k !== 'why');
  const panel = (key: string, note: string, more: ReactNode, body: ReactNode) => (
    <div role="tabpanel" id={`look-${key}`} aria-labelledby={`look-tab-${key}`} hidden={tab !== key}><div className="mb-3 flex flex-wrap items-center justify-between gap-2"><p className="text-[13px] text-muted">{note}</p>{more}</div>{body}</div>
  );
  return (
    <section className="mb-10" aria-label="Inside the leading case">
      <SectionHead title={`Examine ${finding?.component ?? pkg.input.name}`} />
      <TabBar label="Views of the leading case" prefix="look" tabs={views} tab={tab} set={setTab} className="mb-4" />
      {finding && panel('why', 'Every explanation faces the same tests. The leading one stays provisional until a person decides.', <More to={`/hypotheses/${id}`}>Full comparison</More>, <div className="space-y-3"><HypothesisBoard finding={finding} limit={3} /><BeliefAndDoubt pkg={pkg} finding={finding} open={setRecord} limit={4} /></div>)}
      {panel('integrity', 'Ten records from one witness are still one witness.', <More to={`/evidence/${id}`}>Evidence records</More>, <Card><EvidenceIntegrity pkg={pkg} finding={finding} /></Card>)}
      {panel('robust', 'What happens to the diagnosis when evidence is taken away.', <More to={`/robustness/${id}`}>Details</More>, <Card><Robustness pkg={pkg} /></Card>)}
      {panel('story', 'Key moments only. Select one to open its record.', <More to={`/timeline/${id}`}>Every event</More>, <EventTimeline pkg={pkg} view={view} open={setRecord} brief />)}
      {panel('readonly', 'Corroborix looks. People decide and act.', <More to="/audit">Audit</More>, <Card><ReadOnly view={view} /></Card>)}
      {record && <RecordDialog pkg={pkg} id={record} close={() => setRecord(null)} />}
    </section>
  );
}
