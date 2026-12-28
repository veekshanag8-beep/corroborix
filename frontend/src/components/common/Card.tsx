import type { ReactNode } from 'react';
import { cx } from '../../utils/format';
import { InfoTip } from './InfoTip';

interface CardProps {
  title?: ReactNode;
  subtitle?: ReactNode;
  info?: string;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
  padded?: boolean;
  id?: string;
}

/** Standard surface (see ui-panel in index.css). */
export function Card({ title, subtitle, info, actions, children, className, bodyClassName, padded = true, id }: CardProps) {
  return (
    <section id={id} className={cx('min-w-0 ui-panel', className)}>
      {(title || actions) && (
        <header className="flex min-h-[48px] flex-wrap items-center justify-between gap-x-3 gap-y-2 border-b border-line/80 px-4 py-2.5">
          <div className="min-w-0">
            {title && (
              <h2 className="flex items-center gap-1.5 ui-card-title">
                {title}
                {info && <InfoTip text={info} />}
              </h2>
            )}
            {subtitle && <p className="mt-0.5 text-xs text-faint">{subtitle}</p>}
          </div>
          {actions && <div className="flex min-w-0 flex-wrap items-center gap-2 sm:justify-end">{actions}</div>}
        </header>
      )}
      <div className={cx(padded && 'p-4', bodyClassName)}>{children}</div>
    </section>
  );
}

export function PageHeader({ eyebrow, title, description, actions }: { eyebrow?: string; title: string; description?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-3xl">
        {eyebrow && <p className="mb-1.5 ui-label text-accent">{eyebrow}</p>}
        <h1 className="ui-page-title">{title}</h1>
        {description && <p className="mt-2 text-sm leading-relaxed text-muted">{description}</p>}
      </div>
      {actions && <div className="flex min-w-0 max-w-full flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

/** Heads a group of cards: what it answers, one line of help, and where to go next. */
export function SectionHead({ title, note, action, id }: { title: ReactNode; note?: ReactNode; action?: ReactNode; id?: string }) {
  return (
    <div className="mb-3 flex flex-wrap items-end justify-between gap-x-6 gap-y-1.5">
      <div className="min-w-0 max-w-3xl">
        <h2 id={id} className="ui-section-title">{title}</h2>
        {note && <p className="mt-0.5 text-[13px] leading-relaxed text-muted">{note}</p>}
      </div>
      {action}
    </div>
  );
}

export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger';

export const BUTTON_CLS: Record<ButtonVariant, string> = {
  // Gold fill with dark text: the only filled accent control.
  primary: 'bg-accent text-canvas hover:bg-accent-strong active:brightness-95',
  secondary: 'bg-raised text-fg ring-1 ring-line hover:bg-line hover:ring-line-strong active:bg-line/70',
  ghost: 'text-muted hover:bg-raised hover:text-fg active:bg-line',
  danger: 'bg-danger/10 text-danger ring-1 ring-danger/40 hover:bg-danger/20 active:bg-danger/25',
};

export function Button({
  children,
  onClick,
  variant = 'secondary',
  icon,
  disabled,
  title,
  ariaLabel,
}: {
  children: ReactNode;
  onClick?: () => void;
  variant?: ButtonVariant;
  icon?: ReactNode;
  disabled?: boolean;
  title?: string;
  ariaLabel?: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      title={title}
      aria-label={ariaLabel}
      className={cx(
        'inline-flex h-8 items-center gap-1.5 rounded-md px-3 text-[13px] font-medium transition disabled:pointer-events-none disabled:opacity-40',
        BUTTON_CLS[variant],
      )}
    >
      {icon}
      {children}
    </button>
  );
}

/** Shared form-control styling (select, input). */
export const CONTROL_CLS =
  'h-8 rounded-md bg-raised px-2.5 text-[13px] text-fg ring-1 ring-line hover:ring-line-strong focus:outline-none focus-visible:ring-2 focus-visible:ring-accent [color-scheme:dark]';
