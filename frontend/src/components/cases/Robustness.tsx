import type { Package } from '../../services/api/review';
import { holds, REMOVAL, robustness } from '../../utils/investigation';
import { cx } from '../../utils/format';
import { EmptyState } from '../common/States';

const TONE = { ok: 'text-ok', warn: 'text-warn', danger: 'text-danger' } as const;
const FILL = { ok: 'bg-ok', warn: 'bg-warn', danger: 'bg-danger' } as const;
const STATUS: Record<string, [string, string]> = {
  Stable: ['text-ok', 'No single origin decides the conclusion.'],
  Fragile: ['text-warn', 'At least one origin carries the whole conclusion.'],
  Unstable: ['text-danger', 'Removing an origin leads to a different answer.'],
};

/** Each origin was removed and the case diagnosed again. A count of tests, never a likelihood. */
export function Robustness({ pkg }: { pkg: Package }) {
  const r = robustness(pkg);
  if (!r.available) return <EmptyState title="No evidence-removal test" description={r.reason} />;
  return (
    <>
      <div className="flex flex-wrap items-start gap-x-8 gap-y-3">
        <div><p className="text-xs text-faint">Status</p><p className={cx('text-xl font-semibold', STATUS[r.status][0])}>{r.status}</p></div>
        <div>
          <p className="text-xs text-faint">Removals survived</p>
          <p className="flex items-center gap-3 text-xl font-semibold">{r.survived} of {r.total}<span className="flex gap-1" aria-hidden>{r.removals.map((x) => <i key={x.origin} className={cx('h-4 w-4 rounded-[3px]', FILL[(REMOVAL[x.effect] ?? REMOVAL.CHANGES).tone], !holds(x) && 'opacity-80')} />)}</span></p>
        </div>
      </div>
      <p className="mt-3 text-[13px] leading-relaxed text-muted">{STATUS[r.status][1]} This counts repeated diagnoses. It is not the chance that the diagnosis is right, and it is separate from the confidence grade.</p>
      <ul className="mt-4 divide-y divide-line border-t border-line">
        {r.removals.map((x) => {
          const m = REMOVAL[x.effect] ?? { label: x.effect, tone: 'warn' as const };
          return (
            <li key={x.origin} className="grid gap-x-4 gap-y-0.5 py-2.5 text-[13px] sm:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
              <span className="min-w-0"><span className="text-faint">Without </span><span className="break-all font-medium">{x.origin}</span><span className="block text-xs text-faint">{x.records_removed} record{x.records_removed === 1 ? '' : 's'} removed{r.bearing.includes(x.origin) && <span className="text-accent">, load-bearing</span>}</span></span>
              <span className="min-w-0"><span className={cx('font-medium', TONE[m.tone])}>{m.label}</span><span className="block text-xs text-muted">{x.detail}</span></span>
            </li>
          );
        })}
      </ul>
    </>
  );
}

/** What new evidence would test the conclusion next. */
export function CouldChange({ pkg }: { pkg: Package }) {
  const asks = [...new Set([...pkg.missing_evidence, ...pkg.findings.flatMap((f) => f.hypotheses.filter((h) => h.status === 'UNRESOLVED').flatMap((h) => h.missing))])];
  return asks.length ? <ul className="space-y-2 text-[13px]">{asks.map((a) => <li key={a} className="flex gap-2.5"><span className="mt-[7px] h-1.5 w-1.5 shrink-0 rounded-full bg-warn" aria-hidden />{a}</li>)}</ul> : <p className="text-[13px] text-muted">No missing evidence was recorded.</p>;
}
