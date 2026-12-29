import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Ban, BookOpenCheck, CircleHelp, Eye, ShieldAlert, ShieldCheck } from 'lucide-react';
import { api, DATA_MODE } from '../services/api';
import { review } from '../services/api/review';
import { useSession } from '../hooks/session';
import { usePoll } from '../hooks/usePoll';
import { AuditTrail } from '../components/cases/ReadOnly';
import { useApi } from '../hooks/useApi';
import { Card, CONTROL_CLS, PageHeader, SectionHead } from '../components/common/Card';
import { Async, EmptyState, ErrorState } from '../components/common/States';
import { SourceTag } from '../components/common/Badges';
import { GLOSSARY, InfoTip } from '../components/common/InfoTip';
import type { AuditKind, AuditLog } from '../types/corroborix';
import { cx, fmtDateTime, fmtTime } from '../utils/format';

const KIND: Record<AuditKind, { Icon: typeof Eye; cls: string; label: string }> = {
  READ: { Icon: Eye, cls: 'text-info bg-info/10 ring-info/30', label: 'Read' },
  BLOCKED: { Icon: ShieldAlert, cls: 'text-danger bg-danger/10 ring-danger/30', label: 'Blocked' },
  REJECTED: { Icon: Ban, cls: 'text-warn bg-warn/10 ring-warn/30', label: 'Rejected' },
};

export function AuditPage() {
  const audit = useApi(() => api.getAudit(), 'audit');
  return (
    <>
      <PageHeader
        eyebrow="Audit & Integrity"
        title="What Corroborix did, and what it refused"
        description="Investigations only read. Every retrieval and every human decision leaves a record."
      />
      {DATA_MODE === 'api' && <Decisions />}
      <SectionHead title="Reference service gateway" note="Each retrieval with its evidence reference. Refused operations are counted." action={<SourceTag source={audit.source} asOf={audit.asOf} notice={audit.notice} />} />
      <Async state={audit} what="audit log">
        {(log) => (log.events.length ? <AuditBody log={log} notice={audit.notice} /> : <Card><EmptyState title="No gateway operations recorded" description={audit.notice} /></Card>)}
      </Async>
    </>
  );
}

/** The hash-linked record of cases and decisions. The backend shows it only to someone who is signed in. */
function Decisions() {
  const { account } = useSession();
  const log = usePoll(async () => (account ? review.audit() : null), `case-audit:${account?.username}`, 10);
  const intact = log.data?.records_intact;
  return (
    <section className="mb-8">
      <SectionHead title="Cases and decisions" note="Each entry is linked to the one before it, so a later change can be noticed." action={intact === undefined ? undefined : <span className={cx('flex items-center gap-1.5 text-[13px]', intact ? 'text-ok' : 'text-danger')}>{intact ? <ShieldCheck className="h-4 w-4" aria-hidden /> : <ShieldAlert className="h-4 w-4" aria-hidden />}{intact ? 'Record intact' : 'Record altered outside Corroborix'}</span>} />
      <Card>
        {log.error ? <ErrorState error={log.error} what="the decision record" /> : log.data ? <div className="max-h-[420px] overflow-y-auto"><AuditTrail events={log.data.events} /></div> : <p className="text-[13px] leading-relaxed text-muted">This record is shown after you sign in. Use the sign-in at the foot of the sidebar. Each case also lists its own entries under Audit trail.</p>}
      </Card>
    </section>
  );
}

function AuditBody({ log, notice }: { log: AuditLog; notice: string | null }) {
  const { events, blocked, rejected } = log;
  const [kind, setKind] = useState<AuditKind | ''>('');
  const [incident, setIncident] = useState('');
  const incidents = useMemo(() => [...new Set(events.map((e) => e.incidentId).filter(Boolean) as string[])].sort(), [events]);
  const filtered = events.filter((e) => (!kind || e.kind === kind) && (!incident || e.incidentId === incident));

  const reads = events.filter((e) => e.kind === 'READ');
  const refused = blocked + rejected;
  const unverified = reads.filter((e) => e.readOnlyVerified !== true);
  const allVerified = log.allVerified && unverified.length === 0;

  return (
    <>
      <div className="mb-6 grid gap-4 lg:grid-cols-[1.4fr_1fr_1fr_1fr]">
        {allVerified ? (
          <div className="flex items-start gap-3 rounded-lg border border-ok/30 bg-ok/[0.06] p-4">
            <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-ok" />
            <div>
              <div className="flex items-center gap-1.5 text-sm font-semibold text-ok">
                Read-only path verified by the gateway for all {reads.length} retrievals <InfoTip text={GLOSSARY.readOnly} />
              </div>
              <p className="mt-0.5 text-xs leading-relaxed text-ok/70">
                The gateway reported a read-only path for every retrieval. {refused} {refused === 1 ? 'operation was' : 'operations were'} refused before reaching a target.
                {log.mode && ` Mode: ${log.mode}.`} This is Corroborix’s own record, not an outside check.
              </p>
            </div>
          </div>
        ) : (
          <div className="flex items-start gap-3 rounded-lg border border-warn/30 bg-warn/[0.06] p-4">
            <CircleHelp className="mt-0.5 h-5 w-5 shrink-0 text-warn" />
            <div>
              <div className="text-sm font-semibold text-warn">Read-only status not confirmed for {unverified.length || 'all'} retrievals</div>
              <p className="mt-0.5 text-xs text-warn/70">The backend did not confirm a read-only path for these operations. No verification badge is shown.</p>
            </div>
          </div>
        )}
        <Summary label="Reads" n={reads.length} kind="READ" />
        <Summary label="Blocked" n={blocked} kind="BLOCKED" />
        <Summary label="Rejected" n={rejected} kind="REJECTED" />
      </div>

      {(notice || log.truncated || log.gatewayCalls !== null) && (
        <p className="mb-3 text-xs text-muted">
          {log.gatewayCalls !== null && `${log.gatewayCalls} gateway calls recorded. `}
          {notice} {log.truncated && 'Only the newest retrievals are listed.'}
        </p>
      )}

      <Card
        padded={false}
        title="Gateway operations"
        actions={
          <>
            <select value={kind} onChange={(e) => setKind(e.target.value as AuditKind | '')} className={CONTROL_CLS} aria-label="Operation kind">
              <option value="">All kinds</option>
              <option value="READ">Read</option>
              {log.refusalsItemised && <option value="BLOCKED">Blocked</option>}
              {log.refusalsItemised && <option value="REJECTED">Rejected</option>}
            </select>
            <select value={incident} onChange={(e) => setIncident(e.target.value)} className={CONTROL_CLS + ' font-mono'} aria-label="Incident">
              <option value="">All incidents</option>
              {incidents.map((i) => (
                <option key={i}>{i}</option>
              ))}
            </select>
          </>
        }
      >
        <div className="overflow-x-auto">
          <table className="w-full min-w-[900px] text-left text-[12.5px]">
            <thead>
              <tr className="border-b border-line ui-label text-faint">
                <th className="px-4 py-2 font-medium">Time</th>
                <th className="px-3 py-2 font-medium">Kind</th>
                <th className="px-3 py-2 font-medium">Operation</th>
                <th className="px-3 py-2 font-medium">Target</th>
                <th className="px-3 py-2 font-medium">Result</th>
                <th className="px-3 py-2 font-medium">Evidence</th>
                <th className="px-3 py-2 font-medium">Incident</th>
                <th className="px-4 py-2 font-medium">Read-only</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((e) => {
                const k = KIND[e.kind];
                return (
                  <tr key={e.id} className={cx('border-b border-line/60 align-top last:border-0', e.kind !== 'READ' && 'bg-danger/[0.03]')}>
                    <td className="tabular whitespace-nowrap px-4 py-2 text-muted" title={fmtDateTime(e.t)}>
                      {fmtTime(e.t)}
                      <div className="font-mono text-[10px] text-faint">{e.id}</div>
                    </td>
                    <td className="px-3 py-2">
                      <span className={cx('inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10.5px] font-semibold ring-1', k.cls)}>
                        <k.Icon className="h-3 w-3" />
                        {k.label}
                      </span>
                    </td>
                    <td className="px-3 py-2 font-mono text-[11.5px] text-fg">{e.operation}</td>
                    <td className="max-w-[260px] break-words px-3 py-2 font-mono text-[11px] text-muted">{e.target}</td>
                    <td className="max-w-[300px] px-3 py-2 text-xs text-muted">{e.detail}</td>
                    <td className="px-3 py-2 font-mono text-[11px]">
                      {e.evidenceId ? (
                        <Link to={`/investigation/${e.incidentId}`} className="text-accent hover:underline">
                          {e.evidenceId}
                        </Link>
                      ) : (
                        <span className="text-faint">—</span>
                      )}
                    </td>
                    <td className="px-3 py-2 font-mono text-[11px] text-muted">{e.incidentId ?? '—'}</td>
                    <td className="px-4 py-2 text-[11px]">
                      {e.readOnlyVerified === true ? (
                        <span className="inline-flex items-center gap-1 text-ok">
                          <BookOpenCheck className="h-3 w-3" /> verified
                        </span>
                      ) : e.readOnlyVerified === false ? (
                        <span className="text-danger">not read-only</span>
                      ) : (
                        <span className="text-faint">{e.kind === 'READ' ? 'not reported' : 'n/a (refused)'}</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {!filtered.length && <EmptyState title="No operations match" />}
        </div>
      </Card>
    </>
  );
}

function Summary({ label, n, kind }: { label: string; n: number; kind: AuditKind }) {
  const k = KIND[kind];
  return (
    <div className="rounded-lg border border-line bg-surface px-4 py-3">
      <div className="flex items-center justify-between ui-label text-faint">
        {label}
        <k.Icon className="h-3.5 w-3.5" />
      </div>
      <div className="tabular mt-1 text-2xl font-semibold text-fg">{n}</div>
    </div>
  );
}
