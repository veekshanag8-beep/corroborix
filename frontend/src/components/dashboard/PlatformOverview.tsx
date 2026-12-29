import { Link } from 'react-router-dom';
import { BellRing, HeartPulse, Server } from 'lucide-react';
import { review } from '../../services/api/review';
import type { ApiState } from '../../hooks/useApi';
import { usePoll } from '../../hooks/usePoll';
import { COLOR } from '../../theme/tokens';
import type { TelemetrySnapshot } from '../../types/corroborix';
import { isConfirmed, severityOf } from '../../utils/cases';
import { firingRules } from '../../utils/incidents';
import { LivePlatform, liveService } from '../cases/LivePlatform';
import { CaseFrequency, Distribution } from '../charts/CaseCharts';
import { Sparkline } from '../charts/Sparkline';
import { Card, SectionHead } from '../common/Card';
import { Reveal } from '../common/Motion';
import { StatTile } from './StatTile';

const SEVERITY_COLOR = [COLOR.danger, COLOR.warn, '#A8672B', COLOR.faint];

/** The state of the platform, and how incidents are distributed. */
export function PlatformOverview({ telemetry }: { telemetry: ApiState<TelemetrySnapshot> }) {
  const cases = usePoll(review.cases, 'cases', 5);
  const live = usePoll(review.live, 'live', 5);
  const rows = cases.data?.cases ?? [];
  const confirmed = rows.filter(isConfirmed);

  const tel = telemetry.data;
  const waitingForTelemetry = telemetry.loading && !tel && !telemetry.error;
  const when = telemetry.source === 'live' ? 'now' : 'last known';
  const evaluated = !!tel && tel.detector?.evaluated !== false;
  const alerts = evaluated ? firingRules(tel).length : null;
  const errors = tel?.series.find((s) => s.key === 'http_5xx_rate' && s.points.length > 0);
  const success = errors?.points.map((p) => 100 - p.value);
  const services = live.data?.configured ? live.data.services ?? [] : null;
  const states = services?.map((n) => liveService(live.data!, n).state) ?? [];
  const slow = states.filter((s) => s === 'degraded').length;
  const answering = states.filter((s) => s === 'healthy').length + slow; // slow is still an answer
  const watched = tel?.components ?? [];

  return (
    <>
      <SectionHead title="Platform health" note="What answers now." action={<Link to="/services" className="text-[13px] text-accent hover:underline">Service health</Link>} />
      <div className="ui-stagger mb-4 grid gap-3 sm:grid-cols-3">
        <StatTile label="Alerts firing" value={alerts ?? '—'} tone={alerts ? 'danger' : 'default'} to="/monitoring" icon={<BellRing className="h-4 w-4" />} loading={waitingForTelemetry} hint={waitingForTelemetry ? 'checking' : !tel ? 'telemetry unavailable' : !evaluated ? 'rules not evaluated' : `of ${tel.ruleCount ?? tel.series.length} rules, ${when}`} />
        <StatTile label="Availability" value={success ? `${success[success.length - 1].toFixed(1)}%` : '—'} to="/monitoring" icon={<HeartPulse className="h-4 w-4" />} loading={waitingForTelemetry} hint={success ? `requests without a 5xx, ${when}` : waitingForTelemetry ? 'checking' : 'telemetry unavailable'} trend={success && <Sparkline values={success} label="Share of requests without a 5xx error over the window" />} />
        {services ? (
          <StatTile label="Services answering" value={`${answering}/${services.length}`} tone={answering < services.length ? 'danger' : slow ? 'warn' : 'ok'} to="/services" icon={<Server className="h-4 w-4" />} hint={slow ? `${slow} of them slower than normal` : 'on the live platform'} />
        ) : (
          <StatTile label="Services watched" value={tel ? watched.length : '—'} to="/services" icon={<Server className="h-4 w-4" />} loading={waitingForTelemetry} hint="no live platform connected" />
        )}
      </div>

      <LivePlatform live={live.data} className="mb-4" />

      {rows.length > 0 && (
        <Reveal>
        <div className="mt-8"><SectionHead title="Across all incidents" action={<Link to="/reports" className="text-[13px] text-accent hover:underline">Investigations</Link>} /></div>
        <div className="mb-10 grid gap-4 lg:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]">
          <Card title="Incident frequency" info="Investigations opened in each period, by verdict."><CaseFrequency rows={rows} height={268} /></Card>
          <Card title="Severity" subtitle="Confirmed incidents">
            <Distribution unit="confirmed incidents" items={[1, 2, 3, 4].map((n) => ({ label: `SEV-${n}`, count: confirmed.filter((r) => severityOf(r) === n).length, color: SEVERITY_COLOR[n - 1], to: `/cases?severity=${n}` }))} />
            <h3 className="mb-1 mt-4 border-t border-line px-2 pt-3 text-xs text-faint">Confidence in the cause</h3>
            <Distribution unit="confirmed incidents" items={(['HIGH', 'MEDIUM', 'LOW', 'NONE'] as const).map((g) => ({ label: g[0] + g.slice(1).toLowerCase(), count: confirmed.filter((r) => (r.confidence ?? 'NONE') === g).length, color: COLOR.accent, to: '/cases?sort=confidence', note: 'Graded by fixed rules. Not a probability.' }))} />
          </Card>
        </div>
        </Reveal>
      )}
    </>
  );
}
