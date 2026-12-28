import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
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
  const cls = cx('relative block min-w-0 rounded-xl px-4 py-3.5 ui-panel', to && 'ui-lift');
  const body = (
    <>
      <div className="flex items-center justify-between gap-2 ui-label text-faint">
        <span className="min-w-0 break-words">{label}</span>
        <span className="shrink-0 text-accent/80" aria-hidden>
          {icon}
        </span>
      </div>
      {loading ? <div className="mt-2.5 h-7 w-12 animate-pulse rounded bg-raised" /> : <div className={cx('ui-metric mt-2 text-[28px] leading-none', toneCls)}>{value}</div>}
      {hint && <div className="mt-1.5 line-clamp-2 text-xs text-muted">{hint}</div>}
      {trend && <div className="mt-2">{trend}</div>}
    </>
  );
  return to ? (
    <Link to={to} className={cls}>{body}</Link>
  ) : (
    <div className={cls}>{body}</div>
  );
}
