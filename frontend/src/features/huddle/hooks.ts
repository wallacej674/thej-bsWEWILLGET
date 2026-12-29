/** Guard workspace loads and safe create retries, and discover eligible teammates. */
import { useCallback, useEffect, useRef, useState } from "react";
import { workspaceApi, type ApiClient } from "../applications/api";
import type { CurrentUser } from "../applications/types";

export const message = (error: unknown) => error instanceof Error ? error.message : "The request failed. Please try again.";
export function useRequestId() {
  const previous = useRef<{ key: string; id: string } | null>(null);
  return (payload: unknown) => {
    const key = JSON.stringify(payload);
    if (previous.current?.key !== key) previous.current = { key, id: crypto.randomUUID() };
    return previous.current.id;
  };
}
export function useAlive() {
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  return alive;
}
/** A late response cannot replace a load for a different workspace or page. */
export function useLoad<T>(loader: () => Promise<T>) {
  const [state, setState] = useState<{ data: T | null; loading: boolean; error: string | null }>({ data: null, loading: true, error: null });
  const [revision, setRevision] = useState(0);
  const loaded = useRef<(() => Promise<T>) | null>(null);
  useEffect(() => {
    let current = true;
    // Refreshing keeps what is on screen; a different page or workspace never does.
    const refreshing = loaded.current === loader;
    loaded.current = loader;
    setState(previous => ({ data: refreshing ? previous.data : null, loading: true, error: null }));
    loader().then(data => { if (current) setState({ data, loading: false, error: null }); })
      .catch(error => { if (current) setState({ data: null, loading: false, error: message(error) }); });
    return () => { current = false; };
  }, [loader, revision]);
  return { ...state, reload: useCallback(() => setRevision(value => value + 1), []) };
}
export function useTeammates(client: ApiClient, workspaceId: string, userId: string) {
  return useLoad(useCallback(async () => {
    const members: CurrentUser[] = [];
    let page = 1;
    while (true) {
      const response = await workspaceApi.members(client, workspaceId, { page, pageSize: 100 });
      members.push(...response.items.map(item => item.user).filter(user => user.id !== userId));
      if (page >= response.pagination.total_pages) return members;
      page += 1;
    }
  }, [client, workspaceId, userId]));
}
