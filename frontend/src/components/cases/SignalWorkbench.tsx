import { useState } from 'react';
import { ArrowRight, Search, SearchX } from 'lucide-react';
import type { EvidenceRecord, Finding, Package } from '../../services/api/review';
import { readings } from '../../utils/cases';
import { levelOf, type Level } from '../../utils/flow';
import { cx, fmtDateTime, fmtTime } from '../../utils/format';
import { Card, CONTROL_CLS } from '../common/Card';
import { EmptyState } from '../common/States';
import { TabBar } from '../common/TabBar';
import { EvidenceExplorer } from './EvidenceExplorer';
import { ImpactGraph } from './ImpactGraph';
import { Readings } from './Insight';
import { Signals, TraceTimes } from './Reasoning';

type Open = (id: string) => void;
const EVENTS = ['change', 'config', 'run', 'signal'];

/** Logs, metrics, events, dependencies and anomalies of one case: the same evidence, seen the way an engineer looks for it. */
export function SignalWorkbench({ pkg, finding, open }: { pkg: Package; finding?: Finding; open: Open }) {
  const [tab, setTab] = useState('records');
  const of = (kinds: string[]) => pkg.evidence.filter((e) => kinds.includes(e.kind));
  const [logs, metrics, events] = [of(['log']), of(['metric']), of(EVENTS)];
  const counts = { records: pkg.evidence.length, logs: logs.length, metrics: metrics.length, events: events.length, traces: pkg.traces.spans, dependencies: pkg.dependency_graph.length, anomalies: pkg.anomalies.length };
  return (
    <section aria-label="Signals and evidence">
      <TabBar label="Kinds of evidence" prefix="signals" tab={tab} set={setTab} counts={counts} className="mb-4" tabs={[['records', 'All evidence'], ['logs', 'Logs'], ['metrics', 'Metrics'], ['events', 'Events'], ['traces', 'Traces'], ['dependencies', 'Dependencies'], ['anomalies', 'Correlated anomalies']]} />
      <div role="tabpanel" id={`signals-${tab}`} aria-labelledby={`signals-tab-${tab}`} className="space-y-5">
        {tab === 'records' && <EvidenceExplorer pkg={pkg} finding={finding} />}
        {tab === 'logs' && <Logs rows={logs} open={open} />}
        {tab === 'metrics' && (metrics.length ? <><Readings pkg={pkg} open={open} /><Metrics rows={metrics} charted={readings(pkg).length > 0} open={open} /></> : <None what="metric reading" />)}
        {tab === 'events' && <Events rows={events} open={open} />}
        {tab === 'traces' && (pkg.traces.spans ? <TraceTimes pkg={pkg} open={open} /> : <None what="trace" />)}
        {tab === 'dependencies' && <Dependencies pkg={pkg} finding={finding} open={open} />}
        {tab === 'anomalies' && (pkg.anomalies.length ? <><Onset pkg={pkg} open={open} /><Signals pkg={pkg} open={open} /></> : <None what="abnormal reading" />)}
      </div>
    </section>
  );
}

const None = ({ what }: { what: string }) => <Card><EmptyState title={`No ${what} in this case`} description="The evidence did not contain any. Nothing is shown in its place." /></Card>;
const byTime = (a: EvidenceRecord, b: EvidenceRecord) => (a.at ?? '').localeCompare(b.at ?? '');

const LEVEL: Record<Level, string> = { ERROR: 'text-danger', WARN: 'text-warn', INFO: 'text-muted', DEBUG: 'text-faint', '': 'text-faint' };
function Logs({ rows, open }: { rows: EvidenceRecord[]; open: Open }) {
  const [q, setQ] = useState('');
  const [level, setLevel] = useState<Level | 'ANY'>('ANY');
  if (!rows.length) return <None what="log line" />;
  const lines = [...rows].sort(byTime).map((e) => ({ e, level: levelOf(e.text), message: e.text.replace(/^\d{4}-\d\d-\d\dT[\d:.]+Z\s+/, '').replace(/^(FATAL|CRITICAL|ERROR|WARN(ING)?|INFO|DEBUG|TRACE)\s+/, '') }));
  const levels = (['ERROR', 'WARN', 'INFO', 'DEBUG', ''] as const).filter((l) => lines.some((x) => x.level === l));
  const hits = lines.filter((x) => (level === 'ANY' || x.level === level) && (!q || `${x.e.text} ${x.e.component}`.toLowerCase().includes(q.trim().toLowerCase())));
  return (
    <Card title="System logs" subtitle="Log lines kept as evidence. Select one to open its record." padded={false}>
      <div className="flex flex-wrap items-center gap-2 border-b border-line p-3">
        <label className="relative flex min-w-[200px] flex-1 items-center sm:max-w-xs"><Search className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-faint" aria-hidden /><input type="search" aria-label="Search logs" placeholder="Search logs" className={cx(CONTROL_CLS, 'w-full pl-8 placeholder:text-faint')} value={q} onChange={(e) => setQ(e.target.value)} /></label>
        <div role="group" aria-label="Log level" className="flex flex-wrap gap-1.5">
          {levels.map((l) => <button key={l} type="button" aria-pressed={level === l} onClick={() => setLevel(level === l ? 'ANY' : l)} className={cx('h-8 rounded-md px-2.5 text-xs ring-1 transition-colors', level === l ? 'bg-accent/12 text-accent-strong ring-accent/40' : 'text-muted ring-line hover:ring-line-strong')}>{l ? l[0] + l.slice(1).toLowerCase() : 'No level'} <span className="font-mono text-faint">{lines.filter((x) => x.level === l).length}</span></button>)}
        </div>
        <span role="status" className="ml-auto font-mono text-xs text-faint">{hits.length} of {rows.length}</span>
      </div>
      {hits.length ? (
        <ol className="max-h-[520px] overflow-y-auto rounded-b-xl bg-canvas/70 py-2 font-mono text-xs">
          {hits.map(({ e, level: l, message }) => (
            <li key={e.id}>
              <button type="button" onClick={() => open(e.id)} title={fmtDateTime(e.at)} className={cx('grid w-full grid-cols-[62px_44px_minmax(0,1fr)] gap-x-3 border-l-2 px-3.5 py-1 text-left leading-relaxed hover:bg-raised/70 md:grid-cols-[62px_44px_140px_minmax(0,1fr)]', l === 'ERROR' ? 'border-danger/70' : l === 'WARN' ? 'border-warn/70' : 'border-transparent')}>
                <span className="text-faint">{fmtTime(e.at, true)}</span><span className={LEVEL[l]}>{l || '-'}</span><span className="hidden truncate text-info md:block">{e.component ?? '-'}</span><span className="min-w-0 break-words">{message}</span>
              </button>
            </li>
          ))}
        </ol>
      ) : <EmptyState icon={<SearchX className="h-5 w-5" />} title="No log line matches" />}
    </Card>
  );
}

function Metrics({ rows, charted, open }: { rows: EvidenceRecord[]; charted: boolean; open: Open }) {
  return (
    <Card title={charted ? 'Every reading' : 'Metric readings'} subtitle={charted ? undefined : 'Too few readings of one metric to draw a line, so they are listed'} padded={false}>
      <div className="max-h-[420px] overflow-auto">
        <table className="w-full min-w-[560px] text-left text-[13px]">
          <thead className="sticky top-0 bg-surface text-xs text-faint"><tr className="border-b border-line">{['Time', 'Component', 'Reading', 'Expected'].map((h) => <th key={h} className="px-4 py-2 font-normal">{h}</th>)}</tr></thead>
          <tbody className="divide-y divide-line">{[...rows].sort(byTime).map((e) => (
            <tr key={e.id} className="hover:bg-accent/5"><td className="px-4 py-2 font-mono text-xs text-faint">{fmtTime(e.at, true)}</td><td className="px-4 py-2">{e.component ?? 'not named'}</td><td className="px-4 py-2"><button type="button" onClick={() => open(e.id)} className="break-all text-left font-mono text-xs hover:text-accent">{e.text}</button></td><td className="px-4 py-2 font-mono text-xs text-muted">{e.expected ?? 'not recorded'}</td></tr>
          ))}</tbody>
        </table>
      </div>
    </Card>
  );
}

const EVENT: Record<string, [string, string]> = { change: ['Change', 'border-accent text-accent'], config: ['Setting', 'border-accent-deep text-accent'], run: ['Run', 'border-line-strong text-info'], signal: ['Alert', 'border-danger/60 text-danger'] };
function Events({ rows, open }: { rows: EvidenceRecord[]; open: Open }) {
  if (!rows.length) return <None what="change, run or alert" />;
  return (
    <Card title="Events" subtitle="Changes, settings, runs and alerts, in order">
      <ol className="space-y-1">
        {[...rows].sort(byTime).map((e) => (
          <li key={e.id}><button type="button" onClick={() => open(e.id)} className="grid w-full grid-cols-[62px_64px_minmax(0,1fr)] items-start gap-3 rounded-md px-2 py-2 text-left text-[13px] hover:bg-raised/60">
            <span className="pt-0.5 font-mono text-xs text-faint" title={fmtDateTime(e.at)}>{fmtTime(e.at, true)}</span><span className={cx('rounded border px-1.5 py-0.5 text-center text-xs', EVENT[e.kind][1])}>{EVENT[e.kind][0]}</span><span className="min-w-0 break-words">{e.component && <span className="mr-1.5 font-medium">{e.component}</span>}<span className="text-muted">{e.text}</span></span>
          </button></li>
        ))}
      </ol>
    </Card>
  );
}

function Dependencies({ pkg, finding, open }: { pkg: Package; finding?: Finding; open: Open }) {
  if (!pkg.dependency_graph.length) return <None what="dependency map" />;
  return (
    <Card title="Service dependencies" subtitle="Read from the evidence, never assumed">
      {finding && <ImpactGraph pkg={pkg} finding={finding} />}
      <ul className={cx('grid gap-x-6 sm:grid-cols-2', finding && 'mt-4 border-t border-line pt-3')}>{pkg.dependency_graph.map((d) => <li key={d.from + d.to}><button type="button" onClick={() => open(d.evidence)} className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-[13px] hover:bg-raised/60"><span className="truncate">{d.from}</span><ArrowRight className="h-3.5 w-3.5 shrink-0 text-accent" aria-label="feeds" /><span className="truncate">{d.to}</span></button></li>)}</ul>
    </Card>
  );
}

const gap = (s: number) => (s < 1 ? 'first' : s < 60 ? `+${Math.round(s)} s` : s < 3600 ? `+${Math.floor(s / 60)} min ${Math.round(s % 60)} s` : `+${(s / 3600).toFixed(1)} h`);
/** The order in which signals left their range. Order suggests a direction; it does not prove one. */
function Onset({ pkg, open }: { pkg: Package; open: Open }) {
  const list = pkg.anomalies.filter((a) => a.first_deviation && a.incident !== null).sort((a, b) => a.first_deviation!.localeCompare(b.first_deviation!)).slice(0, 12);
  if (list.length < 2) return null;
  const at = (i: number) => Date.parse(list[i].first_deviation!);
  const width = at(list.length - 1) - at(0) || 1;
  return (
    <Card title="Which signal moved first" subtitle="Measured from the first one. Order alone does not prove a cause.">
      <ol className="space-y-1">
        {list.map((a, i) => (
          <li key={i}><button type="button" onClick={() => a.evidence[0] && open(a.evidence[0])} title={a.why} className="grid w-full grid-cols-[minmax(0,1fr)_84px] items-center gap-3 rounded-md px-2 py-1.5 text-left text-[13px] hover:bg-raised/60 md:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)_84px]">
            <span className="min-w-0 truncate"><span className="font-medium">{a.component}</span> <span className="text-muted">{a.signal}</span></span>
            <span className="relative hidden h-5 md:block" aria-hidden><span className="absolute inset-x-1 top-1/2 h-px bg-line-strong" /><span className={cx('absolute top-1/2 h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full ring-4 ring-surface', i === 0 ? 'bg-accent-strong' : a.harmful ? 'bg-danger' : 'bg-series2')} style={{ left: `${3 + (94 * (at(i) - at(0))) / width}%` }} /></span>
            <span className={cx('text-right font-mono text-xs', i === 0 ? 'text-accent' : 'text-muted')}>{gap((at(i) - at(0)) / 1000)}</span>
          </button></li>
        ))}
      </ol>
    </Card>
  );
}
