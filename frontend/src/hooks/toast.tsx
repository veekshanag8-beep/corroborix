import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, CircleAlert, Siren, X } from 'lucide-react';

type Tone = 'ok' | 'bad' | 'alert';
interface Toast { id: number; tone: Tone; title: string; text?: string; to?: string }
const Ctx = createContext<(t: Omit<Toast, 'id'>) => void>(() => undefined);
const LOOK = { ok: [CheckCircle2, 'text-ok'], bad: [CircleAlert, 'text-danger'], alert: [Siren, 'text-accent'] } as const;

/** Short notices about things that really happened: a new incident, a finished upload, a recorded decision. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [list, setList] = useState<Toast[]>([]);
  const next = useRef(0);
  const drop = useCallback((id: number) => setList((l) => l.filter((t) => t.id !== id)), []);
  const push = useCallback((t: Omit<Toast, 'id'>) => {
    const id = ++next.current;
    setList((l) => [...l.slice(-2), { ...t, id }]);
    setTimeout(() => drop(id), 7000);
  }, [drop]);
  return (
    <Ctx.Provider value={push}>
      {children}
      <div role="status" aria-live="polite" className="pointer-events-none fixed inset-x-4 top-20 z-50 flex flex-col items-end gap-2 sm:left-auto sm:w-[340px]">
        {list.map((t) => {
          const [Icon, tone] = LOOK[t.tone];
          return (
            <div key={t.id} className="pointer-events-auto flex w-full animate-toast items-start gap-3 rounded-lg border border-line-strong bg-raised p-3.5 text-[13px] shadow-2xl shadow-black/70">
              <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${tone}`} aria-hidden />
              <div className="min-w-0 flex-1"><p className="font-medium">{t.title}</p>{t.text && <p className="mt-0.5 break-words text-xs leading-relaxed text-muted">{t.text}</p>}{t.to && <Link to={t.to} onClick={() => drop(t.id)} className="mt-1.5 inline-block text-xs text-accent hover:underline">Open it</Link>}</div>
              <button type="button" onClick={() => drop(t.id)} aria-label="Dismiss" className="text-faint hover:text-fg"><X className="h-3.5 w-3.5" /></button>
            </div>
          );
        })}
      </div>
    </Ctx.Provider>
  );
}
export const useToast = () => useContext(Ctx);
