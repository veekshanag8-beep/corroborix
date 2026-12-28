import { BADGE } from '../common/Badges';
import { Card } from '../common/Card';
import { cx } from '../../utils/format';

/** The monitored service does not report CPU or memory. Saying so is the whole card: nothing is drawn in their place. */
export function DemoMetrics() {
  return (
    <Card className="mb-6" title="CPU and memory" actions={<span className={cx(BADGE, 'text-warn ring-1 ring-inset ring-warn/40')}>Not collected</span>}>
      <p className="text-[13px] text-muted">The monitored service does not report CPU or memory, so there is nothing to chart here.</p>
    </Card>
  );
}
