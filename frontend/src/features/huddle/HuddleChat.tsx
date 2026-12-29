/** The workspace's general chat: one conversation every current member can read. */
import { Fragment, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { ArrowDown, SendHorizontal, Trash2 } from "lucide-react";
import { EASE_OUT, PANEL } from "../dashboard/dashboardStyles";
import { clockTime, dayLabel, layoutMessages, markSeen } from "./chatModel";
import { BUTTON, LoadNotice, PRIMARY } from "./common";
import { message as errorText, useAlive, useRequestId } from "./hooks";
import { Avatar } from "./huddleParts";
import { reviewAuthor, reviewTime } from "./reviewModel";
import type { ShareProps } from "./SharePostingDialog";
import type { ChatMessage } from "./types";
import { useChat } from "./useChat";

const NEAR_BOTTOM = 80;

/** Make pasted job links clickable. Only http(s) text ever becomes a link. */
function MessageText({ text }: { text: string }) {
  return text.split(/(https?:\/\/[^\s<>"]+[^\s<>".,;:!?)\]'])/g).map((part, index) =>
    index % 2 === 1
      ? <a key={index} href={part} target="_blank" rel="noopener noreferrer" className="font-medium text-primary underline underline-offset-2 [overflow-wrap:anywhere]">{part}</a>
      : <Fragment key={index}>{part}</Fragment>);
}

function Message({ item, mine, continues, busy, onDelete }: {
  item: ChatMessage; mine: boolean; continues: boolean; busy: boolean; onDelete(): void;
}) {
  const name = reviewAuthor(item.author_name);
  return (
    <motion.li
      initial={{ opacity: 0, y: 12, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, scale: 0.94 }}
      transition={{ duration: 0.28, ease: EASE_OUT }}
      className={`group flex gap-2.5 ${mine ? "flex-row-reverse" : ""} ${continues ? "mt-0.5" : "mt-2.5"}`}
    >
      {!mine && <span className="w-7 flex-none">{!continues && <Avatar id={item.user_id} name={name} size={28} />}</span>}
      <div className={`flex min-w-0 max-w-[82%] flex-col sm:max-w-[min(70%,720px)] ${mine ? "items-end" : "items-start"}`}>
        {!continues && (
          <p className="mb-0.5 px-1 text-xs text-muted-foreground">
            <span className="font-semibold text-foreground">{mine ? "You" : name}</span>
            {" · "}
            <time dateTime={item.created_at} title={reviewTime(item.created_at)}>{clockTime(item.created_at)}</time>
          </p>
        )}
        <div className={`flex max-w-full items-center gap-1 ${mine ? "flex-row-reverse" : ""}`}>
          <p
            title={reviewTime(item.created_at)}
            className={`min-w-0 whitespace-pre-wrap break-words rounded-2xl px-3 py-1.5 text-sm leading-snug text-foreground ${
              mine ? "rounded-tr-md bg-primary/15" : "rounded-tl-md bg-secondary"
            }`}
          >
            <MessageText text={item.text} />
          </p>
          {item.can_delete && (
            <button
              type="button"
              disabled={busy}
              onClick={onDelete}
              aria-label={mine ? "Delete your message" : `Delete message by ${name}`}
              // Touch screens have no hover, so the button stays visible there.
              className="flex-none rounded-md p-1.5 text-muted-foreground transition-opacity hover:text-destructive focus-visible:opacity-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 disabled:opacity-50 [@media(hover:hover)]:opacity-0 [@media(hover:hover)]:group-hover:opacity-100 [@media(hover:hover)]:focus-visible:opacity-100"
            >
              <Trash2 size={14} />
            </button>
          )}
        </div>
      </div>
    </motion.li>
  );
}

export function HuddleChat({ client, workspaceId, userId, workspaceName = "your huddle" }: ShareProps) {
  const chat = useChat(client, workspaceId);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const [behind, setBehind] = useState(false);
  const alive = useAlive();
  const requestId = useRequestId();
  const sentCount = useRef(0);
  const inputId = useId();
  const input = useRef<HTMLTextAreaElement>(null);
  const scroller = useRef<HTMLDivElement>(null);
  // Follow the conversation only while the reader is at its end.
  const atBottom = useRef(true);
  const edges = useRef<{ first?: string; last?: string; height: number }>({ height: 0 });
  const messages = chat.conversation?.messages;
  const newest = messages?.[messages.length - 1];

  const toBottom = () => {
    const node = scroller.current;
    if (node) node.scrollTop = node.scrollHeight;
    atBottom.current = true;
    setBehind(false);
  };

  useLayoutEffect(() => {
    const node = scroller.current;
    if (!node || !messages) return;
    const before = edges.current;
    const first = messages[0]?.id;
    const last = messages[messages.length - 1]?.id;
    if (atBottom.current) node.scrollTop = node.scrollHeight;
    else if (last !== before.last && messages.some(item => item.id === before.last)) setBehind(true);
    // Older messages were added above, so keep the reader's place.
    else if (first !== before.first && last === before.last) node.scrollTop += node.scrollHeight - before.height;
    edges.current = { first, last, height: node.scrollHeight };
  }, [messages]);

  // A phone keyboard or a growing message shrinks the list; keep its end in view.
  useEffect(() => {
    const node = scroller.current;
    if (!node || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(() => { if (atBottom.current) node.scrollTop = node.scrollHeight; });
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (newest) markSeen(workspaceId, userId, newest);
  }, [newest, workspaceId, userId]);

  // Grow with the message up to the CSS limit, then scroll.
  useLayoutEffect(() => {
    const node = input.current;
    if (!node) return;
    node.style.height = "auto";
    node.style.height = `${node.scrollHeight + 2}px`;
  }, [text]);

  const attempt = async (work: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    setFailure(null);
    try { await work(); }
    catch (caught) { if (alive.current) setFailure(errorText(caught)); }
    finally { if (alive.current) setBusy(false); }
  };

  const send = () => {
    const words = text.trim();
    if (!words) return;
    void attempt(async () => {
      atBottom.current = true;
      await chat.send({ text: words, request_id: requestId({ words, sequence: sentCount.current }) });
      sentCount.current += 1;
      if (!alive.current) return;
      setText("");
      setBehind(false);
      input.current?.focus();
    });
  };

  return (
    <section
      aria-label="Chat"
      className={`${PANEL} flex h-[max(420px,calc(100dvh-304px))] flex-col sm:h-[max(480px,calc(100dvh-255px))] overflow-hidden`}
    >
      <header className="flex flex-none flex-wrap items-baseline gap-x-3 border-b border-border px-4 py-2 sm:px-5">
        <h2 className="font-display text-sm font-semibold">General chat</h2>
        <p className="text-xs text-muted-foreground">
          Everyone in {workspaceName} can read this, including people who join later.
        </p>
      </header>

      <div className="relative min-h-0 flex-1">
        <div
          ref={scroller}
          tabIndex={0}
          role="log"
          aria-label="Messages"
          className="h-full overflow-y-auto px-4 pb-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-primary/50 sm:px-5"
          onScroll={event => {
            const node = event.currentTarget;
            atBottom.current = node.scrollHeight - node.scrollTop - node.clientHeight < NEAR_BOTTOM;
            if (atBottom.current) setBehind(false);
          }}
        >
          {!messages && <LoadNotice loading={!chat.error} error={chat.error} retry={() => void chat.refresh()} />}
          {chat.conversation?.hasMore && (
            <div className="pt-4 text-center">
              <button type="button" className={BUTTON} disabled={chat.loadingOlder} onClick={() => void attempt(chat.loadOlder)}>
                {chat.loadingOlder ? "Loading…" : "Show earlier messages"}
              </button>
            </div>
          )}
          {messages?.length === 0 && (
            <div className="flex h-full flex-col items-center justify-center text-center">
              <p className="font-display text-base font-semibold">Start the conversation</p>
              <p className="mt-1 max-w-sm text-sm text-muted-foreground">
                Share a win, ask how an interview went, or post a job link someone might like.
              </p>
            </div>
          )}
          {messages && messages.length > 0 && (
            <ol>
              {/* What is already there when the chat opens does not animate in. */}
              <AnimatePresence initial={false}>
                {layoutMessages(messages).flatMap(({ message, startsDay, continues }) => [
                  startsDay && (
                    <li key={`day-${message.id}`} className="mt-3 flex items-center gap-3 text-xs text-muted-foreground">
                      <span aria-hidden="true" className="h-px flex-1 bg-border" />
                      {dayLabel(message.created_at)}
                      <span aria-hidden="true" className="h-px flex-1 bg-border" />
                    </li>
                  ),
                  <Message
                    key={message.id}
                    item={message}
                    mine={message.user_id === userId}
                    continues={continues}
                    busy={busy}
                    onDelete={() => {
                      if (window.confirm("Delete this message for everyone? This cannot be undone.")) void attempt(() => chat.remove(message.id));
                    }}
                  />,
                ])}
              </AnimatePresence>
            </ol>
          )}
        </div>
        <AnimatePresence>
          {behind && (
            <motion.button
              type="button"
              onClick={toBottom}
              initial={{ opacity: 0, y: 10, x: "-50%" }}
              animate={{ opacity: 1, y: 0, x: "-50%" }}
              exit={{ opacity: 0, y: 10, x: "-50%" }}
              className={`${PRIMARY} absolute bottom-3 left-1/2 rounded-full shadow-lg`}
            >
              <ArrowDown size={14} /> New messages
            </motion.button>
          )}
        </AnimatePresence>
      </div>

      <form
        className="flex-none border-t border-border px-3 py-2 sm:px-4"
        onSubmit={event => { event.preventDefault(); send(); }}
      >
        {failure && <p role="alert" className="mb-2 text-sm text-destructive">{failure}</p>}
        {messages && chat.error && !failure && (
          <p role="status" className="mb-2 text-xs text-muted-foreground">New messages aren’t loading right now. Still trying…</p>
        )}
        <div className="flex items-end gap-2">
          <label htmlFor={inputId} className="sr-only">Message {workspaceName}</label>
          <textarea
            ref={input}
            id={inputId}
            rows={1}
            maxLength={2000}
            value={text}
            readOnly={busy}
            placeholder={`Message ${workspaceName}`}
            onChange={event => setText(event.target.value)}
            onKeyDown={event => {
              // Enter also confirms a suggestion in many Asian-language keyboards.
              if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
              event.preventDefault();
              send();
            }}
            className="max-h-36 min-w-0 flex-1 resize-none rounded-xl border border-border bg-background px-3 py-2 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-primary/50"
          />
          <button type="submit" aria-label="Send message" disabled={busy || !text.trim()} className={`${PRIMARY} h-[38px] w-[38px] flex-none rounded-xl p-0`}>
            <SendHorizontal size={16} />
          </button>
        </div>
        <p className="mt-1 hidden px-1 text-[11px] text-muted-foreground sm:block">Enter to send, Shift+Enter for a new line.</p>
      </form>
    </section>
  );
}
