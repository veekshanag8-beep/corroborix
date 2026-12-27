import { useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Radio, Upload } from 'lucide-react';
import { DATA_MODE } from '../services/api';
import { review, type Package } from '../services/api/review';
import { usePoll } from '../hooks/usePoll';
import { Button, Card, CONTROL_CLS, PageHeader } from '../components/common/Card';
import { EmptyState, ErrorState, LoadingState } from '../components/common/States';
import { ConfidenceBadge, HealthDot } from '../components/common/Badges';
import { ModeBadge, StateBadge, VerdictBadge } from '../components/cases/bits';
import { fmtDateTime } from '../utils/format';

export function CasesPage() {
  if (DATA_MODE === 'mock') return <EmptyState title="Cases need the backend" description="Mock mode has no case records. Start Corroborix with python start.py." />;
  return <Cases />;
}

function Cases() {
  const navigate = useNavigate();
  const file = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [token, setToken] = useState('');
  const cases = usePoll(review.cases, 'cases', 2);
  const live = usePoll(review.live, 'live', 2);

  async function start(label: string, work: () => Promise<Package>) {
    setBusy(label);
    setError('');
    try {
      navigate(`/cases/${(await work()).case_id}`);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy('');
      if (file.current) file.current.value = '';
    }
  }

  const failing = live.data?.failing ?? {};
  const silent = live.data?.silent ?? [];
  const slow = live.data?.slow ?? {};
  const rows = cases.data?.cases ?? [];
  return (
    <>
      <PageHeader
        title="Cases"
        description="Each case is one investigation, waiting for or holding a human decision."
        actions={
          <>
            {cases.data?.token_required && <input type="password" aria-label="Review token" placeholder="Review token" className={CONTROL_CLS} value={token} onChange={(e) => setToken(e.target.value)} />}
            <input ref={file} type="file" accept=".zip,.json" className="sr-only" aria-label="Incident file" tabIndex={-1} onChange={(e) => e.target.files?.[0] && void start('upload', () => review.upload(e.target.files![0], token))} />
            <Button variant="primary" icon={<Upload className="h-3.5 w-3.5" />} disabled={!!busy} onClick={() => file.current?.click()}>{busy === 'upload' ? 'Investigating…' : 'Investigate a ZIP or JSON file'}</Button>
          </>
        }
      />
      {error && <p role="alert" className="mb-4 rounded-md border border-danger/25 bg-danger/5 p-3 text-sm text-danger">{error}</p>}

      {live.data?.configured && (
        <Card className="mb-6" title={<><Radio className="h-4 w-4 text-ok" aria-hidden /> Live: {live.data.platform}</>} actions={<Button disabled={!!busy} onClick={() => void start('live', () => review.investigateLive(token))}>{busy === 'live' ? 'Investigating…' : 'Investigate now'}</Button>}>
          <ul className="flex flex-wrap gap-x-6 gap-y-2 text-[13px]">
            {live.data.services?.map((name) => {
              const bad = failing[name] || silent.includes(name);
              return (
                <li key={name} className="flex items-center gap-2">
                  <HealthDot state={bad ? 'critical' : slow[name] ? 'degraded' : 'healthy'} />
                  <span>{name}</span>
                  {bad ? <span className="text-xs text-danger">{silent.includes(name) ? 'no answer' : `${failing[name]} failed run${failing[name] === 1 ? '' : 's'}`}</span> : slow[name] ? <span className="text-xs text-warn">{slow[name]}</span> : null}
                </li>
              );
            })}
          </ul>
          <p className="mt-3 text-xs text-faint">{live.data.error ? `The last check failed: ${live.data.error}.` : `Checked with GET requests, ${live.data.checked_at ? fmtDateTime(live.data.checked_at) : 'not yet'}. A case opens by itself after repeated failures or a lasting slowdown.`}</p>
        </Card>
      )}

      <Card padded={false} title="All cases">
        {cases.error ? (
          <div className="p-4"><ErrorState error={cases.error} what="cases" /></div>
        ) : !cases.data ? (
          <LoadingState label="Loading cases…" />
        ) : !rows.length ? (
          <EmptyState title="No cases yet" description="Upload an incident file, or break something on the live platform." />
        ) : (
          <ul className="divide-y divide-line">
            {rows.map((c) => (
              <li key={c.case_id}>
                <Link to={`/cases/${c.case_id}`} className="block px-4 py-3 hover:bg-raised/50">
                  <div className="flex flex-wrap items-center gap-2">
                    <VerdictBadge value={c.verdict} />
                    {c.verdict === 'CONFIRMED_INCIDENT' && c.confidence && <ConfidenceBadge grade={c.confidence} />}
                    <span className="text-sm font-medium">{c.component ?? c.name}</span>
                    {c.severity && <span className="font-mono text-xs text-muted">{c.severity}</span>}
                    <span className="ml-auto flex items-center gap-2"><ModeBadge mode={c.mode} /><StateBadge value={c.state} /></span>
                  </div>
                  <p className="mt-1.5 line-clamp-2 max-w-[100ch] text-[13px] leading-relaxed text-muted">{c.summary}</p>
                  <p className="mt-1 font-mono text-[11px] text-faint">{fmtDateTime(c.created_at)}{c.revision > 1 ? `, revision ${c.revision}` : ''}</p>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}
