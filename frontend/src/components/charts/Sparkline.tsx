import { COLOR } from '../../theme/tokens';

/** The shape of a series beside its number. The full chart is on the metrics page. */
export function Sparkline({ values, label }: { values: number[]; label: string }) {
  if (values.length < 2) return null;
  const low = Math.min(...values);
  const range = Math.max(...values) - low || 1;
  const at = (v: number, i: number) => `${((i / (values.length - 1)) * 100).toFixed(2)},${(22 - ((v - low) / range) * 20).toFixed(2)}`;
  return (
    <svg viewBox="0 0 100 24" preserveAspectRatio="none" className="h-6 w-full" role="img" aria-label={label}>
      <polygon points={`0,24 ${values.map(at).join(' ')} 100,24`} fill={COLOR.accent} fillOpacity="0.12" />
      <polyline points={values.map(at).join(' ')} fill="none" stroke={COLOR.accent} strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}
