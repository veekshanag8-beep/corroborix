/**
 * Cases and human decisions. Always same-origin: the backend serves this page, and in
 * development Vite proxies /review. Other sites cannot send these requests.
 */
import { ApiError } from './client';

export type Verdict = 'CONFIRMED_INCIDENT' | 'FALSE_ALARM' | 'INSUFFICIENT_EVIDENCE';
export type Decision = 'APPROVED' | 'REJECTED' | 'SENT_BACK';
export type CaseState = Decision | 'PENDING';
export type Grade = 'HIGH' | 'MEDIUM' | 'LOW' | 'NONE';

export interface CaseRow {
  case_id: string; name: string; mode: string; revision: number; created_at: string; verdict: Verdict; summary: string;
  component: string | null; failure_domain: string | null; severity: string | null; confidence: Grade | null; score: number | null;
  incidents: number; state: CaseState; reviewer: string | null; decided_at: string | null;
}
export interface Check { name: string; result: 'PASS' | 'SUPPORTED' | 'UNKNOWN' | 'FAIL'; explanation: string; evidence: string[] }
export interface ChainLink { role: 'trigger' | 'mechanism' | 'symptom' | 'impact'; component: string | null; at: string | null; statement: string; evidence: string[] }
export interface Account { username: string; name: string; role: 'approver' | 'viewer' }
export interface Anomaly {
  component: string; signal: string; class: string; observed: number | string; baseline: number | string; threshold: number | string; first_deviation: string | null;
  persistence: 'PERSISTENT' | 'INTERMITTENT' | 'RECOVERED' | 'TRANSIENT'; harmful: boolean; incident: number | null; earliest: boolean; why: string; evidence: string[];
}
export interface Hypothesis {
  id: string; statement: string; status: 'SELECTED' | 'LEADING' | 'UNRESOLVED' | 'LESS_LIKELY' | 'REJECTED'; reason: string;
  supporting_evidence: string[]; contradicting_evidence: string[]; missing: string[];
}
export interface Claim { statement: string; evidence: string[] }
export interface Knowledge { observed_facts: Claim[]; inferences: Claim[]; assumptions: Claim[]; unknowns: Claim[] }
export interface Verification { result: 'PASS' | 'WARN' | 'FAIL'; rule: string; checks: { check: string; result: 'PASS' | 'WARN' | 'FAIL'; detail: string; evidence: string[] }[] }
export interface Confidence { grade: Grade; score: number; rubric: { criterion: string; earned: number; possible: number; reason: string }[]; note: string }
export interface Traces {
  spans: number; traces: number; method: string; problems: { statement: string; count: number; evidence: string[] }[];
  own_time: { service: string; operation: string; normal_ms: number; now_ms: number; abnormal: boolean; evidence: string[] }[];
  critical_path: { service: string; calls?: string | null; operation: string; duration_ms: number; evidence?: string[] }[];
}
export interface OtherCause { change: string; component: string | null; at: string | null; evidence: string[]; reason: string; checks?: Check[] }
export interface Recommendation {
  kind: string; executed: false; reason?: string; checks?: string[];
  action: null | {
    component: string; summary: string; changes_system: boolean; parameter?: string; current_value?: unknown; proposed_value?: unknown;
    value_source: string; steps: string[]; evidence: string[]; open_decisions?: string[];
  };
  risk: { level: string; rule?: string; factors?: { factor: string; level: string; reason: string }[]; disruption?: string; areas: { area: string; likelihood: string; severity: string; level: string; reason: string; evidence: string[] }[] };
  impact: { failing_downstream: { component: string }[]; at_risk_downstream: { component: string; hops: number }[]; blast_radius: number; dependency_map: string; if_applied: string; if_not_applied: string;
    observed: { basis: string; statements: (Claim & { component: string })[] }; estimated: { basis: string; components_at_risk: string[]; user_facing: string } };
  validation: null | { before: string[]; after: { measure: string; now: string; expect: string; pass_if: string; fail_if: string; source: string }[]; watch_for: string; watch_source: string };
  rollback: null | { when: string[]; steps: string[]; restore_to?: unknown; limitations: string[]; known_good: { available: boolean; note: string; setting?: string; value?: unknown } };
}
/** The validation agent's check of the plan. `verification` is the check of the diagnosis. */
export interface PlanValidation {
  result: 'PASS' | 'FAIL' | 'NOT_APPLICABLE'; checks: { check: string; result: 'PASS' | 'FAIL'; detail: string; evidence: string[] }[];
  failures: string[]; assumptions: string[]; rule: string; withdrawn: string | null;
}
export interface Finding {
  component: string; failure_domain: string; failure_domain_title: string; mechanism: string | null; root_cause_status: string; root_cause: string;
  confidence: Confidence; hypotheses: Hypothesis[]; knowledge: Knowledge; verification: Verification;
  severity: string; severity_reasons: string[]; causal_chain: ChainLink[]; cause_checks: Check[]; origins: Record<string, string[]>;
  competing_causes: OtherCause[]; ruled_out: OtherCause[]; contradicting_evidence: { statement: string; evidence: string[] }[]; recommendation: Recommendation; plan_validation?: PlanValidation;
}
export type LedgerStatus = Hypothesis['status'] | 'WITHDRAWN';
/** One real read. Fields that may be absent are absent from packages made by earlier versions. */
export interface Step {
  step: number; id?: string; tool?: string; source: string; question: string; why: string; hypothesis: string; outcome?: 'READ' | 'EMPTY' | 'UNUSABLE' | 'FAILED' | 'REJECTED'; found: string; evidence?: string[];
  effect: string; before: string; after: string; changed?: boolean; then?: string; records?: number; planner: string;
  hypothesis_changes?: { id: string; from: LedgerStatus | null; to: LedgerStatus }[]; provenance?: { sha256?: string; via?: string; requests?: number; origins?: string[] };
}
export interface Action { id: string; agent: string; action: string; step: string | null; status: 'DONE' | 'FAILED'; detail: string; refs: string[]; tool_call: boolean; model_call: boolean }
export interface LedgerEntry { id: string; statement: string; component: string | null; status: LedgerStatus; reason: string; missing: string[]; supporting_evidence: string[]; contradicting_evidence: string[];
  finding?: string; history?: { step: number; status: LedgerStatus; reason: string }[] }
export interface Leader { step: number; component: string; mechanism: string | null; cause_status: string; trigger: string | null; grade: Grade }
export type Relation = 'VERIFIED_INDEPENDENT' | 'DECLARED_INDEPENDENT' | 'DEPENDENT' | 'UNKNOWN' | 'SINGLE_ORIGIN';
/** What the leading explanation stands on. `independence` lists each relation that occurs between its origins, not which pair has it. */
export interface Footing { records: number; origins: string[]; independence: Relation[]; circular: boolean; note: string }
export interface Stop { code: string; reason: string; open_questions: string[]; set_aside?: string[]; not_read?: string[]; unavailable?: string[]; copies_skipped?: string[] }
export interface TimelineReview {
  events: { at: string; evidence: string; order: 'FIRST' | 'AFTER' | 'SAME_TIME' | 'UNCERTAIN' }[]; events_left_out: number; undated: number; note: string;
  gaps: { source: string; component: string | null; from: string; to: string; minutes: number; evidence: string[] }[]; conflicts: { what: string; from: string; to: string; evidence: string[] }[];
}
export interface SourceRecord {
  source_id: string; status: 'unread' | 'read' | 'empty' | 'unreadable' | 'unsupported' | 'missing'; detail: string; sha256: string; records: number;
  locator?: string; kinds?: string[]; emitter?: string | null; lineage?: string | null; retrieved_at?: string | null; via?: string;
}
export interface ChangeHistory { component: string; coverage: 'COMPLETE' | 'PARTIAL' | 'UNKNOWN'; states: Record<string, string>; missing: string[] }
export interface EvidenceRecord { id: string; kind: string; source: string; origin: string; at: string | null; component: string | null; text: string; source_sha256: string; role: string; observed?: number | string | null; expected?: number | string | null; trace_id?: string; span_id?: string; reliability: string; missing_fields: string[] }
export interface TimelineEvent { at: string; kind: string; component: string | null; text: string; evidence: string }
export interface Package {
  package_id: string; anomalies: Anomaly[]; detection_confidence: Confidence; traces: Traces; workflow: { stage: string; module: string; did: string; uses_model: boolean }[];
  case_id: string; revision: number; created_at: string; input: { name: string; mode: string }; verdict: Verdict; verdict_reasons: string[]; summary: string;
  findings: Finding[]; stability: { tested: boolean; reason: string; removals: { origin: string; records_removed: number; effect: string; detail: string }[]; load_bearing: string[] };
  signal: { component: string | null; text: string; at: string | null; evidence: string[] }[]; timeline: TimelineEvent[];
  missing_evidence: string[]; dependency_graph: { from: string; to: string; evidence: string }[]; evidence: EvidenceRecord[];
  sources: SourceRecord[]; verdict_evidence?: string[];
  untrusted_instructions: { evidence: string[]; text: string; handling: string }[]; masking: { by_class: Record<string, number>; note: string };
  investigation: {
    method?: string; steps: Step[]; stopped_because: string; stop?: Stop; footing?: Footing | null; leading_explanations?: Leader[]; timeline_review?: TimelineReview; copies_skipped?: { source: string; same_as: string }[]; reads_used: number; reads_in_earlier_rounds?: number; reads_in_total?: number; read_limit_in_total?: number | null; sources_available: number;
    tool_calls?: number; requests_sent?: number; evidence_kept?: string[]; actions?: Action[]; hypotheses?: LedgerEntry[]; change_history?: ChangeHistory[]; known_limitations?: string[]; timing?: { step: string; at: string; duration_ms: number }[]; model_usage: { model: string | null; calls: number; input_tokens: number; output_tokens: number };
  };
  reviewer_question: null | { question: string; answer: string; sources_withdrawn: string[] }; package_sha256: string;
}
export interface DecisionRecord { revision: number; decision: Decision; reviewer: string; reason: string; decided_at: string; package_sha256: string }
export interface AuditEvent { id: number; at: string; event: string; actor: string; case_id?: string | null; revision: number | null; detail: string }
export interface CaseView { package: Package; decisions: DecisionRecord[]; latest_revision: number; state: CaseState; records_intact: boolean; approval: { valid: boolean; reason: string }; audit: AuditEvent[] }
export interface LiveState { configured: boolean; platform?: string; services?: string[]; failing?: Record<string, number>; silent?: string[]; slow?: Record<string, string>; checked_at?: string | null; open_case?: string | null; error?: string | null }

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/review${path}`, { ...init, headers: { Accept: 'application/json', ...init?.headers } });
  } catch {
    throw new ApiError('The Corroborix backend does not answer', 'network');
  }
  const body: unknown = await res.json().catch(() => null);
  if (!res.ok || body === null) {
    const detail = (body as { detail?: unknown } | null)?.detail;
    throw new ApiError(typeof detail === 'string' ? detail : `The backend returned HTTP ${res.status}`, res.status === 404 ? 'not_found' : 'http', res.status);
  }
  return body as T;
}

const write = (token: string, type: string) => ({ 'Content-Type': type, 'X-Corroborix-Request': '1', ...(token ? { 'X-Review-Token': token } : {}) });
const casePath = (id: string, revision: number) => `/cases/${encodeURIComponent(id)}/revisions/${revision}`;

export const review = {
  cases: () => call<{ cases: CaseRow[]; token_required: boolean }>('/cases'),
  one: (id: string, revision?: number) => call<CaseView>(revision ? casePath(id, revision) : `/cases/${encodeURIComponent(id)}`),
  live: () => call<LiveState>('/live'),
  audit: () => call<{ events: AuditEvent[]; records_intact: boolean }>('/audit'),
  session: () => call<{ account: Account | null }>('/session'),
  signIn: (username: string, password: string, token: string) =>
    call<{ account: Account }>('/session', { method: 'POST', headers: write(token, 'application/json'), body: JSON.stringify({ username, password }) }),
  signOut: (token: string) => call<{ account: null }>('/session/end', { method: 'POST', headers: write(token, 'application/json') }),
  investigateLive: (token: string) => call<Package>('/live/investigate', { method: 'POST', headers: write(token, 'application/json') }),
  upload: (file: File, token: string) =>
    call<Package>(`/uploads?filename=${encodeURIComponent(file.name)}`, { method: 'POST', headers: write(token, 'application/octet-stream'), body: file }),
  decide: (p: Package, body: { decision: Decision; reason: string; withdraw: string[] }, token: string) =>
    call<{ next_package: Package | null; next_error: string | null }>(`${casePath(p.case_id, p.revision)}/decision`, {
      method: 'POST',
      headers: write(token, 'application/json'),
      body: JSON.stringify({ ...body, package_sha256: p.package_sha256 }),
    }),
  reportUrl: (p: Pick<Package, 'case_id' | 'revision'>) => `/review${casePath(p.case_id, p.revision)}/report.md`,
};
