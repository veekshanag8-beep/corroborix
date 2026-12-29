import type { Package } from '../../services/api/review';
import { fmtDateTime } from '../../utils/format';
import { Card } from '../common/Card';
import { Cite } from './bits';

const clock = (at: string) => at.slice(11, 19);

/** Where the order of the incident is not known. The timeline shows the events themselves. */
export function EventOrder({ pkg, open }: { pkg: Package; open: (id: string) => void }) {
  const review = pkg.investigation.timeline_review;
  if (!review?.events.length) return null;
  const text = new Map(pkg.timeline.map((e) => [e.evidence, e.text]));
  const unsure = review.events.filter((e) => e.order === 'UNCERTAIN');
  return (
    <Card title="Is the order certain?" subtitle={`${review.events.length} dated events${review.undated ? `, ${review.undated} records without a time` : ''}`}>
      {unsure.length === 0 ? <p className="text-[13px] text-muted">Every listed event has a certain place in the order.</p> : (
        <>
          <p className="mb-3 text-[13px] text-warn">{unsure.length} event(s) are too close to the one before to say which came first.</p>
          <ol className="max-h-80 space-y-2.5 overflow-y-auto pr-1 text-[13px]" aria-label="Events of uncertain order">
            {unsure.map((e) => <li key={e.evidence} className="grid grid-cols-[72px_minmax(0,1fr)] gap-3"><span className="ui-ts text-xs" title={fmtDateTime(e.at)}>{clock(e.at)}</span><div className="min-w-0 break-words text-muted">{text.get(e.evidence)}<Cite ids={[e.evidence]} onOpen={open} /></div></li>)}
          </ol>
        </>
      )}
      {review.events_left_out > 0 && <p className="mt-2 text-xs text-faint">{review.events_left_out} later event(s) are not listed.</p>}
      {review.gaps.map((g, i) => <div key={i} className="mt-3 text-[13px] text-warn">{g.source} recorded nothing for {g.minutes} minutes from {clock(g.from)}, far longer than usual.<Cite ids={g.evidence} onOpen={open} /></div>)}
      {review.conflicts.map((c, i) => <div key={i} className="mt-3 text-[13px] text-warn">Records disagree about the time of {c.what}: {clock(c.from)} or {clock(c.to)}.<Cite ids={c.evidence} onOpen={open} /></div>)}
      <p className="mt-3 text-xs text-faint">{review.note}</p>
    </Card>
  );
}
