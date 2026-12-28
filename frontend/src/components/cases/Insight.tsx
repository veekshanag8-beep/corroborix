import { useState, type ReactNode } from 'react';
import { ArrowRight, Crosshair, Radar } from 'lucide-react';
import type { Confidence, Finding, Package } from '../../services/api/review';
import { COLOR } from '../../theme/tokens';
import { readings } from '../../utils/cases';
import { cx, fmtDateTime, fmtTime } from '../../utils/format';
import { ReadingChart } from '../charts/CaseCharts';
import { GRADE_COLOR } from '../common/Badges';
import { Card } from '../common/Card';
import { Cite } from './bits';

type Open = (id: string) => void;

export const CAUSE_TITLE: Record<string, string> = {
  IDENTIFIED: 'Root cause', SUSPECTED: 'Suspected cause, not proved', AMBIGUOUS: 'Several causes fit', MECHANISM_ONLY: 'What failed. The cause is not established', UNDETERMINED: 'The cause is not established',
};

/** Points earned out of the points possible. The score is a checklist total, so it is never drawn as a percentage. */
export function ScoreRing({ of: { grade, score, rubric }, size = 76 }: { of: Pick<Confidence, 'grade' | 'score' | 'rubric'>; size?: number }) {
  const possible = rubric.reduce((n, r) => n + r.possible, 0) || 1;
  const r = 32;
  const turn = 2 * Math.PI * r;
  return (
    <svg width={size} height={size} viewBox="0 0 80 80" className="shrink-0" role="img" aria-label={`${grade.toLowerCase()} confidence, score ${score.toFixed(2)} of ${possible.toFixed(2)}`}>
      <circle cx="40" cy="40" r={r} fill="none" stroke={COLOR.raised} strokeWidth="6" />
      <circle cx="40" cy="40" r={r} fill="none" stroke={GRADE_COLOR[grade]} strokeWidth="6" strokeLinecap="round" strokeDasharray={`${(turn * score) / possible} ${turn}`} transform="rotate(-90 40 40)" />
      <text x="40" y="41" textAnchor="middle" fill={COLOR.fg} fontSize="18" fontWeight="600">{score.toFixed(2)}</text>
      <text x="40" y="54" textAnchor="middle" fill={COLOR.faint} fontSize="9">of {possible.toFixed(2)}</text>
    </svg>
  );
}

/** Which rules earned the points, and which did not. */
export function Rubric({ rows }: { rows: Confidence['rubric'] }) {
  return (
    <ul className="space-y-2.5 text-[13px]">
      {rows.map((p) => (
        <li key={p.criterion} title={p.reason}>
          <div className="flex justify-between gap-3"><span className={p.earned ? '' : 'text-faint'}>{p.criterion}</span><span className={cx('shrink-0 font-mono text-xs', p.earned < p.possible ? 'text-warn' : 'text-muted')}>{p.earned} / {p.possible}</span></div>
          <div className="mt-1 h-1 rounded-full bg-raised" aria-hidden><div className={cx('h-full rounded-full', p.earned < p.possible ? 'bg-warn' : 'bg-accent')} style={{ width: `${(100 * p.earned) / (p.possible || 1)}%` }} /></div>
        </li>
      ))}
    </ul>
  );
}

/** What was seen: the finding's symptoms and affected services, then its abnormal signals, else the first alert. A service only at risk is not a symptom. */
export function symptomsOf(pkg: Package, finding: Finding): { text: string; at: string | null; evidence: string[] }[] {
  const seen = finding.causal_chain.filter((l) => (l.role === 'symptom' || l.role === 'impact') && l.at).map((l) => ({ text: l.statement, at: l.at, evidence: l.evidence }));
  if (seen.length > 1) return seen;
  const mine = pkg.findings.indexOf(finding) + 1;
  const signals = pkg.anomalies
    .filter((a) => a.harmful && a.incident === mine && !seen.some((s) => s.text.includes(a.signal)))
    .map((a) => ({ text: `${a.component}: ${a.signal} is ${a.observed}, normally ${a.baseline}`, at: a.first_deviation, evidence: a.evidence.slice(0, 2) }));
  const all = [...seen, ...signals];
  return all.length ? all : pkg.signal.map((s) => ({ text: s.text, at: s.at, evidence: s.evidence }));
}

/** Symptoms on the left, the suspected cause on the right. They are different claims with different proof. */
export function SymptomToCause({ pkg, finding, open, limit = 4, footer }: { pkg: Package; finding: Finding; open?: Open; limit?: number; footer?: ReactNode }) {
  const symptoms = symptomsOf(pkg, finding);
  return (
    <div className="grid items-stretch gap-3 lg:grid-cols-[minmax(0,1fr)_28px_minmax(0,1.15fr)]">
      <section className="min-w-0 rounded-xl p-4 ui-panel">
        <h2 className="flex items-center gap-2 ui-label text-warn"><Radar className="h-3.5 w-3.5" aria-hidden /> Detected symptoms</h2>
        <p className="mt-1 text-xs text-faint">What was observed going wrong.</p>
        <ul className="mt-3 space-y-3">
          {symptoms.slice(0, limit).map((s, i) => (
            <li key={i} className="grid grid-cols-[58px_minmax(0,1fr)] gap-2 text-[13px] leading-relaxed">
              <span className="pt-px font-mono text-xs text-faint">{fmtTime(s.at, true)}</span>
              <span className="min-w-0 break-words">{s.text}{open && <Cite ids={s.evidence.slice(0, 2)} onOpen={open} />}</span>
            </li>
          ))}
        </ul>
        {symptoms.length > limit && <p className="mt-3 text-xs text-faint">and {symptoms.length - limit} more in the causal chain</p>}
        {!symptoms.length && <p className="mt-3 text-[13px] text-muted">No separate symptom was recorded.</p>}
      </section>
      <div className="flex items-center justify-center text-accent" aria-hidden><ArrowRight className="h-5 w-5 rotate-90 lg:rotate-0" /></div>
      <section className="flex min-w-0 flex-col rounded-xl p-4 ui-panel-gold">
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <h2 className="flex items-center gap-2 ui-label text-accent"><Crosshair className="h-3.5 w-3.5 shrink-0" aria-hidden /> {CAUSE_TITLE[finding.root_cause_status] ?? 'Finding'}</h2>
            <p className="mt-1 text-xs text-faint">Why it happened, in <span className="font-mono">{finding.failure_domain_title.toLowerCase()}</span>.</p>
          </div>
          <ScoreRing of={finding.confidence} />
        </div>
        <p className="mt-2 break-words text-[15px] leading-relaxed">{finding.root_cause}</p>
        {finding.contradicting_evidence.map((c, i) => <div key={i} className="mt-3 text-[13px] text-warn">Speaks against it: {c.statement}{open && <Cite ids={c.evidence} onOpen={open} />}</div>)}
        {footer && <div className="mt-auto pt-4">{footer}</div>}
      </section>
    </div>
  );
}

/** Metric readings from the evidence, as charts that share one time cursor. */
export function Readings({ pkg, open }: { pkg: Package; open: Open }) {
  const all = readings(pkg);
  if (!all.length) return null;
  return (
    <Card title="Metric readings" subtitle="Readings kept as evidence. Select a dot to open its record.">
      <div className="grid gap-x-6 gap-y-5 md:grid-cols-2">{all.slice(0, 6).map((s) => <ReadingChart key={s.component + s.metric} series={s} open={open} />)}</div>
    </Card>
  );
}

const KINDS: Record<string, [string, string]> = {
  signal: ['Alert', COLOR.danger], change: ['Change', COLOR.accent], config: ['Setting', COLOR.accentDeep], metric: ['Metric', COLOR.warn], log: ['Log', COLOR.series2], trace: ['Trace', COLOR.muted], run: ['Run', COLOR.info],
};
const kindOf = (k: string): [string, string] => KINDS[k] ?? [k.replace(/_/g, ' '), COLOR.faint];
const FIRST = 8;
/** The time is already in its own column, and a span is best read as its operation and duration. */
function readable(kind: string, text: string) {
  const span = kind === 'trace' ? /operation=(.+?), start_time=.*duration_ms=([\d.]+)(?:, status=(\w+))?/.exec(text) : null;
  return span ? `${span[1]}, ${span[2]} ms${span[3] && span[3] !== 'OK' ? `, ${span[3]}` : ''}` : text.replace(/^\d{4}-\d\d-\d\dT[\d:.]+Z\s+/, '');
}

/** Everything that happened, in order: a lane for each kind of record, then the list. */
export function EventTimeline({ pkg, open }: { pkg: Package; open: Open }) {
  const [hidden, setHidden] = useState<string[]>([]);
  const [all, setAll] = useState(false);
  const events = pkg.timeline.filter((e) => Number.isFinite(Date.parse(e.at)));
  if (!events.length) return null;
  const kinds = [...new Set(events.map((e) => e.kind))];
  const shown = events.filter((e) => !hidden.includes(e.kind));
  const times = events.map((e) => Date.parse(e.at));
  const start = Math.min(...times);
  const width = Math.max(...times) - start || 1;
  const place = (at: string) => `${((Date.parse(at) - start) / width) * 100}%`;
  return (
    <Card id="timeline" title="Timeline" subtitle={`${fmtDateTime(new Date(start).toISOString())} to ${fmtDateTime(new Date(start + width).toISOString())}`}>
      <div role="group" aria-label="Kinds of record" className="space-y-1">
        {kinds.map((k) => {
          const [label, color] = kindOf(k);
          const off = hidden.includes(k);
          return (
            <div key={k} className="grid grid-cols-[104px_minmax(0,1fr)] items-center gap-3">
              <button type="button" aria-pressed={!off} onClick={() => setHidden(off ? hidden.filter((x) => x !== k) : [...hidden, k])} title={off ? `Show ${label.toLowerCase()} records` : `Hide ${label.toLowerCase()} records`} className={cx('flex h-7 items-center gap-2 rounded-md px-2 text-left text-xs capitalize hover:bg-raised', off ? 'text-faint line-through' : 'text-muted')}>
                <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: off ? COLOR.lineStrong : color }} aria-hidden />{label}<span className="ml-auto font-mono text-faint">{events.filter((e) => e.kind === k).length}</span>
              </button>
              <div className={cx('relative mx-2 h-7 border-b border-line transition-opacity', off && 'opacity-20')}>
                {events.filter((e) => e.kind === k).map((e, i) => (
                  <button key={i} type="button" tabIndex={-1} aria-hidden onClick={() => open(e.evidence)} title={`${fmtTime(e.at, true)} UTC, ${readable(e.kind, e.text).slice(0, 160)}`} className="group absolute top-0 flex h-7 w-6 -translate-x-1/2 items-center justify-center" style={{ left: place(e.at) }}>
                    <span className="h-2.5 w-2.5 rounded-full ring-2 ring-surface transition-transform group-hover:scale-150" style={{ background: color }} />
                  </button>
                ))}
              </div>
            </div>
          );
        })}
      </div>
      <ol className="mt-4 border-t border-line pt-3">
        {shown.slice(0, all ? undefined : FIRST).map((e, i) => (
          <li key={i} className="grid grid-cols-[62px_minmax(0,1fr)] gap-3 rounded-md px-2 py-1.5 text-[13px] hover:bg-raised/50">
            <span className="pt-0.5 font-mono text-xs text-faint">{fmtTime(e.at, true)}</span>
            <div className="flex min-w-0 items-start gap-2">
              <span className="mt-[7px] h-1.5 w-1.5 shrink-0 rounded-full" style={{ background: kindOf(e.kind)[1] }} aria-hidden />
              <button type="button" onClick={() => open(e.evidence)} className="min-w-0 text-left"><span className="text-xs text-faint">{kindOf(e.kind)[0]}{e.component && `, ${e.component}`}</span><span className="line-clamp-2 break-words text-muted hover:text-fg">{readable(e.kind, e.text)}</span></button>
            </div>
          </li>
        ))}
      </ol>
      {!shown.length && <p className="py-4 text-center text-[13px] text-faint">Every kind of record is hidden.</p>}
      {shown.length > FIRST && <button type="button" onClick={() => setAll(!all)} className="mt-2 px-2 text-[13px] text-accent hover:underline">{all ? 'Show fewer' : `Show all ${shown.length} records`}</button>}
    </Card>
  );
}

/** A small bar: where a reading stands against its normal value and its limit. */
export function AgainstNormal({ observed, baseline, threshold, bad }: { observed: number | string; baseline: number | string; threshold: number | string; bad: boolean }) {
  const [o, b, t] = [observed, baseline, threshold].map((v) => (typeof v === 'number' ? v : NaN));
  if (![o, b, t].every((v) => Number.isFinite(v) && v >= 0)) return null;
  const top = Math.max(o, b, t) || 1;
  const at = (v: number) => `${(100 * v) / top}%`;
  return (
    <span className="relative mt-1.5 block h-2 w-full min-w-[110px] rounded-sm bg-raised" title={`Now ${o}. Normal ${b}. Limit ${t}.`} aria-hidden>
      <span className={cx('block h-full rounded-sm', bad ? 'bg-danger' : 'bg-accent')} style={{ width: at(o) }} />
      <span className="absolute -inset-y-0.5 w-0.5 bg-fg" style={{ left: `min(calc(100% - 2px), ${at(b)})` }} />
      <span className="absolute -inset-y-0.5 border-l border-dashed border-fg" style={{ left: `min(calc(100% - 2px), ${at(t)})` }} />
    </span>
  );
}
