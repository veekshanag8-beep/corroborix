import type { Finding } from '../../services/api/review';
import { cx } from '../../utils/format';
import { BADGE } from '../common/Badges';
import { Cite } from './bits';

export type PlanState = 'PASS' | 'FAIL' | 'NOT_APPLICABLE' | 'NOT_RECORDED';
/** Anything but a recorded PASS is not a pass, also when nothing was recorded at all. */
export const planState = (f: Finding): PlanState => f.plan_validation?.result ?? 'NOT_RECORDED';
export const PLAN: Record<PlanState, [string, string, string]> = {
  PASS: ['Plan validated', 'text-ok ring-ok/40', 'Passed.'],
  FAIL: ['Plan failed', 'text-danger ring-danger/40', 'Failed. The proposed change was withdrawn, and this package cannot be approved. Reject it, or send it back with a question.'],
  NOT_APPLICABLE: ['No plan to check', 'text-muted ring-line-strong', 'Not applicable. No change is proposed, so there is no plan to check. This is not a pass.'],
  NOT_RECORDED: ['Not validated', 'text-warn ring-warn/40', 'Not validated. This package was made by an earlier version, and nothing in it shows that the plan was checked.'],
};
export const PlanBadge = ({ value }: { value: PlanState }) => <span data-plan={value} className={cx(BADGE, 'ring-1 ring-inset', PLAN[value][1])}>{PLAN[value][0]}</span>;

/** The validation agent's result, check by check. The check of the diagnosis is something else. */
export function PlanCheck({ finding, open }: { finding: Finding; open: (id: string) => void }) {
  const plan = finding.plan_validation;
  const state = planState(finding);
  return (
    <section aria-label="Check of the plan" className="mt-4 rounded-md bg-raised px-3 py-2.5 text-[13px]">
      <div className="flex flex-wrap items-center gap-2"><h3 className="font-medium">Check of the plan by the validation agent</h3><PlanBadge value={state} /></div>
      <p className={cx('mt-1', PLAN[state][1].split(' ')[0])}>{PLAN[state][2]}{state === 'PASS' && plan && ` ${plan.checks.filter((c) => c.result === 'PASS').length} of ${plan.checks.length} checks.`}</p>
      {plan?.withdrawn && <p className="mt-1 break-words text-muted">Withdrawn proposal: {plan.withdrawn}</p>}
      {!!plan?.failures.length && <><p className="mt-2 font-medium">Why it failed</p><ul className="list-disc space-y-1 break-words pl-4 text-muted">{plan.failures.map((x) => <li key={x}>{x}</li>)}</ul></>}
      {!!plan?.checks.length && (
        <ul className="mt-2 space-y-2" aria-label="Validation checks">
          {plan.checks.map((c, i) => (
            <li key={i} className="grid grid-cols-[52px_minmax(0,1fr)] gap-2">
              <span className={cx('font-mono text-xs leading-5', c.result === 'PASS' ? 'text-ok' : 'text-danger')}>{c.result}</span>
              <div className="min-w-0 break-words"><span>{c.check}.</span> <span className="text-muted">{c.detail}</span><Cite ids={c.evidence} onOpen={open} /></div>
            </li>
          ))}
        </ul>
      )}
      {!!plan?.assumptions.length && <><p className="mt-2 font-medium">Assumed, not taken from the evidence</p><ul className="list-disc space-y-1 break-words pl-4 text-muted">{plan.assumptions.map((x) => <li key={x}>{x}</li>)}</ul></>}
      {state !== 'NOT_APPLICABLE' && plan?.rule && <p className="mt-2 text-xs text-faint">{plan.rule}</p>}
    </section>
  );
}
