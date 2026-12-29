import { useEffect, useRef, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { ArrowUp, FlaskConical } from 'lucide-react';
import { still } from '../common/Motion';
import { cx } from '../../utils/format';
import { DATA_MODE } from '../../services/api';
import { review } from '../../services/api/review';
import { usePoll } from '../../hooks/usePoll';
import { useToast } from '../../hooks/toast';
import { Header } from './Header';
import { Sidebar } from './Sidebar';

/** Says when a case opens by itself while someone is looking at another page. */
function CaseWatch() {
  const toast = useToast();
  const cases = usePoll(review.cases, 'watch', 10);
  const seen = useRef<Set<string> | null>(null);
  useEffect(() => {
    if (!cases.data) return;
    const fresh = seen.current ? cases.data.cases.filter((c) => !seen.current!.has(c.case_id)) : [];
    seen.current = new Set([...(seen.current ?? []), ...cases.data.cases.map((c) => c.case_id)]);
    for (const c of fresh) toast({ tone: 'alert', title: `New case: ${c.component ?? c.name}`, text: c.summary.slice(0, 140), to: `/cases/${c.case_id}` });
  }, [cases.data, toast]);
  return null;
}

export function AppLayout() {
  const [open, setOpen] = useState(false);
  const { pathname, hash } = useLocation();
  const main = useRef<HTMLElement>(null);
  const bar = useRef<HTMLDivElement>(null);
  const [far, setFar] = useState(false);
  const scrolled = () => {
    const el = main.current;
    if (!el) return;
    const room = el.scrollHeight - el.clientHeight;
    bar.current?.style.setProperty('transform', `scaleX(${room > 0 ? Math.min(1, el.scrollTop / room) : 0})`);
    setFar(el.scrollTop > 500);
  };
  // A new page starts at its top, unless the link names a place on it.
  useEffect(() => {
    if (!hash && main.current) main.current.scrollTop = 0;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pathname]);

  return (
    <div className="flex h-full">
      {DATA_MODE === 'api' && <CaseWatch />}
      <Sidebar open={open} onClose={() => setOpen(false)} />
      <div className="relative flex min-w-0 flex-1 flex-col overflow-hidden">
        <Header onMenu={() => setOpen(true)} />
        <div className="relative z-20 h-0" aria-hidden><div ref={bar} className="h-0.5 origin-left scale-x-0 bg-accent" /></div>
        <main ref={main} onScroll={scrolled} className="flex-1 overflow-y-auto overflow-x-hidden">
          {DATA_MODE === 'mock' && (
            <div role="note" className="flex items-start gap-2 border-b border-line px-4 py-2 text-xs leading-relaxed text-muted lg:px-8">
              <FlaskConical className="mt-0.5 h-3.5 w-3.5 shrink-0 text-mock" aria-hidden />
              <span>
                <span className="font-medium text-mock">Mock data mode.</span> Incidents, telemetry and evidence are a bundled demonstration scenario
                (fixed snapshot, <span className="font-mono">22 Dec 2026 14:30 UTC</span>). No backend is connected and nothing here is live.
              </span>
            </div>
          )}
          <div key={pathname.split('/')[1]} className="mx-auto max-w-[1480px] animate-fade-in px-4 py-6 lg:px-8">
            <Outlet />
          </div>
        </main>
        <button type="button" aria-label="Back to top" tabIndex={far ? 0 : -1} aria-hidden={!far} onClick={() => main.current?.scrollTo({ top: 0, behavior: still() ? 'auto' : 'smooth' })} className={cx('absolute bottom-5 right-6 z-10 flex h-11 w-11 items-center justify-center rounded-full border border-accent/50 bg-raised text-accent shadow-xl shadow-black transition duration-300 hover:-translate-y-1 hover:bg-accent hover:text-canvas', !far && 'pointer-events-none translate-y-4 opacity-0')}>
          <ArrowUp className="h-5 w-5" aria-hidden />
        </button>
      </div>
    </div>
  );
}
