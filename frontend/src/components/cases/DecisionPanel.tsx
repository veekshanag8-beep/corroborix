import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { ApiError } from '../../services/api/client';
import { review, type CaseView, type Decision } from '../../services/api/review';
import { useSession } from '../../hooks/session';
import { useToast } from '../../hooks/toast';
import { fmtDateTime } from '../../utils/format';
import { BUTTON_CLS, Card, CONTROL_CLS } from '../common/Card';
import { StateBadge } from './bits';
import { PlanBadge, planState } from './PlanCheck';

export interface Notice { bad: boolean; text: string }
const FILL = 'inline-flex h-8 items-center rounded-md px-3 text-[13px] font-medium disabled:opacity-40';

/** The human gate. It records a decision about one exact package and can start nothing else. */
export function DecisionPanel({ view, tokenRequired, message, setMessage, onDone }: { view: CaseView; tokenRequired: boolean; message: Notice | null; setMessage: (n: Notice | null) => void; onDone: () => void }) {
  const { package: pkg, decisions, state, latest_revision } = view;
  const navigate = useNavigate();
  const session = useSession();
  const account = session.account;
  const toast = useToast();
  const [reason, setReason] = useState('');
  const [token, setToken] = useState('');
  const [withdraw, setWithdraw] = useState<string[]>([]);
  const [busy, setBusy] = useState<Decision | null>(null);
  const open = state === 'PENDING' && pkg.revision === latest_revision;
  const failed = pkg.findings.filter((f) => planState(f) === 'FAIL').map((f) => f.component);
  const unchecked = pkg.findings.some((f) => planState(f) === 'NOT_RECORDED');
  const run = pkg.investigation;
  const spent = run.read_limit_in_total != null && run.reads_in_total !== undefined && run.reads_in_total >= run.read_limit_in_total;
  const read = pkg.sources.filter((s) => s.status === 'read');

  async function submit(e: FormEvent) {
    e.preventDefault();
    const decision = ((e.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null)?.value as Decision | undefined;
    if (!decision) return;
    setBusy(decision);
    setMessage(null);
    try {
      const result = await review.decide(pkg, { decision, reason, withdraw: decision === 'SENT_BACK' ? withdraw : [] }, token);
      setReason('');
      setWithdraw([]);
      if (result.next_package) navigate(`/cases/${pkg.case_id}`);
      setMessage({ bad: !!result.next_error, text: result.next_error ?? (result.next_package ? `Revision ${result.next_package.revision} is ready. It answers your question.` : 'Decision recorded. Nothing was executed.') });
      toast({ tone: 'ok', title: { APPROVED: 'Approved', REJECTED: 'Rejected', SENT_BACK: 'Sent back' }[decision], text: `Recorded for ${pkg.package_id}.` });
      onDone();
    } catch (err) {
      setMessage({ bad: true, text: (err as Error).message });
      const status = err instanceof ApiError ? err.status : undefined;
      if (status === 401) void session.reload(); // the session ended, so ask for a sign-in again
      if (status === 409) onDone(); // decided or replaced meanwhile, so show what holds now
    } finally {
      setBusy(null);
    }
  }

  async function leave() {
    await review.signOut(token).catch(() => undefined);
    await session.reload();
  }

  return (
    <Card title="Your decision" actions={<StateBadge value={state} />}>
      <dl className="mb-4 space-y-1.5 border-b border-line pb-3 text-[13px]" aria-label="Approval status">
        {pkg.findings.length === 0 && <div className="flex justify-between gap-3"><dt className="text-muted">Recommendation</dt><dd>None</dd></div>}
        {pkg.findings.map((f, i) => <div key={i} className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1"><dt className="min-w-0 break-words text-muted">{pkg.findings.length > 1 ? `Plan for ${f.component}` : 'Plan'}</dt><dd><PlanBadge value={planState(f)} /></dd></div>)}
        <div className="flex items-center justify-between gap-3"><dt className="text-muted">Human approval</dt><dd><StateBadge value={state} /></dd></div>
        <div className="flex justify-between gap-3"><dt className="text-muted">Change</dt><dd>Not executed</dd></div>
      </dl>
      {open && !session.loaded && !session.error ? (
        <p className="text-[13px] text-muted">Checking who is signed in…</p>
      ) : open && session.error ? (
        <p role="alert" className="text-[13px] text-danger">Could not check who is signed in: {session.error.message}. <button type="button" onClick={() => void session.reload()} className="text-accent hover:underline">Try again</button></p>
      ) : open && !account ? (
        <SignIn token={token} setToken={setToken} tokenRequired={tokenRequired} onDone={() => { setMessage(null); void session.reload(); }} />
      ) : open && account?.role !== 'approver' ? (
        <p className="text-[13px] text-muted">{account?.name} may read cases but not decide them. <button type="button" onClick={() => void leave()} className="text-accent hover:underline">Sign out</button></p>
      ) : open ? (
        <form onSubmit={submit} className="space-y-3 text-[13px]">
          <p className="text-muted">Signed in as <span className="text-fg">{account?.name}</span>. <button type="button" onClick={() => void leave()} className="text-accent hover:underline">Sign out</button></p>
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
            <button value="APPROVED" disabled={!!busy || failed.length > 0} className={`${FILL} ${BUTTON_CLS.primary}`}>Approve</button>
            <button value="SENT_BACK" disabled={!!busy} className={`${FILL} ${BUTTON_CLS.secondary}`}>{busy === 'SENT_BACK' ? 'Investigating again…' : 'Send back'}</button>
            <button value="REJECTED" disabled={!!busy} className={`${FILL} ${BUTTON_CLS.danger}`}>Reject</button>
          </div>
          {failed.length > 0 && <p className="text-danger">The plan for {failed.join(', ')} failed validation, so this package cannot be approved. Reject it or send it back.</p>}
          {unchecked && <p className="text-warn">Nothing in this package shows that its plan was validated. Check it yourself before you approve.</p>}
          {spent && <p className="text-warn">All {run.read_limit_in_total} reads of this case are used. You can still send it back, but no new round can start.</p>}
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
      {state === 'APPROVED' && <p className={`mt-3 text-[13px] ${view.approval.valid ? 'text-ok' : 'text-danger'}`}>{view.approval.valid ? 'This approval holds for exactly this package.' : `This approval no longer holds. ${view.approval.reason}`}</p>}
      {view.audit.length > 0 && (
        <details className="mt-3 text-[13px]">
          <summary className="cursor-pointer text-muted">History ({view.audit.length})</summary>
          <ul className="mt-2 space-y-1.5 text-xs text-muted">
            {view.audit.map((e) => <li key={e.id} className="break-words"><span className="text-fg">{e.event.replace(/_/g, ' ').toLowerCase()}</span> by {e.actor}, revision {e.revision}, {fmtDateTime(e.at)}{e.event === 'DECISION_REFUSED' ? `. ${e.detail}` : ''}</li>)}
          </ul>
        </details>
      )}
      {!view.records_intact && <p className="mt-3 text-sm text-danger">The decision log was altered outside Corroborix. Do not rely on it.</p>}
      <p className="mt-3 break-all font-mono text-[11px] text-faint">{pkg.package_id}<br />SHA-256 {pkg.package_sha256}</p>
    </Card>
  );
}

export function SignIn({ token, setToken, tokenRequired, onDone }: { token: string; setToken: (t: string) => void; tokenRequired: boolean; onDone: () => void }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const toast = useToast();
  async function submit(e: FormEvent) {
    e.preventDefault();
    setError('');
    try {
      const { account } = await review.signIn(username, password, token);
      toast({ tone: 'ok', title: account ? `Signed in as ${account.name}` : 'Signed in' });
      onDone();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setPassword('');
    }
  }
  return (
    <form onSubmit={submit} className="space-y-3 text-[13px]">
      <p className="text-muted">Sign in to decide. The first password is printed where Corroborix was started.</p>
      <label className="block"><span className="text-muted">User name</span><input className={`${CONTROL_CLS} mt-1 w-full`} value={username} onChange={(e) => setUsername(e.target.value)} required maxLength={40} autoComplete="username" /></label>
      <label className="block"><span className="text-muted">Password</span><input type="password" className={`${CONTROL_CLS} mt-1 w-full`} value={password} onChange={(e) => setPassword(e.target.value)} required maxLength={200} autoComplete="current-password" /></label>
      {tokenRequired && <label className="block"><span className="text-muted">Review token</span><input type="password" className={`${CONTROL_CLS} mt-1 w-full`} value={token} onChange={(e) => setToken(e.target.value)} required autoComplete="off" /></label>}
      <button className={`${FILL} ${BUTTON_CLS.primary}`}>Sign in</button>
      {error && <p role="alert" className="text-danger">{error}</p>}
    </form>
  );
}
