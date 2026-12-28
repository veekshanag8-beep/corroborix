import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, SearchX } from 'lucide-react';
import type { CaseRow, Package } from '../../services/api/review';
import { isConfirmed, severityOf, sortCases } from '../../utils/cases';
import { flowOf, isRecovered, RANGES, within } from '../../utils/flow';
import { detectedAt } from '../../utils/investigation';
import { cx, fmtDateTime } from '../../utils/format';
import { StateBadge, VerdictBadge } from '../cases/bits';
import { FlowBar } from '../cases/InvestigationFlow';
import { SeverityBadge, toSeverity } from '../common/Badges';
import { Button, Card, CONTROL_CLS } from '../common/Card';
import { EmptyState } from '../common/States';

const MOST = 6;
const COLS = 'lg:grid-cols-[74px_minmax(0,1.9fr)_minmax(0,1.1fr)_128px_132px_148px_16px]';

/** Every case at a glance, filtered in place. A row opens the case. */
export function IncidentMonitor({ rows, of }: { rows: CaseRow[]; of: (r: CaseRow) => Package | null }) {
  const [severity, setSeverity] = useState('');
  const [status, setStatus] = useState('');
  const [range, setRange] = useState('');
  const now = Date.now();
  const hits = sortCases(rows, 'newest').filter((r) =>
    (!severity || (isConfirmed(r) && severityOf(r) === Number(severity))) && within(r.created_at, range, now) &&
    (!status || (status === 'open' ? isConfirmed(r) && r.state === 'PENDING' : status === 'recovered' ? isRecovered(of(r)) : status === 'decided' ? r.state !== 'PENDING' : !isConfirmed(r))));
  const pick = (label: string, value: string, set: (v: string) => void, options: [string, string][]) => (
    <select aria-label={label} className={cx(CONTROL_CLS, value && 'text-accent-strong ring-accent/50')} value={value} onChange={(e) => set(e.target.value)}>{options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
  );
  return (
    <Card title="Incident monitor" padded={false} className="mb-8" actions={
      <>
        {pick('Filter by severity', severity, setSeverity, [['', 'Any severity'], ['1', 'SEV-1'], ['2', 'SEV-2'], ['3', 'SEV-3'], ['4', 'SEV-4']])}
        {pick('Filter by status', status, setStatus, [['', 'Any status'], ['open', 'Open'], ['recovered', 'Recovered'], ['decided', 'Decided'], ['closed', 'Not an incident']])}
        {pick('Filter by time', range, setRange, [['', 'Any time'], ...Object.entries(RANGES).map(([k, [l]]) => [k, l] as [string, string])])}
      </>
    }>
      <div className={cx('hidden gap-4 border-b border-line px-4 py-2 text-xs text-faint lg:grid', COLS)} aria-hidden><span>Severity</span><span>What is wrong</span><span>Services</span><span>Detected</span><span>Investigation</span><span>Status</span><span /></div>
      {hits.length ? (
        <ul className="divide-y divide-line">
          {hits.slice(0, MOST).map((r) => {
            const pkg = of(r);
            const finding = isConfirmed(r) ? pkg?.findings[0] : undefined;
            const hit = finding?.recommendation.impact;
            const others = [...(hit?.failing_downstream ?? []), ...(hit?.at_risk_downstream ?? [])].map((x) => x.component);
            const worst = pkg?.anomalies.find((a) => a.earliest && a.incident !== null) ?? pkg?.anomalies.find((a) => a.harmful);
            return (
              <li key={r.case_id}>
                <Link to={`/cases/${r.case_id}`} className={cx('group grid gap-x-4 gap-y-2 px-4 py-3 text-[13px] transition-colors hover:bg-accent/5 lg:items-center', COLS)}>
                  <span>{r.severity ? <SeverityBadge severity={toSeverity(r.severity)} /> : <span className="text-xs text-faint">None</span>}</span>
                  <span className="min-w-0"><span className="line-clamp-2 leading-snug group-hover:text-accent-strong">{r.summary}</span>{worst && <span className="mt-0.5 block truncate text-xs text-faint">{worst.signal} reads {worst.observed}, normally {worst.baseline}</span>}</span>
                  <span className="min-w-0"><span className="block truncate font-medium">{r.component ?? r.name}</span>{others.length > 0 && <span className="block truncate text-xs text-faint" title={others.join(', ')}>and {others.length} downstream</span>}</span>
                  <span className="text-xs text-muted">{fmtDateTime(pkg ? detectedAt(pkg) ?? r.created_at : r.created_at)}</span>
                  <FlowBar steps={pkg ? flowOf(pkg, finding) : null} />
                  <span>{isConfirmed(r) ? <StateBadge value={r.state} /> : <VerdictBadge value={r.verdict} />}</span>
                  <ArrowRight className="hidden h-4 w-4 text-faint transition-transform group-hover:translate-x-0.5 group-hover:text-accent lg:block" aria-hidden />
                </Link>
              </li>
            );
          })}
        </ul>
      ) : <EmptyState icon={<SearchX className="h-5 w-5" />} title="No case in this view" description="Nothing matches these filters." action={<Button onClick={() => { setSeverity(''); setStatus(''); setRange(''); }}>Clear filters</Button>} />}
      <div className="flex items-center justify-between gap-3 border-t border-line px-4 py-2.5 text-xs text-faint"><span role="status">{Math.min(MOST, hits.length)} of {hits.length} shown</span><Link to="/cases" className="text-[13px] text-accent hover:underline">All incidents</Link></div>
    </Card>
  );
}
