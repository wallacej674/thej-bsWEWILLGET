/** Shared huddle form surfaces, accessible modal behavior, errors and server pagination. */
import { type ReactNode, useEffect, useId, useRef } from "react";
import { X } from "lucide-react";
import type { Pagination } from "../applications/types";

export const FIELD = "mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-primary/50";
export const BUTTON = "inline-flex items-center justify-center gap-1.5 rounded-lg border border-border px-3 py-2 text-xs font-medium text-foreground transition-colors hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 disabled:opacity-50";
export const PRIMARY = `${BUTTON} border-primary bg-primary text-primary-foreground hover:bg-primary/90`;
export const CARD = "rounded-2xl border border-border bg-card p-5 shadow-[var(--shadow-panel)]";
export function LoadNotice({ loading, error, retry }: { loading: boolean; error: string | null; retry(): void }) {
  if (loading) return <p role="status" className="py-4 text-sm text-muted-foreground">Loading…</p>;
  return error ? <div role="alert" className="my-3 rounded-lg border border-destructive/30 p-3 text-sm"><p>{error}</p><button className={`${BUTTON} mt-2`} onClick={retry}>Try again</button></div> : null;
}
export function Pager({ pagination, onPage, previous = "Previous", next = "Next" }: { pagination: Pagination; onPage(page: number): void; previous?: string; next?: string }) {
  return pagination.total_pages > 1 ? <div className="mt-4 flex items-center justify-between gap-3 text-xs">
    <button className={BUTTON} disabled={pagination.page <= 1} onClick={() => onPage(pagination.page - 1)}>{previous}</button>
    <span>Page {pagination.page} of {pagination.total_pages}</span>
    <button className={BUTTON} disabled={pagination.page >= pagination.total_pages} onClick={() => onPage(pagination.page + 1)}>{next}</button>
  </div> : null;
}
export function Modal({ title, children, onClose }: { title: string; children: ReactNode; onClose(): void }) {
  const titleId = useId();
  const ref = useRef<HTMLDivElement>(null);
  const close = useRef(onClose);
  useEffect(() => { close.current = onClose; }, [onClose]);
  useEffect(() => {
    const trigger = document.activeElement as HTMLElement | null;
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    ref.current?.focus();
    const key = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape") { event.stopPropagation(); close.current(); }
      if (event.key !== "Tab") return;
      const elements = Array.from(ref.current?.querySelectorAll<HTMLElement>('button:not(:disabled), input, textarea, select, a[href], [tabindex="0"]') ?? []);
      const first = elements[0]; const last = elements[elements.length - 1];
      if (event.shiftKey && (document.activeElement === first || document.activeElement === ref.current)) { event.preventDefault(); last?.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
    };
    window.addEventListener("keydown", key, true);
    return () => { window.removeEventListener("keydown", key, true); document.body.style.overflow = overflow; trigger?.focus(); };
  }, []);
  return <div className="fixed inset-0 z-[120] flex items-center justify-center bg-black/45 p-4" onClick={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div ref={ref} tabIndex={-1} role="dialog" aria-modal="true" aria-labelledby={titleId} className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-border bg-card p-5 text-foreground shadow-xl outline-none">
      <header className="mb-4 flex items-center justify-between gap-3"><h2 id={titleId} className="font-display text-lg font-semibold">{title}</h2><button type="button" onClick={onClose} aria-label="Close dialog" className={BUTTON}><X size={16} /></button></header>
      {children}
    </div>
  </div>;
}
