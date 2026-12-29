import { useEffect, useRef, useState, type ReactNode } from 'react';
import { cx } from '../../utils/format';

/** True when nothing should move: the visitor asked for that, or the browser cannot say. */
export const still = () => typeof window.matchMedia !== 'function' || window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const canWatch = () => typeof IntersectionObserver === 'function' && !still();

/** Turns true once, when the element first comes into view. */
export function useSeen<T extends Element>(margin = '0px 0px -8% 0px') {
  const ref = useRef<T>(null);
  const [seen, setSeen] = useState(() => !canWatch());
  useEffect(() => {
    if (seen || !ref.current) return;
    const watch = new IntersectionObserver(([e]) => e.isIntersecting && setSeen(true), { rootMargin: margin });
    watch.observe(ref.current);
    return () => watch.disconnect();
  }, [seen, margin]);
  return [ref, seen] as const;
}

/** Rises into place the first time it is scrolled to. */
export function Reveal({ children, className, delay = 0 }: { children: ReactNode; className?: string; delay?: number }) {
  const [ref, seen] = useSeen<HTMLDivElement>();
  return <div ref={ref} className={cx('ui-reveal', seen && 'is-seen', className)} style={delay ? { transitionDelay: `${delay}ms` } : undefined}>{children}</div>;
}

/** Counts up to a fixed fact. Not for live numbers: a passing zero there would be a false reading. */
export function CountUp({ to }: { to: number }) {
  const [ref, seen] = useSeen<HTMLSpanElement>();
  const [n, setN] = useState(() => (still() ? to : 0));
  useEffect(() => {
    if (!seen || still()) return;
    const start = performance.now();
    let frame = requestAnimationFrame(function step(now) {
      const t = Math.min(1, Math.max(0, now - start) / 1100);
      setN(Math.round(to * (1 - (1 - t) ** 3)));
      if (t < 1) frame = requestAnimationFrame(step);
    });
    const end = setTimeout(() => setN(to), 1300); // background tabs draw no frames
    return () => { cancelAnimationFrame(frame); clearTimeout(end); };
  }, [seen, to]);
  return <span ref={ref}><span aria-hidden>{n}</span><span className="sr-only">{to}</span></span>;
}

/** The id of the element that crosses the middle of the screen. */
export function useCurrent(ids: readonly string[]) {
  const [current, setCurrent] = useState<string | null>(null);
  const key = ids.join(' ');
  useEffect(() => {
    if (typeof IntersectionObserver !== 'function') return;
    const watch = new IntersectionObserver((entries) => {
      for (const e of entries) setCurrent((was) => (e.isIntersecting ? e.target.id : was === e.target.id ? null : was));
    }, { rootMargin: '-49% 0px -50% 0px' });
    for (const id of key.split(' ')) { const el = document.getElementById(id); if (el) watch.observe(el); }
    return () => watch.disconnect();
  }, [key]);
  return current;
}

/** Lets every `.ui-spot` surface light up under the pointer. Mounted once. */
export function PointerLight() {
  useEffect(() => {
    if (still()) return;
    const move = (e: PointerEvent) => {
      const el = (e.target as Element | null)?.closest?.<HTMLElement>('.ui-spot');
      if (!el) return;
      const box = el.getBoundingClientRect();
      el.style.setProperty('--mx', `${e.clientX - box.left}px`);
      el.style.setProperty('--my', `${e.clientY - box.top}px`);
    };
    document.addEventListener('pointermove', move, { passive: true });
    return () => document.removeEventListener('pointermove', move);
  }, []);
  return null;
}
