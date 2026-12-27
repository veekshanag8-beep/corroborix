import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { review, type CaseView, type Decision } from '../../services/api/review';
import { fmtDateTime } from '../../utils/format';
import { BUTTON_CLS, Card, CONTROL_CLS } from '../common/Card';
import { StateBadge } from './bits';

const FILL = 'inline-flex h-8 items-center rounded-md px-3 text-[13px] font-medium disabled:opacity-40';

/** The human gate. It records a decision about one exact package and can start nothing else. */
export function DecisionPanel({ view, tokenRequired, onDone }: { view: CaseView; tokenRequired: boolean; onDone: () => void }) {
  const { package: pkg, decisions, state, latest_revision } = view;
  const navigate = useNavigate();
  const [reviewer, setReviewer] = useState('');
  const [reason, setReason] = useState('');
  const [token, setToken] = useState('');
  const [withdraw, setWithdraw] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ bad: boolean; text: string } | null>(null);
  const open = state === 'PENDING' && pkg.revision === latest_revision;
  const read = pkg.sources.filter((s) => s.status === 'read');

  async function submit(e: FormEvent) {
    e.preventDefault();
    const decision = ((e.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null)?.value as Decision | undefined;
    if (!decision) return;
    setBusy(true);
    setMessage(null);
    try {
      const result = await review.decide(pkg, { decision, reviewer, reason, withdraw: decision === 'SENT_BACK' ? withdraw : [] }, token);
      setReason('');
      setWithdraw([]);
      if (result.next_package) navigate(`/cases/${pkg.case_id}`);
      setMessage({ bad: !!result.next_error, text: result.next_error ?? (result.next_package ? `Revision ${result.next_package.revision} is ready. It answers your question.` : 'Decision recorded. Nothing was executed.') });
      onDone();
    } catch (err) {
      setMessage({ bad: true, text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card title="Your decision" actions={<StateBadge value={state} />}>
      {open ? (
        <form onSubmit={submit} className="space-y-3 text-[13px]">
          <label className="block">
            <span className="text-muted">Your name</span>
            <input className={`${CONTROL_CLS} mt-1 w-full`} value={reviewer} onChange={(e) => setReviewer(e.target.value)} required minLength={2} maxLength={120} autoComplete="name" />
          </label>
          <label className="block">
            <span className="text-muted">Reason, or the question to investigate</span>
            <textarea className={`${CONTROL_CLS} mt-1 h-20 w-full py-2`} value={reason} onChange={(e) => setReason(e.target.value)} required minLength={5} maxLength={2000} />
          </label>
          {tokenRequired && (
            <label className="block">
              <span className="text-muted">Review token</span>
              <input type="password" className={`${CONTROL_CLS} mt-1 w-full`} value={token} onChange={(e) => setToken(e.target.value)} required autoComplete="off" />
            </label>
          )}
          <details>
            <summary className="cursor-pointer text-muted">Leave out evidence when sending back{withdraw.length ? ` (${withdraw.length})` : ''}</summary>
            <div className="mt-2 max-h-40 space-y-1 overflow-y-auto">
              {read.map((s) => (
                <label key={s.source_id} className="flex items-center gap-2 font-mono text-xs">
                  <input type="checkbox" checked={withdraw.includes(s.source_id)} onChange={(e) => setWithdraw((w) => (e.target.checked ? [...w, s.source_id] : w.filter((x) => x !== s.source_id)))} />
                  <span className="truncate">{s.source_id}</span>
                </label>
              ))}
            </div>
          </details>
          <div className="flex flex-wrap gap-2">
            <button value="APPROVED" disabled={busy} className={`${FILL} ${BUTTON_CLS.primary}`}>Approve</button>
            <button value="SENT_BACK" disabled={busy} className={`${FILL} ${BUTTON_CLS.secondary}`}>Send back</button>
            <button value="REJECTED" disabled={busy} className={`${FILL} ${BUTTON_CLS.danger}`}>Reject</button>
          </div>
          <p className="text-xs leading-relaxed text-faint">Approval is a record. An engineer applies the change; Corroborix cannot.</p>
        </form>
      ) : (
        state === 'PENDING' && <p className="text-sm text-muted">Revision {latest_revision} has replaced this package.</p>
      )}
      <p role="status" className={message ? `mt-3 text-sm ${message.bad ? 'text-danger' : 'text-ok'}` : ''}>{message?.text}</p>
      {decisions.length > 0 && (
        <ul className="mt-3 space-y-3 border-t border-line pt-3 text-[13px]">
          {decisions.map((d) => (
            <li key={d.revision}>
              <div className="flex flex-wrap items-center gap-2"><StateBadge value={d.decision} /><span>{d.reviewer}</span><span className="text-xs text-faint">revision {d.revision}, {fmtDateTime(d.decided_at)}</span></div>
              <p className="mt-1 text-muted">{d.reason}</p>
            </li>
          ))}
        </ul>
      )}
      {!view.records_intact && <p className="mt-3 text-sm text-danger">The decision log was altered outside Corroborix. Do not rely on it.</p>}
      <p className="mt-3 break-all font-mono text-[11px] text-faint">SHA-256 {pkg.package_sha256}</p>
    </Card>
  );
}
