import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { ArrowUpRight } from 'lucide-react';
import { cx } from '../../utils/format';

export function StatTile({
  label,
  value,
  hint,
  icon,
  tone = 'default',
  loading,
  to,
  trend,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  icon?: ReactNode;
  tone?: 'default' | 'danger' | 'ok' | 'warn' | 'mock';
  loading?: boolean;
  /** Where the number leads. */
  to?: string;
  /** A small chart under the value. */
  trend?: ReactNode;
}) {
  const toneCls = {
    default: 'text-fg',
    danger: 'text-danger',
    ok: 'text-ok',
    warn: 'text-warn',
    mock: 'text-mock',
  }[tone];
  const cls = cx('group ui-spot block min-w-0 px-4 py-3.5 ui-panel', to && 'ui-lift');
  const body = (
    <>
      <div className="flex items-center justify-between gap-2 ui-label text-faint">
        <span className="min-w-0 break-words">{label}</span>
        {icon && <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-accent/20 bg-accent/8 text-accent transition duration-200 group-hover:-rotate-6 group-hover:scale-110 group-hover:border-accent/45 group-hover:bg-accent/14" aria-hidden>{icon}</span>}
      </div>
      {loading ? <div className="mt-2.5 h-7 w-12 animate-pulse rounded bg-raised" /> : <div className={cx('ui-metric mt-1.5 text-[30px] leading-none', toneCls)}><span key={typeof value === 'object' ? 'node' : String(value)} className="ui-roll">{value}</span></div>}
      {hint && <div className="mt-1.5 line-clamp-2 text-xs text-muted">{hint}</div>}
      {trend && <div className="mt-2">{trend}</div>}
      {to && <ArrowUpRight className="absolute bottom-3 right-3 h-4 w-4 -translate-x-1 translate-y-1 text-accent opacity-0 transition duration-200 group-hover:translate-x-0 group-hover:translate-y-0 group-hover:opacity-100" aria-hidden />}
    </>
  );
  return to ? (
    <Link to={to} className={cls}>{body}</Link>
  ) : (
    <div className={cls}>{body}</div>
  );
}
