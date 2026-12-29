import { useState, type ReactNode } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { DATA_MODE } from '../services/api';
import { review, type CaseView, type Finding, type Package } from '../services/api/review';
import { usePoll } from '../hooks/usePoll';
import { priorityCase, sortCases } from '../utils/cases';
import { DECISION_LABEL, stageOf } from '../utils/investigation';
import { fmtDateTime } from '../utils/format';
import { Card, CONTROL_CLS, PageHeader, SectionHead } from '../components/common/Card';
import { EmptyState, ErrorState, LoadingState } from '../components/common/States';
import { ConfidenceBadge } from '../components/common/Badges';
import { VerdictBadge } from '../components/cases/bits';
import { SignalWorkbench } from '../components/cases/SignalWorkbench';
import { BeliefAndDoubt, HypothesisBoard } from '../components/cases/HypothesisBoard';
import { EventTimeline, Rubric } from '../components/cases/Insight';
import { EvidenceIntegrity } from '../components/cases/Provenance';
import { Known } from '../components/cases/Reasoning';
import { RecordDialog } from '../components/cases/RecordDialog';
import { CouldChange, Robustness } from '../components/cases/Robustness';

interface Scope { pkg: Package; view: CaseView; finding?: Finding; open: (id: string) => void }

/** One question asked of one case. The case is in the address, so the page can be linked to. */
type LensProps = { path: string; title: string; description: string; children: (s: Scope) => ReactNode };
function Lens(props: LensProps) {
  if (DATA_MODE === 'mock') return <EmptyState title="Cases need the backend" description="Mock mode has no case records." />;
  return <Live {...props} />;
}

function Live({ path, title, description, children }: LensProps) {
  const { caseId } = useParams();
  const navigate = useNavigate();
  const cases = usePoll(review.cases, 'cases', 10);
  const rows = sortCases(cases.data?.cases ?? [], 'newest');
  const id = caseId ?? priorityCase(rows)?.case_id;
  const picked = rows.find((r) => r.case_id === id);
  return (
    <>
      <PageHeader
        eyebrow="Examine a case"
        title={title}
        description={description}
        actions={rows.length > 0 && (
          <select aria-label="Case" className={`${CONTROL_CLS} max-w-[320px]`} value={id} onChange={(e) => navigate(`${path}/${e.target.value}`)}>
            {!picked && id && <option value={id}>{id}</option>}
            {rows.map((r) => <option key={r.case_id} value={r.case_id}>{r.component ?? r.name}, {fmtDateTime(r.created_at)}</option>)}
          </select>
        )}
      />
      {id ? <One key={`${id}:${picked?.revision}:${picked?.state}`} id={id}>{children}</One>
        : cases.error ? <ErrorState error={cases.error} what="cases" />
        : !cases.data ? <LoadingState label="Loading cases…" />
        : <Card><EmptyState title="No cases yet" description="Upload an incident file on the Incidents page, or connect a live platform." /></Card>}
    </>
  );
}

function One({ id, children }: { id: string; children: (s: Scope) => ReactNode }) {
  const view = usePoll(() => review.one(id), id, 0);
  const [index, setIndex] = useState(0);
  const [record, setRecord] = useState<string | null>(null);
  if (view.error) return <ErrorState error={view.error} what="this case" />;
  if (!view.data) return <LoadingState label="Loading the case…" />;
  const pkg = view.data.package;
  const finding = pkg.verdict === 'CONFIRMED_INCIDENT' ? pkg.findings[index] as Finding | undefined : undefined;
  return (
    <>
      <div className="mb-5 flex flex-wrap items-center gap-x-3 gap-y-2 border-y border-line py-2.5 text-[13px]">
        <Link to={`/cases/${pkg.case_id}`} className="font-medium text-accent hover:underline">{finding?.component ?? pkg.input.name}</Link>
        <VerdictBadge value={pkg.verdict} />
        {finding && <ConfidenceBadge grade={finding.confidence.grade} />}
        <span className="text-muted">{stageOf(pkg)}. {DECISION_LABEL[view.data.state]}.</span>
        {finding && pkg.findings.length > 1 && (
          <select aria-label="Incident in this case" className={`${CONTROL_CLS} ml-auto max-w-[260px]`} value={index} onChange={(e) => setIndex(Number(e.target.value))}>
            {pkg.findings.map((f, i) => <option key={i} value={i}>{f.component}, {f.failure_domain_title.toLowerCase()}</option>)}
          </select>
        )}
      </div>
      {children({ pkg, view: view.data, finding, open: setRecord })}
      {record && <RecordDialog pkg={pkg} id={record} close={() => setRecord(null)} />}
    </>
  );
}

const NoFinding = ({ pkg }: { pkg: Package }) => (
  <Card><EmptyState title={pkg.verdict === 'FALSE_ALARM' ? 'No fault to explain' : 'Insufficient evidence'} description={pkg.verdict_reasons.join(' ') || pkg.summary} /></Card>
);

export function EvidencePage() {
  return (
    <Lens path="/evidence" title="Evidence Explorer" description="Where every record came from, who recorded it, and whether the witnesses are really separate.">
      {({ pkg, finding, open }) => (
        <div className="space-y-5">
          <SignalWorkbench pkg={pkg} finding={finding} open={open} />
          <Card title="Evidence Integrity" info="Independence is read from the emitter and lineage recorded with each source. Corroborix has no way to verify it yet."><EvidenceIntegrity pkg={pkg} finding={finding} detail /></Card>
        </div>
      )}
    </Lens>
  );
}

export function HypothesesPage() {
  return (
    <Lens path="/hypotheses" title="Hypotheses" description="Every explanation that was considered, judged by the same tests. A leading explanation is not a confirmed cause.">
      {({ pkg, finding, open }) => (finding ? (
        <div className="space-y-6">
          <HypothesisBoard finding={finding} open={open} />
          <section><SectionHead title="The case for and against the leading explanation" /><BeliefAndDoubt pkg={pkg} finding={finding} open={open} /></section>
          <Known finding={finding} />
        </div>
      ) : <NoFinding pkg={pkg} />)}
    </Lens>
  );
}

export function TimelinePage() {
  return (
    <Lens path="/timeline" title="Timeline" description="The incident rebuilt from dated records. Select an event to open the record behind it.">
      {({ pkg, view, open }) => <EventTimeline pkg={pkg} view={view} open={open} />}
    </Lens>
  );
}

export function RobustnessPage() {
  return (
    <Lens path="/robustness" title="How Robust Is This Diagnosis?" description="Each origin of evidence was taken away and the case diagnosed again. This shows what the conclusion depends on.">
      {({ pkg, finding }) => (
        <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
          <Card title="Evidence removal"><Robustness pkg={pkg} /></Card>
          <div className="min-w-0 space-y-5">
            {finding && <Card title="Confidence grade" subtitle="A separate measure" actions={<ConfidenceBadge grade={finding.confidence.grade} />}><p className="mb-4 text-[13px] leading-relaxed text-muted">Fixed rules set this grade from the evidence itself. The removal results do not change it.</p><Rubric rows={finding.confidence.rubric} /></Card>}
            <Card title="What would test it further"><CouldChange pkg={pkg} /></Card>
          </div>
        </div>
      )}
    </Lens>
  );
}
