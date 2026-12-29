import { createContext, useContext, type ReactNode } from 'react';
import { DATA_MODE } from '../services/api/client';
import { review, type Account } from '../services/api/review';
import { usePoll } from './usePoll';

interface Session { account: Account | null; loaded: boolean; error: Error | null; reload: () => Promise<void> }
const Ctx = createContext<Session>({ account: null, loaded: false, error: null, reload: async () => undefined });

/** One sign-in shared by the sidebar, the decision panel and the audit page. */
export function SessionProvider({ children }: { children: ReactNode }) {
  const state = usePoll(() => (DATA_MODE === 'mock' ? Promise.resolve({ account: null }) : review.session()), 'session', 0);
  return <Ctx.Provider value={{ account: state.data?.account ?? null, loaded: !!state.data, error: state.error, reload: state.reload }}>{children}</Ctx.Provider>;
}
export const useSession = () => useContext(Ctx);
