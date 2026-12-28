import { Check, CircleDashed, CircleHelp, X } from 'lucide-react';
import type { CaseView, Finding } from '../../services/api/review';
import { beganAt, DECISION_LABEL, detectedAt, STAGE_NOTE, stageOf } from '../../utils/investigation';
import { cx, fmtDateTime } from '../../utils/format';

type Mark = 'done' | 'open' | 'doubt' | 'bad';
const ICON = { done: Check, open: CircleDashed, doubt: CircleHelp, bad: X };
const TONE: Record<Mark, string> = { done: 'text-ok', open: 'text-accent', doubt: 'text-warn', bad: 'text-danger' };

/** Detected, investigated, diagnosed or not, decided: four different claims, never merged into one. */
export function StageRail({ view, finding }: { view: CaseView; finding?: Finding }) {
  const pkg = view.package;
  const stage = stageOf(pkg);
  const seen = detectedAt(pkg) ?? beganAt(pkg, finding);
  const steps: [string, string, Mark][] = [
    ['Detected', seen ? fmtDateTime(seen) : 'time not recorded', 'done'],
    ['Investigated', `${pkg.investigation.reads_used} sources read, ${fmtDateTime(pkg.created_at)}`, 'done'],
    [stage === 'Detected' ? 'Not diagnosed' : stage, STAGE_NOTE[stage], stage === 'Unresolved' || stage === 'Detected' ? 'doubt' : 'done'],
    [DECISION_LABEL[view.state], view.state === 'PENDING' ? 'Nothing happens until someone decides' : fmtDateTime(view.decisions[view.decisions.length - 1]?.decided_at), view.state === 'PENDING' ? 'open' : view.state === 'APPROVED' ? 'done' : view.state === 'REJECTED' ? 'bad' : 'doubt'],
  ];
  return (
    <ol className="grid gap-px overflow-hidden rounded-md border border-line bg-line sm:grid-cols-2 xl:grid-cols-4" aria-label="Investigation status">
      {steps.map(([title, note, mark]) => {
        const Icon = ICON[mark];
        return <li key={title} className="flex min-w-0 gap-2.5 bg-surface px-3.5 py-3"><Icon className={cx('mt-0.5 h-4 w-4 shrink-0', TONE[mark])} aria-hidden /><span className="min-w-0"><span className="block text-[13px] font-medium">{title}</span><span className="block text-xs leading-relaxed text-muted">{note}</span></span></li>;
      })}
    </ol>
  );
}
