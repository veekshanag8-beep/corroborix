/**
 * What the pages say about a case, derived only from fields the backend recorded.
 * Nothing here estimates, scores or fills a gap: an absent field stays "not recorded".
 */
import type { CaseState, CaseView, Check, EvidenceRecord, Finding, Hypothesis, Package } from '../services/api/review';
import type { Independence } from '../types/corroborix';

export type Removal = Package['stability']['removals'][number];
export interface Origin {
  name: string;
  records: EvidenceRecord[];
  /** The diagnosis rests on it. */
  key: boolean;
  state: Independence;
  why: string;
  emitters: string[];
  lineages: string[];
  removal: Removal | null;
}

const known = (list: (string | null | undefined)[]) => [...new Set(list.filter((x): x is string => !!x))];

/**
 * Who observed the evidence, and whether the witnesses are separate. The same rule the backend uses for its reference
 * service: a shared lineage is dependence, a recorded emitter and lineage is a declaration, anything less is unknown.
 * No verifier exists, so nothing is ever VERIFIED_INDEPENDENT here.
 */
export function originsOf(pkg: Package, finding?: Finding): Origin[] {
  const keys = new Set(finding ? Object.values(finding.origins).flat() : []);
  const groups = new Map<string, EvidenceRecord[]>();
  for (const e of pkg.evidence) groups.set(e.origin, [...(groups.get(e.origin) ?? []), e]);
  const sources = new Map(pkg.sources.map((s) => [s.source_id, s]));
  // The backend's own verdict on the leading explanation comes first: it may not count what a source declares about itself.
  const footing = pkg.investigation.footing;
  const mayDeclare = !footing || footing.independence.includes('DECLARED_INDEPENDENT');
  const facts = [...groups].map(([name, records]) => {
    const from = known(records.map((r) => r.source)).map((id) => sources.get(id));
    const declared = from.length > 0 && from.every((s) => s?.emitter && s.lineage);
    return { name, records, declared, emitters: known(from.map((s) => s?.emitter)), lineages: known(from.map((s) => s?.lineage)) };
  });
  return facts
    .map(({ name, records, declared, emitters, lineages }): Origin => {
      const key = keys.has(name);
      const twins = facts.filter((o) => o.name !== name && o.lineages.some((l) => lineages.includes(l))).map((o) => o.name);
      const [state, why]: [Independence, string] = twins.length
        ? ['DEPENDENT', `Shares a recorded lineage with ${twins.join(', ')}. Together they count once.`]
        : key && keys.size === 1 && records.length > 1
          ? ['DEPENDENT', 'Every key record comes from this one origin. They repeat one witness and do not confirm each other.']
          : mayDeclare && declared && facts.some((o) => o.name !== name && o.declared)
            ? ['DECLARED_INDEPENDENT', 'A separate emitter and lineage were declared with the evidence. Nobody has verified them.']
            : ['UNKNOWN', declared ? 'Nothing recorded shows whether it is a separate witness.' : 'Its emitter or lineage was not recorded, so nothing shows whether it is a separate witness.'];
      return { name, records, key, state, why, emitters, lineages, removal: pkg.stability.removals.find((r) => r.origin === name) ?? null };
    })
    .sort((a, b) => Number(b.key) - Number(a.key) || b.records.length - a.records.length);
}

export const retrievalMethod = (pkg: Package) => (pkg.input.mode === 'LIVE' ? 'HTTP GET from the live service' : 'Read from the supplied file');

/* ── Where a case stands ── */
export type Stage = 'Detected' | 'Diagnosed' | 'Unresolved' | 'Recovered' | 'No incident';
export const STAGE_NOTE: Record<Stage, string> = {
  Detected: 'Something is wrong. No cause was examined yet.',
  Diagnosed: 'One explanation passed the tests. A person has not confirmed it unless the case is approved.',
  Unresolved: 'The evidence does not justify naming one cause.',
  Recovered: 'Every abnormal signal of this incident returned to its normal range.',
  'No incident': 'The signals were explained without a fault.',
};
export function stageOf(pkg: Package): Stage {
  if (pkg.verdict === 'FALSE_ALARM') return 'No incident';
  if (pkg.verdict !== 'CONFIRMED_INCIDENT') return 'Unresolved';
  if (!pkg.findings.length) return 'Detected';
  const mine = pkg.anomalies.filter((a) => a.incident === 1);
  if (mine.length > 0 && mine.every((a) => a.persistence === 'RECOVERED')) return 'Recovered';
  return pkg.findings[0].root_cause_status === 'IDENTIFIED' ? 'Diagnosed' : 'Unresolved';
}
export const DECISION_LABEL: Record<CaseState, string> = { PENDING: 'Waiting for a person', APPROVED: 'Approved by a person', REJECTED: 'Rejected by a person', SENT_BACK: 'Sent back with a question' };

/** When it began: the first dated link of the causal chain, else the first signal. */
export const beganAt = (pkg: Package, finding?: Finding) =>
  finding?.causal_chain.map((l) => l.at).filter((t): t is string => !!t).sort()[0] ?? pkg.signal.find((s) => s.at)?.at ?? null;
export const detectedAt = (pkg: Package) => pkg.signal.map((s) => s.at).filter((t): t is string => !!t).sort()[0] ?? null;

/* ── Hypotheses ── */
/** The four tests a candidate change went through. An explanation without a change was never tested this way. */
export function checksOf(finding: Finding, h: Hypothesis): Check[] {
  if (h.status === 'SELECTED' || h.status === 'LEADING') return finding.cause_checks;
  return [...finding.ruled_out, ...finding.competing_causes].find((o) => h.statement.startsWith(o.change))?.checks ?? [];
}

export interface Doubt { kind: 'Contradicting evidence' | 'Unresolved' | 'Insufficient evidence' | 'Load-bearing'; text: string; evidence: string[] }
/** Every recorded reason the leading explanation may still be wrong. */
export function doubtsOf(pkg: Package, finding: Finding): Doubt[] {
  const out: Doubt[] = finding.contradicting_evidence.map((c) => ({ kind: 'Contradicting evidence', text: c.statement, evidence: c.evidence }));
  for (const c of finding.cause_checks.filter((c) => c.result === 'FAIL' || c.result === 'UNKNOWN')) out.push({ kind: c.result === 'FAIL' ? 'Contradicting evidence' : 'Unresolved', text: c.explanation, evidence: c.evidence });
  for (const h of finding.hypotheses.filter((h) => h.status === 'UNRESOLVED')) out.push({ kind: 'Unresolved', text: `Not ruled out: ${h.statement} ${h.reason}`, evidence: [...h.supporting_evidence, ...h.contradicting_evidence] });
  const open = new Set(finding.hypotheses.flatMap((h) => h.missing));
  for (const m of new Set([...pkg.missing_evidence, ...finding.knowledge.unknowns.map((u) => u.statement)])) if (!open.has(m)) out.push({ kind: 'Insufficient evidence', text: `Not available: ${m}.`, evidence: [] });
  for (const c of finding.competing_causes) if (!finding.hypotheses.some((h) => h.status === 'UNRESOLVED' && h.statement.startsWith(c.change))) out.push({ kind: 'Unresolved', text: `${c.change}: ${c.reason}`, evidence: c.evidence });
  if (finding === pkg.findings[0]) for (const text of pkg.investigation.known_limitations ?? []) out.push({ kind: 'Unresolved', text, evidence: [] });
  if (finding === pkg.findings[0] && pkg.stability.load_bearing.length) out.push({ kind: 'Load-bearing', text: `Without ${pkg.stability.load_bearing.join(' or ')}, this conclusion does not stand.`, evidence: [] });
  return out;
}

/* ── Robustness ── */
export const holds = (r: Removal) => r.effect === 'UNCHANGED' || r.effect === 'WEAKER';
export const REMOVAL: Record<string, { label: string; tone: 'ok' | 'warn' | 'danger' }> = {
  UNCHANGED: { label: 'Same conclusion', tone: 'ok' },
  WEAKER: { label: 'Same cause, weaker', tone: 'warn' },
  ABSTAINS: { label: 'Conclusion lost', tone: 'danger' },
  CHANGES: { label: 'Different answer', tone: 'danger' },
};
export function robustness(pkg: Package) {
  const { tested, reason, removals, load_bearing } = pkg.stability;
  if (!tested || !removals.length) return { available: false as const, reason: reason || 'No evidence-removal test was recorded for this case.' };
  const survived = removals.filter(holds).length;
  const status = removals.some((r) => r.effect === 'CHANGES') ? 'Unstable' : load_bearing.length ? 'Fragile' : 'Stable';
  return { available: true as const, survived, total: removals.length, status, bearing: load_bearing, removals };
}

/* ── Timeline ── */
export interface StoryEvent { at: string; kind: string; component: string | null; text: string; evidence: string | null; /** Worth showing before any raw record. */ key: boolean }
/** Raw records, the moments a signal left its range, and what Corroborix and the reviewer did. Undated events are left out. */
export function storyOf(pkg: Package, view?: Pick<CaseView, 'decisions'>): StoryEvent[] {
  const out: StoryEvent[] = pkg.timeline.map((e) => ({ ...e, key: ['change', 'signal', 'run'].includes(e.kind) }));
  for (const a of pkg.anomalies) if (a.first_deviation) out.push({ at: a.first_deviation, kind: 'anomaly', component: a.component, text: `${a.signal} left its normal range, ${a.baseline} to ${a.observed}${a.persistence === 'RECOVERED' ? '. It later recovered' : ''}${a.incident === null ? '. Not part of this incident' : ''}`, evidence: a.evidence[0] ?? null, key: a.incident !== null });
  const read = pkg.sources.map((s) => s.retrieved_at).filter((t): t is string => !!t).sort();
  if (read[0]) out.push({ at: read[0], kind: 'investigation', component: null, text: `Investigation started. ${pkg.investigation.reads_used} of ${pkg.investigation.sources_available} sources were read`, evidence: null, key: true });
  out.push({ at: pkg.created_at, kind: 'investigation', component: null, text: `Package ${pkg.package_id} sealed: ${pkg.verdict.replace(/_/g, ' ').toLowerCase()}`, evidence: null, key: true });
  for (const d of view?.decisions ?? []) out.push({ at: d.decided_at, kind: 'investigation', component: null, text: `${d.reviewer}: ${d.decision.replace(/_/g, ' ').toLowerCase()}. ${d.reason}`, evidence: null, key: true });
  return out.filter((e) => Number.isFinite(Date.parse(e.at))).sort((a, b) => Date.parse(a.at) - Date.parse(b.at));
}
