import { Activity, BellRing, Crosshair, FileText, LayoutDashboard, Microscope, ScrollText, Server, Settings, Siren, Waypoints } from 'lucide-react';

export interface NavItem {
  path: string;
  label: string;
  Icon: typeof Activity;
  incidentScoped?: boolean;
  section: 'monitor' | 'cases' | 'analyse' | 'system';
}

export const SECTIONS: { key: NavItem['section']; label: string }[] = [
  { key: 'monitor', label: 'Monitor' },
  { key: 'cases', label: 'Incidents' },
  { key: 'analyse', label: 'Demo service analysis' },
  { key: 'system', label: 'System' },
];

export const NAV: NavItem[] = [
  { path: '/overview', label: 'Overview', Icon: LayoutDashboard, section: 'monitor' },
  { path: '/monitoring', label: 'Metrics', Icon: Activity, section: 'monitor' },
  { path: '/services', label: 'Service health', Icon: Server, section: 'monitor' },
  { path: '/cases', label: 'Incident cases', Icon: Siren, section: 'cases' },
  { path: '/reports', label: 'Reports and history', Icon: FileText, section: 'cases' },
  { path: '/incidents', label: 'Detected incidents', Icon: BellRing, section: 'analyse' },
  { path: '/investigation', label: 'Investigation', Icon: Microscope, section: 'analyse', incidentScoped: true },
  { path: '/diagnosis', label: 'Root cause analysis', Icon: Crosshair, section: 'analyse', incidentScoped: true },
  { path: '/integrity', label: 'Evidence integrity', Icon: Waypoints, section: 'analyse', incidentScoped: true },
  { path: '/audit', label: 'Audit trail', Icon: ScrollText, section: 'system' },
  { path: '/settings', label: 'Settings', Icon: Settings, section: 'system' },
];

export function navForPath(pathname: string): NavItem {
  return NAV.find((n) => pathname.startsWith(n.path)) ?? NAV[0];
}
