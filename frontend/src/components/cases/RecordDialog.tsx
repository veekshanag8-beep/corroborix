import { useEffect } from 'react';
import type { Package } from '../../services/api/review';
import { fmtDateTime } from '../../utils/format';

/** The stored record behind a citation. */
export function RecordDialog({ pkg, id, close }: { pkg: Package; id: string; close: () => void }) {
  const item = pkg.evidence.find((e) => e.id === id);
  useEffect(() => {
    const key = (e: KeyboardEvent) => e.key === 'Escape' && close();
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, [close]);
  return (
    <div role="dialog" aria-label="Evidence record" className="fixed inset-x-4 bottom-4 z-20 mx-auto max-w-2xl animate-fade-in rounded-lg border border-accent/40 bg-raised p-4 shadow-2xl shadow-black">
      <div className="flex items-start justify-between gap-3"><h2 className="break-all font-mono text-[13px] text-info">{id}</h2><button type="button" autoFocus onClick={close} className="text-[13px] text-muted hover:text-fg">Close</button></div>
      {item ? (
        <>
          <p className="mt-2 max-h-48 overflow-y-auto whitespace-pre-wrap break-words font-mono text-xs leading-relaxed">{item.text}</p>
          <p className="mt-3 text-xs text-muted">{[item.kind, item.component, item.at && fmtDateTime(item.at), `recorded by ${item.origin}`, `${item.reliability.toLowerCase()} reliability`, item.trace_id && `trace ${item.trace_id}, span ${item.span_id}`].filter(Boolean).join(', ')}</p>
          <p className="mt-1 break-all font-mono text-[11px] text-faint">Source SHA-256 {item.source_sha256}</p>
        </>
      ) : <p className="mt-2 text-sm text-muted">This record is not in the package.</p>}
    </div>
  );
}
