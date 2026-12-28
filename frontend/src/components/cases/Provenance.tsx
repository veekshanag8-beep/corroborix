import type { Finding, Package } from '../../services/api/review';
import { COLOR } from '../../theme/tokens';
import type { Independence } from '../../types/corroborix';
import { originsOf, retrievalMethod, type Origin } from '../../utils/investigation';
import { cx } from '../../utils/format';
import { INDEPENDENCE_META, IndependenceBadge } from '../common/Badges';

const LINE: Record<Independence, { dash?: string; width: number }> = { VERIFIED_INDEPENDENT: { width: 3 }, DECLARED_INDEPENDENT: { dash: '7 4', width: 2 }, DEPENDENT: { width: 2 }, UNKNOWN: { dash: '2 5', width: 2 } };
const cut = (s: string, n: number) => (s.length > n ? `${s.slice(0, n - 1)}…` : s);
const ROW = 58;

/** Many records, fewer witnesses, one conclusion. The line style says how separate each witness is. */
export function ProvenanceMap({ origins, target }: { origins: Origin[]; target: string }) {
  const height = Math.max(origins.length * ROW, 84);
  const mid = height / 2;
  const y = (i: number) => mid + (i - (origins.length - 1) / 2) * ROW;
  const label = origins.map((o) => `${o.records.length} records from ${o.name}, ${INDEPENDENCE_META[o.state].label.toLowerCase()}`).join('; ');
  return (
    <div className="overflow-x-auto">
      <svg viewBox={`0 0 640 ${height}`} className="block w-full min-w-[480px]" role="img" aria-label={`Evidence behind ${target}: ${label}`}>
        {origins.map((o, i) => {
          const { color } = INDEPENDENCE_META[o.state];
          const dots = Math.min(o.records.length, 7);
          return (
            <g key={o.name}>
              {Array.from({ length: dots }, (_, d) => {
                const dy = y(i) + (d - (dots - 1) / 2) * 7;
                return <g key={d}><path d={`M58 ${dy} C110 ${dy} 120 ${y(i)} 172 ${y(i)}`} fill="none" stroke={COLOR.lineStrong} /><circle cx="54" cy={dy} r="2.8" fill={COLOR.muted} /></g>;
              })}
              <text x="38" y={y(i) + 4} textAnchor="end" fill={COLOR.muted} fontSize="13" fontFamily="var(--font-mono)">{o.records.length}</text>
              <path d={`M182 ${y(i)} H330 C400 ${y(i)} 410 ${mid} 478 ${mid}`} fill="none" stroke={color} strokeWidth={LINE[o.state].width} strokeDasharray={LINE[o.state].dash} opacity={o.key ? 1 : 0.55} />
              <circle cx="178" cy={y(i)} r="6" fill={COLOR.surface} stroke={color} strokeWidth="2.5" />
              <rect x="194" y={y(i) - 20} width={cut(o.name, 22).length * 7.3 + 6} height="16" fill={COLOR.surface} />
              <text x="196" y={y(i) - 8} fill={COLOR.fg} fontSize="12.5">{cut(o.name, 22)}</text>
            </g>
          );
        })}
        <rect x="480" y={mid - 26} width="156" height="52" rx="6" fill={COLOR.raised} stroke={COLOR.accent} />
        <text x="558" y={mid - 5} textAnchor="middle" fill={COLOR.faint} fontSize="11">explanation of</text>
        <text x="558" y={mid + 13} textAnchor="middle" fill={COLOR.fg} fontSize="13.5" fontWeight="600">{cut(target, 20)}</text>
      </svg>
    </div>
  );
}

const MEANING: [Independence, string][] = [
  ['VERIFIED_INDEPENDENT', 'A check proved that the witnesses are separate. Corroborix has no such verifier yet, so it never claims this.'],
  ['DECLARED_INDEPENDENT', 'The evidence says they are separate. Nobody checked. This is weaker than verified.'],
  ['DEPENDENT', 'Records share an origin. However many there are, they count once.'],
  ['UNKNOWN', 'The origin was not established. It is never treated as independent.'],
];
export function IndependenceLegend({ counts }: { counts: Partial<Record<Independence, number>> }) {
  return (
    <dl className="grid gap-px overflow-hidden rounded-md border border-line bg-line sm:grid-cols-2">
      {MEANING.map(([state, text]) => (
        <div key={state} className={cx('bg-surface p-3', !counts[state] && 'text-faint')}>
          <dt className="flex items-center gap-2"><IndependenceBadge value={state} /><span className="ml-auto font-mono text-[13px]">{counts[state] ?? 0}</span></dt>
          <dd className="mt-1.5 text-xs leading-relaxed text-muted">{text}</dd>
        </div>
      ))}
    </dl>
  );
}

/** The witnesses behind the leading explanation, how separate they are, and why. */
export function EvidenceIntegrity({ pkg, finding, detail }: { pkg: Package; finding?: Finding; detail?: boolean }) {
  const all = originsOf(pkg, finding);
  const keys = all.filter((o) => o.key);
  const shown = keys.length ? keys : all;
  const listed = detail ? all : shown;
  const counts = shown.reduce<Partial<Record<Independence, number>>>((n, o) => ({ ...n, [o.state]: (n[o.state] ?? 0) + 1 }), {});
  const records = shown.reduce((n, o) => n + o.records.length, 0);
  if (!all.length) return <p className="text-[13px] text-muted">This case holds no evidence records.</p>;
  return (
    <div className="space-y-4">
      <p className="text-[15px] leading-relaxed">
        {records} record{records === 1 ? '' : 's'} from <strong className="font-semibold">{shown.length} origin{shown.length === 1 ? '' : 's'}</strong>.{' '}
        <span className="text-muted">{keys.length === 1 ? 'That is one witness, not several confirmations.' : counts.DECLARED_INDEPENDENT ? 'Separate by declaration only. None is verified.' : 'None is verified as independent.'}</span>
      </p>
      <ProvenanceMap origins={shown.slice(0, 6)} target={finding?.component ?? pkg.input.name} />
      <IndependenceLegend counts={counts} />
      <div className="overflow-x-auto">
        <table className="w-full min-w-[540px] text-left text-[13px]">
          <thead className="text-xs text-faint"><tr>{['Origin', 'Independence', 'Emitter and lineage', 'Retrieved by'].map((h) => <th key={h} className="pb-2 pr-4 font-normal">{h}</th>)}</tr></thead>
          <tbody className="divide-y divide-line">
            {listed.map((o) => (
              <tr key={o.name} className="align-top">
                <td className="py-2 pr-4"><span className="break-words">{o.name}</span><span className="block text-xs text-faint">{o.records.length} record{o.records.length === 1 ? '' : 's'}{keys.length > 0 && !o.key && ', not decisive'}</span></td>
                <td className="py-2 pr-4"><IndependenceBadge value={o.state} /><span className="mt-1 block max-w-[34ch] text-xs leading-relaxed text-muted">{o.why}</span></td>
                <td className="py-2 pr-4 text-xs text-muted">{o.emitters.join(', ') || 'emitter not recorded'}<span className="mt-1 block text-faint">{o.lineages.join(', ') || 'lineage not recorded'}</span></td>
                <td className="py-2 text-xs text-muted">{retrievalMethod(pkg)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
