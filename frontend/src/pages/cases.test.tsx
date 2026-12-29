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
  // Once in the verdict at the top, once in the recommendation.
  expect(await screen.findAllByText('Read the full error output.')).toHaveLength(2);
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
  expect(text()).toContain('That is one witness, not several confirmations.');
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

it('does not call an origin declared when the backend does not', async () => {
  const declare = (p: Package) => { p.sources.forEach((s) => { s.emitter = s.source_id.split('/')[0]; s.lineage = s.emitter; }); };
  const counted = async () => { await screen.findByLabelText('Independence of the evidence'); return document.querySelector('#case-evidence table')!.textContent; };
  await open(page, withLive(declare));
  expect(await counted()).not.toContain('Declared independent');
  cleanup();
  await open(page, withLive((p) => { declare(p); p.investigation.footing!.independence = ['DECLARED_INDEPENDENT']; }));
  expect(await counted()).toContain('Declared independent');
});

it('lists every source with its status and provenance, and filters by status', async () => {
  await open(`${page}?tab=evidence`, withLive((p) => { Object.assign(p.sources.find((s) => s.source_id === 'feed/logs.json')!, { status: 'missing', detail: 'no answer in 5 s' }); }));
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
  expect(screen.getAllByLabelText(new RegExp(`^Confidence ${grade},`)).length).toBe(3);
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
  await screen.findByText('This is a real incident, but the evidence does not prove one cause.');
  expect(text()).toContain('CHG-9: Explains the failure equally well.');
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
  await open(`${page}?tab=investigation`, { [one]: latest, [`/review/cases/${live.case_id}/revisions/1`]: { body: view({ package: live, latest_revision: 2 }) } });
  const rounds = (await screen.findByRole('list', { name: 'Investigation rounds' })).children;
  expect(rounds.length).toBe(2);
  expect(rounds[0].textContent).toContain('The first investigation.');
  expect(rounds[0].textContent).toContain('Sent back');
  expect(rounds[1].textContent).toContain('Asked: Is it true without board?');
  expect(rounds[1].textContent).toContain('Left out: board/logs.json');
  cleanup();
  await open(`${page}?tab=investigation`, { [one]: latest, [`/review/cases/${live.case_id}/revisions/1`]: 'offline' });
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

const rows = [row, { ...row, case_id: 'quiet', name: 'quiet', component: null, verdict: 'FALSE_ALARM', severity: null, confidence: null, score: null, state: 'REJECTED', summary: 'A planned load test.', created_at: '2020-01-01T00:00:00Z' }];
const both: Routes = { '/review/cases': { body: { cases: rows, token_required: false } } };

it('walks through the seven steps and opens the next one', async () => {
  await open(`${page}?tab=investigation&step=cause`);
  const step = (name: RegExp) => screen.getByRole('button', { name });
  await waitFor(() => expect(step(/^Root cause identification/).getAttribute('aria-expanded')).toBe('true'));
  expect(screen.getByRole('list', { name: 'Investigation progress' }).children.length).toBe(8);
  fireEvent.click(step(/^Next: confidence assessment/));
  expect(step(/^Confidence assessment/).getAttribute('aria-expanded')).toBe('true');
  expect(step(/^Root cause identification/).getAttribute('aria-expanded')).toBe('false');
});

it('shows logs and filters them by their stated level', async () => {
  await open(`/evidence/${pkg.case_id}`, both);
  fireEvent.click(await screen.findByRole('tab', { name: /^Logs/ }));
  const logs = pkg.evidence.filter((e) => e.kind === 'log');
  await screen.findByText(`${logs.length} of ${logs.length}`);
  fireEvent.change(screen.getByLabelText('Search logs'), { target: { value: 'nothing like this' } });
  await screen.findByText('No log line matches');
  for (const name of [/^Metrics/, /^Events/, /^Traces/, /^Dependencies/, /^Correlated/]) {
    const tab = document.querySelector('[aria-label="Kinds of evidence"]')!;
    const button = [...tab.querySelectorAll('button')].find((b) => name.test(b.textContent ?? ''))!;
    fireEvent.click(button);
    expect(button.getAttribute('aria-selected')).toBe('true');
  }
});

it('finds a case from anywhere with the keyboard', async () => {
  await open('/settings', both);
  fireEvent.keyDown(window, { key: 'k', ctrlKey: true });
  const box = await screen.findByLabelText('Search incidents and pages');
  fireEvent.change(box, { target: { value: finding.component } });
  const dialog = screen.getByRole('dialog', { name: 'Search' });
  await waitFor(() => expect(dialog.textContent).toContain(pkg.summary));
  fireEvent.keyDown(box, { key: 'Enter' });
  await waitFor(() => expect(window.location.pathname).toBe(page));
  expect(screen.queryByRole('dialog', { name: 'Search' })).toBeNull();
});

it('filters the incident monitor in place and can clear it', async () => {
  await open('/overview', both);
  const box = await screen.findByLabelText('Filter by severity');
  await screen.findByText('2 of 2 shown');
  fireEvent.change(box, { target: { value: '1' } });
  await screen.findByText('No case in this view');
  fireEvent.click(screen.getByText('Clear filters'));
  fireEvent.change(screen.getByLabelText('Filter by status'), { target: { value: 'closed' } });
  await screen.findByText('1 of 1 shown');
});

it('says who is signed in, and confirms a decision', async () => {
  await open(page, { [decision]: { body: { next_package: null, next_error: null } } });
  await screen.findByText('Can decide cases');
  fill();
  fireEvent.click(screen.getByText('Approve'));
  await screen.findByText(`Recorded for ${pkg.package_id}.`);
});

it('filters cases, keeps the filter in the address, and can clear it', async () => {
  await open('/cases', both);
  await screen.findByText('quiet');
  fireEvent.click(screen.getByRole('button', { name: 'False alarm' }));
  await waitFor(() => expect(screen.queryByText(finding.component)).toBeNull());
  expect(window.location.search).toBe('?verdict=FALSE_ALARM');
  fireEvent.change(screen.getByLabelText('Search cases'), { target: { value: 'nothing like this' } });
  await screen.findByText('No case matches these filters');
  fireEvent.click(screen.getByText('Clear'));
  await screen.findByText(finding.component);
});

it('opens a row to the symptoms and the cause without leaving the list', async () => {
  await open('/cases', both);
  fireEvent.click((await screen.findAllByRole('button', { name: 'Show the short answer' }))[0]);
  await screen.findByText(finding.root_cause);
  await screen.findByText('Detected symptoms');
  expect(window.location.pathname).toBe('/cases');
});

it('puts the undecided incident first on the overview', async () => {
  await open('/overview', both);
  await screen.findByText(finding.root_cause);
  expect(screen.getByText('Awaiting decision').closest('a')?.textContent).toContain('1');
});

it('opens on the front page, which leads to the console', async () => {
  const calls = await open('/', both);
  await screen.findByRole('heading', { level: 1, name: /Find the root cause/ });
  expect(window.location.pathname).toBe('/');
  expect(calls.every((c) => c.method === 'GET')).toBe(true);
  fireEvent.click(screen.getAllByRole('link', { name: 'Open Investigation Console' })[0]);
  await screen.findByText(finding.root_cause);
  expect(window.location.pathname).toBe('/overview');
});

it('shows the recorded result of removing a source, and a trial decision sends nothing', async () => {
  const calls = await open('/', both);
  fireEvent.click(await screen.findByRole('button', { name: 'Remove Change tracker' }));
  await screen.findByText('NO CAUSE NAMED');
  fireEvent.click(screen.getByRole('button', { name: 'Remove Config pipeline' }));
  await screen.findByText('Nothing changes');
  fireEvent.click(screen.getByRole('button', { name: 'Approve' }));
  await screen.findByText('Approval recorded.');
  expect(calls.every((c) => c.method === 'GET')).toBe(true);
});

it('counts a slow service as answering, but says that it is slow', async () => {
  await open('/overview', { ...both, '/review/live': { body: { configured: true, platform: 'demo', services: ['a', 'b', 'c'], failing: { c: 2 }, silent: [], slow: { b: 'took 2 s, normally 1 s' }, checked_at: pkg.created_at, open_case: null, error: null } } });
  const tile = (await screen.findByText('Services answering')).closest('a');
  expect(tile?.textContent).toContain('2/3');
  expect(tile?.textContent).toContain('1 of them slower');
});

it('links each report and filters by decision', async () => {
  await open('/reports', both);
  expect((await screen.findAllByText('Open report'))[0].closest('a')?.getAttribute('href')).toBe(`${one}/revisions/1/report.md`);
  fireEvent.click(screen.getByRole('button', { name: /Rejected/ }));
  expect(screen.queryByText(finding.component)).toBeNull();
  await screen.findByText('quiet');
});

it('never sends anything but GET until a person acts', async () => {
  for (const path of ['/overview', '/services', '/reports', '/cases', '/evidence', '/hypotheses', '/timeline', '/robustness', '/audit', page]) {
    const calls = await open(path, both);
    await waitFor(() => expect(calls.length).toBeGreaterThan(2));
    expect(calls.every((c) => c.method === 'GET')).toBe(true);
    cleanup();
  }
});

it('shows the belief, the doubt and the robustness of the leading incident on the overview', async () => {
  await open('/overview', both);
  await screen.findByText('Why it might be wrong');
  expect(text()).toContain('Investigation Command Center');
  for (const h of finding.hypotheses) expect(text()).toContain(h.reason);
  const held = pkg.stability.removals.filter((r) => r.effect === 'UNCHANGED' || r.effect === 'WEAKER').length;
  expect(text()).toContain(`${held} of ${pkg.stability.removals.length}`);
  expect(text()).toContain('It is not the chance that the diagnosis is right');
  expect(screen.getByText('Active incidents').closest('a')?.textContent).toContain('1');
});

it('never claims a verified origin, and says when an origin is unknown', async () => {
  const bare = { ...pkg, sources: pkg.sources.map((s) => ({ ...s, emitter: null, lineage: null })) };
  await open(`/evidence/${pkg.case_id}`, { ...both, [one]: { body: view({ package: bare }) } });
  await screen.findByText('Evidence Integrity');
  expect(text()).toContain('Corroborix has no such verifier yet');
  expect(text()).toContain('None is verified as independent.');
  expect(text()).toContain('not recorded');
});

it('filters evidence records and opens one', async () => {
  await open('/evidence', both);
  const against = pkg.evidence.filter((e) => e.role === 'CONTRADICTS');
  fireEvent.change(await screen.findByLabelText('Role'), { target: { value: 'CONTRADICTS' } });
  await screen.findByText(`${against.length} of ${pkg.evidence.length}`);
  fireEvent.click(screen.getByText(against[0].text));
  await screen.findByText(against[0].source_sha256);
});

it.each(['/evidence', '/hypotheses', '/timeline', '/robustness'])('%s handles no cases, a dead backend and mock mode', async (path) => {
  await open(path, { '/review/cases': { body: { cases: [], token_required: false } } });
  await screen.findByText('No cases yet');
  cleanup();
  await open(path, { '/review/cases': 'offline' });
  await screen.findByText('Backend disconnected');
  cleanup();
  await open(path, {}, 'mock');
  await screen.findByText('Cases need the backend');
});

it('does not test a diagnosis that does not exist', async () => {
  const quiet = { ...pkg, verdict: 'FALSE_ALARM', findings: [], stability: { tested: false, reason: 'There is no diagnosis to test.', removals: [], load_bearing: [] } };
  await open('/robustness', { ...both, [one]: { body: view({ package: quiet }) } });
  await screen.findByText('No evidence-removal test');
  expect(text()).toContain('There is no diagnosis to test.');
  expect(text()).not.toMatch(/Stable|Fragile|Removals survived/);
});

it('keeps the open tab in the address', async () => {
  await open(page);
  fireEvent.click(await screen.findByRole('tab', { name: 'Robustness' }));
  await waitFor(() => expect(window.location.search).toBe('?tab=robustness'));
  expect(screen.getByRole('tab', { name: 'Robustness' }).getAttribute('aria-selected')).toBe('true');
});
