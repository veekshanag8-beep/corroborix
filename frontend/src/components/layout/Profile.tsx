import { useState } from 'react';
import { createPortal } from 'react-dom';
import { LogIn, LogOut, UserRound, X } from 'lucide-react';
import { DATA_MODE } from '../../services/api';
import { review } from '../../services/api/review';
import { usePoll } from '../../hooks/usePoll';
import { useSession } from '../../hooks/session';
import { useToast } from '../../hooks/toast';
import { cx } from '../../utils/format';
import { SignIn } from '../cases/DecisionPanel';

const ROLE = { approver: 'Can decide cases', viewer: 'Can read cases' };

/** Who is using Corroborix. Reading needs no account; deciding does. */
export function Profile({ narrow }: { narrow: boolean }) {
  const { account, reload } = useSession();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  if (DATA_MODE === 'mock') return null;
  async function leave() {
    try {
      await review.signOut('');
      toast({ tone: 'ok', title: 'Signed out' });
    } catch (e) {
      toast({ tone: 'bad', title: 'Could not sign out', text: (e as Error).message });
    }
    await reload();
  }
  const initials = account?.name.split(/\s+/).map((w) => w[0]).join('').slice(0, 2).toUpperCase();
  return (
    <div className="border-t border-line p-3">
      <div className={cx('flex items-center gap-2.5', narrow && 'lg:justify-center')}>
        <button type="button" onClick={() => !account && setOpen(true)} title={narrow ? account?.name ?? 'Sign in' : undefined} aria-label={account ? account.name : 'Open sign-in'} className={cx('flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border text-xs font-semibold', account ? 'border-accent/50 bg-accent/12 text-accent-strong' : 'border-line-strong bg-raised text-faint')}>{initials ?? <UserRound className="h-4 w-4" aria-hidden />}</button>
        <div className={cx('min-w-0 flex-1', narrow && 'lg:hidden')}><p className="truncate text-[13px] font-medium">{account?.name ?? 'Guest'}</p><p className="truncate text-[11.5px] text-faint">{account ? ROLE[account.role] : 'Reading only'}</p></div>
        <button type="button" onClick={() => (account ? void leave() : setOpen(true))} aria-label={account ? 'Leave this account' : 'Sign in to decide'} title={account ? 'Sign out' : 'Sign in'} className={cx('rounded-md p-2 text-faint hover:bg-raised hover:text-accent', narrow && 'lg:hidden')}>{account ? <LogOut className="h-4 w-4" /> : <LogIn className="h-4 w-4" />}</button>
      </div>
      {open && !account && createPortal(<SignInDialog close={() => setOpen(false)} />, document.body)}
    </div>
  );
}

function SignInDialog({ close }: { close: () => void }) {
  const { reload } = useSession();
  const cases = usePoll(review.cases, 'token', 0);
  const [token, setToken] = useState('');
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4" onMouseDown={(e) => e.target === e.currentTarget && close()} onKeyDown={(e) => e.key === 'Escape' && close()}>
      <div role="dialog" aria-label="Sign in" className="w-full max-w-sm animate-fade-in rounded-xl border border-line-strong bg-surface p-5 shadow-2xl shadow-black">
        <div className="mb-3 flex items-center justify-between"><h2 className="ui-section-title">Sign in</h2><button type="button" onClick={close} aria-label="Close" className="text-faint hover:text-fg"><X className="h-4 w-4" /></button></div>
        <SignIn token={token} setToken={setToken} tokenRequired={!!cases.data?.token_required} onDone={() => { void reload(); close(); }} />
      </div>
    </div>
  );
}
