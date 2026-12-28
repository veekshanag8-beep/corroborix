import { useState } from 'react';
import type { MetricSeries } from '../../types/corroborix';
import { BADGE } from '../common/Badges';
import { Button, Card } from '../common/Card';
import { cx } from '../../utils/format';
import { MetricChart } from './MetricChart';

/** Fixed, invented curves. They are never mixed with measured series and carry no detection rule. */
const example = (key: string, label: string, base: number, swing: number, load: number): MetricSeries => ({
  key, label, component: 'example', unit: '%', threshold: null, query: 'demonstration values, not a query',
  points: Array.from({ length: 61 }, (_, i) => ({ t: new Date(Date.UTC(2026, 0, 1, 12, i)).toISOString(), value: base + swing * Math.sin(i / 6) + load / (1 + Math.exp((34 - i) / 3)) })),
});
const EXAMPLES = [example('cpu_example', 'CPU', 31, 5, 38), example('memory_example', 'Memory', 48, 2, 17)];

/** The monitored service does not report CPU or memory. That is said first; an example is shown only on request. */
export function DemoMetrics() {
  const [show, setShow] = useState(false);
  return (
    <Card
      className="mb-6"
      title="CPU and memory"
      actions={<><span className={cx(BADGE, 'text-warn ring-1 ring-inset ring-warn/40')}>{show ? 'Demonstration data' : 'Not collected'}</span><Button onClick={() => setShow(!show)}>{show ? 'Hide the example' : 'Show an example'}</Button></>}
    >
      <p className="text-[13px] text-muted">The monitored service does not report CPU or memory, so there is nothing real to chart here.{show && ' The curves below are invented to show the layout. They are not measurements and no investigation uses them.'}</p>
      {show && (
        <div className="mt-4 grid animate-fade-in gap-4 md:grid-cols-2">
          {EXAMPLES.map((s) => <figure key={s.key} className="rounded-lg border border-dashed border-warn/40 p-3"><figcaption className="mb-1 text-[13px]">{s.label} <span className="text-warn">(example, not measured)</span></figcaption><MetricChart series={s} height={150} /></figure>)}
        </div>
      )}
    </Card>
  );
}
