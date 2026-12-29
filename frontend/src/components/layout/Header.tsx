import { ChevronRight, Menu, RefreshCw } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';
import { AUTO_REFRESH_S, useRefresh } from '../../hooks/refresh';
import { API_BASE_URL, DATA_MODE } from '../../services/api';
import { fmtTime } from '../../utils/format';
import { BADGE, EnvBadge } from '../common/Badges';
import { BUTTON_CLS } from '../common/Card';
import { Tooltip } from '../common/InfoTip';
import { cx } from '../../utils/format';
import { navForPath } from './nav';
import { SearchPalette } from './SearchPalette';

export function Header({ onMenu }: { onMenu: () => void }) {
  const { pathname } = useLocation();
  const { refresh, lastUpdated } = useRefresh();
  const item = navForPath(pathname);
  const incidentId = item.incidentScoped || item.caseScoped ? pathname.split('/')[2] : undefined;
  const mock = DATA_MODE === 'mock';

  return (
    <header className="sticky top-0 z-20 flex h-16 shrink-0 items-center gap-3 border-b border-line bg-canvas/90 px-4 backdrop-blur-md lg:px-8">
      <button className="rounded p-1.5 text-muted hover:bg-raised lg:hidden" onClick={onMenu} aria-label="Open navigation">
        <Menu className="h-4 w-4" />
      </button>

      <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-[13.5px]">
        <Link to="/" className="hidden text-faint hover:text-muted sm:inline">
          Corroborix
        </Link>
        <ChevronRight className="hidden h-3.5 w-3.5 shrink-0 text-line-strong sm:inline" aria-hidden />
        <span className={incidentId ? 'truncate text-muted' : 'truncate text-fg'}>{item.label}</span>
        {incidentId && (
          <>
            <ChevronRight className="h-3.5 w-3.5 shrink-0 text-line-strong" aria-hidden />
            <span className="truncate font-mono text-[13px] text-fg">{incidentId}</span>
          </>
        )}
      </nav>

      <div className="ml-auto flex items-center gap-2">
        <SearchPalette />
        {lastUpdated && (
          <span className="mr-1 hidden whitespace-nowrap font-mono text-xs text-faint xl:inline">
            updated <span className="tabular text-muted">{fmtTime(lastUpdated, true)} UTC</span>
          </span>
        )}

        <Tooltip side="bottom" text={mock ? 'Mock mode: no backend is contacted. Set VITE_DATA_MODE=api to connect.' : `Requests go to ${API_BASE_URL || 'the server of this page'}. Data is requested again every ${AUTO_REFRESH_S} s.`}>
          <span className={cx(BADGE, mock ? 'text-mock ring-1 ring-inset ring-mock/35' : 'text-muted ring-1 ring-inset ring-line-strong')}>
            {mock ? 'Mock data' : 'API'}
          </span>
        </Tooltip>

        <span className="hidden sm:inline-flex">
          <Tooltip side="bottom" text="Corroborix only reads the systems it investigates. No control on any page changes them.">
            <EnvBadge>Read-only</EnvBadge>
          </Tooltip>
        </span>

        <button onClick={refresh} className={cx('inline-flex h-8 items-center gap-1.5 rounded-md px-2.5 text-[13px] transition-colors', BUTTON_CLS.ghost)} aria-label="Refresh data">
          <RefreshCw className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Refresh</span>
        </button>
      </div>
    </header>
  );
}
