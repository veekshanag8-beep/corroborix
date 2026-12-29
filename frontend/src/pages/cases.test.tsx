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
