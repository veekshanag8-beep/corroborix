import { useState } from 'react';
import { ChevronRight, Search } from 'lucide-react';
import type { EvidenceRecord, Finding, Package } from '../../services/api/review';
import { originsOf, retrievalMethod } from '../../utils/investigation';
import { cx, fmtDateTime } from '../../utils/format';
import { IndependenceBadge } from '../common/Badges';
import { Card, CONTROL_CLS } from '../common/Card';
import { EmptyState } from '../common/States';

const ROLE: Record<string, [string, string]> = { SUPPORTS: ['Supporting', 'text-ok'], CONTRADICTS: ['Contradicting', 'text-danger'], CONTEXT: ['Context', 'text-faint'] };
const PAGE = 25;

/** Every record in the package, with where it came from and what it was used for. */
export function EvidenceExplorer({ pkg, finding }: { pkg: Package; finding?: Finding }) {
  const [q, setQ] = useState('');
  const [role, setRole] = useState('');
  const [kind, setKind] = useState('');
  const [origin, setOrigin] = useState('');
  const [shown, setShown] = useState(PAGE);
  const origins = originsOf(pkg, finding);
  const rows = pkg.evidence.filter((e) => (!role || e.role === role) && (!kind || e.kind === kind) && (!origin || e.origin === origin) && (!q || `${e.id} ${e.text} ${e.component}`.toLowerCase().includes(q.trim().toLowerCase())));
  const unread = pkg.sources.filter((s) => s.status !== 'read').length;
  const pick = (label: string, value: string, set: (v: string) => void, options: string[], all: string) => (
    <select aria-label={label} className={cx(CONTROL_CLS, 'max-w-[180px]')} value={value} onChange={(e) => { set(e.target.value); setShown(PAGE); }}>
      <option value="">{all}</option>
      {[...new Set(options)].sort().map((o) => <option key={o} value={o}>{ROLE[o]?.[0] ?? o}</option>)}
    </select>
  );
  return (
    <Card id="records" title="Evidence records" subtitle={`${pkg.evidence.length} kept from ${pkg.sources.length - unread} sources read${unread ? `. ${unread} sources were not read` : ''}`} padded={false}>
      <div className="flex flex-wrap items-center gap-2 border-b border-line p-3">
        <label className="relative flex min-w-[200px] flex-1 items-center sm:max-w-xs"><Search className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-faint" aria-hidden /><input type="search" aria-label="Search evidence" placeholder="Search records" className={cx(CONTROL_CLS, 'w-full pl-8 placeholder:text-faint')} value={q} onChange={(e) => setQ(e.target.value)} /></label>
        {pick('Role', role, setRole, pkg.evidence.map((e) => e.role), 'Any role')}
        {pick('Kind', kind, setKind, pkg.evidence.map((e) => e.kind), 'Any kind')}
        {pick('Origin', origin, setOrigin, pkg.evidence.map((e) => e.origin), 'Any origin')}
        <span role="status" className="ml-auto font-mono text-xs text-faint">{rows.length} of {pkg.evidence.length}</span>
      </div>
      {rows.length ? <ul className="divide-y divide-line">{rows.slice(0, shown).map((e) => <Row key={e.id} e={e} pkg={pkg} finding={finding} origins={origins} />)}</ul> : <EmptyState title={pkg.evidence.length ? 'No record matches' : 'No evidence record'} />}
      {rows.length > shown && <button type="button" onClick={() => setShown(shown + PAGE)} className="w-full border-t border-line py-2.5 text-[13px] text-accent hover:bg-raised">Show {Math.min(PAGE, rows.length - shown)} more</button>}
    </Card>
  );
}

function Row({ e, pkg, finding, origins }: { e: EvidenceRecord; pkg: Package; finding?: Finding; origins: ReturnType<typeof originsOf> }) {
  const [open, setOpen] = useState(false);
  const [label, tone] = ROLE[e.role] ?? [e.role.toLowerCase(), 'text-faint'];
  const origin = origins.find((o) => o.name === e.origin);
  const source = pkg.sources.find((s) => s.source_id === e.source);
  const uses = (finding?.hypotheses ?? []).flatMap((h) => [h.supporting_evidence.includes(e.id) && `supports ${h.id}`, h.contradicting_evidence.includes(e.id) && `contradicts ${h.id}`]).filter(Boolean);
  const facts: [string, string][] = [
    ['Source', e.source], ['Retrieved by', retrievalMethod(pkg)], ['Retrieved at', source?.retrieved_at ? fmtDateTime(source.retrieved_at) : 'not recorded'],
    ['Emitter', source?.emitter || 'not recorded'], ['Lineage', source?.lineage || 'not recorded'], ['Reliability', e.reliability.toLowerCase()],
    ['Used', uses.join(', ') || (e.role === 'CONTEXT' ? 'as context only' : 'in the causal chain')], ['Source SHA-256', e.source_sha256],
  ];
  return (
    <li>
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="grid w-full grid-cols-[16px_minmax(0,1fr)] items-start gap-x-3 px-4 py-2.5 text-left text-[13px] hover:bg-raised/60 md:grid-cols-[16px_104px_minmax(0,1fr)_170px]">
        <ChevronRight className={cx('mt-0.5 h-3.5 w-3.5 text-faint transition-transform', open && 'rotate-90')} aria-hidden />
        <span className={cx('text-xs md:pt-0.5', tone)}>{label}</span>
        <span className="col-start-2 min-w-0 md:col-start-3"><span className={cx('break-words', open ? 'block' : 'line-clamp-1')}>{e.text}</span><span className="block break-all font-mono text-[11px] text-faint">{e.id}</span></span>
        <span className="col-start-2 min-w-0 text-xs text-muted md:col-start-4 md:text-right"><span className="block truncate">{e.origin}</span><span className="block text-faint">{fmtDateTime(e.at)}</span></span>
      </button>
      {open && (
        <div className="animate-fade-in px-4 pb-4 md:pl-[44px]">
          <dl className="grid gap-x-6 gap-y-2 rounded-md bg-canvas p-3 text-xs sm:grid-cols-2">{facts.map(([k, v]) => <div key={k} className={cx('min-w-0', k.startsWith('Source SHA') && 'sm:col-span-2')}><dt className="text-faint">{k}</dt><dd className="break-all">{v}</dd></div>)}</dl>
          {origin && <p className="mt-2 flex flex-wrap items-center gap-2 text-xs text-muted"><IndependenceBadge value={origin.state} />{origin.why}</p>}
        </div>
      )}
    </li>
  );
}
