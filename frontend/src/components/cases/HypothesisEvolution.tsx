import type { LedgerEntry, LedgerStatus, Package } from '../../services/api/review';
import { cx } from '../../utils/format';
import { ConfidenceBadge } from '../common/Badges';
import { Card } from '../common/Card';
import { Cite } from './bits';

export const LEDGER_STATUS: Record<LedgerStatus, [string, string]> = {
  SELECTED: ['selected', 'text-ok'], LEADING: ['leading', 'text-accent'], UNRESOLVED: ['open', 'text-warn'], LESS_LIKELY: ['less likely', 'text-muted'], REJECTED: ['rejected', 'text-danger'], WITHDRAWN: ['withdrawn', 'text-faint'],
};
const ORDER = Object.keys(LEDGER_STATUS) as LedgerStatus[];
const CAUSE: Record<string, string> = {
  IDENTIFIED: 'cause identified', SUSPECTED: 'cause suspected, not proved', AMBIGUOUS: 'several causes fit', MECHANISM_ONLY: 'cause not established', UNDETERMINED: 'cause not established',
};
const when = (step: number) => (step === 0 ? 'Before the first read' : `Read ${step}`);
const leads = (h: LedgerEntry) => h.status === 'SELECTED' || h.status === 'LEADING';

/** How the answer formed: the grade after each read that moved it, and what became of every explanation. */
export function HypothesisEvolution({ pkg, open }: { pkg: Package; open: (id: string) => void }) {
  const { hypotheses, leading_explanations: leaders } = pkg.investigation;
  if (!hypotheses) return <Card title="How the explanations changed"><p className="text-[13px] text-muted">Not recorded. This package was made by an earlier version.</p></Card>;
  const rows = [...hypotheses].sort((a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status));
  const lead = rows.filter(leads);
  const rest = rows.filter((h) => !leads(h));
  const several = new Set(rows.map((h) => h.finding)).size > 1;
  return (
    <Card title="How the explanations changed" subtitle={`${rows.length} considered, ${rest.filter((h) => h.status === 'REJECTED').length} rejected, ${rest.filter((h) => h.status === 'WITHDRAWN').length} withdrawn`}>
      <h3 className="mb-2 text-[13px] font-medium">Confidence in the leading explanation</h3>
      {leaders?.length ? (
        <ol className="space-y-2" aria-label="Confidence by read">
          {leaders.map((l, i) => (
            <li key={i} className="grid grid-cols-[84px_minmax(0,1fr)] gap-3 text-[13px]">
              <span className="text-faint">{when(l.step)}</span>
              <div className="min-w-0 break-words"><ConfidenceBadge grade={l.grade} /> <span>{l.component}</span><span className="text-muted">: {(l.mechanism ?? 'failure not explained').replace(/_/g, ' ')}, {CAUSE[l.cause_status] ?? l.cause_status}.{l.trigger && ` ${l.trigger}.`}</span></div>
            </li>
          ))}
        </ol>
      ) : <p className="text-[13px] text-muted">No explanation ever led, so there is no grade.</p>}
      <h3 className="mb-2 mt-5 text-[13px] font-medium">Leading explanation</h3>
      {lead.length ? <Entries rows={lead} several={several} open={open} label="Leading explanation" /> : <p className="text-[13px] text-muted">None. The evidence singles out no explanation.</p>}
      {rest.length > 0 && <><h3 className="mb-2 mt-5 text-[13px] font-medium">Alternatives</h3><Entries rows={rest} several={several} open={open} label="Alternative explanations" /></>}
    </Card>
  );
}

function Entries({ rows, several, open, label }: { rows: LedgerEntry[]; several: boolean; open: (id: string) => void; label: string }) {
  return (
    <ul className="space-y-4 text-[13px]" aria-label={label}>
      {rows.map((h) => (
        <li key={h.id} className={cx('min-w-0 break-words border-l-2 pl-3', leads(h) ? 'border-accent' : 'border-line')}>
          <p><span className="font-mono text-xs text-faint">{h.id}</span> <span className={LEDGER_STATUS[h.status][1]}>{LEDGER_STATUS[h.status][0]}</span> {h.statement}{several && h.finding && <span className="text-faint"> (about {h.finding})</span>}</p>
          {h.history?.length ? (
            <ol className="mt-1 space-y-0.5 text-xs text-muted">
              {h.history.map((m, i) => <li key={i}><span className="text-faint">{when(m.step)}:</span> <span className={LEDGER_STATUS[m.status][1]}>{LEDGER_STATUS[m.status][0]}</span>. {m.reason}</li>)}
            </ol>
          ) : <p className="mt-1 text-xs text-muted">{h.reason}</p>}
          {h.supporting_evidence.length > 0 && <div className="mt-1 text-xs text-faint">For<Cite ids={h.supporting_evidence} onOpen={open} /></div>}
          {h.contradicting_evidence.length > 0 && <div className="mt-1 text-xs text-faint">Against<Cite ids={h.contradicting_evidence} onOpen={open} /></div>}
          {h.status !== 'WITHDRAWN' && h.missing.length > 0 && <p className="mt-1 text-xs text-muted">Missing: {h.missing.join('. ')}</p>}
        </li>
      ))}
    </ul>
  );
}
