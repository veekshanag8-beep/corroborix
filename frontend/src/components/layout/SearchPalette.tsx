import { useEffect, useState, type KeyboardEvent } from 'react';
import { createPortal } from 'react-dom';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Search, Siren } from 'lucide-react';
import { DATA_MODE } from '../../services/api';
import { review } from '../../services/api/review';
import { usePoll } from '../../hooks/usePoll';
import { sortCases } from '../../utils/cases';
import { cx, fmtDateTime } from '../../utils/format';
import { NAV } from './nav';

/** Opens with the button in the header, Ctrl+K or "/". Searches real cases and every page. */
export function SearchPalette() {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const key = (e: globalThis.KeyboardEvent) => {
      const typing = e.target instanceof HTMLElement && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName);
      if ((e.key.toLowerCase() === 'k' && (e.ctrlKey || e.metaKey)) || (e.key === '/' && !typing)) {
        e.preventDefault();
        setOpen(true);
      }
    };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, []);
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} aria-label="Search" className="flex h-9 items-center gap-2.5 rounded-lg border border-line bg-surface px-2.5 text-[13px] text-faint transition-colors hover:border-line-strong hover:text-muted lg:w-64">
        <Search className="h-4 w-4 shrink-0" aria-hidden /><span className="hidden whitespace-nowrap lg:inline">Search incidents, pages</span><kbd className="ml-auto hidden whitespace-nowrap rounded border border-line-strong px-1.5 font-mono text-[10.5px] lg:inline">Ctrl K</kbd>
      </button>
      {open && createPortal(<Palette close={() => setOpen(false)} />, document.body)}
    </>
  );
}

function Palette({ close }: { close: () => void }) {
  const navigate = useNavigate();
  const [q, setQ] = useState('');
  const [at, setAt] = useState(0);
  const cases = usePoll(() => (DATA_MODE === 'mock' ? Promise.resolve({ cases: [], token_required: false }) : review.cases()), 'palette', 0);
  const words = q.trim().toLowerCase();
  const hits = [
    ...sortCases(cases.data?.cases ?? [], 'newest').filter((c) => !words || `${c.component} ${c.name} ${c.summary} ${c.case_id}`.toLowerCase().includes(words)).slice(0, words ? 8 : 4).map((c) => ({ key: c.case_id, to: `/cases/${c.case_id}`, title: c.component ?? c.name, note: c.summary, side: fmtDateTime(c.created_at), Icon: Siren })),
    ...NAV.filter((n) => !words || n.label.toLowerCase().includes(words)).map((n) => ({ key: n.path, to: n.path, title: n.label, note: '', side: 'Page', Icon: n.Icon })),
  ];
  const go = (to: string) => { navigate(to); close(); };
  function key(e: KeyboardEvent) {
    if (e.key === 'Escape') close();
    if (e.key === 'ArrowDown') { e.preventDefault(); setAt((n) => Math.min(n + 1, hits.length - 1)); }
    if (e.key === 'ArrowUp') { e.preventDefault(); setAt((n) => Math.max(n - 1, 0)); }
    if (e.key === 'Enter' && hits[at]) go(hits[at].to);
  }
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/70 px-4 pt-[12vh]" onMouseDown={(e) => e.target === e.currentTarget && close()} onKeyDown={key}>
      <div role="dialog" aria-label="Search" className="w-full max-w-xl animate-fade-in overflow-hidden rounded-xl border border-line-strong bg-surface shadow-2xl shadow-black">
        <div className="flex items-center gap-3 border-b border-line px-4"><Search className="h-4 w-4 text-accent" aria-hidden /><input autoFocus type="search" aria-label="Search incidents and pages" placeholder="Service, cause, case or page" value={q} onChange={(e) => { setQ(e.target.value); setAt(0); }} className="h-13 w-full bg-transparent text-[15px] outline-none! placeholder:text-faint" /></div>
        <ul className="max-h-[52vh] overflow-y-auto p-2">
          {hits.map((h, i) => (
            <li key={h.key}>
              <button type="button" onMouseMove={() => setAt(i)} onClick={() => go(h.to)} className={cx('flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left', i === at && 'bg-accent/10')}>
                <h.Icon className={cx('h-4 w-4 shrink-0', i === at ? 'text-accent' : 'text-faint')} aria-hidden />
                <span className="min-w-0 flex-1"><span className="block truncate text-[13.5px]">{h.title}</span>{h.note && <span className="block truncate text-xs text-faint">{h.note}</span>}</span>
                <span className="shrink-0 text-xs text-faint">{h.side}</span>{i === at && <ArrowRight className="h-3.5 w-3.5 text-accent" aria-hidden />}
              </button>
            </li>
          ))}
          {!hits.length && <li className="px-3 py-8 text-center text-[13px] text-muted">Nothing matches "{q}".</li>}
        </ul>
      </div>
    </div>
  );
}
