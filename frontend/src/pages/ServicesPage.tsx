import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api, DATA_MODE } from '../services/api';
import { review, type CaseRow } from '../services/api/review';
import { useApi } from '../hooks/useApi';
import { usePoll } from '../hooks/usePoll';
import { ImpactGraph } from '../components/cases/ImpactGraph';
import { LivePlatform } from '../components/cases/LivePlatform';
import { HealthDot, SeverityBadge, SourceTag, toSeverity } from '../components/common/Badges';
import { Card, CONTROL_CLS, PageHeader } from '../components/common/Card';
import { Async, EmptyState, ErrorState, LoadingState } from '../components/common/States';
import { byService, isConfirmed, sortCases } from '../utils/cases';
import { fmtDateTime } from '../utils/format';

export function ServicesPage() {
  const telemetry = useApi(() => api.getTelemetry(), 'telemetry');
  return (
    <>
      <PageHeader eyebrow="Service health" title="Services and dependencies" description="What answers now, where past investigations placed the fault, and which services depend on it." />
      {DATA_MODE === 'api' && <FromCases />}
      <Card title="Demo service telemetry" padded={false} actions={<SourceTag source={telemetry.source} asOf={telemetry.asOf} notice={telemetry.notice} />}>
        <Async state={telemetry} what="telemetry">
          {(t) => (
            <ul className="divide-y divide-line/70">
              {t.components.map((c) => <li key={c.name} className="flex items-center gap-3 px-4 py-3 text-[13px]"><HealthDot state={c.status} pulse /><span>{c.name}</span><span className="ml-auto text-xs text-muted">{c.note}</span></li>)}
            </ul>
          )}
        </Async>
      </Card>
    </>
  );
}

function FromCases() {
  const cases = usePoll(review.cases, 'cases', 5);
  const live = usePoll(review.live, 'live', 2);
  if (cases.error) return <div className="mb-5"><ErrorState error={cases.error} what="incident cases" /></div>;
  if (!cases.data) return <LoadingState label="Loading services…" />;
  const services = byService(cases.data.cases);
  return (
    <>
      <LivePlatform live={live.data} className="mb-5" />
      <div className="mb-5 space-y-5">
        <Dependencies rows={sortCases(cases.data.cases.filter(isConfirmed), 'newest')} />
        <Card title="Where incidents started" subtitle="Services named in confirmed cases" padded={false}>
          {services.length ? (
            <ul className="grid gap-px bg-line/70 md:grid-cols-2">
              {services.map((s) => (
                <li key={s.name} className="bg-surface">
                  <Link to={`/cases?q=${encodeURIComponent(s.name)}`} className="flex items-center gap-3 px-4 py-3 transition-colors hover:bg-raised/60">
                    {s.worst && <SeverityBadge severity={toSeverity(s.worst)} />}
                    <span className="min-w-0 flex-1"><span className="block truncate text-[13px]">{s.name}</span><span className="block text-xs text-faint">last seen {fmtDateTime(s.latest.created_at)}</span></span>
                    <span className="text-right text-xs text-muted">{s.cases} case{s.cases === 1 ? '' : 's'}{s.waiting > 0 && <span className="block text-warn">{s.waiting} undecided</span>}</span>
                  </Link>
                </li>
              ))}
            </ul>
          ) : <EmptyState title="No confirmed incident yet" />}
        </Card>
      </div>
    </>
  );
}

/** Dependencies are read from the evidence of a case, so the map always names the case it comes from. */
function Dependencies({ rows }: { rows: CaseRow[] }) {
  const [picked, setPicked] = useState('');
  const maps = usePoll(async () => (await Promise.all(rows.slice(0, 12).map((r) => review.one(r.case_id)))).map((v) => v.package).filter((p) => p.dependency_graph.length > 0), rows.map((r) => r.case_id + r.revision).join(), 0);
  const list = maps.data ?? [];
  const pkg = list.find((p) => p.case_id === picked) ?? [...list].sort((a, b) => b.dependency_graph.length - a.dependency_graph.length)[0];
  return (
    <Card
      title="Dependency map"
      subtitle={pkg ? 'Recorded in the evidence of the selected case' : undefined}
      actions={list.length > 1 && <select aria-label="Case shown in the map" className={`${CONTROL_CLS} max-w-[230px]`} value={pkg?.case_id} onChange={(e) => setPicked(e.target.value)}>{list.map((p) => <option key={p.case_id} value={p.case_id}>{p.findings[0].component}, {fmtDateTime(p.created_at)}</option>)}</select>}
    >
      {maps.error ? <ErrorState error={maps.error} what="dependency maps" /> : !maps.data ? <LoadingState label="Loading dependencies…" /> : !pkg ? <EmptyState title="No dependency map" description="None of the recent cases had dependency evidence." /> : (
        <>
          <ImpactGraph key={pkg.case_id} pkg={pkg} finding={pkg.findings[0]} />
          <Link to={`/cases/${pkg.case_id}`} className="mt-3 inline-block text-[13px] text-accent hover:underline">Open this case</Link>
        </>
      )}
    </Card>
  );
}
