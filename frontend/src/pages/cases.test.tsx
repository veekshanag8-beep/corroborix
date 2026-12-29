// @vitest-environment jsdom
import { afterEach, beforeAll, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { realRoutes, stubBackend, type Routes } from '../test/backend';
import type { Package } from '../services/api/review';
import saved from '../test/fixtures/case.json';
import savedLive from '../test/fixtures/case.live.json';

const pkg = saved as unknown as Package; // written by the backend from fixtures/mvp_incident
const finding = pkg.findings[0];
const view = (changes: object = {}) => ({ package: pkg, decisions: [], latest_revision: 1, state: 'PENDING', records_intact: true, approval: { valid: false, reason: 'No one has decided yet.' }, audit: [], ...changes });
const one = `/review/cases/${pkg.case_id}`;
const decision = `${one}/revisions/1/decision`;
const row = {
  case_id: pkg.case_id, name: pkg.input.name, mode: pkg.input.mode, revision: 1, created_at: pkg.created_at, verdict: pkg.verdict, summary: pkg.summary,
  component: finding.component, failure_domain: null, severity: 'SEV2', confidence: 'MEDIUM', score: 0.7, incidents: 1, state: 'PENDING', reviewer: null, decided_at: null,
};

beforeAll(async () => {
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} });
  await import('../App');
}, 60_000);
afterEach(() => { cleanup(); vi.unstubAllEnvs(); });

async function open(path: string, routes: Routes = {}, mode = 'api') {
  vi.resetModules();
  vi.stubEnv('VITE_DATA_MODE', mode);
  const calls = stubBackend({ ...realRoutes(), '/review/cases': { body: { cases: [row], token_required: false } }, '/review/live': { body: { configured: false } }, [one]: { body: view() }, '/review/session': { body: { account: { username: 'one', name: 'Reviewer One', role: 'approver' } } }, ...routes });
  window.history.pushState({}, '', path);
  const { default: App } = await import('../App');
  render(<App />);
  return calls;
}
const text = () => document.body.textContent ?? '';
const page = `/cases/${pkg.case_id}`;

function fill(reason = 'The evidence supports it.') {
  fireEvent.change(screen.getByLabelText(/^Reason/), { target: { value: reason } });
}

it('lists cases and shows which live services fail', async () => {
  await open('/cases', { '/review/live': { body: { configured: true, platform: 'demo', services: ['a-feed', 'b-loader'], failing: { 'b-loader': 3 }, silent: [], checked_at: null, open_case: null, error: null } } });
  expect((await screen.findByText(finding.component)).closest('a')?.getAttribute('href')).toBe(page);
  await screen.findByText('3 failed runs');
});

it('shows the cause, its tests, the recommendation and that nothing ran', async () => {
  await open(page);
  await screen.findByText(finding.root_cause);
  for (const check of finding.cause_checks) expect(text()).toContain(check.explanation);
  expect(text()).toContain(finding.recommendation.action!.summary);
  expect(text()).toContain('Not executed.');
  expect(text()).toContain(pkg.package_sha256);
  expect(text()).toContain(`${pkg.investigation.reads_used} of ${pkg.investigation.sources_available} sources read`);
});

it('lists safe checks when no change is recommended', async () => {
  const weak = { ...finding, root_cause_status: 'MECHANISM_ONLY', recommendation: { ...finding.recommendation, kind: 'READ_ONLY_CHECKS', action: null, validation: null, rollback: null, reason: 'Not established.', checks: ['Read the full error output.'] } };
  await open(page, { [one]: { body: view({ package: { ...pkg, findings: [weak] } }) } });
  await screen.findByText('Read the full error output.');
  expect(text()).toContain('No change is recommended. Not established.');
});

it('approves this exact package', async () => {
  const calls = await open(page, { [decision]: { body: { next_package: null, next_error: null } } });
  await screen.findByText('Approve');
  fill();
  fireEvent.click(screen.getByText('Approve'));
  await waitFor(() => expect(calls.some((c) => c.method === 'POST')).toBe(true));
  const sent = calls.filter((c) => c.method === 'POST');
  expect(sent.map((c) => c.url)).toEqual([decision]);
  expect(sent[0].headers['X-Corroborix-Request']).toBe('1');
  expect(JSON.parse(sent[0].body as string)).toEqual({ decision: 'APPROVED', reason: 'The evidence supports it.', withdraw: [], package_sha256: pkg.package_sha256 });
});

it('sends back a question with evidence left out', async () => {
  const calls = await open(page, { [decision]: { body: { next_package: { ...pkg, revision: 2 }, next_error: null } } });
  await screen.findByText('Send back');
  fill('Is it still true without this file?');
  const source = pkg.sources.find((s) => s.status === 'read')!.source_id;
  fireEvent.click(screen.getByLabelText(source));
  fireEvent.click(screen.getByText('Send back'));
  await waitFor(() => expect(calls.some((c) => c.method === 'POST')).toBe(true));
  expect(JSON.parse(calls.find((c) => c.method === 'POST')!.body as string)).toMatchObject({ decision: 'SENT_BACK', withdraw: [source] });
});

it('shows why a decision was refused', async () => {
  await open(page, { [decision]: { status: 409, body: { detail: 'This package was already decided.' } } });
  await screen.findByText('Reject');
  fill();
  fireEvent.click(screen.getByText('Reject'));
  await screen.findByText('This package was already decided.');
});

it('offers no buttons once decided, and warns when the log was altered', async () => {
  const record = { revision: 1, decision: 'APPROVED', reviewer: 'Reviewer One', reason: 'Agreed.', decided_at: pkg.created_at, package_sha256: pkg.package_sha256 };
  await open(page, { [one]: { body: view({ state: 'APPROVED', decisions: [record], records_intact: false }) } });
  await screen.findByText('Agreed.');
  expect(screen.queryByText('Approve')).toBeNull();
  expect(text()).toContain('altered outside Corroborix');
});

it('opens the masked record behind a citation', async () => {
  await open(page);
  const id = finding.causal_chain[0].evidence[0];
  fireEvent.click((await screen.findAllByText(id))[0]);
  await waitFor(() => expect(text()).toContain(pkg.evidence.find((e) => e.id === id)!.source_sha256));
});

it('compares explanations and separates the two kinds of confidence', async () => {
  await open(page);
  await screen.findByText('Explanations compared');
  for (const h of finding.hypotheses) expect(text()).toContain(h.reason);
  for (const a of finding.recommendation.risk.areas) expect(text()).toContain(a.reason);
  for (const s of pkg.workflow) expect(text()).toContain(s.did);
  expect(text()).toContain(`Something is wrong: ${pkg.detection_confidence.grade.toLowerCase()} confidence`);
  expect(text()).toContain(`This is the cause: ${finding.confidence.grade.toLowerCase()} confidence`);
});

it('asks for a sign-in, and gives a viewer no buttons', async () => {
  const calls = await open(page, { '/review/session': { body: { account: null } } });
  fireEvent.change(await screen.findByLabelText('User name'), { target: { value: 'one' } });
  fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'only-used-in-tests' } });
  expect(screen.queryByText('Approve')).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));
  await waitFor(() => expect(calls.some((c) => c.method === 'POST' && c.url === '/review/session')).toBe(true));
  cleanup();
  await open(page, { '/review/session': { body: { account: { username: 'r', name: 'A Reader', role: 'viewer' } } } });
  await screen.findByText(/may read cases but not decide them/);
  expect(screen.queryByText('Approve')).toBeNull();
});

it('says when an approval no longer holds', async () => {
  await open(page, { [one]: { body: view({ state: 'APPROVED', approval: { valid: false, reason: 'Revision 2 has replaced this package.' } }) } });
  await screen.findByText(/This approval no longer holds. Revision 2/);
});

it('says cases need the backend in mock mode', async () => {
  await open('/cases', {}, 'mock');
  await screen.findByText('Cases need the backend');
});

it('shows the real trace of a live case: each question, its tool, its request and what that changed', async () => {
  const live = savedLive as unknown as Package; // written by the backend while it asked a real HTTP server
  const run = live.investigation;
  await open(page, { [one]: { body: { ...view(), package: live } } });
  const rounds = (await screen.findByLabelText('Investigation trace')).children;
  expect(rounds.length).toBe(run.steps.length);
  run.steps.forEach((s, i) => {
    const shown = rounds[i].textContent ?? '';
    for (const part of [s.question, s.tool!, s.source, s.effect]) expect(shown).toContain(part);
    expect(shown.includes('GET http')).toBe((s.provenance!.requests ?? 0) > 0);
    for (const c of s.hypothesis_changes!) expect(shown).toContain(c.id);
    if (s.changed) expect(shown).toContain(s.after);
  });
  expect(screen.getByText('Live requests').parentElement?.textContent).toContain(String(run.requests_sent));
  expect(screen.getByText('Tool calls').parentElement?.textContent).toContain(String(run.steps.length));
  expect(text()).toContain(run.stopped_because);
  expect(text()).toContain(`Action log (${run.actions!.length})`);
});

it('shows a plan that failed as withdrawn, and does not offer to approve it', async () => {
  const live = structuredClone(savedLive) as unknown as Package;
  await open(page, { [one]: { body: { ...view(), package: live } } });
  expect((await screen.findByLabelText('Check of the plan')).textContent).toContain('Passed.');
  expect((screen.getByRole('button', { name: 'Approve' }) as HTMLButtonElement).disabled).toBe(false);
  cleanup();
  const f = live.findings[0];
  f.plan_validation = { ...f.plan_validation!, result: 'FAIL', failures: ["criterion 'banana': Nothing of this name was measured in this incident."], withdrawn: 'Set it to anything.' };
  f.recommendation = { ...f.recommendation, kind: 'READ_ONLY_CHECKS', action: null, validation: null, rollback: null, reason: 'Withdrawn.', checks: ['Look first.'] };
  await open(page, { [one]: { body: { ...view(), package: live } } });
  const shown = (await screen.findByLabelText('Check of the plan')).textContent;
  expect(shown).toContain('withdrawn, and this package cannot be approved');
  expect(shown).toContain('banana');
  expect((await screen.findByRole('button', { name: 'Approve' }) as HTMLButtonElement).disabled).toBe(true);
  expect((screen.getByRole('button', { name: 'Reject' }) as HTMLButtonElement).disabled).toBe(false);
});

const live = savedLive as unknown as Package;
const withLive = (edit: (p: Package) => void = () => undefined, changes: object = {}): Routes => {
  const copy = structuredClone(live);
  edit(copy);
  return { [one]: { body: view({ package: copy, ...changes }) } };
};
const region = async (label: string) => (await screen.findByLabelText(label)).textContent ?? '';

it('says how the run ended, what each read gave, and why it went on', async () => {
  await open(page, withLive());
  const rounds = (await screen.findByLabelText('Investigation trace')).children;
  live.investigation.steps.forEach((s, i) => {
    const shown = rounds[i].textContent ?? '';
    expect(shown).toContain(s.outcome === 'READ' ? 'retrieved' : s.outcome!.toLowerCase());
    if (s.then!.startsWith('Continued')) expect(shown).toContain(s.then);
  });
  expect(live.investigation.stop!.code).toBe('READ_BUDGET');
  expect(text()).toContain('Stopped at a limit');
  expect(text()).toContain(`Not read (${live.investigation.stop!.not_read!.length})`);
  cleanup();
  await open(page, withLive((p) => { p.investigation.stop!.code = 'SOURCES_UNAVAILABLE'; p.investigation.steps[1].outcome = 'FAILED'; }));
  expect((await screen.findByLabelText('Investigation trace')).children[1].textContent).toContain('failed');
  expect(text()).toContain('Finished without sources that could have answered');
});

it('never shows shared or unknown origins as independent confirmation', async () => {
  await open(page, withLive());
  expect(live.investigation.footing!.independence).toEqual(['UNKNOWN']);
  const shown = await region('Independence of the evidence');
  expect(shown).toContain('Unknown');
  expect(shown).toContain('do not count as independent confirmation');
  expect(shown).not.toContain('Verified independent');
  const origins = screen.getByLabelText('Records by origin').children;
  expect(origins.length).toBe(new Set(live.evidence.map((e) => e.origin)).size);
  for (const li of origins) expect(li.textContent!.includes('one witness')).toBe(li.querySelectorAll('li').length > 1);
  expect(text()).not.toContain('separate origins');
});

it.each([
  ['VERIFIED_INDEPENDENT', 'Verified independent', 'Only this counts'], ['DECLARED_INDEPENDENT', 'Declared independent', 'does not count as independent confirmation'],
  ['DEPENDENT', 'Dependent', 'count as one witness'], ['SINGLE_ORIGIN', 'Single origin', 'confirm nothing further'],
] as const)('tells %s apart from the other relations', async (state, label, meaning) => {
  await open(page, withLive((p) => { p.investigation.footing!.independence = [state]; }));
  const shown = await region('Independence of the evidence');
  expect(shown).toContain(label);
  expect(shown).toContain(meaning);
  expect(shown).not.toContain('Unknown');
});

it('lists every source with its status and provenance, and filters by status', async () => {
  await open(page, withLive((p) => { Object.assign(p.sources.find((s) => s.source_id === 'feed/logs.json')!, { status: 'missing', detail: 'no answer in 5 s' }); }));
  const table = await screen.findByLabelText('Evidence sources');
  expect(table.querySelectorAll('tbody tr').length).toBe(live.sources.length);
  expect(table.textContent).toContain('GET http://127.0.0.1');
  expect(table.textContent).toContain(live.sources[0].sha256);
  fireEvent.click(screen.getByRole('button', { name: 'Did not answer 1' }));
  const rows = table.querySelectorAll('tbody tr');
  expect(rows.length).toBe(1);
  expect(rows[0].textContent).toContain('no answer in 5 s');
});

it('shows how each explanation changed and separates the leading one from the alternatives', async () => {
  await open(page, withLive());
  const run = live.investigation;
  const grades = (await screen.findByLabelText('Confidence by read')).children;
  expect([...grades].map((g) => g.querySelector('[aria-label^="Confidence"]')!.getAttribute('aria-label')!.split(/[ ,]/)[1])).toEqual(run.leading_explanations!.map((l) => l.grade));
  const lead = await region('Leading explanation');
  const others = await region('Alternative explanations');
  for (const h of run.hypotheses!) {
    const mine = h.status === 'SELECTED' ? lead : others;
    expect(mine).toContain(h.statement);
    for (const m of h.history!) expect(mine).toContain(m.reason);
    if (h.status !== 'SELECTED') expect(lead).not.toContain(h.statement);
  }
});

it.each(['HIGH', 'MEDIUM', 'LOW', 'NONE'] as const)('shows the grade %s as the backend gave it', async (grade) => {
  await open(page, withLive((p) => { p.findings[0].confidence.grade = grade; p.investigation.leading_explanations = [{ ...p.investigation.leading_explanations![0], grade }]; }));
  await screen.findByLabelText('Confidence by read');
  expect(screen.getAllByLabelText(new RegExp(`^Confidence ${grade},`)).length).toBe(2);
  expect(text()).toContain(`This is the cause: ${grade.toLowerCase()} confidence`);
});

it('invents no diagnosis when the backend made none', async () => {
  await open(page, withLive((p) => {
    Object.assign(p, { verdict: 'INSUFFICIENT_EVIDENCE', verdict_reasons: ['Nothing shows a failure.'], summary: 'Not enough evidence to decide.', findings: [], anomalies: [] });
    Object.assign(p.investigation, { footing: null, hypotheses: [], leading_explanations: [] });
  }));
  await screen.findByText('No diagnosis was produced');
  expect(text()).toContain('Nothing shows a failure.');
  expect(text()).toContain('No explanation ever led, so there is no grade.');
  expect(text()).toContain('Not assessed. No incident is confirmed');
  expect(screen.queryByRole('heading', { name: /cause/i })).toBeNull();
  for (const absent of ['Causal chain', 'Plan validated', 'Evidence for this']) expect(text()).not.toContain(absent);
  expect(screen.queryByLabelText(/^Confidence (HIGH|MEDIUM|LOW)/)).toBeNull();
});

it('says what is still uncertain about a suspicion', async () => {
  await open(page, withLive((p) => { Object.assign(p.findings[0], { root_cause_status: 'SUSPECTED', competing_causes: [{ change: 'CHG-9', component: 'store', at: null, evidence: [], reason: 'Explains the failure equally well.' }] }); }));
  const shown = await region('Still uncertain');
  expect(shown).toContain('does not prove it');
  expect(shown).toContain('CHG-9: Explains the failure equally well.');
});

it('shows every validation check with its result', async () => {
  await open(page, withLive());
  const plan = live.findings[0].plan_validation!;
  const rows = (await screen.findByLabelText('Validation checks')).children;
  expect([...rows].map((r) => r.firstElementChild!.textContent)).toEqual(plan.checks.map((c) => c.result));
  plan.checks.forEach((c, i) => expect(rows[i].textContent).toContain(c.detail));
});

it('never calls a plan validated without a recorded pass', async () => {
  const badges = () => [...document.querySelectorAll('[data-plan]')].map((b) => b.getAttribute('data-plan'));
  await open(page); // an earlier version, without the validation agent
  expect(await region('Check of the plan')).toContain('Not validated.');
  expect(new Set(badges())).toEqual(new Set(['NOT_RECORDED']));
  expect(text()).not.toContain('Plan validated');
  await screen.findByText(/Nothing in this package shows that its plan was validated/);
  cleanup();
  await open(page, withLive((p) => { Object.assign(p.findings[0].plan_validation!, { result: 'NOT_APPLICABLE', checks: [], assumptions: [] }); }));
  expect(await region('Check of the plan')).toContain('This is not a pass.');
  expect(new Set(badges())).toEqual(new Set(['NOT_APPLICABLE']));
  expect(text()).not.toContain('Plan validated');
});

it('shows every round of a case that was sent back, and says when they cannot be loaded', async () => {
  const second = structuredClone(live);
  Object.assign(second, { revision: 2, package_sha256: 'b'.repeat(64), reviewer_question: { question: 'Is it true without board?', answer: 'Yes.', sources_withdrawn: ['board/logs.json'] } });
  const sent = { revision: 1, decision: 'SENT_BACK', reviewer: 'Reviewer One', reason: 'Is it true without board?', decided_at: live.created_at, package_sha256: live.package_sha256 };
  const latest = { body: view({ package: second, latest_revision: 2, decisions: [sent] }) };
  await open(page, { [one]: latest, [`/review/cases/${live.case_id}/revisions/1`]: { body: view({ package: live, latest_revision: 2 }) } });
  const rounds = (await screen.findByRole('list', { name: 'Investigation rounds' })).children;
  expect(rounds.length).toBe(2);
  expect(rounds[0].textContent).toContain('The first investigation.');
  expect(rounds[0].textContent).toContain('Sent back');
  expect(rounds[1].textContent).toContain('Asked: Is it true without board?');
  expect(rounds[1].textContent).toContain('Left out: board/logs.json');
  cleanup();
  await open(page, { [one]: latest, [`/review/cases/${live.case_id}/revisions/1`]: 'offline' });
  await screen.findByText('Backend disconnected');
});

it('keeps the result of sending back on screen when the new package replaces the old one', async () => {
  const routes = { ...withLive(), [`/review/cases/${live.case_id}/revisions/1/decision`]: { body: { next_package: { ...live, revision: 2 }, next_error: null } } };
  await open(page, routes);
  await screen.findByText('Send back');
  fill('Is it true without board?');
  routes[one] = { body: view({ package: { ...live, revision: 2, package_sha256: 'c'.repeat(64) }, latest_revision: 2 }) };
  stubBackend({ ...realRoutes(), ...routes, '/review/cases': { body: { cases: [row], token_required: false } }, '/review/session': { body: { account: null } } });
  fireEvent.click(screen.getByText('Send back'));
  await screen.findByText('Revision 2 is ready. It answers your question.');
  await waitFor(() => expect(screen.getByLabelText('Revision')).toBeTruthy());
  expect(text()).toContain('Revision 2 is ready.');
});

it('asks for a sign-in again when the session has ended, and says when it cannot check', async () => {
  const calls = await open(page, { [decision]: { status: 401, body: { detail: 'Sign in to decide.' } } });
  await screen.findByText('Approve');
  fill();
  fireEvent.click(screen.getByText('Approve'));
  await screen.findByText('Sign in to decide.');
  await waitFor(() => expect(calls.filter((c) => c.url === '/review/session').length).toBe(2));
  cleanup();
  await open(page, { '/review/session': 'offline' });
  await screen.findByText(/Could not check who is signed in/);
  expect(screen.queryByText('Approve')).toBeNull();
});

it('says that it only reads, and offers no way to carry anything out', async () => {
  await open(page, withLive());
  expect(await region('Read-only investigation')).toContain('cannot change any system');
  expect(await region('Approval status')).toContain('ChangeNot executed');
  await screen.findByText('Approve');
  const names = screen.getAllByRole('button').map((b) => b.textContent ?? '');
  for (const name of names) expect(name).not.toMatch(/execut|apply|remediat|deploy|run |roll ?back|fix/i);
});
