import { Link } from 'react-router-dom';
import { Bar, BarChart, CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import type { CaseRow } from '../../services/api/review';
import { CHART, COLOR } from '../../theme/tokens';
import { perPeriod, type Bucket, type ReadingSeries } from '../../utils/cases';
import { cx, fmtDateTime, fmtTime } from '../../utils/format';
import { axisTick, ChartTooltipBox } from './chartKit';
import { axisMax } from './MetricChart';

const OUTCOMES = [
  { key: 'confirmed', label: 'Confirmed incident', color: COLOR.danger },
  { key: 'insufficient', label: 'Insufficient evidence', color: COLOR.warn },
  { key: 'falseAlarm', label: 'False alarm', color: COLOR.ok },
] as const satisfies readonly { key: keyof Bucket; label: string; color: string }[];

const HOUR = 3_600_000;
const span = (step: number) => (step < HOUR ? `${step / 60_000} min` : step < 24 * HOUR ? `${step / HOUR} h` : `${step / (24 * HOUR)} d`);
const day = (t: number) => new Date(t).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });

/** Cases opened per period, stacked by verdict. */
export function CaseFrequency({ rows, height = 190 }: { rows: CaseRow[]; height?: number }) {
  const { step, buckets } = perPeriod(rows);
  return (
    <div>
      <ul className="mb-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
        {OUTCOMES.map((o) => <li key={o.key} className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-[2px]" style={{ background: o.color }} aria-hidden />{o.label}</li>)}
        <li className="ml-auto font-mono text-faint">one bar = {span(step)}</li>
      </ul>
      <div style={{ height }} role="img" aria-label={`${rows.length} cases between ${fmtDateTime(new Date(buckets[0]?.t ?? 0).toISOString())} and ${fmtDateTime(new Date(buckets[buckets.length - 1]?.t ?? 0).toISOString())}`}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={buckets} margin={{ top: 4, right: 4, bottom: 0, left: -18 }} maxBarSize={24}>
            <CartesianGrid stroke={CHART.grid} vertical={false} />
            <XAxis dataKey="t" tickFormatter={(t: number) => (step < 24 * HOUR ? fmtTime(new Date(t).toISOString()) : day(t))} tick={axisTick} axisLine={{ stroke: CHART.axisLine }} tickLine={false} minTickGap={28} />
            <YAxis allowDecimals={false} tick={axisTick} axisLine={false} tickLine={false} />
            <Tooltip
              cursor={{ fill: COLOR.accent, fillOpacity: 0.07 }}
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const b = payload[0].payload as Bucket;
                return <ChartTooltipBox title={fmtDateTime(new Date(b.t).toISOString())} rows={OUTCOMES.map((o) => ({ color: o.color, label: o.label, value: b[o.key] }))} />;
              }}
            />
            {OUTCOMES.map((o) => <Bar key={o.key} dataKey={o.key} stackId="cases" fill={o.color} stroke={COLOR.surface} strokeWidth={2} isAnimationActive={false} />)}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

export interface Share { label: string; count: number; color: string; to?: string; note?: string }
/** Counts as bars. Each bar opens the matching list. */
export function Distribution({ items, unit }: { items: Share[]; unit: string }) {
  const top = Math.max(1, ...items.map((i) => i.count));
  return (
    <ul className="space-y-1">
      {items.map((i) => {
        const body = (
          <>
            <span className="w-[92px] shrink-0 text-[13px] text-muted group-hover:text-fg">{i.label}</span>
            <span className="h-2.5 min-w-0 flex-1 rounded-r bg-raised"><span className="block h-full rounded-r transition-[width] duration-300" style={{ width: `${(100 * i.count) / top}%`, background: i.color }} /></span>
            <span className={cx('w-6 text-right font-mono text-[13px] tabular', i.count ? 'text-fg' : 'text-faint')}>{i.count}</span>
          </>
        );
        const cls = 'group flex items-center gap-3 rounded-md px-2 py-1.5';
        return <li key={i.label} title={`${i.count} ${unit}${i.note ? `. ${i.note}` : ''}`}>{i.to && i.count ? <Link to={i.to} className={cx(cls, 'hover:bg-raised/60')}>{body}</Link> : <div className={cls}>{body}</div>}</li>;
      })}
    </ul>
  );
}

const short = (v: number) => (Math.abs(v) >= 10_000 ? `${Number((v / 1000).toPrecision(3))}K` : String(Number(v.toPrecision(3))));

/** The readings of one metric that the investigation kept, against what was normal. Each dot opens its record. */
export function ReadingChart({ series, open, height = 150 }: { series: ReadingSeries; open: (id: string) => void; height?: number }) {
  const { points, anomaly: a } = series;
  const limit = typeof a?.threshold === 'number' ? a.threshold : null;
  const normal = typeof a?.baseline === 'number' ? a.baseline : null;
  const values = [...points.map((p) => p.value), ...(limit === null ? [] : [limit])];
  const over = (v: number) => limit !== null && normal !== null && (limit >= normal ? v > limit : v < limit);
  const sameMinute = points[points.length - 1].t - points[0].t < 10 * 60_000;
  return (
    <figure className="min-w-0">
      <figcaption className="mb-1 flex items-baseline justify-between gap-3 text-[13px]">
        <span className="min-w-0"><span className="block truncate" title={series.metric}>{series.metric}</span><span className="block truncate text-xs text-faint">{series.component}</span></span>
        <span className={cx('font-mono', over(points[points.length - 1].value) ? 'text-danger' : 'text-fg')}>{short(points[points.length - 1].value)}</span>
      </figcaption>
      <p className="flex gap-4 text-[11px] text-faint">
        {normal !== null && <span className="flex items-center gap-1.5"><span className="w-4 border-t border-faint" aria-hidden />normal {short(normal)}</span>}
        {limit !== null && <span className="flex items-center gap-1.5"><span className="w-4 border-t-2 border-dashed border-muted" aria-hidden />limit {short(limit)}</span>}
      </p>
      <div style={{ height }} role="img" aria-label={`${series.metric} of ${series.component}: ${points.map((p) => short(p.value)).join(', ')}`}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points} syncId="case" syncMethod="value" margin={{ top: 10, right: 24, bottom: 0, left: -14 }}>
            <CartesianGrid stroke={CHART.grid} vertical={false} />
            <XAxis dataKey="t" type="number" domain={['dataMin', 'dataMax']} tickFormatter={(t: number) => fmtTime(new Date(t).toISOString(), sameMinute)} tick={axisTick} axisLine={{ stroke: CHART.axisLine }} tickLine={false} minTickGap={48} />
            <YAxis domain={[(min: number) => Math.min(0, min), axisMax(Math.max(0, ...values))]} tickFormatter={short} tick={axisTick} axisLine={false} tickLine={false} />
            {normal !== null && <ReferenceLine y={normal} stroke={COLOR.faint} />}
            {limit !== null && <ReferenceLine y={limit} stroke={COLOR.muted} strokeDasharray="6 4" />}
            <Tooltip
              cursor={{ stroke: CHART.cursor }}
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const p = payload[0].payload as { t: number; value: number };
                return <ChartTooltipBox title={`${fmtTime(new Date(p.t).toISOString(), true)} UTC`} rows={[{ color: COLOR.accent, label: series.metric, value: short(p.value), flag: over(p.value) ? <span className="font-mono text-[10.5px] text-danger">▲ over limit</span> : null }]} />;
              }}
            />
            <Line
              dataKey="value"
              stroke={COLOR.accent}
              strokeWidth={CHART.lineWidth}
              isAnimationActive={false}
              dot={(d: { cx?: number; cy?: number; payload: { id: string; value: number } }) => (
                <circle key={d.payload.id} cx={d.cx} cy={d.cy} r={4} fill={over(d.payload.value) ? COLOR.danger : COLOR.accent} stroke={COLOR.surface} strokeWidth={2} className="cursor-pointer" onClick={() => open(d.payload.id)} />
              )}
              activeDot={{ r: 5, stroke: COLOR.surface, strokeWidth: 2 }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </figure>
  );
}
