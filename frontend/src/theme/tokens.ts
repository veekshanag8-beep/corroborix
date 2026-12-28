/**
 * Design tokens for places that need colours in JavaScript (charts, React Flow,
 * inline SVG). Keep these in sync with the @theme block in src/index.css,
 * which is the source of truth for Tailwind classes.
 */
export const COLOR = {
  canvas: '#090908',
  sidebar: '#0D0C0B',
  surface: '#131211',
  raised: '#1E1C19',
  line: '#2A2723',
  lineStrong: '#453F35',

  fg: '#F6F2EA',
  muted: '#B0A99C',
  faint: '#8C8578',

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
