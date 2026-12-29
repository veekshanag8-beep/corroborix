import { ShieldCheck, TriangleAlert } from 'lucide-react';
import { api } from '../../services/api';
import type { AuditEvent, CaseView } from '../../services/api/review';
import { useApi } from '../../hooks/useApi';
import { DECISION_LABEL } from '../../utils/investigation';
import { cx, fmtDateTime } from '../../utils/format';

/** What Corroborix did to reach this conclusion, and what it cannot do. */
export function ReadOnly({ view, gateway = true }: { view: CaseView; gateway?: boolean }) {
  const { investigation: run, sources, evidence, package_sha256 } = view.package;
  const traced = evidence.filter((e) => e.source_sha256).length;
  const rows: [string, string][] = [
    ['Sources read', `${run.reads_used} of ${run.sources_available}`],
    ['Allowed operation', view.package.input.mode === 'LIVE' ? 'HTTP GET only' : 'Read the supplied file'],
    ['Changes made', 'None. There is no write path'],
    ['Records traced to a source hash', `${traced} of ${evidence.length}`],
    ['Sources that could not be used', String(sources.filter((s) => !['read', 'unread'].includes(s.status)).length)],
    ['Decision', DECISION_LABEL[view.state]],
  ];
  return (
    <>
      <p className={cx('flex items-start gap-2 text-[13px] leading-relaxed', view.records_intact ? 'text-ok' : 'text-danger')}>
        {view.records_intact ? <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" aria-hidden /> : <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />}
        {view.records_intact ? 'Read-only investigation. The decision record is intact.' : 'The decision record was altered outside Corroborix.'}
      </p>
      <dl className="mt-3 divide-y divide-line text-[13px]">
        {rows.map(([k, v]) => <div key={k} className="flex justify-between gap-4 py-2"><dt className="text-muted">{k}</dt><dd className="text-right">{v}</dd></div>)}
        {gateway && <Gateway />}
      </dl>
      <p className="mt-2 break-all font-mono text-[11px] text-faint">Package hash {package_sha256}</p>
    </>
  );
}

/** Refusals are counted by the gateway of the reference service. Cases have no gateway counter. */
function Gateway() {
  const audit = useApi(() => api.getAudit(), 'audit');
  const log = audit.data;
  return (
    <div className="flex justify-between gap-4 py-2">
      <dt className="text-muted">Reference service gateway</dt>
      <dd className="text-right">{log ? `${log.gatewayCalls ?? log.events.length} calls, ${log.blocked} blocked, ${log.rejected} rejected` : audit.error ? 'not available' : '…'}</dd>
    </div>
  );
}

export function CaseAudit({ view }: { view: CaseView }) {
  return <AuditTrail events={view.audit} />;
}

export function AuditTrail({ events }: { events: AuditEvent[] }) {
  if (!events.length) return <p className="text-[13px] text-muted">No audit entry was recorded.</p>;
  return (
    <ol className="divide-y divide-line text-[13px]">
      {events.map((a) => (
        <li key={a.id} className="grid gap-x-4 py-2 sm:grid-cols-[130px_minmax(0,1fr)_auto]"><span className="font-mono text-xs text-faint">{fmtDateTime(a.at)}</span><span className="min-w-0 break-words">{a.event.replace(/_/g, ' ').toLowerCase().replace(/^./, (c) => c.toUpperCase())}<span className="block text-xs text-muted">{a.detail}</span></span><span className="text-xs text-muted">{a.actor}{a.revision ? `, revision ${a.revision}` : ''}</span></li>
      ))}
    </ol>
  );
}
