import { useState } from 'react';
import { Link } from 'react-router-dom';
import { FileText } from 'lucide-react';
import { DATA_MODE } from '../services/api';
import { review, type CaseState } from '../services/api/review';
import { usePoll } from '../hooks/usePoll';
import { StateBadge, VerdictBadge } from '../components/cases/bits';
import { ConfidenceBadge } from '../components/common/Badges';
import { Card, PageHeader } from '../components/common/Card';
import { EmptyState, ErrorState, LoadingState } from '../components/common/States';
import { sortCases } from '../utils/cases';
import { cx, fmtDateTime } from '../utils/format';

const TABS: [CaseState | '', string][] = [['', 'All'], ['PENDING', 'Undecided'], ['APPROVED', 'Approved'], ['REJECTED', 'Rejected'], ['SENT_BACK', 'Sent back']];

export function ReportsPage() {
  return DATA_MODE === 'mock' ? <EmptyState title="Reports need the backend" description="Mock mode has no case records." /> : <Reports />;
}

function Reports() {
  const cases = usePoll(review.cases, 'cases', 10);
  const [tab, setTab] = useState<CaseState | ''>('');
  const all = sortCases(cases.data?.cases ?? [], 'newest');
  const rows = all.filter((r) => !tab || r.state === tab);
  return (
    <>
      <PageHeader eyebrow="Reports and history" title="Investigation history" description="Every investigation with its written report and the decision a person made on it." />
      {cases.data && (
        <div role="group" aria-label="Decision" className="mb-3 flex flex-wrap gap-1.5">
          {TABS.map(([key, label]) => <button key={key} type="button" aria-pressed={tab === key} onClick={() => setTab(key)} className={cx('h-8 rounded-md px-3 text-[13px] ring-1 transition-colors', tab === key ? 'bg-accent/12 text-accent-strong ring-accent/40' : 'text-muted ring-line hover:text-fg hover:ring-line-strong')}>{label} <span className="font-mono text-xs opacity-70">{all.filter((r) => !key || r.state === key).length}</span></button>)}
        </div>
      )}
      <Card padded={false}>
        {cases.error ? <div className="p-4"><ErrorState error={cases.error} what="reports" /></div> : !cases.data ? <LoadingState label="Loading reports…" /> : !rows.length ? <EmptyState title={all.length ? 'No report with this decision' : 'No investigation yet'} /> : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[820px] text-left text-[13px]">
              <thead><tr className="border-b border-line ui-label text-faint">{['Investigated', 'Case', 'Verdict', 'Confidence', 'Decision', 'Report'].map((h) => <th key={h} className="px-4 py-2.5 font-medium">{h}</th>)}</tr></thead>
              <tbody className="divide-y divide-line/60">
                {rows.map((r) => (
                  <tr key={r.case_id} className="align-top transition-colors hover:bg-raised/40">
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-muted">{fmtDateTime(r.created_at)}</td>
                    <td className="px-4 py-3"><Link to={`/cases/${r.case_id}`} className="hover:text-accent">{r.component ?? r.name}</Link>{r.revision > 1 && <span className="block text-xs text-faint">revision {r.revision}</span>}</td>
                    <td className="px-4 py-3"><VerdictBadge value={r.verdict} /></td>
                    <td className="px-4 py-3"><ConfidenceBadge grade={r.verdict === 'CONFIRMED_INCIDENT' ? r.confidence : null} /></td>
                    <td className="px-4 py-3"><StateBadge value={r.state} />{r.reviewer && <span className="mt-1 block text-xs text-faint">{r.reviewer}, {fmtDateTime(r.decided_at)}</span>}</td>
                    <td className="px-4 py-3"><a href={review.reportUrl(r)} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 text-accent hover:underline"><FileText className="h-3.5 w-3.5" aria-hidden />Open report</a></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}
