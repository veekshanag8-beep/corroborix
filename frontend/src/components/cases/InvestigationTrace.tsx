import type { LedgerStatus, Package, Step } from '../../services/api/review';
import { cx } from '../../utils/format';
import { Card } from '../common/Card';
import { Cite } from './bits';

type Open = (id: string) => void;
const STATUS: Record<LedgerStatus, [string, string]> = {
  SELECTED: ['selected', 'text-ok'], LEADING: ['leading', 'text-accent'], UNRESOLVED: ['open', 'text-warn'], LESS_LIKELY: ['less likely', 'text-muted'], REJECTED: ['rejected', 'text-danger'], WITHDRAWN: ['withdrawn', 'text-faint'],
};
const WHO: Record<string, string> = {
  ORCHESTRATOR: 'Orchestrator', EVIDENCE_COLLECTOR: 'Evidence collector', HYPOTHESIS_EVALUATOR: 'Hypothesis evaluator', DIAGNOSIS_GENERATOR: 'Diagnosis generator', TIMELINE_ANALYZER: 'Timeline analyzer', REMEDIATION_PLANNER: 'Remediation planner', VALIDATION_AGENT: 'Validation agent',
};
const words = (s: string) => s.replace(/_/g, ' ').toLowerCase();
const Heading = ({ children }: { children: string }) => <h3 className="mb-1.5 mt-5 text-[13px] font-medium">{children}</h3>;
const Bullets = ({ items }: { items: string[] }) => <ul className="list-disc space-y-1 break-words pl-4 text-[13px] leading-relaxed text-muted">{items.map((x) => <li key={x}>{x}</li>)}</ul>;

function Tally({ label, value, note }: { label: string; value: string; note?: string }) {
  return <div className="min-w-0 rounded-md bg-raised px-3 py-2"><dt className="text-xs text-faint">{label}</dt><dd className="font-mono text-sm">{value}</dd>{note && <dd className="text-[11px] text-faint">{note}</dd>}</div>;
}

/** Every read in the order it happened: the open question, what was chosen for it and why, what came back, and what that changed. */
export function InvestigationTrace({ pkg, open }: { pkg: Package; open: Open }) {
  const run = pkg.investigation;
  const claims = new Map((run.hypotheses ?? []).map((h) => [h.id, h.statement]));
  const unusable = pkg.sources.filter((s) => !['read', 'unread'].includes(s.status));
  const took = new Map((run.timing ?? []).map((t) => [t.step, t]));
  const actions = run.actions ?? [];
  const live = pkg.input.mode === 'LIVE';
  return (
    <Card title="Investigation" subtitle={`${run.reads_used} of ${run.sources_available} sources read. ${run.model_usage.calls ? `${run.model_usage.calls} model calls.` : 'No AI model used.'}`}>
      <p className="text-[13px] leading-relaxed text-muted">{run.method}</p>
      <dl className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Tally label="Tool calls" value={String(run.tool_calls ?? run.reads_used)} note="one read each" />
        <Tally label="Live requests" value={live ? String(run.requests_sent ?? 'not recorded') : '0'} note={live ? 'GET only' : 'evidence bundle'} />
        <Tally label="Reads in this case" value={`${run.reads_in_total ?? run.reads_used}${run.read_limit_in_total ? ` / ${run.read_limit_in_total}` : ''}`} note={`revision ${pkg.revision}`} />
        <Tally label="Changed the picture" value={run.steps.some((s) => s.changed === undefined) ? 'not recorded' : String(run.steps.filter((s) => s.changed).length)} note="of the reads" />
      </dl>
      {!!run.evidence_kept?.length && <p className="mt-3 text-[13px] text-muted">{run.evidence_kept.length} sources of earlier rounds were kept and not asked for again.</p>}
      <ol className="mt-5 space-y-5" aria-label="Investigation trace">
        {run.steps.map((s) => <Round key={s.step} step={s} claims={claims} ms={took.get(s.id ?? '')?.duration_ms} open={open} />)}
      </ol>
      <Heading>Why it stopped</Heading>
      <p className="text-[13px] text-muted">{run.stopped_because}</p>
      {!!run.stop?.open_questions.length && <><Heading>Still open</Heading><Bullets items={[...new Set(run.stop.open_questions)]} /></>}
      {(run.change_history ?? []).map((h) => (
        <div key={h.component}>
          <Heading>{`Change history of ${h.component}: ${words(h.coverage)}`}</Heading>
          <p className="break-words text-[13px] text-muted">{Object.entries(h.states).map(([name, state]) => `${name}: ${words(state)}`).join(', ')}</p>
          {h.missing.length > 0 && <Bullets items={h.missing} />}
        </div>
      ))}
      {!!run.known_limitations?.length && <><Heading>Known limitations</Heading><Bullets items={run.known_limitations} /></>}
      {unusable.length > 0 && <><Heading>Could not be used</Heading><Bullets items={unusable.map((s) => `${s.source_id}: ${s.status}. ${s.detail}`)} /></>}
      {actions.length > 0 && (
        <details className="mt-5 text-[13px]">
          <summary className="cursor-pointer text-muted">Action log ({actions.length})</summary>
          <div className="mt-2 max-h-96 overflow-auto">
            <table className="w-full min-w-[560px] text-left text-xs">
              <thead className="text-faint"><tr>{['', 'Step', 'Who', 'Did', 'Detail'].map((h) => <th key={h} className="pb-1.5 pr-3 font-normal">{h}</th>)}</tr></thead>
              <tbody className="divide-y divide-line text-muted">
                {actions.map((a) => (
                  <tr key={a.id} className="align-top">
                    <td className="py-1 pr-3 font-mono text-faint">{a.id}</td><td className="py-1 pr-3 font-mono">{a.step ?? ''}</td><td className="whitespace-nowrap py-1 pr-3">{WHO[a.agent] ?? a.agent}</td>
                    <td className={cx('whitespace-nowrap py-1 pr-3', a.tool_call && 'text-info', a.status === 'FAILED' && 'text-danger')}>{words(a.action)}</td><td className="break-words py-1">{a.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </Card>
  );
}

function Round({ step: s, claims, ms, open }: { step: Step; claims: Map<string, string>; ms?: number; open: Open }) {
  const usable = !s.outcome || s.outcome === 'READ'; // packages of earlier versions do not say
  const moved = s.hypothesis_changes ?? [];
  return (
    <li className={cx('grid grid-cols-[28px_minmax(0,1fr)] gap-2 border-l-2 pl-3 text-[13px]', s.changed ? 'border-accent' : 'border-line')}>
      <span className="font-mono text-faint">{s.step}</span>
      <div className="min-w-0 space-y-1 break-words">
        <p className="font-medium">{s.question}</p>
        <p className="text-muted">
          {s.tool && <span className="font-mono text-xs text-info">{s.tool} </span>}<span className="font-mono text-xs text-fg">{s.source}</span>. {s.why}
        </p>
        {s.provenance?.via?.startsWith('GET ') && <p className="break-all font-mono text-[11px] text-faint">{s.provenance.via}{(s.provenance.requests ?? 1) > 1 && `, asked ${s.provenance.requests} times`}{ms !== undefined && `, ${ms} ms`}</p>}
        <p className={usable ? 'text-muted' : 'text-warn'}>{s.found} <span className="text-fg">{s.effect}</span>{usable && !!s.evidence?.length && <Cite ids={s.evidence.slice(0, 3)} onOpen={open} />}</p>
        {moved.length > 0 && (
          <ul className="space-y-0.5 text-xs text-muted">
            {moved.map((c) => <li key={c.id}><span className="font-mono text-faint">{c.id}</span> <span className={STATUS[c.to][1]}>{c.from ? `${STATUS[c.from][0]} → ` : 'new, '}{STATUS[c.to][0]}</span> {claims.get(c.id)}</li>)}
          </ul>
        )}
        {s.changed && <p className="text-xs"><span className="text-faint">Diagnosis now: </span>{s.after}</p>}
      </div>
    </li>
  );
}
