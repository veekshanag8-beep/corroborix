import type { MetricSeries } from '../../types/corroborix';
import { crosses, cx, fmtMetric, fmtTime } from '../../utils/format';
import { Card } from '../common/Card';

const SLICES = 48;
interface Slice { from: number; samples: number; worst: number | null; over: boolean }

/** The window cut into equal slices. A slice without samples stays empty: no reading is not a good reading. */
export function slices(series: MetricSeries, start: number, end: number, count = SLICES): Slice[] {
  const th = series.threshold;
  const low = th?.comparator === '<' || th?.comparator === '≤';
  const size = (end - start) / count || 1;
  const out: Slice[] = Array.from({ length: count }, (_, i) => ({ from: start + i * size, samples: 0, worst: null, over: false }));
  for (const p of series.points) {
    const slot = out[Math.min(count - 1, Math.floor((Date.parse(p.t) - start) / size))];
    if (!slot) continue;
    slot.samples++;
    slot.worst = slot.worst === null ? p.value : low ? Math.min(slot.worst, p.value) : Math.max(slot.worst, p.value);
    slot.over ||= th !== null && crosses(p.value, th.comparator, th.value);
  }
  return out;
}

/** Health over time: every metric against its own fixed limit, on one shared time axis. */
export function HealthStrip({ series, className }: { series: MetricSeries[]; className?: string }) {
  const times = series.flatMap((s) => s.points.map((p) => Date.parse(p.t)));
  if (!times.length) return null;
  const start = Math.min(...times);
  const end = Math.max(...times);
  return (
    <Card className={className} title="System health over time" info="Each block is one slice of the window, coloured by its worst sample against the metric's fixed limit. Empty blocks had no samples.">
      <div className="space-y-2.5">
        {series.map((s) => {
          const cells = slices(s, start, end);
          const over = cells.filter((c) => c.over).length;
          const judged = s.threshold !== null;
          return (
            <div key={s.key + s.component} className="grid items-center gap-x-4 gap-y-1 sm:grid-cols-[210px_minmax(0,1fr)_110px]">
              <div className="min-w-0 truncate text-[13px] text-muted">{s.label}</div>
              <div className="flex h-6 gap-[2px]" role="img" aria-label={`${s.label}: ${judged ? `${over} of ${cells.filter((c) => c.samples).length} slices with samples over the limit` : 'no fixed limit'}`}>
                {cells.map((c, i) => (
                  <span
                    key={i}
                    title={`${fmtTime(new Date(c.from).toISOString(), true)} UTC: ${c.worst === null ? 'no samples' : `worst ${fmtMetric(c.worst, s.unit)}${c.over ? ', over the limit' : ''}`}`}
                    className={cx('min-w-0 flex-1 rounded-[2px] transition hover:brightness-125', !c.samples ? 'bg-raised/60' : !judged ? 'bg-accent-deep' : c.over ? 'bg-danger' : 'bg-ok/70')}
                  />
                ))}
              </div>
              <div className={cx('text-xs', over ? 'text-danger' : 'text-faint')}>{!judged ? 'no fixed limit' : over ? `▲ over in ${over}` : 'within limit'}</div>
            </div>
          );
        })}
      </div>
      <div className="mt-2 flex justify-between font-mono text-[11px] text-faint sm:ml-[226px] sm:mr-[126px]"><span>{fmtTime(new Date(start).toISOString(), true)}</span><span>{fmtTime(new Date(end).toISOString(), true)} UTC</span></div>
    </Card>
  );
}
