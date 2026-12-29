import { describe, expect, it } from 'vitest';
import type { CaseRow, Package } from '../services/api/review';
import saved from '../test/fixtures/case.json';
import { activeAnomalies, flowOf, fmtSeconds, headlineOf, investigationSeconds, levelOf, within } from './flow';

const pkg = saved as unknown as Package;
const row = { verdict: 'CONFIRMED_INCIDENT', state: 'PENDING' } as CaseRow;

describe('the seven steps', () => {
  it('come from the package and never claim a cause that was withheld', () => {
    expect(flowOf(pkg, pkg.findings[0])).toHaveLength(7);
    const unproved = { ...pkg.findings[0], root_cause_status: 'AMBIGUOUS' };
    expect(flowOf(pkg, unproved).find((s) => s.id === 'cause')).toMatchObject({ mark: 'doubt', result: 'Not established' });
    expect(headlineOf(pkg, unproved)).toContain('does not prove one cause');
  });
  it('need no cause for a false alarm, and withhold one without evidence', () => {
    expect(flowOf({ ...pkg, verdict: 'FALSE_ALARM' }).find((s) => s.id === 'cause')?.mark).toBe('none');
    expect(flowOf({ ...pkg, verdict: 'INSUFFICIENT_EVIDENCE' }).find((s) => s.id === 'cause')?.result).toBe('Withheld');
  });
});

it('times an investigation from its first read, and only a first revision', () => {
  const timed = { ...pkg, revision: 1, created_at: '2026-01-01T00:00:05Z', sources: [{ ...pkg.sources[0], retrieved_at: '2026-01-01T00:00:02Z' }] };
  expect(investigationSeconds(timed)).toBe(3);
  expect(investigationSeconds({ ...timed, revision: 2 })).toBeNull();
  expect(investigationSeconds({ ...timed, sources: [] })).toBeNull();
  expect([0, 3, 75].map(fmtSeconds)).toEqual(['< 1 s', '3 s', '1 min 15 s']);
});

it('counts only signals that are still abnormal in open incidents', () => {
  const a = { incident: 1, persistence: 'PERSISTENT' } as Package['anomalies'][number];
  const of = () => ({ ...pkg, anomalies: [a, { ...a, persistence: 'RECOVERED' as const }, { ...a, incident: null }] });
  expect(activeAnomalies([row, { ...row, state: 'APPROVED' }], of)).toBe(1);
  expect(activeAnomalies([row], () => null)).toBe(0);
});

it('reads a log level only where the line states one', () => {
  expect(levelOf('2027-03-04T13:12:00Z ERROR loader: failed')).toBe('ERROR');
  expect(levelOf('WARNING disk')).toBe('WARN');
  expect(levelOf('permission denied')).toBe('');
});

it('filters by age', () => {
  const now = Date.parse('2026-01-02T00:00:00Z');
  expect(within('2026-01-01T23:30:00Z', '1h', now)).toBe(true);
  expect(within('2026-01-01T20:00:00Z', '1h', now)).toBe(false);
  expect(within('2020-01-01T00:00:00Z', '', now)).toBe(true);
});
