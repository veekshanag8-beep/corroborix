import { review, type CaseView, type Package } from '../../services/api/review';
import { usePoll } from '../../hooks/usePoll';
import { ConfidenceBadge } from '../common/Badges';
import { Card } from '../common/Card';
import { ErrorState, LoadingState } from '../common/States';
import { StateBadge, VerdictBadge } from './bits';

/** Every round of a case that was sent back: what was asked, what was read, and how the answer changed. */
export function Rounds({ view, pick }: { view: CaseView; pick: (revision: number) => void }) {
  const { package: now, latest_revision: latest, decisions } = view;
  const rounds = usePoll(
    () => Promise.all(Array.from({ length: latest }, async (_, i) => (i + 1 === now.revision ? now : (await review.one(now.case_id, i + 1)).package))),
    `${now.case_id}:rounds:${latest}:${now.revision}`, 0,
  );
  if (latest < 2) return null;
  return (
    <Card title="Investigation rounds" subtitle={`${latest} rounds, oldest first`}>
      {rounds.error ? <ErrorState error={rounds.error} what="the other rounds" /> : !rounds.data ? <LoadingState label="Loading the other rounds…" /> : (
        <ol className="space-y-5" aria-label="Investigation rounds">
          {rounds.data.map((p) => <Round key={p.revision} pkg={p} current={p.revision === now.revision} decision={decisions.find((d) => d.revision === p.revision)} pick={pick} />)}
        </ol>
      )}
    </Card>
  );
}

function Round({ pkg, current, decision, pick }: { pkg: Package; current: boolean; decision?: CaseView['decisions'][number]; pick: (revision: number) => void }) {
  const run = pkg.investigation;
  const finding = pkg.verdict === 'CONFIRMED_INCIDENT' ? pkg.findings[0] : undefined;
  const got = run.steps.filter((s) => !s.outcome || s.outcome === 'READ').map((s) => s.source);
  const lost = run.steps.filter((s) => s.outcome && s.outcome !== 'READ').map((s) => s.source);
  const out = pkg.reviewer_question?.sources_withdrawn ?? [];
  return (
    <li className={`min-w-0 space-y-1 break-words border-l-2 pl-3 text-[13px] ${current ? 'border-accent' : 'border-line'}`}>
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-medium">Round {pkg.revision}</span><VerdictBadge value={pkg.verdict} />{finding && <ConfidenceBadge grade={finding.confidence.grade} />}{decision && <StateBadge value={decision.decision} />}
        {current ? <span className="text-xs text-faint">shown on this page</span> : <button type="button" onClick={() => pick(pkg.revision)} className="text-xs text-accent hover:underline">Open round {pkg.revision}</button>}
      </div>
      <p className="text-muted">{pkg.reviewer_question ? `Asked: ${pkg.reviewer_question.question}` : 'The first investigation.'}</p>
      <p>{finding ? finding.root_cause : pkg.summary}</p>
      <details><summary className="cursor-pointer text-muted">{run.reads_used} read(s){run.evidence_kept?.length ? `, ${run.evidence_kept.length} source(s) kept from earlier` : ''}</summary>
        <p className="mt-1 font-mono text-xs text-muted">{got.join(', ') || 'Nothing new was read.'}</p>
        {lost.length > 0 && <p className="mt-1 text-xs text-warn">Asked for, and gave nothing: {lost.join(', ')}</p>}
      </details>
      {out.length > 0 && <p className="text-xs text-faint">Left out: {out.join(', ')}</p>}
      <p className="text-xs text-faint">Stopped: {run.stopped_because}</p>
      {decision && <p className="text-muted">{decision.reviewer}: {decision.reason}</p>}
    </li>
  );
}
