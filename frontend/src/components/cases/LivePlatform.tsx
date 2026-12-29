import type { ReactNode } from 'react';
import { Radio } from 'lucide-react';
import type { LiveState } from '../../services/api/review';
import type { HealthState } from '../../types/corroborix';
import { cx, fmtDateTime } from '../../utils/format';
import { HealthDot } from '../common/Badges';
import { Card } from '../common/Card';

/** What the last GET check of one live service found. */
export function liveService(live: LiveState, name: string): { state: HealthState; note: string } {
  const failed = live.failing?.[name];
  if (live.silent?.includes(name)) return { state: 'critical', note: 'no answer' };
  if (failed) return { state: 'critical', note: `${failed} failed run${failed === 1 ? '' : 's'}` };
  if (live.slow?.[name]) return { state: 'degraded', note: live.slow[name] };
  return live.checked_at ? { state: 'healthy', note: 'answering' } : { state: 'unknown', note: 'not checked yet' };
}

const TONE: Record<HealthState, string> = { healthy: 'text-muted', degraded: 'text-warn', critical: 'text-danger', unknown: 'text-faint' };

/** The connected live platform, service by service. Shown only when one is configured. */
export function LivePlatform({ live, actions, className }: { live: LiveState | null; actions?: ReactNode; className?: string }) {
  if (!live?.configured) return null;
  return (
    <Card className={className} title={<><Radio className="h-4 w-4 text-ok" aria-hidden /> Live: {live.platform}</>} actions={actions}>
      <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {live.services?.map((name) => {
          const { state, note } = liveService(live, name);
          return (
            <li key={name} className={cx('flex min-w-0 items-center gap-2.5 rounded-lg border bg-canvas/40 px-3 py-2 text-[13px]', state === 'critical' ? 'border-danger/40' : state === 'degraded' ? 'border-warn/40' : 'border-line')}>
              <HealthDot state={state} pulse />
              {state === 'degraded' ? (
                <span className="min-w-0"><span className="block truncate">{name}</span><span className="block break-words text-xs text-warn">{note}</span></span>
              ) : (
                <><span className="min-w-0 truncate">{name}</span><span className={cx('ml-auto shrink-0 text-xs', TONE[state])}>{note}</span></>
              )}
            </li>
          );
        })}
      </ul>
      <p className="mt-3 text-xs text-faint">{live.error ? `The last check failed: ${live.error}.` : `Checked with GET requests, ${live.checked_at ? fmtDateTime(live.checked_at) : 'not yet'}. A case opens by itself after repeated failures or a lasting slowdown.`}</p>
    </Card>
  );
}
