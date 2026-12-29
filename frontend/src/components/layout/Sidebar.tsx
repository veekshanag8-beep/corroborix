import { useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { ArrowLeft, ChevronRight, PanelLeftClose, PanelLeftOpen, ShieldCheck, X } from 'lucide-react';
import { DATA_MODE, api } from '../../services/api';
import { useSelection } from '../../hooks/selection';
import { useApi } from '../../hooks/useApi';
import { COLOR } from '../../theme/tokens';
import { cx } from '../../utils/format';
import { HealthDot } from '../common/Badges';
import type { HealthState } from '../../types/corroborix';
import { Profile } from './Profile';
import { caseInPath, NAV, navForPath, SECTIONS } from './nav';

export function Logo({ compact }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <svg viewBox="0 0 32 32" className="h-7 w-7 shrink-0" aria-hidden>
        <rect width="32" height="32" rx="7" fill={COLOR.surface} stroke={COLOR.line} />
        <path d="M10 11 16 22 22 11" stroke={COLOR.accent} strokeWidth="1.6" fill="none" opacity=".5" />
        <circle cx="10" cy="11" r="2.8" fill={COLOR.accent} />
        <circle cx="22" cy="11" r="2.8" fill={COLOR.series2} />
        <circle cx="16" cy="22" r="3.3" fill={COLOR.fg} />
      </svg>
      <div className={cx('leading-tight', compact && 'lg:hidden')}>
        <div className="text-[13px] font-semibold tracking-[0.16em] text-fg">CORROBORIX</div>
        <div className="mt-0.5 whitespace-nowrap text-[10px] leading-tight tracking-tight text-faint">Evidence-Driven Root Cause Analysis</div>
      </div>
    </div>
  );
}

const KEY = 'corroborix.sidebar';
function remembered() {
  try {
    return localStorage.getItem(KEY) === 'narrow';
  } catch {
    return false; // storage can be blocked
  }
}

export function Sidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { selectedId } = useSelection();
  const { pathname } = useLocation();
  const caseId = caseInPath(pathname);
  const [unfolded, setUnfolded] = useState(false);
  /** Icons only, on wide screens. The phone drawer always shows labels. */
  const [narrow, setNarrow] = useState(remembered);
  const toggle = () => {
    setNarrow(!narrow);
    try {
      localStorage.setItem(KEY, narrow ? 'wide' : 'narrow');
    } catch {
      /* the choice then lasts until the page is reloaded */
    }
  };
  const telemetry = useApi(() => api.getTelemetry(), 'sidebar-telemetry');
  const mock = DATA_MODE === 'mock';

  let telLabel = 'Checking…';
  let telState: HealthState = 'unknown';
  if (mock) {
    telLabel = 'Mock snapshot, not live';
  } else if (telemetry.error) {
    telLabel = (telemetry.error as Error & { kind?: string }).kind === 'network' ? 'Backend offline' : 'Not running';
    telState = telLabel === 'Backend offline' ? 'critical' : 'unknown';
  } else if (telemetry.data) {
    const live = telemetry.source === 'live';
    telLabel = live ? 'Prometheus live' : 'Last known samples';
    telState = live ? 'healthy' : 'degraded';
  }

  return (
    <>
      {open && <div className="fixed inset-0 z-30 bg-black/60 lg:hidden" onClick={onClose} aria-hidden />}
      <aside
        aria-label="Main navigation"
        className={cx(
          'fixed inset-y-0 left-0 z-40 flex w-60 flex-col border-r border-line bg-sidebar transition-[transform,width] duration-200 lg:static lg:translate-x-0',
          narrow && 'lg:w-[68px]',
          open ? 'translate-x-0' : '-translate-x-full',
        )}
      >
        <div className="flex h-16 shrink-0 items-center justify-between border-b border-line px-4">
          <Logo compact={narrow} />
          <button className="rounded p-1 text-muted hover:bg-raised lg:hidden" onClick={onClose} aria-label="Close navigation">
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4">
          {SECTIONS.map(({ key: sec, label, folded }) => {
            const shown = !folded || unfolded || navForPath(pathname).section === sec;
            return (
            <div key={sec} className="mb-4">
              {folded ? (
                <button type="button" aria-expanded={shown} onClick={() => setUnfolded(!unfolded)} className={cx('mb-1 flex w-full items-center gap-1 rounded px-2.5 py-1 text-left ui-label text-faint hover:text-muted', narrow && 'lg:hidden')}>{label}<ChevronRight className={cx('h-3 w-3 transition-transform', shown && 'rotate-90')} aria-hidden /></button>
              ) : <div className={cx('px-2.5 pb-1.5 ui-eyebrow', narrow && 'lg:hidden')}>{label}</div>}
              <ul className={cx('space-y-0.5', !shown && (narrow ? 'hidden lg:block' : 'hidden'))}>
                {NAV.filter((n) => n.section === sec).map((n) => {
                  const to = n.incidentScoped && selectedId ? `${n.path}/${selectedId}` : n.caseScoped && caseId ? `${n.path}/${caseId}` : n.path;
                  return (
                    <li key={n.path}>
                      <NavLink
                        to={to}
                        onClick={onClose}
                        title={narrow ? n.label : undefined}
                        className={({ isActive }) =>
                          cx(
                            'group relative flex h-[34px] items-center gap-2.5 rounded-md px-2.5 text-[13.5px] transition-colors',
                            narrow && 'lg:justify-center lg:px-0',
                            isActive ? 'bg-gradient-to-r from-accent/18 to-accent/4 font-medium text-fg' : 'text-muted hover:bg-raised/60 hover:text-fg',
                          )
                        }
                      >
                        {({ isActive }) => (
                          <>
                            {isActive && <span className="animate-fade-in absolute inset-y-1 left-0 w-[3px] rounded-r bg-accent" aria-hidden />}
                            <n.Icon className={cx('h-4 w-4 shrink-0 transition-transform duration-200 group-hover:scale-115', isActive ? 'text-accent' : 'text-faint group-hover:text-muted')} strokeWidth={1.75} />
                            <span className={cx('truncate', narrow && 'lg:sr-only')}>{n.label}</span>
                          </>
                        )}
                      </NavLink>
                    </li>
                  );
                })}
              </ul>
            </div>
            );
          })}
        </nav>

        <div className="border-t border-line p-2">
          <Link to="/" title={narrow ? 'Front page' : undefined} className={cx('flex h-8 items-center gap-2.5 rounded-md px-2.5 text-[13px] text-faint transition-colors hover:bg-raised hover:text-fg', narrow && 'lg:justify-center lg:px-0')}>
            <ArrowLeft className="h-4 w-4 shrink-0" aria-hidden /><span className={cx(narrow && 'lg:sr-only')}>Front page</span>
          </Link>
        </div>
        <div className="hidden border-t border-line p-2 lg:block">
          <button onClick={toggle} aria-expanded={!narrow} aria-label={narrow ? 'Widen navigation' : 'Collapse navigation'} title={narrow ? 'Widen navigation' : undefined} className={cx('flex h-8 w-full items-center gap-2.5 rounded-md px-2.5 text-[13px] text-faint transition-colors hover:bg-raised hover:text-fg', narrow && 'justify-center px-0')}>
            {narrow ? <PanelLeftOpen className="h-4 w-4" aria-hidden /> : <><PanelLeftClose className="h-4 w-4" aria-hidden /> Collapse</>}
          </button>
        </div>

        <Profile narrow={narrow} />
        <div className={cx('space-y-1.5 border-t border-line px-4 py-2.5 text-xs', narrow && 'lg:hidden')}>
          <div className="flex items-center justify-between gap-2">
            <span className="text-faint">Telemetry</span>
            <span className={cx('flex items-center gap-1.5', mock ? 'text-mock' : 'text-muted')}>
              {mock ? <span className="h-2 w-2 rounded-full border border-mock" aria-hidden /> : <HealthDot state={telState} />}
              {telLabel}
            </span>
          </div>
          <div className="flex items-center gap-1.5 text-faint">
            <ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden />
            Never changes the systems it reads
          </div>
        </div>
      </aside>
    </>
  );
}
