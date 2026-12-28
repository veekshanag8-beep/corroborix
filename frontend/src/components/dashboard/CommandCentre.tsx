import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { review, type CaseRow, type CaseView, type Finding } from '../../services/api/review';
import { usePoll } from '../../hooks/usePoll';
import { isConfirmed, priorityCase, severityOf, sortCases } from '../../utils/cases';
import { beganAt, detectedAt } from '../../utils/investigation';
import { fmtDateTime } from '../../utils/format';
import { ModeBadge } from '../cases/bits';
import { BeliefAndDoubt, HypothesisBoard } from '../cases/HypothesisBoard';
import { CAUSE_TITLE, EventTimeline } from '../cases/Insight';
import { EvidenceIntegrity } from '../cases/Provenance';
import { ReadOnly } from '../cases/ReadOnly';
import { RecordDialog } from '../cases/RecordDialog';
import { Robustness } from '../cases/Robustness';
import { StageRail } from '../cases/StageRail';
import { ConfidenceBadge, SeverityBadge, toSeverity } from '../common/Badges';
import { BUTTON_CLS, Card, SectionHead } from '../common/Card';
import { EmptyState, ErrorState } from '../common/States';
import { StatTile } from './StatTile';

const More = ({ to, children }: { to: string; children: string }) => <Link to={to} className="inline-flex shrink-0 items-center gap-1 text-[13px] text-accent hover:underline">{children}<ArrowRight className="h-3.5 w-3.5" aria-hidden /></Link>;

/** The incident to look at now, and everything needed to judge its explanation. */
export function CommandCentre() {
  const cases = usePoll(review.cases, 'cases', 5);
  const rows = cases.data?.cases ?? [];
  const loading = !cases.data && !cases.error;
  const open = rows.filter((r) => isConfirmed(r) && r.state === 'PENDING');
  const services = new Set(open.map((r) => r.component).filter(Boolean));
  const latest = sortCases(rows.filter(isConfirmed), 'newest')[0];
  const first = priorityCase(rows);
  const count = (n: number) => (cases.data ? n : '—');
  const state = (s: CaseRow['state']) => rows.filter((r) => r.state === s).length;
  const serious = open.filter((r) => severityOf(r) <= 2).length;
  return (
    <>
      <div className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
        <StatTile label="Active incidents" value={count(open.length)} tone={open.length ? 'danger' : 'default'} to="/cases?verdict=CONFIRMED_INCIDENT&state=PENDING" loading={loading} hint={cases.data ? `${serious} high severity` : 'cases unavailable'} />
        <StatTile label="Awaiting decision" value={count(state('PENDING'))} tone={state('PENDING') ? 'warn' : 'default'} to="/cases?state=PENDING" loading={loading} hint={`${count(state('APPROVED'))} approved, ${count(state('REJECTED'))} rejected, ${count(state('SENT_BACK'))} sent back`} />
        <StatTile label="Investigations completed" value={count(rows.length)} to="/reports" loading={loading} hint={`false alarms: ${count(rows.filter((r) => r.verdict === 'FALSE_ALARM').length)}, too little evidence: ${count(rows.filter((r) => r.verdict === 'INSUFFICIENT_EVIDENCE').length)}`} />
        <StatTile label="Services under investigation" value={count(services.size)} to="/services" loading={loading} hint={[...services].slice(0, 2).join(', ') || 'none open'} />
        <StatTile label="Latest detected incident" value={latest ? <span className="block truncate text-[17px] leading-7">{latest.component ?? latest.name}</span> : '—'} to={latest ? `/cases/${latest.case_id}` : undefined} loading={loading} hint={latest ? `investigated ${fmtDateTime(latest.created_at)}` : 'none confirmed'} />
      </div>
      {cases.error && <div className="mb-6"><ErrorState error={cases.error} what="incident cases" /></div>}
      {first ? <Spotlight key={first.case_id} row={first} /> : cases.data ? <Card className="mb-8"><EmptyState title="No cases yet" description="Nothing needs your attention. Upload an incident file on the Incidents page, or connect a live platform." /></Card> : loading && <div className="mb-8 h-64 animate-pulse ui-panel" />}
    </>
  );
}

function Spotlight({ row }: { row: CaseRow }) {
  const view = usePoll(() => review.one(row.case_id), `${row.case_id}:${row.revision}:${row.state}`, 0);
  const finding = isConfirmed(row) ? view.data?.package.findings[0] : undefined;
  return (
    <>
      <section className="mb-8 p-5 ui-panel-gold" aria-labelledby="spotlight">
        <div className="flex flex-wrap items-center gap-2">
          <p className="mr-1 ui-label text-accent">{row.state !== 'PENDING' ? 'Most serious recorded case' : isConfirmed(row) ? 'Active incident. Look at this first' : 'Waiting for your decision'}</p>
          {row.severity && <SeverityBadge severity={toSeverity(row.severity)} />}
          <ModeBadge mode={row.mode} />
          <Link to={`/cases/${row.case_id}`} className={`inline-flex h-8 items-center gap-1.5 rounded-md px-3 text-[13px] font-medium sm:ml-auto ${BUTTON_CLS.primary}`}>Open investigation <ArrowRight className="h-3.5 w-3.5" aria-hidden /></Link>
        </div>
        <h2 id="spotlight" className="mt-3 text-[24px] font-semibold leading-tight tracking-[-0.015em]"><Link to={`/cases/${row.case_id}`} className="hover:text-accent-strong">{row.component ?? row.name}</Link></h2>
        {view.error ? <div className="mt-4"><ErrorState error={view.error} what="this case" /></div> : !view.data ? <div className="mt-4 h-40 animate-pulse rounded-md bg-raised" /> : <Head view={view.data} finding={finding} />}
      </section>
      {view.data && <Workspace view={view.data} finding={finding} />}
    </>
  );
}

function Head({ view, finding }: { view: CaseView; finding?: Finding }) {
  const pkg = view.package;
  const began = beganAt(pkg, finding);
  const facts: [string, string][] = [['Case', pkg.case_id], ['Began', fmtDateTime(began)], ['Detected', fmtDateTime(detectedAt(pkg))], ['Last updated', fmtDateTime(view.decisions[view.decisions.length - 1]?.decided_at ?? pkg.created_at)]];
  return (
    <>
      <dl className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-[13px]">{facts.map(([k, v]) => <div key={k} className="flex min-w-0 gap-1.5"><dt className="text-faint">{k}</dt><dd className="min-w-0 break-all">{v}</dd></div>)}</dl>
      <div className="my-5 max-w-4xl">
        {finding && <p className="mb-1.5 flex flex-wrap items-center gap-2 text-[13px] text-muted">{CAUSE_TITLE[finding.root_cause_status] ?? 'Finding'}<ConfidenceBadge grade={finding.confidence.grade} /></p>}
        <p className="break-words text-[17px] leading-relaxed">{finding ? finding.root_cause : pkg.summary}</p>
      </div>
      <StageRail view={view} finding={finding} />
    </>
  );
}

function Workspace({ view, finding }: { view: CaseView; finding?: Finding }) {
  const [record, setRecord] = useState<string | null>(null);
  const pkg = view.package;
  const id = pkg.case_id;
  return (
    <div className="mb-10 space-y-8">
      {finding && (
        <section aria-labelledby="belief">
          <SectionHead id="belief" title="Why we believe this, and why we might be wrong" note="Every explanation faces the same tests. The leading one stays provisional until a person decides." action={<More to={`/hypotheses/${id}`}>Full comparison</More>} />
          <div className="space-y-3"><HypothesisBoard finding={finding} limit={3} /><BeliefAndDoubt pkg={pkg} finding={finding} open={setRecord} limit={4} /></div>
        </section>
      )}
      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.45fr)_minmax(0,1fr)]">
        <section className="min-w-0" aria-labelledby="integrity"><SectionHead id="integrity" title="Evidence Integrity" note="Ten records from one witness are still one witness." action={<More to={`/evidence/${id}`}>Evidence records</More>} /><Card><EvidenceIntegrity pkg={pkg} finding={finding} /></Card></section>
        <section className="min-w-0" aria-labelledby="robust"><SectionHead id="robust" title="How robust is this diagnosis?" note="What happens to it when evidence is taken away." action={<More to={`/robustness/${id}`}>Details</More>} /><Card><Robustness pkg={pkg} /></Card></section>
      </div>
      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.45fr)_minmax(0,1fr)]">
        <section className="min-w-0" aria-labelledby="story"><SectionHead id="story" title="What happened, in order" note="Key moments only. Select one to open its record." action={<More to={`/timeline/${id}`}>Every event</More>} /><EventTimeline pkg={pkg} view={view} open={setRecord} brief /></section>
        <section className="min-w-0" aria-labelledby="readonly"><SectionHead id="readonly" title="Read-only investigation" note="Corroborix looks. People decide and act." action={<More to="/audit">Audit</More>} /><Card><ReadOnly view={view} /></Card></section>
      </div>
      {record && <RecordDialog pkg={pkg} id={record} close={() => setRecord(null)} />}
    </div>
  );
}
