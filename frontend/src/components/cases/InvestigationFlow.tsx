import { useState, type ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, BadgeCheck, ChevronDown, Crosshair, FileCheck2, Fingerprint, Gauge, Network, Radar, Siren, UserRoundCheck } from 'lucide-react';
import type { CaseView, Finding } from '../../services/api/review';
import { flowOf, systemsOf, type FlowStep, type StepId, type StepMark } from '../../utils/flow';
import { DECISION_LABEL, detectedAt, robustness } from '../../utils/investigation';
import { cx, fmtDateTime, fmtTime } from '../../utils/format';
import { BUTTON_CLS, Card } from '../common/Card';
import { Cite } from './bits';
import { ImpactGraph } from './ImpactGraph';
import { AgainstNormal, Rubric, ScoreRing } from './Insight';

const ICON: Record<StepId, typeof Siren> = { detected: Siren, signals: Radar, evidence: Fingerprint, systems: Network, cause: Crosshair, confidence: Gauge, report: FileCheck2 };
const NODE: Record<StepMark, string> = { done: 'border-accent/60 bg-accent/14 text-accent-strong', doubt: 'border-warn/60 bg-warn/12 text-warn', none: 'border-line-strong bg-raised text-faint' };
export const MARK_NOTE: Record<StepMark, string> = { done: 'Completed', doubt: 'Completed with open doubts', none: 'Not applicable to this case' };

/** Seven steps and the human gate in one line. Each opens its own detail. */
export function FlowRail({ view, finding, to }: { view: CaseView; finding?: Finding; to: (step: StepId | 'decision') => string }) {
  const steps = flowOf(view.package, finding);
  const gate = view.state === 'PENDING' ? 'Waiting for you' : DECISION_LABEL[view.state].replace(' by a person', '');
  return (
    <ol aria-label="Investigation progress" className="ui-stagger grid grid-cols-2 gap-x-2 gap-y-1 sm:grid-cols-4 xl:grid-cols-8">
      {steps.map((s, i) => <RailItem key={s.id} to={to(s.id)} Icon={ICON[s.id]} title={s.title} note={s.result} cls={NODE[s.mark]} hint={MARK_NOTE[s.mark]} line={i > 0} />)}
      <RailItem to={to('decision')} Icon={UserRoundCheck} title="Human decision" note={gate} cls={view.state === 'APPROVED' ? NODE.done : view.state === 'PENDING' ? 'ui-waiting border-dashed border-accent bg-transparent text-accent' : NODE.doubt} hint="Corroborix stops here. A person decides." line />
    </ol>
  );
}

function RailItem({ to, Icon, title, note, cls, hint, line }: { to: string; Icon: typeof Siren; title: string; note: string; cls: string; hint: string; line: boolean }) {
  return (
    <li className="relative min-w-0">
      {line && <span className="absolute right-[calc(100%-6px)] top-[25px] hidden ui-grow h-px w-[calc(100%-46px)] bg-gradient-to-r from-accent/60 to-line-strong xl:block" aria-hidden />}
      <Link to={to} title={hint} className="group relative flex h-full items-start gap-2.5 rounded-lg p-2 transition-colors hover:bg-raised/70 xl:block">
        <span className={cx('flex h-[34px] w-[34px] shrink-0 items-center justify-center rounded-full border transition duration-200 group-hover:scale-110 group-hover:shadow-[0_0_0_4px_rgb(220_171_79/0.12)]', cls)}><Icon className="h-4 w-4" aria-hidden /></span>
        <span className="block min-w-0 xl:mt-2"><span className="block text-[12.5px] font-medium leading-snug">{title}</span><span className="mt-0.5 block text-xs leading-snug text-faint">{note}</span></span>
      </Link>
    </li>
  );
}

/** Seven marks for a table row. */
export function FlowBar({ steps }: { steps: FlowStep[] | null }) {
  if (!steps) return <span className="block h-1.5 w-24 animate-pulse rounded-full bg-raised" />;
  const doubt = steps.filter((s) => s.mark === 'doubt').map((s) => s.title.toLowerCase());
  return (
    <span className="flex gap-[3px]" role="img" aria-label={`Seven steps completed${doubt.length ? `, open doubts in ${doubt.join(', ')}` : ''}`}>
      {steps.map((s) => <span key={s.id} title={`${s.title}: ${s.result}`} className={cx('h-1.5 w-3.5 rounded-full', s.mark === 'done' ? 'bg-accent' : s.mark === 'doubt' ? 'bg-warn/45 ring-1 ring-inset ring-warn' : 'bg-line-strong')} />)}
    </span>
  );
}

/** How the system arrived at its answer, one step at a time. */
export function InvestigationFlow({ view, finding, open, start, goto }: { view: CaseView; finding?: Finding; open: (id: string) => void; start?: string | null; goto: (tab: string) => void }) {
  const pkg = view.package;
  const steps = flowOf(pkg, finding);
  const [shown, setShown] = useState<StepId[]>([steps.find((s) => s.id === start)?.id ?? 'detected']);
  const all = shown.length === steps.length;
  const next = (id: StepId) => {
    setShown([id]);
    document.getElementById(`flow-${id}`)?.focus();
  };
  return (
    <Card title="How Corroborix reached this answer" actions={<button type="button" onClick={() => setShown(all ? [] : steps.map((s) => s.id))} className="text-[13px] text-accent hover:underline">{all ? 'Close all' : 'Open all'}</button>}>
      <ol>
        {steps.map((s, i) => {
          const Icon = ICON[s.id];
          const on = shown.includes(s.id);
          return (
            <li key={s.id} className="relative grid grid-cols-[36px_minmax(0,1fr)] gap-x-3 pb-2 last:pb-0 sm:gap-x-4">
              {i < steps.length - 1 && <span className={cx('absolute bottom-0 left-[17.5px] top-10 w-px', s.mark === 'none' ? 'bg-line-strong' : 'bg-gradient-to-b from-accent/70 to-accent/20')} aria-hidden />}
              <span className={cx('relative mt-1 flex h-9 w-9 items-center justify-center rounded-full border', NODE[s.mark], on && 'shadow-[0_0_0_4px_rgb(220_171_79/0.1)]')} title={MARK_NOTE[s.mark]}><Icon className="h-4 w-4" aria-hidden /></span>
              <div className={cx('min-w-0 rounded-lg border transition-colors', on ? 'mb-2 border-line-strong bg-canvas/40' : 'border-transparent')}>
                <button id={`flow-${s.id}`} type="button" aria-expanded={on} onClick={() => setShown(on ? shown.filter((x) => x !== s.id) : [...shown, s.id])} className="flex min-h-11 w-full flex-wrap items-center gap-x-3 gap-y-0.5 rounded-lg px-3 py-2 text-left hover:bg-raised/50">
                  <span className="text-[14px] font-medium">{s.title}</span>
                  <span className={cx('text-[13px]', s.mark === 'doubt' ? 'text-warn' : 'text-muted')}>{s.result}</span>
                  <ChevronDown className={cx('ml-auto h-4 w-4 text-faint transition-transform', on && 'rotate-180')} aria-hidden />
                </button>
                {on && (
                  <div className="animate-fade-in space-y-4 px-3 pb-3.5 pt-1.5 text-[13px]">
                    <Detail id={s.id} view={view} finding={finding} open={open} />
                    <div className="flex flex-wrap gap-2 border-t border-line pt-3">
                      {steps[i + 1] && <button type="button" onClick={() => next(steps[i + 1].id)} className={cx('inline-flex h-8 items-center gap-1.5 rounded-md px-3 font-medium', BUTTON_CLS.secondary)}>Next: {steps[i + 1].title.toLowerCase()}<ArrowRight className="h-3.5 w-3.5" aria-hidden /></button>}
                      {s.tab !== 'summary' && <button type="button" onClick={() => goto(s.tab)} className={cx('inline-flex h-8 items-center rounded-md px-3', BUTTON_CLS.ghost)}>Everything behind this step</button>}
                    </div>
                  </div>
                )}
              </div>
            </li>
          );
        })}
      </ol>
    </Card>
  );
}

function Detail({ id, view, finding, open }: { id: StepId; view: CaseView; finding?: Finding; open: (id: string) => void }): ReactNode {
  const pkg = view.package;
  if (id === 'detected') return (
    <>
      <p className="text-muted">First signal: {fmtDateTime(detectedAt(pkg))}.</p>
      <ul className="space-y-3">{pkg.signal.slice(0, 5).map((s, i) => <li key={i} className="min-w-0 break-words"><span className="mr-2 font-mono text-xs text-faint">{fmtTime(s.at, true)}</span>{s.component && <span className="mr-1.5 font-medium">{s.component}</span>}{s.text}<Cite ids={s.evidence} onOpen={open} /></li>)}</ul>
      {pkg.signal.length > 5 && <p className="text-faint">and {pkg.signal.length - 5} more</p>}
      {!pkg.signal.length && <p className="text-muted">No alert came with this case. The abnormal readings were found in the evidence.</p>}
    </>
  );
  if (id === 'signals') return (
    <div className="grid gap-5 md:grid-cols-[minmax(0,1fr)_240px]">
      <ul className="space-y-3.5">
        {pkg.anomalies.slice(0, 5).map((a) => <li key={a.component + a.signal} className="min-w-0"><p className="break-words"><span className="font-medium">{a.component}</span> {a.signal} <span className="text-muted">reads {a.observed}, normally {a.baseline}</span></p><AgainstNormal {...a} bad={a.harmful} /><p className="mt-1 break-words text-xs text-faint">{a.why}</p></li>)}
        {!pkg.anomalies.length && <li className="text-muted">{pkg.verdict_reasons.join(' ') || 'No reading could be compared with a normal value.'}</li>}
      </ul>
      <div><p className="mb-3 text-xs text-faint">Is something really wrong?</p><ScoreRing of={pkg.detection_confidence} size={92} /><p className="mt-3 text-xs leading-relaxed text-muted">{pkg.detection_confidence.note}</p></div>
    </div>
  );
  if (id === 'evidence') return (
    <>
      <ol className="space-y-2.5">{pkg.investigation.steps.slice(0, 6).map((s) => <li key={s.step} className="grid grid-cols-[22px_minmax(0,1fr)] gap-1"><span className="font-mono text-xs leading-5 text-faint">{s.step}</span><span className="min-w-0 break-words"><span className="font-medium">{s.question}</span> <span className="text-muted">{s.found}</span></span></li>)}</ol>
      {pkg.investigation.steps.length > 6 && <p className="text-faint">and {pkg.investigation.steps.length - 6} more reads, listed below</p>}
      <p className="text-muted">Stopped because: {pkg.investigation.stopped_because}</p>
      {pkg.missing_evidence.length > 0 && <p className="text-warn">Not available: {pkg.missing_evidence.join('; ')}</p>}
    </>
  );
  if (id === 'systems') {
    const systems = systemsOf(pkg);
    const most = systems[0]?.records ?? 1;
    return (
      <>
        <ul className="grid gap-x-6 gap-y-2 sm:grid-cols-2">{systems.slice(0, 10).map((s) => <li key={s.name} className="grid grid-cols-[minmax(0,1fr)_90px_28px] items-center gap-2"><span className={cx('truncate', s.name === finding?.component && 'font-medium text-accent-strong')} title={s.name}>{s.name}</span><span className="h-1.5 rounded-full bg-raised"><span className="block h-full rounded-full bg-accent/70" style={{ width: `${(100 * s.records) / most}%` }} /></span><span className="text-right font-mono text-xs text-muted">{s.records}</span></li>)}</ul>
        {finding && pkg.dependency_graph.length > 0 ? <ImpactGraph pkg={pkg} finding={finding} /> : <p className="text-muted">{pkg.dependency_graph.length ? `${pkg.dependency_graph.length} dependencies recorded.` : 'The evidence has no dependency map, so nothing is assumed about which service feeds which.'}</p>}
      </>
    );
  }
  if (id === 'cause') return finding && pkg.verdict === 'CONFIRMED_INCIDENT' ? (
    <>
      <p className="break-words text-[15px] leading-relaxed">{finding.root_cause}</p>
      <ul className="space-y-1.5">{finding.cause_checks.map((c) => <li key={c.name} className="flex gap-2"><BadgeCheck className={cx('mt-0.5 h-4 w-4 shrink-0', c.result === 'PASS' || c.result === 'SUPPORTED' ? 'text-ok' : c.result === 'FAIL' ? 'text-danger' : 'text-warn')} aria-hidden /><span className="min-w-0 break-words text-muted">{c.explanation}</span></li>)}</ul>
      <p className="text-muted">{finding.hypotheses.length} explanations compared, {finding.hypotheses.filter((h) => h.status === 'REJECTED').length} rejected.</p>
    </>
  ) : <p className="leading-relaxed text-muted">{pkg.verdict_reasons.join(' ') || pkg.summary}</p>;
  if (id === 'confidence') {
    const hold = robustness(pkg);
    return finding && pkg.verdict === 'CONFIRMED_INCIDENT' ? (
      <div className="grid items-start gap-5 sm:grid-cols-[100px_minmax(0,1fr)]">
        <ScoreRing of={finding.confidence} size={96} />
        <div className="min-w-0 space-y-3"><Rubric rows={finding.confidence.rubric} /><p className="text-muted">{hold.available ? `The diagnosis was run again without each origin of evidence. It kept its cause in ${hold.survived} of ${hold.total}.` : hold.reason} The score counts rules met. It is not a probability.</p></div>
      </div>
    ) : <p className="text-muted">No cause was named, so there is nothing to grade.</p>;
  }
  return (
    <dl className="grid gap-3 sm:grid-cols-2">
      {[['Package', pkg.package_id], ['Sealed', fmtDateTime(pkg.created_at)], ['SHA-256', pkg.package_sha256], ['Decision', DECISION_LABEL[view.state]]].map(([k, v]) => <div key={k} className="min-w-0"><dt className="text-xs text-faint">{k}</dt><dd className="break-all">{v}</dd></div>)}
    </dl>
  );
}
