/**
 * Design tokens for places that need colours in JavaScript (charts, React Flow,
 * inline SVG). Keep these in sync with the @theme block in src/index.css,
 * which is the source of truth for Tailwind classes.
 */
export const COLOR = {
  canvas: '#0B0B0C',
  sidebar: '#0F0F10',
  surface: '#151516',
  raised: '#1F1F20',
  line: '#2B2A29',
  lineStrong: '#46423B',

  fg: '#F6F2EA',
  muted: '#B4AFA6',
  faint: '#918B81',

  accent: '#DCAB4F',
  accentDeep: '#8A6424',
  series2: '#9AA1AA',
  series3: '#B98A3A',

  danger: '#EF5350',
  warn: '#F59E42',
  ok: '#5CC98B',
  info: '#A9B0B8',
  mock: '#9D8BC9',
} as const;

/** Chart chrome shared by every Recharts chart. */
export const CHART = {
  grid: COLOR.line,
  axis: COLOR.faint,
  axisLine: COLOR.line,
  cursor: COLOR.lineStrong,
  tickFont: 11,
  lineWidth: 2,
  fillOpacity: 0.2,
} as const;
