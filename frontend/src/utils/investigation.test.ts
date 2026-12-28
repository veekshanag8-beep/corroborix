import { expect, it } from 'vitest';
import type { Package } from '../services/api/review';
import saved from '../test/fixtures/case.json';
import { doubtsOf, originsOf, robustness, stageOf, storyOf } from './investigation';

const pkg = saved as unknown as Package;
const finding = pkg.findings[0];
const edit = (change: (p: Package) => void) => { const p = structuredClone(pkg); change(p); return p; };
/** Two origins, one record each, from two sources. */
const pair = (a: object, b: object) => edit((p) => {
  p.evidence = ['a', 'b'].map((o) => ({ ...p.evidence[0], id: o, source: o, origin: o }));
  p.sources = [{ ...p.sources[0], source_id: 'a', emitter: null, lineage: null, ...a }, { ...p.sources[0], source_id: 'b', emitter: null, lineage: null, ...b }];
  p.findings[0].origins = { mechanism: ['a'], trigger: ['b'] };
});
const states = (p: Package) => originsOf(p, p.findings[0]).map((o) => o.state);

it('reads independence only from what was recorded, and never verifies it', () => {
  expect(states(pair({}, {}))).toEqual(['UNKNOWN', 'UNKNOWN']);
  expect(states(pair({ emitter: 'x', lineage: 'l1' }, { emitter: 'y', lineage: 'l2' }))).toEqual(['DECLARED_INDEPENDENT', 'DECLARED_INDEPENDENT']);
  expect(states(pair({ emitter: 'x', lineage: 'same' }, { emitter: 'y', lineage: 'same' }))).toEqual(['DEPENDENT', 'DEPENDENT']);
  expect(states(pair({ emitter: 'x', lineage: 'l1' }, { emitter: 'y' }))).toEqual(['UNKNOWN', 'UNKNOWN']);
  expect(states(pkg)).not.toContain('VERIFIED_INDEPENDENT');
});

it('treats many records from one origin as one witness', () => {
  const p = edit((x) => { x.evidence = x.evidence.slice(0, 3).map((e) => ({ ...e, origin: 'one' })); x.findings[0].origins = { mechanism: ['one'] }; });
  expect(states(p)).toEqual(['DEPENDENT']);
});

it('counts removals that kept the cause, and gives no result when nothing was tested', () => {
  const p = edit((x) => { x.stability = { tested: true, reason: '', load_bearing: ['c'], removals: ['UNCHANGED', 'WEAKER', 'ABSTAINS'].map((effect, i) => ({ origin: 'abc'[i], records_removed: 1, effect, detail: '' })) }; });
  expect(robustness(p)).toMatchObject({ survived: 2, total: 3, status: 'Fragile' });
  p.stability.removals[2].effect = 'CHANGES';
  expect(robustness(p)).toMatchObject({ survived: 2, status: 'Unstable' });
  expect(robustness(edit((x) => { x.stability.tested = false; x.stability.reason = 'Nothing to test.'; }))).toEqual({ available: false, reason: 'Nothing to test.' });
});

it('calls a case diagnosed only when one cause was identified', () => {
  expect(stageOf(edit((p) => { p.findings[0].root_cause_status = 'IDENTIFIED'; }))).toBe('Diagnosed');
  for (const s of ['SUSPECTED', 'AMBIGUOUS', 'MECHANISM_ONLY', 'UNDETERMINED']) expect(stageOf(edit((p) => { p.findings[0].root_cause_status = s; }))).toBe('Unresolved');
  expect(stageOf(edit((p) => { p.verdict = 'INSUFFICIENT_EVIDENCE'; }))).toBe('Unresolved');
  expect(stageOf(edit((p) => { p.verdict = 'FALSE_ALARM'; }))).toBe('No incident');
  expect(stageOf(edit((p) => { p.anomalies.forEach((a) => { a.incident = 1; a.persistence = 'RECOVERED'; }); }))).toBe('Recovered');
});

it('lists the open explanations and the missing evidence as doubts', () => {
  const doubts = doubtsOf(pkg, finding).map((d) => d.text).join(' ');
  for (const h of finding.hypotheses.filter((h) => h.status === 'UNRESOLVED')) expect(doubts).toContain(h.statement);
  expect(doubts).toContain('a dependency map');
});

it('keeps the timeline in order and leaves out events without a time', () => {
  const p = edit((x) => { x.timeline.push({ ...x.timeline[0], at: '' }); });
  const story = storyOf(p);
  expect(story.every((e, i) => i === 0 || Date.parse(story[i - 1].at) <= Date.parse(e.at))).toBe(true);
  expect(story.some((e) => !e.at)).toBe(false);
});
