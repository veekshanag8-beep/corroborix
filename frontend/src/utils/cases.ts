import type { Anomaly, CaseRow, EvidenceRecord, Package } from '../services/api/review';

/** SEV1 is the most serious. A case without a severity sorts last. */
export const severityOf = (row: { severity: string | null }) => Number(row.severity?.replace(/\D/g, '')) || 9;
export const isConfirmed = (row: CaseRow) => row.verdict === 'CONFIRMED_INCIDENT';

/** The case to look at first: confirmed and undecided, then most serious, then newest. */
export function priorityCase(rows: CaseRow[]): CaseRow | null {
  const waiting = (r: CaseRow) => (isConfirmed(r) && r.state === 'PENDING' ? 0 : isConfirmed(r) ? 1 : 2);
  return [...rows].sort((a, b) => waiting(a) - waiting(b) || severityOf(a) - severityOf(b) || b.created_at.localeCompare(a.created_at))[0] ?? null;
}

export type SortKey = 'newest' | 'severity' | 'confidence';
export function sortCases(rows: CaseRow[], by: SortKey): CaseRow[] {
  const newest = (a: CaseRow, b: CaseRow) => b.created_at.localeCompare(a.created_at);
  return [...rows].sort((a, b) => (by === 'severity' ? severityOf(a) - severityOf(b) : by === 'confidence' ? (b.score ?? -1) - (a.score ?? -1) : 0) || newest(a, b));
}

const MINUTE = 60_000;
const STEPS = [1, 5, 15, 60, 6 * 60, 24 * 60, 7 * 24 * 60].map((m) => m * MINUTE);

export interface Bucket { t: number; confirmed: number; falseAlarm: number; insufficient: number }
/** Cases per equal slice of time, with the finest slice that needs at most `most` bars. Empty slices are kept. */
export function perPeriod(rows: CaseRow[], most = 24): { step: number; buckets: Bucket[] } {
  const times = rows.map((r) => Date.parse(r.created_at)).filter(Number.isFinite);
  if (!times.length) return { step: STEPS[0], buckets: [] };
  const [first, last] = [Math.min(...times), Math.max(...times)];
  const count = (step: number) => Math.floor(last / step) - Math.floor(first / step) + 1;
  let step = STEPS.find((s) => count(s) <= most) ?? STEPS[STEPS.length - 1];
  while (count(step) > most) step *= 2;
  const start = Math.floor(first / step) * step;
  const buckets: Bucket[] = Array.from({ length: count(step) }, (_, i) => ({ t: start + i * step, confirmed: 0, falseAlarm: 0, insufficient: 0 }));
  for (const r of rows) {
    const slot = buckets[Math.floor((Date.parse(r.created_at) - start) / step)];
    if (slot) slot[r.verdict === 'CONFIRMED_INCIDENT' ? 'confirmed' : r.verdict === 'FALSE_ALARM' ? 'falseAlarm' : 'insufficient']++;
  }
  return { step, buckets };
}

export interface Reading { id: string; t: number; value: number }
export interface ReadingSeries { component: string; metric: string; points: Reading[]; anomaly: Anomaly | null }
const metricName = (e: EvidenceRecord) => e.text.split('=')[0].trim();

/** Metric readings kept as evidence, one series per component and metric. Nothing is filled in between them. */
export function readings(pkg: Package): ReadingSeries[] {
  const out = new Map<string, ReadingSeries>();
  for (const e of pkg.evidence) {
    const t = e.at ? Date.parse(e.at) : NaN;
    if (e.kind !== 'metric' || typeof e.observed !== 'number' || !Number.isFinite(t) || !e.component) continue;
    const metric = metricName(e);
    const key = `${e.component}\n${metric}`;
    if (!out.has(key)) out.set(key, { component: e.component, metric, points: [], anomaly: pkg.anomalies.find((a) => a.component === e.component && a.signal === metric) ?? null });
    out.get(key)!.points.push({ id: e.id, t, value: e.observed });
  }
  return [...out.values()].filter((s) => s.points.length >= 3).map((s) => ({ ...s, points: s.points.sort((a, b) => a.t - b.t) }));
}

export interface ServiceRecord { name: string; cases: number; waiting: number; worst: string | null; latest: CaseRow }
/** Where past investigations placed the fault. */
export function byService(rows: CaseRow[]): ServiceRecord[] {
  const out = new Map<string, ServiceRecord>();
  for (const r of sortCases(rows, 'newest')) {
    if (!r.component || !isConfirmed(r)) continue;
    const s = out.get(r.component) ?? { name: r.component, cases: 0, waiting: 0, worst: null, latest: r };
    s.cases++;
    if (r.state === 'PENDING') s.waiting++;
    if (severityOf(r) < severityOf({ severity: s.worst })) s.worst = r.severity;
    out.set(r.component, s);
  }
  return [...out.values()].sort((a, b) => severityOf({ severity: a.worst }) - severityOf({ severity: b.worst }) || b.cases - a.cases);
}
