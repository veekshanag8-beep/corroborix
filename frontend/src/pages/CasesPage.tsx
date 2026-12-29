import { useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ChevronRight, Search, Upload, X } from 'lucide-react';
import { DATA_MODE } from '../services/api';
import { review, type CaseRow, type Package } from '../services/api/review';
import { usePackages } from '../hooks/packages';
import { useToast } from '../hooks/toast';
import { usePoll } from '../hooks/usePoll';
import { Button, Card, CONTROL_CLS, PageHeader } from '../components/common/Card';
import { EmptyState, ErrorState, LoadingState } from '../components/common/States';
import { ConfidenceBadge, SeverityBadge, toSeverity } from '../components/common/Badges';
import { ModeBadge, StateBadge, VerdictBadge } from '../components/cases/bits';
import { SymptomToCause } from '../components/cases/Insight';
import { FlowBar } from '../components/cases/InvestigationFlow';
import { LivePlatform } from '../components/cases/LivePlatform';
import { isConfirmed, severityOf, sortCases, type SortKey } from '../utils/cases';
import { flowOf, isRecovered, RANGES, within } from '../utils/flow';
import { detectedAt } from '../utils/investigation';
import { cx, fmtDateTime } from '../utils/format';

export function CasesPage() {
  if (DATA_MODE === 'mock') return <EmptyState title="Cases need the backend" description="Mock mode has no case records. Start Corroborix with python start.py." />;
  return <Cases />;
}

function Cases() {
  const navigate = useNavigate();
  const file = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useSearchParams();
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [token, setToken] = useState('');
  const cases = usePoll(review.cases, 'cases', 2);
  const live = usePoll(review.live, 'live', 2);

  const toast = useToast();
  const { of, ready } = usePackages(sortCases(cases.data?.cases ?? [], 'newest'));

  async function start(label: string, work: () => Promise<Package>) {
    setBusy(label);
    setError('');
    try {
      const made = await work();
      toast({ tone: 'ok', title: 'Investigation finished', text: made.summary.slice(0, 140) });
      navigate(`/cases/${made.case_id}`);
    } catch (e) {
      setError((e as Error).message);
      toast({ tone: 'bad', title: 'The investigation did not start', text: (e as Error).message });
    } finally {
      setBusy('');
      if (file.current) file.current.value = '';
    }
  }

  const set = (key: string, value: string) =>
    setQuery((old) => {
      const next = new URLSearchParams(old);
      if (value) next.set(key, value);
      else next.delete(key);
      return next;
    }, { replace: true });

  const all = cases.data?.cases ?? [];
  const [q, verdict, severity, state, sort, range, health] = ['q', 'verdict', 'severity', 'state', 'sort', 'range', 'health'].map((k) => query.get(k) ?? '');
  const rows = sortCases(
    all.filter((c) =>
      (!q || `${c.component} ${c.name} ${c.summary} ${c.case_id} ${c.failure_domain}`.toLowerCase().includes(q.trim().toLowerCase())) &&
      (!verdict || c.verdict === verdict) && within(c.created_at, range) && (!health || (isConfirmed(c) && !!of(c) && isRecovered(of(c)) === (health === 'RECOVERED'))) && (!state || c.state === state) && (!severity || (isConfirmed(c) && severityOf(c) === Number(severity)))),
    sort === 'severity' || sort === 'confidence' ? (sort satisfies SortKey) : 'newest',
  );
  return (
    <>
      <PageHeader
        title="Incidents"
        description="Each case is one investigation, waiting for or holding a human decision."
        actions={
          <>
            {cases.data?.token_required && <input type="password" aria-label="Review token" placeholder="Review token" className={CONTROL_CLS} value={token} onChange={(e) => setToken(e.target.value)} />}
            <input ref={file} type="file" accept=".zip,.json" className="sr-only" aria-label="Incident file" tabIndex={-1} onChange={(e) => e.target.files?.[0] && void start('upload', () => review.upload(e.target.files![0], token))} />
            <Button variant="primary" icon={<Upload className="h-3.5 w-3.5" />} disabled={!!busy} onClick={() => file.current?.click()}>{busy === 'upload' ? 'Investigating…' : 'Investigate a ZIP or JSON file'}</Button>
          </>
        }
      />
      {error && <p role="alert" className="mb-4 rounded-md border border-danger/25 bg-danger/5 p-3 text-sm text-danger">{error}</p>}

      <LivePlatform live={live.data} className="mb-5" actions={<Button disabled={!!busy} onClick={() => void start('live', () => review.investigateLive(token))}>{busy === 'live' ? 'Investigating…' : 'Investigate now'}</Button>} />

      <Filters query={query} set={set} clear={() => setQuery({}, { replace: true })} shown={rows.length} total={all.length} />
      {cases.error ? (
        <ErrorState error={cases.error} what="cases" />
      ) : !cases.data ? (
        <Card padded={false}><LoadingState label="Loading cases…" /></Card>
      ) : health && !ready ? (
        <Card padded={false}><LoadingState label="Reading the cases…" /></Card>
      ) : !rows.length ? (
        <Card padded={false}>{all.length ? <EmptyState title="No case matches these filters" description="Change or clear the filters." /> : <EmptyState title="No cases yet" description="Upload an incident file, or break something on the live platform." />}</Card>
      ) : (
        <ul className="space-y-2.5">{rows.map((c) => <CaseItem key={c.case_id} row={c} pkg={of(c)} />)}</ul>
      )}
    </>
  );
}

const VERDICTS = [['CONFIRMED_INCIDENT', 'Confirmed'], ['INSUFFICIENT_EVIDENCE', 'Insufficient evidence'], ['FALSE_ALARM', 'False alarm']] as const;
type Set = (key: string, value: string) => void;

/** Filters live in the address, so a filtered list can be linked to and survives a reload. */
function Filters({ query, set, clear, shown, total }: { query: URLSearchParams; set: Set; clear: () => void; shown: number; total: number }) {
  const get = (k: string) => query.get(k) ?? '';
  const active = ['q', 'verdict', 'severity', 'state', 'range', 'health'].some(get);
  return (
    <div className="mb-3 flex flex-wrap items-center gap-2">
      <label className="relative flex min-w-[220px] flex-1 items-center sm:max-w-xs">
        <Search className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-faint" aria-hidden />
        <input type="search" aria-label="Search cases" placeholder="Search service, cause or file" className={cx(CONTROL_CLS, 'w-full pl-8 placeholder:text-faint')} value={get('q')} onChange={(e) => set('q', e.target.value)} />
      </label>
      <div role="group" aria-label="Verdict" className="flex flex-wrap gap-1.5">
        {VERDICTS.map(([key, label]) => <button key={key} type="button" aria-pressed={get('verdict') === key} onClick={() => set('verdict', get('verdict') === key ? '' : key)} className={cx('h-8 rounded-md px-3 text-[13px] ring-1 transition-colors', get('verdict') === key ? 'bg-accent/12 text-accent-strong ring-accent/40' : 'text-muted ring-line hover:text-fg hover:ring-line-strong')}>{label}</button>)}
      </div>
      <select aria-label="Severity" className={CONTROL_CLS} value={get('severity')} onChange={(e) => set('severity', e.target.value)}>
        <option value="">Any severity</option>
        {[1, 2, 3, 4].map((n) => <option key={n} value={n}>SEV-{n}</option>)}
      </select>
      <select aria-label="Decision" className={CONTROL_CLS} value={get('state')} onChange={(e) => set('state', e.target.value)}>
        <option value="">Any decision</option>
        <option value="PENDING">Waiting for review</option>
        <option value="APPROVED">Approved</option>
        <option value="REJECTED">Rejected</option>
        <option value="SENT_BACK">Sent back</option>
      </select>
      <select aria-label="Signals" className={CONTROL_CLS} value={get('health')} onChange={(e) => set('health', e.target.value)}>
        <option value="">Any signal state</option>
        <option value="ACTIVE">Still abnormal</option>
        <option value="RECOVERED">Back to normal</option>
      </select>
      <select aria-label="Time range" className={CONTROL_CLS} value={get('range')} onChange={(e) => set('range', e.target.value)}>
        <option value="">Any time</option>
        {Object.entries(RANGES).map(([k, [label]]) => <option key={k} value={k}>{label}</option>)}
      </select>
      <select aria-label="Sort by" className={cx(CONTROL_CLS, 'sm:ml-auto')} value={get('sort') || 'newest'} onChange={(e) => set('sort', e.target.value === 'newest' ? '' : e.target.value)}>
        <option value="newest">Newest first</option>
        <option value="severity">Most serious first</option>
        <option value="confidence">Strongest evidence first</option>
      </select>
      {active && <Button variant="ghost" icon={<X className="h-3.5 w-3.5" />} onClick={clear}>Clear</Button>}
      <span className="font-mono text-xs text-faint" role="status">{shown} of {total}</span>
    </div>
  );
}

const EDGE: Record<number, string> = { 1: 'before:bg-danger', 2: 'before:bg-warn', 3: 'before:bg-warn/50' };

function CaseItem({ row: c, pkg }: { row: CaseRow; pkg: Package | null }) {
  const [open, setOpen] = useState(false);
  const confirmed = isConfirmed(c);
  const panel = `case-${c.case_id}`;
  return (
    <li className={cx('relative overflow-hidden ui-panel ui-lift before:absolute before:inset-y-0 before:left-0 before:w-[3px]', (confirmed && EDGE[severityOf(c)]) || 'before:bg-line-strong')}>
      <div className="flex items-stretch">
        <button type="button" aria-expanded={open} aria-controls={panel} aria-label={open ? 'Hide the short answer' : 'Show the short answer'} onClick={() => setOpen(!open)} className="flex w-11 shrink-0 items-start justify-center pt-4 text-faint hover:text-accent">
          <ChevronRight className={cx('h-4 w-4 transition-transform', open && 'rotate-90')} aria-hidden />
        </button>
        <Link to={`/cases/${c.case_id}`} className="group block min-w-0 flex-1 py-3 pr-4">
          <div className="flex flex-wrap items-center gap-2">
            {c.severity && <SeverityBadge severity={toSeverity(c.severity)} />}
            <span className="text-[15px] font-medium group-hover:text-accent-strong">{c.component ?? c.name}</span>
            <VerdictBadge value={c.verdict} />
            {confirmed && c.confidence && <ConfidenceBadge grade={c.confidence} />}
            <span className="flex items-center gap-2 sm:ml-auto"><ModeBadge mode={c.mode} /><StateBadge value={c.state} /></span>
          </div>
          <p className="mt-1.5 line-clamp-2 max-w-[110ch] text-[13px] leading-relaxed text-muted">{c.summary}</p>
          <div className="mt-2 flex flex-wrap items-center gap-x-5 gap-y-1.5 text-xs text-faint">
            <FlowBar steps={pkg ? flowOf(pkg, confirmed ? pkg.findings[0] : undefined) : null} />
            <span>{pkg && detectedAt(pkg) ? `Detected ${fmtDateTime(detectedAt(pkg))}` : `Opened ${fmtDateTime(c.created_at)}`}</span>
            {pkg && pkg.anomalies.length > 0 && <span>{pkg.anomalies.length} abnormal signal{pkg.anomalies.length === 1 ? '' : 's'}</span>}
            {c.revision > 1 && <span>Revision {c.revision}</span>}
            {c.incidents > 1 && <span>{c.incidents} incidents</span>}
          </div>
        </Link>
      </div>
      {open && <div id={panel} className="animate-fade-in border-t border-line bg-canvas/40 p-4"><ShortAnswer row={c} /></div>}
    </li>
  );
}

/** Loaded only when a row is opened. */
function ShortAnswer({ row }: { row: CaseRow }) {
  const view = usePoll(() => review.one(row.case_id), `${row.case_id}:${row.revision}`, 0);
  if (view.error) return <ErrorState error={view.error} what="this case" />;
  if (!view.data) return <LoadingState label="Loading the case…" className="py-6" />;
  const pkg = view.data.package;
  const finding = pkg.findings[0];
  return (
    <>
      {isConfirmed(row) && finding ? <SymptomToCause pkg={pkg} finding={finding} limit={2} /> : <p className="text-[13px] leading-relaxed">{pkg.verdict_reasons.join(' ') || pkg.summary}</p>}
      <p className="mt-3 text-xs text-muted">Read {pkg.investigation.reads_used} of {pkg.investigation.sources_available} sources, {pkg.anomalies.length} abnormal signal{pkg.anomalies.length === 1 ? '' : 's'}. <Link to={`/cases/${row.case_id}`} className="text-accent hover:underline">Open the full investigation</Link></p>
    </>
  );
}
