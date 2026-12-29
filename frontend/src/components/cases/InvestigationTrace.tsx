import type { Package, Step } from '../../services/api/review';
import { cx, fmtDateTime } from '../../utils/format';
import { BADGE } from '../common/Badges';
import { Card } from '../common/Card';
import { Cite } from './bits';
import { LEDGER_STATUS as STATUS } from './HypothesisEvolution';

type Open = (id: string) => void;
const OUTCOME: Record<NonNullable<Step['outcome']>, [string, string]> = {
  READ: ['retrieved', 'text-ok'], EMPTY: ['empty', 'text-warn'], UNUSABLE: ['unusable', 'text-danger'], FAILED: ['failed', 'text-danger'], REJECTED: ['rejected', 'text-danger'],
};
/** How a run ended. A package exists only after the run is over, so nothing here is ever still running. */
const ENDED: Record<string, [string, string]> = {
  SUFFICIENT: ['Finished', 'text-ok ring-ok/40'], ALL_READ: ['Finished', 'text-ok ring-ok/40'], NO_USEFUL_ACTION: ['Finished', 'text-ok ring-ok/40'], NO_NEW_INFORMATION: ['Finished', 'text-ok ring-ok/40'],
  READ_BUDGET: ['Stopped at a limit', 'text-warn ring-warn/40'], TIME_BUDGET: ['Stopped at a limit', 'text-warn ring-warn/40'],
  SOURCES_UNAVAILABLE: ['Finished without sources that could have answered', 'text-warn ring-warn/40'],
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
  const ended = run.stop && (ENDED[run.stop.code] ?? [words(run.stop.code), 'text-muted ring-line-strong']);
  return (
    <Card title="Investigation" subtitle={`${run.reads_used} of ${run.sources_available} sources read. ${run.model_usage.calls ? `${run.model_usage.calls} model calls.` : 'No AI model used.'}`} actions={ended && <span className={cx(BADGE, 'ring-1 ring-inset', ended[1])}>{ended[0]}</span>}>
      <p className="text-[13px] leading-relaxed text-muted">{run.method}</p>
      <dl className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Tally label="Tool calls" value={String(run.tool_calls ?? run.reads_used)} note="one read each" />
        <Tally label="Live requests" value={live ? String(run.requests_sent ?? 'not recorded') : '0'} note={live ? 'GET only' : 'evidence bundle'} />
        <Tally label="Reads in this case" value={`${run.reads_in_total ?? run.reads_used}${run.read_limit_in_total ? ` / ${run.read_limit_in_total}` : ''}`} note={`revision ${pkg.revision}`} />
        <Tally label="Changed the picture" value={run.steps.some((s) => s.changed === undefined) ? 'not recorded' : String(run.steps.filter((s) => s.changed).length)} note="of the reads" />
      </dl>
      {!!run.evidence_kept?.length && <p className="mt-3 text-[13px] text-muted">{run.evidence_kept.length} sources of earlier rounds were kept and not asked for again.</p>}
      <ol className="mt-5 space-y-5" aria-label="Investigation trace">
        {run.steps.map((s) => <Round key={s.step} step={s} claims={claims} took={took.get(s.id ?? '')} open={open} />)}
      </ol>
      {run.steps.length === 0 && <p className="text-[13px] text-muted">No source was read in this round.</p>}
      <Heading>Why it stopped</Heading>
      <p className="text-[13px] text-muted">{run.stopped_because}{run.stop && <span className="ml-1.5 font-mono text-[11px] text-faint">{run.stop.code}</span>}</p>
      {!!run.stop?.open_questions.length && <><Heading>Still open</Heading><Bullets items={[...new Set(run.stop.open_questions)]} /></>}
      {!!run.stop?.set_aside?.length && <><Heading>Set aside, because reads did not advance it</Heading><Bullets items={run.stop.set_aside} /></>}
      {!!run.stop?.not_read?.length && <details className="mt-4 text-[13px]"><summary className="cursor-pointer text-muted">Not read ({run.stop.not_read.length})</summary><div className="mt-2"><Bullets items={run.stop.not_read} /></div></details>}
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

function Round({ step: s, claims, took, open }: { step: Step; claims: Map<string, string>; took?: { at: string; duration_ms: number }; open: Open }) {
  const usable = !s.outcome || s.outcome === 'READ'; // packages of earlier versions do not say
  const moved = s.hypothesis_changes ?? [];
  return (
    <li className={cx('grid grid-cols-[28px_minmax(0,1fr)] gap-2 border-l-2 pl-3 text-[13px]', s.changed ? 'border-accent' : 'border-line')}>
      <span className="font-mono text-faint">{s.step}</span>
      <div className="min-w-0 space-y-1 break-words">
        <p className="font-medium">{s.question}</p>
        <p className="text-muted">
          <span className="text-faint">Requested </span>{s.tool && <span className="font-mono text-xs text-info">{s.tool} </span>}<span className="font-mono text-xs text-fg">{s.source}</span>. {s.why}
        </p>
        {s.provenance?.via?.startsWith('GET ') && <p className="break-all font-mono text-[11px] text-faint">{s.provenance.via}{(s.provenance.requests ?? 1) > 1 && `, asked ${s.provenance.requests} times`}{took && `, ${took.duration_ms} ms`}</p>}
        <p className={usable ? 'text-muted' : 'text-warn'}>{s.outcome && <span className={cx('mr-1.5 font-mono text-xs', OUTCOME[s.outcome]?.[1])} title={took?.at ? fmtDateTime(took.at) : undefined}>{OUTCOME[s.outcome]?.[0] ?? words(s.outcome)}</span>}{s.found} <span className="text-fg">{s.effect}</span>{usable && !!s.evidence?.length && <Cite ids={s.evidence.slice(0, 3)} onOpen={open} />}</p>
        {moved.length > 0 && (
          <ul className="space-y-0.5 text-xs text-muted">
            {moved.map((c) => <li key={c.id}><span className="font-mono text-faint">{c.id}</span> <span className={STATUS[c.to][1]}>{c.from ? `${STATUS[c.from][0]} → ` : 'new, '}{STATUS[c.to][0]}</span> {claims.get(c.id)}</li>)}
          </ul>
        )}
        {s.changed && <p className="text-xs"><span className="text-faint">Diagnosis now: </span>{s.after}</p>}
        {s.then?.startsWith('Continued') && <p className="text-xs text-faint">{s.then}</p>}
      </div>
    </li>
  );
}
