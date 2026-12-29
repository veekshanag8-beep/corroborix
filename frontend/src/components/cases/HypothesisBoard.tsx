import { Check as Tick, CircleHelp, Minus, X } from 'lucide-react';
import type { Check, Finding, Hypothesis, Package } from '../../services/api/review';
import { checksOf, doubtsOf, type Doubt } from '../../utils/investigation';
import { cx } from '../../utils/format';
import { BADGE, ConfidenceBadge } from '../common/Badges';
import { Cite } from './bits';

type Open = (id: string) => void;
const STATUS: Record<Hypothesis['status'], [string, string]> = {
  SELECTED: ['Leading', 'text-accent ring-accent/50'], LEADING: ['Leading, not proved', 'text-accent ring-accent/50'], UNRESOLVED: ['Unresolved', 'text-warn ring-warn/40'],
  LESS_LIKELY: ['Less likely', 'text-muted ring-line-strong'], REJECTED: ['Ruled out', 'text-danger ring-danger/40'],
};
const TEST: Record<string, string> = { order: 'It came first', place: 'It is in the right place', compatibility: 'It can cause this failure', counterfactual: 'Without it, no failure' };
const RESULT: Record<Check['result'], [string, string, typeof Tick]> = {
  PASS: ['Passed', 'text-ok', Tick], SUPPORTED: ['Supported', 'text-ok', Tick], UNKNOWN: ['Unresolved', 'text-warn', CircleHelp], FAIL: ['Failed', 'text-danger', X],
};
const leads = (h: Hypothesis) => h.status === 'SELECTED' || h.status === 'LEADING';

/** The explanations side by side, judged by the same tests. */
export function HypothesisBoard({ finding, open, limit }: { finding: Finding; open?: Open; limit?: number }) {
  const all = [...finding.hypotheses].sort((a, b) => Number(leads(b)) - Number(leads(a)));
  if (!all.length) return <p className="ui-panel p-4 text-[13px] text-muted">No competing explanation was recorded for this incident.</p>;
  const shown = all.slice(0, limit);
  return (
    <>
      <ul className="grid gap-3 [grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr))]" aria-label="Hypotheses compared">
        {shown.map((h) => <HypothesisCard key={h.id} h={h} finding={finding} open={open} />)}
      </ul>
      {all.length > shown.length && <p className="mt-2 text-xs text-faint">{all.length - shown.length} more in the full comparison.</p>}
    </>
  );
}

function HypothesisCard({ h, finding, open }: { h: Hypothesis; finding: Finding; open?: Open }) {
  const lead = leads(h);
  const checks = checksOf(finding, h);
  const thin = !h.supporting_evidence.length && !h.contradicting_evidence.length;
  return (
    <li className={cx('ui-spot ui-lift flex min-w-0 flex-col p-4', lead ? 'ui-panel-gold' : 'ui-panel')}>
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono text-xs text-faint">{h.id}</span>
        <span className={cx(BADGE, 'ring-1 ring-inset', STATUS[h.status][1])}>{STATUS[h.status][0]}</span>
        <span className="ml-auto text-xs text-faint">{lead ? <ConfidenceBadge grade={finding.confidence.grade} /> : 'Not graded'}</span>
      </div>
      <h3 className="mt-3 break-words text-[14.5px] font-medium leading-relaxed">{h.statement}</h3>
      <p className="mt-1 break-words text-[13px] leading-relaxed text-muted">{h.reason}</p>

      {checks.length > 0 && (
        <ul className="mt-4 grid grid-cols-2 gap-x-4 gap-y-1.5 border-t border-line pt-3" aria-label={`Tests of ${h.id}`}>
          {checks.map((c) => {
            const [label, tone, Icon] = RESULT[c.result];
            return <li key={c.name} title={c.explanation} className={cx('flex items-start gap-1.5 text-xs', c.result === 'FAIL' ? 'text-fg' : 'text-muted')}><Icon className={cx('mt-px h-3.5 w-3.5 shrink-0', tone)} aria-label={label} />{TEST[c.name] ?? c.name}</li>;
          })}
        </ul>
      )}

      <dl className="mt-auto pt-4">
        <Row label="Supporting evidence" ids={h.supporting_evidence} tone="text-ok" open={open} />
        <Row label="Contradicting evidence" ids={h.contradicting_evidence} tone="text-danger" open={open} />
        <div className="flex gap-3 border-t border-line py-2 text-[13px]">
          <dt className="flex-1 text-muted">{thin ? 'Insufficient evidence' : 'Unresolved'}{h.missing.length > 0 && <span className="mt-0.5 block text-xs text-warn">{h.missing.join('. ')}</span>}</dt>
          <dd className={cx('font-mono', h.missing.length ? 'text-warn' : 'text-faint')}>{h.missing.length}</dd>
        </div>
      </dl>
    </li>
  );
}

function Row({ label, ids, tone, open }: { label: string; ids: string[]; tone: string; open?: Open }) {
  return (
    <div className="flex gap-3 border-t border-line py-2 text-[13px]">
      <dt className="min-w-0 flex-1 text-muted">{label}{open && <Cite ids={ids.slice(0, 3)} onOpen={open} />}</dt>
      <dd className={cx('font-mono', ids.length ? tone : 'text-faint')}>{ids.length}</dd>
    </div>
  );
}

const DOUBT: Record<Doubt['kind'], string> = { 'Contradicting evidence': 'text-danger', Unresolved: 'text-warn', 'Insufficient evidence': 'text-warn', 'Load-bearing': 'text-accent' };

/** The case for the leading explanation and the case against it, given equal room. */
export function BeliefAndDoubt({ pkg, finding, open, limit }: { pkg: Package; finding: Finding; open?: Open; limit?: number }) {
  const passed = finding.cause_checks.filter((c) => c.result === 'PASS' || c.result === 'SUPPORTED');
  const doubts = doubtsOf(pkg, finding);
  return (
    <div className="grid gap-px overflow-hidden rounded-lg border border-line bg-line lg:grid-cols-2">
      <section className="min-w-0 bg-surface p-4">
        <h3 className="flex items-center gap-2 text-sm font-semibold"><Tick className="h-4 w-4 text-ok" aria-hidden />Why we believe it</h3>
        <ul className="mt-3 space-y-2.5 text-[13px] leading-relaxed">
          {passed.map((c) => <li key={c.name} className="break-words"><span className="block text-xs text-faint">{TEST[c.name] ?? c.name}</span>{c.explanation}{open && <Cite ids={c.evidence.slice(0, 2)} onOpen={open} />}</li>)}
          {!passed.length && <li className="text-muted">No test supports this explanation yet.</li>}
        </ul>
      </section>
      <section className="min-w-0 bg-surface p-4">
        <h3 className="flex items-center gap-2 text-sm font-semibold"><CircleHelp className="h-4 w-4 text-warn" aria-hidden />Why it might be wrong</h3>
        <ul className="mt-3 space-y-2.5 text-[13px] leading-relaxed">
          {doubts.slice(0, limit).map((d, i) => <li key={i} className="break-words"><span className={cx('block text-xs', DOUBT[d.kind])}>{d.kind}</span>{d.text}{open && <Cite ids={d.evidence.slice(0, 2)} onOpen={open} />}</li>)}
          {!doubts.length && <li className="flex items-start gap-2 text-muted"><Minus className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />No open doubt was recorded. That is not proof.</li>}
        </ul>
        {limit && doubts.length > limit && <p className="mt-2 text-xs text-faint">and {doubts.length - limit} more</p>}
      </section>
    </div>
  );
}
