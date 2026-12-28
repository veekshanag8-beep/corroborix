import { cx } from '../../utils/format';

/** Tabs with arrow-key movement. The panel is `${prefix}-${id}`. */
export function TabBar({ label, prefix, tabs, tab, set, className, counts }: { label: string; prefix: string; tabs: readonly (readonly [string, string, ...unknown[]])[]; tab: string; set: (id: string) => void; className?: string; counts?: Record<string, number> }) {
  const move = (by: number) => {
    const next = tabs[(tabs.findIndex(([id]) => id === tab) + by + tabs.length) % tabs.length][0];
    set(next);
    document.getElementById(`${prefix}-tab-${next}`)?.focus();
  };
  return (
    <div role="tablist" aria-label={label} onKeyDown={(e) => { if (e.key === 'ArrowRight') move(1); if (e.key === 'ArrowLeft') move(-1); }} className={cx('flex gap-1 overflow-x-auto border-b border-line [scrollbar-width:none]', className)}>
      {tabs.map(([id, text]) => (
        <button key={id} id={`${prefix}-tab-${id}`} type="button" role="tab" aria-selected={tab === id} aria-controls={`${prefix}-${id}`} tabIndex={tab === id ? 0 : -1} onClick={() => set(id)} className={cx('-mb-px flex h-11 shrink-0 items-center gap-2 border-b-2 px-3 text-[13.5px] transition-colors', tab === id ? 'border-accent font-medium text-fg' : 'border-transparent text-muted hover:border-line-strong hover:text-fg')}>
          {text}{counts && <span className={cx('font-mono text-xs', tab === id ? 'text-accent' : 'text-faint')} aria-hidden>{counts[id] ?? 0}</span>}
        </button>
      ))}
    </div>
  );
}
