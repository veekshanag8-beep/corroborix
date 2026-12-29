import { useState } from 'react';
import type { EvidenceRecord, Footing, Package, Relation, SourceRecord } from '../../services/api/review';
import { cx, fmtDateTime } from '../../utils/format';
import { BADGE, INDEPENDENCE_META } from '../common/Badges';
import { Card } from '../common/Card';
import { Cite } from './bits';

type Open = (id: string) => void;
export const SOURCE_STATUS: Record<SourceRecord['status'], [string, string]> = {
  read: ['Read', 'text-ok'], unread: ['Not opened', 'text-faint'], empty: ['Empty', 'text-warn'],
  unreadable: ['Unreadable', 'text-danger'], unsupported: ['No reader for it', 'text-danger'], missing: ['Did not answer', 'text-danger'],
};
const ROLE: Record<string, [string, string]> = { SUPPORTS: ['supports', 'text-ok'], CONTRADICTS: ['contradicts', 'text-danger'], CONTEXT: ['context', 'text-faint'] };
const MEANS: Record<Relation, string> = {
  VERIFIED_INDEPENDENT: 'Verified to come from separate origins. Only this counts as independent confirmation.',
  DECLARED_INDEPENDENT: 'Somebody declared these origins independent, and nothing verified it. It does not count as independent confirmation.',
  DEPENDENT: 'These origins share a source, an emitter or a lineage. Together they count as one witness.',
  UNKNOWN: 'Nothing recorded shows whether these origins are independent, so they do not count as independent confirmation.',
  SINGLE_ORIGIN: 'Everything comes from one origin. Repeats of it confirm nothing further.',
};

/** The four relations of the backend, and the case of one origin, where there is nothing to compare. */
export function RelationBadge({ value }: { value: Relation }) {
  if (value === 'SINGLE_ORIGIN') return <span className={cx(BADGE, 'normal-case tracking-normal text-warn ring-1 ring-inset ring-warn/40')}>Single origin</span>;
  const { label, color, Icon } = INDEPENDENCE_META[value] ?? INDEPENDENCE_META.UNKNOWN;
  return <span title={value} className={cx(BADGE, 'normal-case tracking-normal ring-1 ring-inset ring-current/40')} style={{ color }}><Icon className="h-3 w-3" aria-hidden />{label}</span>;
}

/** Where the evidence came from, what each source gave, and how far its origins can confirm each other. */
export function EvidenceExplorer({ pkg, open }: { pkg: Package; open: Open }) {
  const [status, setStatus] = useState<SourceRecord['status'] | null>(null);
  const run = pkg.investigation;
  const counts = new Map<SourceRecord['status'], number>();
  for (const s of pkg.sources) counts.set(s.status, (counts.get(s.status) ?? 0) + 1);
  const copies = new Map((run.copies_skipped ?? []).map((c) => [c.source, c.same_as]));
  const steps = new Map(run.steps.map((s) => [s.source, s.step]));
  const kept = new Set(run.evidence_kept ?? []);
  const withdrawn = new Set(pkg.reviewer_question?.sources_withdrawn ?? []);
  const shown = pkg.sources.filter((s) => !status || s.status === status);
  const why = (s: SourceRecord) =>
    withdrawn.has(s.source_id) ? 'Left out by the reviewer' : copies.has(s.source_id) ? `Skipped: a copy of ${copies.get(s.source_id)}` : kept.has(s.source_id) ? 'Kept from an earlier round' : steps.has(s.source_id) ? `Read ${steps.get(s.source_id)}` : '';
  return (
    <Card title="Evidence" subtitle={`${pkg.evidence.length} records in this package, from ${pkg.sources.length} sources`}>
      <Independence footing={run.footing} />
      <Origins pkg={pkg} open={open} />
      <h3 className="mb-2 mt-5 text-[13px] font-medium">Sources</h3>
      {pkg.sources.length === 0 ? <p className="text-[13px] text-muted">This package lists no sources.</p> : (
        <>
          <div className="mb-2 flex flex-wrap gap-1.5" role="group" aria-label="Filter sources by status">
            <Pick on={status === null} pick={() => setStatus(null)}>All {pkg.sources.length}</Pick>
            {[...counts].map(([name, n]) => <Pick key={name} on={status === name} pick={() => setStatus(name)}>{SOURCE_STATUS[name]?.[0] ?? name} {n}</Pick>)}
          </div>
          <div className="max-h-96 overflow-auto">
            <table className="w-full min-w-[620px] text-left text-xs" aria-label="Evidence sources">
              <thead className="text-faint"><tr>{['Source', 'Status', 'Records', 'Recorded by', 'Provenance'].map((h) => <th key={h} className="pb-1.5 pr-3 font-normal">{h}</th>)}</tr></thead>
              <tbody className="divide-y divide-line text-muted">
                {shown.map((s) => (
                  <tr key={s.source_id} className="align-top">
                    <td className="max-w-[200px] break-all py-1.5 pr-3 font-mono text-fg">{s.source_id}{!!s.kinds?.length && <span className="block font-sans text-faint">{s.kinds.join(', ')}</span>}</td>
                    <td className="py-1.5 pr-3"><span className={SOURCE_STATUS[s.status]?.[1]}>{SOURCE_STATUS[s.status]?.[0] ?? s.status}</span>{why(s) && <span className="block break-words text-faint">{why(s)}</span>}{s.detail && <span className="block break-words">{s.detail}</span>}</td>
                    <td className="py-1.5 pr-3 font-mono">{s.status === 'unread' ? 'not known' : s.records}</td>
                    <td className="max-w-[140px] break-words py-1.5 pr-3">{s.emitter ?? 'not recorded'}{s.lineage && <span className="block text-faint">lineage {s.lineage}</span>}</td>
                    <td className="max-w-[240px] py-1.5">
                      <span className="block break-all font-mono text-[11px]">{s.via && s.via !== 'file' ? s.via : s.locator ?? s.source_id}</span>
                      {s.retrieved_at && <span className="block text-faint">{fmtDateTime(s.retrieved_at)}</span>}
                      {s.sha256 && <span className="block truncate font-mono text-[11px] text-faint" title={s.sha256}>SHA-256 {s.sha256}</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </Card>
  );
}

function Pick({ on, pick, children }: { on: boolean; pick: () => void; children: React.ReactNode }) {
  return <button type="button" aria-pressed={on} onClick={pick} className={cx('rounded-md px-2 py-0.5 text-xs ring-1', on ? 'bg-raised text-fg ring-accent' : 'text-muted ring-line hover:ring-line-strong')}>{children}</button>;
}

function Independence({ footing }: { footing?: Footing | null }) {
  return (
    <section aria-label="Independence of the evidence" className="rounded-md bg-raised px-3 py-2.5 text-[13px]">
      <h3 className="font-medium">Is it confirmed independently?</h3>
      {footing === undefined ? <p className="mt-1 text-muted">Not recorded. This package was made by an earlier version.</p>
        : footing === null ? <p className="mt-1 text-muted">Not assessed. No incident is confirmed, so there is no explanation to stand on.</p>
        : (
          <>
            <p className="mt-1 text-muted">The leading explanation cites {footing.records} record(s) from {footing.origins.length} origin(s): {footing.origins.join(', ')}.</p>
            <ul className="mt-2 space-y-1.5">
              {footing.independence.map((r) => <li key={r} className="flex flex-wrap items-center gap-2"><RelationBadge value={r} /><span className="min-w-0 text-muted">{MEANS[r] ?? MEANS.UNKNOWN}</span></li>)}
            </ul>
            {footing.independence.length > 1 && <p className="mt-1.5 text-xs text-faint">Each of these occurs between some of the origins. The package does not record which pair has which.</p>}
            {footing.circular && <p className="mt-1.5 text-warn">The cause and the failure are shown by the same records, so neither supports the other.</p>}
            <p className="mt-1.5 text-xs text-faint">{footing.note}</p>
          </>
        )}
    </section>
  );
}

/** Records grouped by who recorded them, because records of one origin are one witness. */
function Origins({ pkg, open }: { pkg: Package; open: Open }) {
  const groups = new Map<string, EvidenceRecord[]>();
  for (const e of pkg.evidence) groups.set(e.origin, [...(groups.get(e.origin) ?? []), e]);
  const without = new Map(pkg.stability.removals.map((r) => [r.origin, r.detail]));
  const uses = (rows: EvidenceRecord[], role: string) => rows.filter((e) => e.role === role).length;
  const rows = [...groups].sort((a, b) => uses(b[1], 'SUPPORTS') - uses(a[1], 'SUPPORTS') || a[0].localeCompare(b[0]));
  return (
    <>
      <h3 className="mb-2 mt-5 text-[13px] font-medium">Records by origin</h3>
      {rows.length === 0 && <p className="text-[13px] text-muted">No record is cited in this package.</p>}
      <ul className="space-y-2" aria-label="Records by origin">
        {rows.map(([origin, records]) => (
          <li key={origin} className="rounded-md ring-1 ring-line">
            <details>
              <summary className="cursor-pointer px-3 py-2 text-[13px]">
                <span className="break-all font-medium">{origin}</span>{' '}
                <span className="text-muted">{records.length === 1 ? '1 record' : `${records.length} records, one witness`}. {['SUPPORTS', 'CONTRADICTS'].filter((r) => uses(records, r)).map((r) => `${uses(records, r)} ${ROLE[r][0]}`).join(', ') || 'context only'}.</span>
                {records.length > 1 && <span className="ml-2 inline-flex align-middle"><RelationBadge value="DEPENDENT" /></span>}
              </summary>
              <div className="border-t border-line px-3 py-2 text-xs">
                {without.has(origin) && <p className="mb-2 text-muted">Without this origin: {without.get(origin)}</p>}
                <ul className="max-h-72 space-y-2 overflow-y-auto">
                  {records.map((e) => (
                    <li key={e.id} className="min-w-0">
                      <Cite ids={[e.id]} onOpen={open} />
                      <p className="mt-0.5 line-clamp-2 break-words text-muted">{e.text}</p>
                      <p className="text-faint"><span className={ROLE[e.role]?.[1]}>{ROLE[e.role]?.[0] ?? e.role}</span>, {e.kind}, {e.reliability.toLowerCase()} reliability{e.missing_fields.length > 0 && `, no ${e.missing_fields.join(' or ')}`}</p>
                    </li>
                  ))}
                </ul>
              </div>
            </details>
          </li>
        ))}
      </ul>
    </>
  );
}
