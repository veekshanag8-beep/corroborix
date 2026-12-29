import type { Package, TimelineReview } from '../../services/api/review';
import { fmtDateTime } from '../../utils/format';
import { Card } from '../common/Card';
import { Cite } from './bits';

const ORDER: Record<TimelineReview['events'][number]['order'], [string, string]> = {
  FIRST: ['first', 'text-faint'], AFTER: ['after', 'text-faint'], SAME_TIME: ['same time', 'text-faint'], UNCERTAIN: ['order uncertain', 'text-warn'],
};

/** What happened in the incident, in order, and where the order is not known. The trace shows what Corroborix did. */
export function EventOrder({ pkg, open }: { pkg: Package; open: (id: string) => void }) {
  const events = pkg.timeline ?? [];
  const review = pkg.investigation.timeline_review;
  const order = new Map((review?.events ?? []).map((e) => [e.evidence, e.order]));
  if (!events.length) return null;
  return (
    <Card title="Order of events" subtitle={`${events.length} dated records${review?.undated ? `, ${review.undated} without a time` : ''}`}>
      <ol className="max-h-80 space-y-2.5 overflow-y-auto pr-1 text-[13px]" aria-label="Order of events">
        {events.map((e) => {
          const place = order.get(e.evidence);
          return (
            <li key={e.evidence} className="grid grid-cols-[92px_minmax(0,1fr)] gap-3">
              <div><span className="ui-ts block text-xs" title={fmtDateTime(e.at)}>{e.at.slice(11, 19)}</span>{place && <span className={`text-[11px] ${ORDER[place]?.[1]}`}>{ORDER[place]?.[0] ?? place}</span>}</div>
              <div className="min-w-0 break-words"><span className="text-faint">{[e.kind, e.component].filter(Boolean).join(', ')}: </span>{e.text}<Cite ids={[e.evidence]} onOpen={open} /></div>
            </li>
          );
        })}
      </ol>
      {!!review?.events_left_out && <p className="mt-2 text-xs text-faint">{review.events_left_out} later event(s) are not listed.</p>}
      {review?.gaps.map((g, i) => <div key={i} className="mt-3 text-[13px] text-warn">{g.source} recorded nothing for {g.minutes} minutes from {g.from.slice(11, 19)}, far longer than usual.<Cite ids={g.evidence} onOpen={open} /></div>)}
      {review?.conflicts.map((c, i) => <div key={i} className="mt-3 text-[13px] text-warn">Records disagree about the time of {c.what}: {c.from.slice(11, 19)} or {c.to.slice(11, 19)}.<Cite ids={c.evidence} onOpen={open} /></div>)}
      {review && <p className="mt-3 text-xs text-faint">{review.note}</p>}
    </Card>
  );
}
