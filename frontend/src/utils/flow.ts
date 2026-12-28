/** The seven steps of an investigation, each with what was really recorded for it. */
import type { CaseRow, Finding, Package } from '../services/api/review';
import { robustness, stageOf } from './investigation';
import { isConfirmed } from './cases';

export type StepMark = 'done' | 'doubt' | 'none';
export type StepId = 'detected' | 'signals' | 'evidence' | 'systems' | 'cause' | 'confidence' | 'report';
export interface FlowStep { id: StepId; title: string; result: string; mark: StepMark; /** Case tab with everything behind this step. */ tab: string }

const many = (n: number, one: string, more = `${one}s`) => `${n} ${n === 1 ? one : more}`;

/** Services and components that left at least one record. */
export const systemsOf = (pkg: Package) => {
  const count = new Map<string, number>();
  for (const e of pkg.evidence) if (e.component) count.set(e.component, (count.get(e.component) ?? 0) + 1);
  return [...count].map(([name, records]) => ({ name, records })).sort((a, b) => b.records - a.records);
};

export function flowOf(pkg: Package, finding?: Finding): FlowStep[] {
  const confirmed = pkg.verdict === 'CONFIRMED_INCIDENT' && !!finding;
  const quiet = pkg.verdict === 'FALSE_ALARM';
  const systems = systemsOf(pkg);
  const hold = robustness(pkg);
  const identified = finding?.root_cause_status === 'IDENTIFIED';
  return [
    { id: 'detected', title: 'Anomaly detected', result: pkg.signal.length ? many(pkg.signal.length, 'signal') + ' raised' : pkg.anomalies.length ? many(pkg.anomalies.length, 'abnormal reading') : 'No signal recorded', mark: pkg.signal.length || pkg.anomalies.length ? 'done' : 'none', tab: 'summary' },
    { id: 'signals', title: 'Initial signal analysis', result: quiet ? 'Explained without a fault' : pkg.verdict === 'INSUFFICIENT_EVIDENCE' ? 'Too little to judge' : `A real fault, ${pkg.detection_confidence.grade.toLowerCase()} confidence`, mark: pkg.verdict === 'INSUFFICIENT_EVIDENCE' ? 'doubt' : 'done', tab: 'evidence' },
    { id: 'evidence', title: 'Evidence collection', result: `${many(pkg.evidence.length, 'record')} from ${many(pkg.investigation.reads_used, 'source')}${pkg.missing_evidence.length ? `, ${pkg.missing_evidence.length} missing` : ''}`, mark: pkg.evidence.length ? (pkg.missing_evidence.length ? 'doubt' : 'done') : 'none', tab: 'evidence' },
    { id: 'systems', title: 'Cross-system investigation', result: systems.length ? `${many(systems.length, 'system')} compared` : 'No system named', mark: systems.length > 1 ? 'done' : 'none', tab: 'evidence' },
    { id: 'cause', title: 'Root cause identification', result: confirmed ? (identified ? 'One explanation passed' : 'Not established') : quiet ? 'Not needed' : 'Withheld', mark: confirmed && identified ? 'done' : quiet ? 'none' : 'doubt', tab: confirmed ? 'hypotheses' : 'summary' },
    { id: 'confidence', title: 'Confidence assessment', result: confirmed ? `${finding.confidence.grade[0]}${finding.confidence.grade.slice(1).toLowerCase()}${hold.available ? `, survives ${hold.survived} of ${hold.total} removals` : ''}` : 'No cause to grade', mark: !confirmed ? 'none' : finding.confidence.grade === 'HIGH' || finding.confidence.grade === 'MEDIUM' ? 'done' : 'doubt', tab: 'robustness' },
    { id: 'report', title: 'Final investigation report', result: `Sealed, revision ${pkg.revision}`, mark: 'done', tab: 'audit' },
  ];
}

/** One plain sentence for the top of a case. */
export function headlineOf(pkg: Package, finding?: Finding): string {
  if (pkg.verdict === 'FALSE_ALARM') return 'This was a false alarm. Nothing needs fixing.';
  if (pkg.verdict !== 'CONFIRMED_INCIDENT' || !finding) return 'There is not enough evidence to say what happened.';
  const sure = finding.confidence.grade.toLowerCase();
  if (finding.root_cause_status !== 'IDENTIFIED') return 'This is a real incident, but the evidence does not prove one cause.';
  return stageOf(pkg) === 'Recovered' ? `A real incident that has since recovered. Its cause was found with ${sure} confidence.` : `This is a real incident, and its cause was found with ${sure} confidence.`;
}

/** Seconds from the first source read to the sealed package. A revision reuses earlier reads, so only a first revision can be timed. */
export function investigationSeconds(pkg: Package): number | null {
  if (pkg.revision !== 1) return null;
  const reads = pkg.sources.map((s) => Date.parse(s.retrieved_at ?? '')).filter(Number.isFinite);
  const seconds = (Date.parse(pkg.created_at) - Math.min(...reads)) / 1000;
  return Number.isFinite(seconds) && seconds >= 0 ? seconds : null;
}
/** Times are recorded to the second, so anything shorter is only known to be under one. */
export const fmtSeconds = (s: number) => (s < 1 ? '< 1 s' : s < 60 ? `${Number(s.toFixed(1))} s` : `${Math.floor(s / 60)} min ${Math.round(s % 60)} s`);

export const isRecovered = (pkg: Package | null) => !!pkg && stageOf(pkg) === 'Recovered';

/** Abnormal signals of open incidents that have not returned to normal. */
export function activeAnomalies(rows: CaseRow[], of: (r: CaseRow) => Package | null): number {
  return rows.filter((r) => isConfirmed(r) && r.state === 'PENDING').flatMap((r) => of(r)?.anomalies ?? []).filter((a) => a.incident !== null && a.persistence !== 'RECOVERED' && a.persistence !== 'TRANSIENT').length;
}

/* ── Filters shared by the overview and the incident list ── */
export const RANGES = { '1h': ['Last hour', 1], '24h': ['Last 24 hours', 24], '7d': ['Last 7 days', 168], '30d': ['Last 30 days', 720] } as const;
export const within = (iso: string, range: string, now = Date.now()) => !(range in RANGES) || now - Date.parse(iso) <= RANGES[range as keyof typeof RANGES][1] * 3_600_000;

export type Level = 'ERROR' | 'WARN' | 'INFO' | 'DEBUG' | '';
/** The level a log line states about itself. Nothing is guessed from its words. */
export function levelOf(text: string): Level {
  const m = /\b(FATAL|CRITICAL|ERROR|WARN(?:ING)?|INFO|DEBUG|TRACE)\b/.exec(text.slice(0, 80))?.[1];
  return !m ? '' : m === 'FATAL' || m === 'CRITICAL' ? 'ERROR' : m.startsWith('WARN') ? 'WARN' : m === 'TRACE' ? 'DEBUG' : (m as Level);
}
