/** Keep the shared conversation current by polling while the page is visible. */
import { useCallback, useEffect, useRef, useState } from "react";
import type { ApiClient } from "../applications/api";
import { chatApi } from "./api";
import { type Conversation, isUnread, withLatest, withOlder } from "./chatModel";
import { message as errorText, useAlive } from "./hooks";

const CHAT_POLL_MS = 5_000;
const UNREAD_POLL_MS = 30_000;

/** Run now, on an interval while visible, and again on returning to the page. */
function usePolling(run: () => void, interval: number, enabled = true) {
  useEffect(() => {
    if (!enabled) return;
    const tick = () => { if (document.visibilityState === "visible") run(); };
    run();
    const timer = window.setInterval(tick, interval);
    document.addEventListener("visibilitychange", tick);
    return () => { window.clearInterval(timer); document.removeEventListener("visibilitychange", tick); };
  }, [run, interval, enabled]);
}

/** Callers key this by workspace and user, so one instance has one conversation. */
export function useChat(client: ApiClient, workspaceId: string) {
  const [conversation, setConversation] = useState<Conversation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loadingOlder, setLoadingOlder] = useState(false);
  const alive = useAlive();
  // A poll that began before a newer poll, a send or a deletion is out of date.
  const latest = useRef(0);

  const refresh = useCallback(async () => {
    const turn = ++latest.current;
    try {
      const page = await chatApi.list(client, workspaceId);
      if (!alive.current || turn !== latest.current) return;
      setConversation(current => withLatest(current, page));
      setError(null);
    } catch (caught) {
      if (alive.current && turn === latest.current) setError(errorText(caught));
    }
  }, [client, workspaceId, alive]);
  usePolling(refresh, CHAT_POLL_MS);

  const loadOlder = async () => {
    const oldest = conversation?.messages[0];
    if (!oldest || loadingOlder) return;
    setLoadingOlder(true);
    try {
      const page = await chatApi.list(client, workspaceId, oldest.id);
      // A poll may have restarted the conversation; these messages would leave a gap.
      if (alive.current) setConversation(current => current?.messages[0]?.id === oldest.id ? withOlder(current, page) : current);
    } finally {
      if (alive.current) setLoadingOlder(false);
    }
  };

  const send = async (input: { request_id: string; text: string }) => {
    const sent = await chatApi.send(client, workspaceId, input);
    latest.current += 1;
    if (!alive.current) return;
    setConversation(current => current && !current.messages.some(item => item.id === sent.id)
      ? { ...current, messages: [...current.messages, sent] } : current);
    void refresh();
  };

  const remove = async (id: string) => {
    await chatApi.remove(client, workspaceId, id);
    latest.current += 1;
    if (!alive.current) return;
    setConversation(current => current && { ...current, messages: current.messages.filter(item => item.id !== id) });
    void refresh();
  };

  return { conversation, error, loadingOlder, refresh, loadOlder, send, remove };
}

/** Whether someone else has written since this member last had the chat open here. */
export function useUnreadChat(client: ApiClient, workspaceId: string, userId: string, chatOpen: boolean) {
  const [unread, setUnread] = useState(false);
  const alive = useAlive();
  const check = useCallback(async () => {
    try {
      const page = await chatApi.list(client, workspaceId, undefined, 1);
      if (alive.current) setUnread(isUnread(workspaceId, userId, page.items[0]));
    } catch { /* The dot is a hint; opening the chat reports any real problem. */ }
  }, [client, workspaceId, userId, alive]);
  usePolling(check, UNREAD_POLL_MS, !chatOpen);
  // Opening the chat reads it, so leaving must not show the earlier answer.
  useEffect(() => { if (chatOpen) setUnread(false); }, [chatOpen]);
  return unread && !chatOpen;
}
