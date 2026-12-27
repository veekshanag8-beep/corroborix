import { useCallback, useEffect, useRef, useState } from 'react';

/** Load now, then again every `seconds` while the tab is visible. Old answers never replace newer ones. */
export function usePoll<T>(load: () => Promise<T>, key: string, seconds: number) {
  const [state, setState] = useState<{ key: string; data: T | null; error: Error | null }>({ key, data: null, error: null });
  const latest = useRef(load);
  latest.current = load;
  const turn = useRef(0);
  const reload = useCallback(async () => {
    const mine = ++turn.current;
    try {
      const data = await latest.current();
      if (mine === turn.current) setState({ key, data, error: null });
    } catch (e) {
      if (mine === turn.current) setState({ key, data: null, error: e as Error });
    }
  }, [key]);
  useEffect(() => {
    void reload();
    const timer = seconds > 0 ? setInterval(() => !document.hidden && void reload(), seconds * 1000) : undefined;
    return () => {
      turn.current++;
      clearInterval(timer);
    };
  }, [reload, seconds]);
  const current = state.key === key ? state : { data: null, error: null };
  return { data: current.data, error: current.error, reload };
}
