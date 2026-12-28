import type { ReactNode } from 'react';
import type { KnownMetricKey, MetricKey, MetricSeries } from '../../types/corroborix';
import { CHART, COLOR } from '../../theme/tokens';

/** Each metric has its own chart, so every single series is gold. */
const SERIES_COLOR: Record<KnownMetricKey, string> = {
  db_pool_utilization: COLOR.accent,
  latency_p95_ms: COLOR.accent,
  http_5xx_rate: COLOR.accent,
};

export const seriesColor = (key: MetricKey): string => SERIES_COLOR[key as KnownMetricKey] ?? COLOR.accent;

export const axisTick = { fill: CHART.axis, fontSize: CHART.tickFont, fontFamily: 'Geist Mono, ui-monospace, monospace' };

export const unitTick = (unit: MetricSeries['unit']) => (v: number) => (unit === 'ms' ? (v >= 1000 ? `${v / 1000}s` : `${v}`) : unit === '%' ? `${v}%` : `${v}`);

/** One tooltip look for every chart. */
export function ChartTooltipBox({ title, rows }: { title: string; rows: { color?: string; label: string; value: ReactNode; flag?: ReactNode }[] }) {
  return (
    <div className="min-w-[150px] rounded-lg border border-line-strong bg-raised/95 px-3 py-2 text-xs shadow-xl shadow-black/50">
      <div className="ui-ts text-faint">{title}</div>
      {rows.map((r) => (
        <div key={r.label} className="mt-1 flex items-center gap-2">
          {r.color && <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: r.color }} aria-hidden />}
          <span className="text-muted">{r.label}</span>
          <span className="ml-auto tabular font-medium text-fg">{r.value}</span>
          {r.flag}
        </div>
      ))}
    </div>
  );
}

export const thresholdLabel = (fill: string = COLOR.danger) => ({ position: 'insideTopRight' as const, fill, fontSize: 10.5, fontFamily: axisTick.fontFamily });
