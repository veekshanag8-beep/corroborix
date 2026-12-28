import type { Anomaly, Finding, Hypothesis, Knowledge, Package } from '../../services/api/review';
import { cx } from '../../utils/format';
import { Card } from '../common/Card';
import { Cite } from './bits';
import { AgainstNormal } from './Insight';

type Open = (id: string) => void;
const LASTS: Record<Anomaly['persistence'], string> = { PERSISTENT: 'still abnormal', INTERMITTENT: 'comes and goes', RECOVERED: 'recovered', TRANSIENT: 'one reading' };
const STATUS: Record<Hypothesis['status'], [string, string]> = {
  SELECTED: ['Selected', 'text-ok'], LEADING: ['Leading, not proved', 'text-accent'], UNRESOLVED: ['Open', 'text-warn'], LESS_LIKELY: ['Less likely', 'text-muted'], REJECTED: ['Rejected', 'text-danger'],
};

/** The six responsibilities in order, with what each did for this case. */
export function Workflow({ pkg }: { pkg: Package }) {
  return (
    <ol className="grid gap-px overflow-hidden rounded-xl bg-line ring-1 ring-line sm:grid-cols-2 lg:grid-cols-3" aria-label="How this package was made">
      {pkg.workflow.map((s, i) => (
        <li key={s.stage} className="bg-surface p-3">
          <p className="text-[13px] font-medium">{i + 1}. {s.stage}</p>
          <p className="mt-0.5 text-xs leading-relaxed text-muted">{s.did}</p>
        </li>
      ))}
    </ol>
  );
}

export function Signals({ pkg, open }: { pkg: Package; open: Open }) {
  if (!pkg.anomalies.length) return null;
  return (
    <Card title="Abnormal signals" subtitle="Earliest first. Solid mark: normal. Dashed mark: limit.">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[560px] text-left text-[13px]">
          <thead className="text-xs text-faint"><tr>{['First seen', 'Signal', 'Observed', 'Normal', 'Limit', ''].map((h) => <th key={h} className="pb-2 pr-3 font-normal">{h}</th>)}</tr></thead>
          <tbody className="divide-y divide-line">
            {pkg.anomalies.slice(0, 12).map((a, i) => (
              <tr key={i} title={a.why} className={cx('align-top', a.incident === null && 'opacity-60')}>
                <td className="ui-ts py-2 pr-3 text-xs">{a.first_deviation?.slice(11, 19) ?? 'unknown'}{a.earliest && <span className="block text-accent">first</span>}</td>
                <td className="py-2 pr-3"><span className="break-all">{a.component}</span><span className="block break-all text-xs text-muted">{a.signal}, {a.class}</span><Cite ids={a.evidence.slice(0, 2)} onOpen={open} /></td>
                <td className={cx('py-2 pr-3 font-mono text-xs', a.harmful && a.incident !== null && 'text-danger')}>{a.observed}<AgainstNormal observed={a.observed} baseline={a.baseline} threshold={a.threshold} bad={a.harmful && a.incident !== null} /></td>
                <td className="py-2 pr-3 font-mono text-xs">{a.baseline}</td>
                <td className="py-2 pr-3 font-mono text-xs">{a.threshold}</td>
                <td className="py-2 text-xs text-muted">{LASTS[a.persistence]}{a.incident === null && ', not part of this incident'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

export function TraceTimes({ pkg, open }: { pkg: Package; open: Open }) {
  const t = pkg.traces;
  if (!t.spans) return null;
  const top = Math.max(...t.own_time.map((o) => o.now_ms), 1);
  return (
    <Card title="Where the time goes" subtitle={`${t.spans} spans in ${t.traces} traces. Time spent in calls to others is not counted.`}>
      <ul className="space-y-3 text-[13px]">
        {t.own_time.slice(0, 6).map((o, i) => (
          <li key={i}>
            <div className="flex flex-wrap justify-between gap-x-3"><span className="min-w-0 break-words">{o.service}, <span className="text-muted">{o.operation}</span></span><span className={cx('font-mono text-xs', o.abnormal ? 'text-danger' : 'text-muted')}>{o.normal_ms} ms, now {o.now_ms} ms</span></div>
            <div className="mt-1 h-1.5 rounded bg-raised" aria-hidden><div className={cx('h-full rounded', o.abnormal ? 'bg-danger' : 'bg-line-strong')} style={{ width: `${Math.max(1, (100 * o.now_ms) / top)}%` }} /></div>
            {o.abnormal && <Cite ids={o.evidence.slice(0, 3)} onOpen={open} />}
          </li>
        ))}
      </ul>
      {t.critical_path.length > 0 && <p className="mt-4 break-words text-[13px] text-muted">Slowest recent trace: {t.critical_path.map((s) => `${s.calls ?? s.service} (${s.duration_ms} ms)`).join(' > ')}</p>}
      {t.problems.map((p, i) => <p key={i} className="mt-2 text-[13px] text-warn">Incomplete: {p.count} {p.statement}</p>)}
    </Card>
  );
}

export function Hypotheses({ finding, open }: { finding: Finding; open: Open }) {
  return (
    <Card title="Explanations compared">
      <ul className="space-y-4 text-[13px]">
        {finding.hypotheses.map((h) => (
          <li key={h.id} className="grid gap-x-3 gap-y-1 sm:grid-cols-[130px_minmax(0,1fr)]">
            <span className={STATUS[h.status][1]}>{h.id} {STATUS[h.status][0]}</span>
            <div className="min-w-0 break-words">
              <p>{h.statement}</p>
              <p className="text-muted">{h.reason}</p>
              {h.missing.length > 0 && <p className="text-muted">Missing: {h.missing.join('. ')}</p>}
              {h.supporting_evidence.length > 0 && <div className="mt-1 text-xs text-faint">For<Cite ids={h.supporting_evidence.slice(0, 3)} onOpen={open} /></div>}
              {h.contradicting_evidence.length > 0 && <div className="mt-1 text-xs text-faint">Against<Cite ids={h.contradicting_evidence.slice(0, 3)} onOpen={open} /></div>}
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}

const KNOWN: [keyof Knowledge, string][] = [['observed_facts', 'Observed'], ['inferences', 'Concluded'], ['assumptions', 'Taken for granted'], ['unknowns', 'Not known']];
export function Known({ finding }: { finding: Finding }) {
  const v = finding.verification;
  const passed = v.checks.filter((c) => c.result === 'PASS').length;
  return (
    <Card title="What is known, and what is not" actions={<span className={cx('text-xs', v.result === 'FAIL' ? 'text-danger' : v.result === 'WARN' ? 'text-warn' : 'text-ok')}>{passed} of {v.checks.length} evidence checks passed</span>}>
      <div className="grid gap-4 md:grid-cols-2">
        {KNOWN.map(([key, title]) => finding.knowledge[key].length > 0 && (
          <div key={key} className="min-w-0"><h3 className="mb-1.5 text-[13px] font-medium">{title}</h3><ul className="list-disc space-y-1 break-words pl-4 text-[13px] leading-relaxed text-muted">{finding.knowledge[key].filter((c) => c.statement !== finding.root_cause).slice(0, 6).map((c, i) => <li key={i}>{c.statement}</li>)}</ul></div>
        ))}
      </div>
      {v.checks.filter((c) => c.result !== 'PASS').map((c) => <p key={c.check} className={cx('mt-3 text-[13px]', c.result === 'FAIL' ? 'text-danger' : 'text-warn')}>{c.check}: {c.detail}</p>)}
    </Card>
  );
}
