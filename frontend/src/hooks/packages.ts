import { useEffect, useState } from 'react';
import { review, type CaseRow, type Package } from '../services/api/review';

const store = new Map<string, Package>();
const keyOf = (r: CaseRow) => `${r.case_id}:${r.revision}`;
const MOST = 30;

/** The full packages behind the newest cases. A package never changes, so each revision is loaded once. */
export function usePackages(rows: CaseRow[]): { of: (r: CaseRow) => Package | null; ready: boolean } {
  const wanted = rows.slice(0, MOST);
  const key = wanted.map(keyOf).join();
  const [done, setDone] = useState('');
  useEffect(() => {
    let live = true;
    void Promise.allSettled(wanted.filter((r) => !store.has(keyOf(r))).map(async (r) => store.set(keyOf(r), (await review.one(r.case_id, r.revision)).package))).then(() => live && setDone(key));
    return () => { live = false; };
    // The key names every wanted revision.
  }, [key]);
  return { of: (r) => store.get(keyOf(r)) ?? null, ready: done === key };
}
