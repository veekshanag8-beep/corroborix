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
export interface OtherCause { change: string; component: string | null; at: string | null; evidence: string[]; reason: string }
export interface Recommendation {
  kind: string; executed: false; reason?: string; checks?: string[];
  action: null | {
    component: string; summary: string; changes_system: boolean; parameter?: string; current_value?: unknown; proposed_value?: unknown;
    value_source: string; steps: string[]; evidence: string[]; open_decisions?: string[];
  };
  risk: { level: string; rule?: string; factors?: { factor: string; level: string; reason: string }[]; disruption?: string };
  impact: { failing_downstream: { component: string }[]; at_risk_downstream: { component: string; hops: number }[]; blast_radius: number; dependency_map: string; if_applied: string; if_not_applied: string };
  validation: null | { before: string[]; after: { measure: string; expect: string; pass_if: string; source: string }[]; watch_for: string; watch_source: string };
  rollback: null | { when: string[]; steps: string[]; restore_to?: unknown };
}
export interface Finding {
  component: string; failure_domain: string; failure_domain_title: string; mechanism: string | null; root_cause_status: string; root_cause: string;
  confidence: { grade: Grade; score: number; rubric: { criterion: string; earned: number; possible: number; reason: string }[]; note: string };
  severity: string; severity_reasons: string[]; causal_chain: ChainLink[]; cause_checks: Check[]; origins: Record<string, string[]>;
  competing_causes: OtherCause[]; ruled_out: OtherCause[]; contradicting_evidence: { statement: string; evidence: string[] }[]; recommendation: Recommendation;
}
export interface Step { step: number; source: string; question: string; why: string; hypothesis: string; found: string; effect: string; after: string; planner: string }
export interface EvidenceRecord { id: string; kind: string; source: string; origin: string; at: string | null; component: string | null; text: string; source_sha256: string }
export interface Package {
  case_id: string; revision: number; created_at: string; input: { name: string; mode: string }; verdict: Verdict; verdict_reasons: string[]; summary: string;
  findings: Finding[]; stability: { tested: boolean; reason: string; removals: { origin: string; records_removed: number; effect: string; detail: string }[]; load_bearing: string[] };
  missing_evidence: string[]; dependency_graph: { from: string; to: string; evidence: string }[]; evidence: EvidenceRecord[];
  sources: { source_id: string; status: string; detail: string; sha256: string; records: number }[];
  untrusted_instructions: { evidence: string[]; text: string; handling: string }[]; masking: { by_class: Record<string, number>; note: string };
  investigation: { steps: Step[]; stopped_because: string; reads_used: number; sources_available: number; model_usage: { model: string | null; calls: number; input_tokens: number; output_tokens: number } };
  reviewer_question: null | { question: string; answer: string; sources_withdrawn: string[] }; package_sha256: string;
}
export interface DecisionRecord { revision: number; decision: Decision; reviewer: string; reason: string; decided_at: string; package_sha256: string }
export interface CaseView { package: Package; decisions: DecisionRecord[]; latest_revision: number; state: CaseState; records_intact: boolean }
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
  investigateLive: (token: string) => call<Package>('/live/investigate', { method: 'POST', headers: write(token, 'application/json') }),
  upload: (file: File, token: string) =>
    call<Package>(`/uploads?filename=${encodeURIComponent(file.name)}`, { method: 'POST', headers: write(token, 'application/octet-stream'), body: file }),
  decide: (p: Package, body: { decision: Decision; reviewer: string; reason: string; withdraw: string[] }, token: string) =>
    call<{ next_package: Package | null; next_error: string | null }>(`${casePath(p.case_id, p.revision)}/decision`, {
      method: 'POST',
      headers: write(token, 'application/json'),
      body: JSON.stringify({ ...body, package_sha256: p.package_sha256 }),
    }),
  reportUrl: (p: Package) => `/review${casePath(p.case_id, p.revision)}/report.md`,
};
