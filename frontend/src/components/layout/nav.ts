import { Activity, BellRing, ChartGantt, Crosshair, Fingerprint, FolderSearch, GitCompareArrows, LayoutDashboard, Microscope, ScrollText, Server, Settings, ShieldHalf, Siren, Waypoints } from 'lucide-react';

export interface NavItem {
  path: string;
  label: string;
  Icon: typeof Activity;
  /** Opens for one incident of the reference service. */
  incidentScoped?: boolean;
  /** Opens for one case, and keeps the case that is already open. */
  caseScoped?: boolean;
  section: 'respond' | 'examine' | 'platform' | 'reference';
}

export const SECTIONS: { key: NavItem['section']; label: string; folded?: boolean }[] = [
  { key: 'respond', label: 'Respond' },
  { key: 'examine', label: 'Examine a case' },
  { key: 'platform', label: 'Platform' },
  { key: 'reference', label: 'Reference service', folded: true },
];

export const NAV: NavItem[] = [
  { path: '/overview', label: 'Overview', Icon: LayoutDashboard, section: 'respond' },
  { path: '/cases', label: 'Incidents', Icon: Siren, section: 'respond' },
  { path: '/reports', label: 'Investigations', Icon: FolderSearch, section: 'respond' },
  { path: '/evidence', label: 'Evidence Explorer', Icon: Fingerprint, section: 'examine', caseScoped: true },
  { path: '/hypotheses', label: 'Hypotheses', Icon: GitCompareArrows, section: 'examine', caseScoped: true },
  { path: '/timeline', label: 'Timeline', Icon: ChartGantt, section: 'examine', caseScoped: true },
  { path: '/robustness', label: 'Diagnosis Robustness', Icon: ShieldHalf, section: 'examine', caseScoped: true },
  { path: '/services', label: 'Service health', Icon: Server, section: 'platform' },
  { path: '/monitoring', label: 'Metrics', Icon: Activity, section: 'platform' },
  { path: '/audit', label: 'Audit & Integrity', Icon: ScrollText, section: 'platform' },
  { path: '/settings', label: 'Settings', Icon: Settings, section: 'platform' },
  { path: '/incidents', label: 'Detected incidents', Icon: BellRing, section: 'reference' },
  { path: '/investigation', label: 'Investigation', Icon: Microscope, section: 'reference', incidentScoped: true },
  { path: '/diagnosis', label: 'Root cause analysis', Icon: Crosshair, section: 'reference', incidentScoped: true },
  { path: '/integrity', label: 'Evidence integrity', Icon: Waypoints, section: 'reference', incidentScoped: true },
];

export function navForPath(pathname: string): NavItem {
  return NAV.find((n) => pathname.startsWith(n.path)) ?? NAV[0];
}

/** The case in the address, so moving between the case pages keeps it. */
export const caseInPath = (pathname: string) => /^\/(?:cases|evidence|hypotheses|timeline|robustness)\/([^/]+)/.exec(pathname)?.[1] ?? null;
