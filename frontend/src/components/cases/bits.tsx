import type { CaseState, Verdict } from '../../services/api/review';
import { cx } from '../../utils/format';
import { BADGE } from '../common/Badges';

const VERDICT: Record<Verdict, [string, string]> = {
  CONFIRMED_INCIDENT: ['Confirmed incident', 'text-danger ring-danger/40'],
  FALSE_ALARM: ['False alarm', 'text-ok ring-ok/40'],
  INSUFFICIENT_EVIDENCE: ['Insufficient evidence', 'text-warn ring-warn/40'],
};
const STATE: Record<CaseState, [string, string]> = {
  PENDING: ['Waiting for review', 'text-accent ring-accent/40'],
  APPROVED: ['Approved', 'text-ok ring-ok/40'],
  REJECTED: ['Rejected', 'text-danger ring-danger/40'],
  SENT_BACK: ['Sent back', 'text-info ring-info/40'],
};
const Tag = ({ of: [label, cls] }: { of: [string, string] }) => <span className={cx(BADGE, 'ring-1 ring-inset', cls)}>{label}</span>;
export const VerdictBadge = ({ value }: { value: Verdict }) => <Tag of={VERDICT[value]} />;
export const StateBadge = ({ value }: { value: CaseState }) => <Tag of={STATE[value]} />;
/** Live services and recorded files must never be confused. */
export const ModeBadge = ({ mode }: { mode: string }) => (
  <Tag of={mode === 'LIVE' ? ['Live services', 'text-ok ring-ok/40'] : ['Recorded files', 'text-muted ring-line-strong']} />
);

export function Cite({ ids, onOpen }: { ids: string[]; onOpen: (id: string) => void }) {
  if (!ids.length) return null;
  return (
    <span className="mt-1 flex flex-wrap gap-1.5">
      {ids.slice(0, 5).map((id) => (
        <button key={id} type="button" onClick={() => onOpen(id)} className="max-w-full truncate rounded bg-raised px-1.5 py-0.5 font-mono text-[11px] text-info ring-1 ring-line hover:ring-line-strong">
          {id}
        </button>
      ))}
      {ids.length > 5 && <span className="text-xs text-faint">and {ids.length - 5} more</span>}
    </span>
  );
}

/** Said on every case: nothing here can change a system. */
export const ReadOnlyNote = ({ mode }: { mode?: string }) => (
  <p role="note" aria-label="Read-only investigation" className="mb-5 rounded-lg border border-line bg-surface px-4 py-2.5 text-[13px] text-muted">
    <span className="font-medium text-fg">Read-only investigation.</span> Corroborix reads evidence and writes a recommendation. {mode === 'LIVE' && 'It asked the live services with GET requests only. '}A person has to approve it, and an engineer applies it outside Corroborix, which cannot change any system.
  </p>
);
