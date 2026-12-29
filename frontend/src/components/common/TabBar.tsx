import { useLayoutEffect, useRef, useState } from 'react';
import { cx } from '../../utils/format';

/** Tabs with arrow-key movement. The panel is `${prefix}-${id}`. */
export function TabBar({ label, prefix, tabs, tab, set, className, counts }: { label: string; prefix: string; tabs: readonly (readonly [string, string, ...unknown[]])[]; tab: string; set: (id: string) => void; className?: string; counts?: Record<string, number> }) {
  const list = useRef<HTMLDivElement>(null);
  const [mark, setMark] = useState({ left: 0, width: 0 });
  // Runs after every render: counts can change the width of a tab.
  useLayoutEffect(() => {
    const on = list.current?.querySelector<HTMLElement>('[aria-selected="true"]');
    if (on && (on.offsetLeft !== mark.left || on.offsetWidth !== mark.width)) setMark({ left: on.offsetLeft, width: on.offsetWidth });
  });
  const move = (by: number) => {
    const next = tabs[(tabs.findIndex(([id]) => id === tab) + by + tabs.length) % tabs.length][0];
    set(next);
    document.getElementById(`${prefix}-tab-${next}`)?.focus();
  };
  return (
    <div ref={list} role="tablist" aria-label={label} onKeyDown={(e) => { if (e.key === 'ArrowRight') move(1); if (e.key === 'ArrowLeft') move(-1); }} className={cx('relative flex gap-1 overflow-x-auto overflow-y-hidden border-b border-line [scrollbar-width:none]', className)}>
      {tabs.map(([id, text]) => (
        <button key={id} id={`${prefix}-tab-${id}`} type="button" role="tab" aria-selected={tab === id} aria-controls={`${prefix}-${id}`} tabIndex={tab === id ? 0 : -1} onClick={() => set(id)} className={cx('flex h-11 shrink-0 items-center gap-2 rounded-t-lg px-3 text-[13.5px] transition-colors', tab === id ? 'font-medium text-fg' : 'text-muted hover:bg-raised/50 hover:text-fg')}>
          {text}{counts && <span className={cx('font-mono text-xs', tab === id ? 'text-accent' : 'text-faint')} aria-hidden>{counts[id] ?? 0}</span>}
        </button>
      ))}
      <span className="absolute bottom-0 left-0 h-0.5 rounded-full bg-accent transition-[transform,width] duration-300 ease-out" style={{ width: mark.width, transform: `translateX(${mark.left}px)` }} aria-hidden />
    </div>
  );
}
