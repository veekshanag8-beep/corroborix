import { expect, it } from 'vitest';
import type { CaseRow, Package } from '../services/api/review';
import saved from '../test/fixtures/case.json';
import { byService, perPeriod, priorityCase, readings, sortCases } from './cases';

const row = (case_id: string, changes: Partial<CaseRow> = {}): CaseRow => ({
  case_id, name: case_id, mode: 'RECORDED', revision: 1, created_at: '2026-12-28T10:00:00Z', verdict: 'CONFIRMED_INCIDENT', summary: '', component: 'a',
  failure_domain: null, severity: 'SEV3', confidence: 'HIGH', score: 0.9, incidents: 1, state: 'PENDING', reviewer: null, decided_at: null, ...changes,
});

it('puts an undecided incident before a more serious decided one', () => {
  expect(priorityCase([row('done', { severity: 'SEV1', state: 'APPROVED' }), row('open'), row('worse', { severity: 'SEV2' })])?.case_id).toBe('worse');
  expect(priorityCase([])).toBeNull();
});

it('sorts cases without a severity or score last', () => {
  const none = row('none', { severity: null, score: null });
  for (const by of ['severity', 'confidence'] as const) expect(sortCases([none, row('some')], by).map((r) => r.case_id)).toEqual(['some', 'none']);
});

it('keeps empty periods and counts every case once', () => {
  const { step, buckets } = perPeriod([row('1'), row('2', { created_at: '2026-12-28T10:10:00Z', verdict: 'FALSE_ALARM' })]);
  expect(step).toBe(60_000);
  expect(buckets).toHaveLength(11);
  expect(buckets.reduce((n, b) => n + b.confirmed + b.falseAlarm + b.insufficient, 0)).toBe(2);
  const years = perPeriod([row('1', { created_at: '2020-01-01T00:00:00Z' }), row('2')]);
  expect(years.buckets.length).toBeLessThanOrEqual(24);
});

it('charts only readings that are in the package', () => {
  const pkg = saved as unknown as Package;
  const series = readings(pkg);
  expect(series.length).toBeGreaterThan(0);
  for (const s of series) for (const p of s.points) expect(pkg.evidence.find((e) => e.id === p.id)?.observed).toBe(p.value);
});

it('counts only confirmed incidents against a service', () => {
  const [a, ...rest] = byService([row('1'), row('2', { severity: 'SEV1', state: 'APPROVED' }), row('3', { verdict: 'FALSE_ALARM', component: 'b' })]);
  expect(a).toMatchObject({ name: 'a', cases: 2, waiting: 1, worst: 'SEV1' });
  expect(rest).toEqual([]);
});
