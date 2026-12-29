/**
 * The Jobs page: software postings downloaded from company job boards, newest first,
 * with search, level, remote, company and hide "May be closed" filters kept in the URL. It is laid out like
 * Applications: the filters in a sticky panel, then rows beside a preview of the selected
 * posting on wide screens (a click or ↑/↓ moves it). On narrow screens a posting opens in
 * place of the list. "Add to my applications" opens the add form filled in from it.
 *
 * Like autofill on Applications, AI reads the selected posting for what it asks for and
 * its salary. A reading is saved for everyone, so most postings arrive already read; an
 * unread one is read once the selection rests, one at a time, so arrowing through the
 * list doesn't spend quota. "Open details" opens the drawer with the résumé match.
 */

import { type KeyboardEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import { ArrowLeft, EyeOff, RefreshCw, SearchX } from "lucide-react";
import { AnimatePresence, MotionConfig, motion } from "motion/react";

import { DarkSelect } from "../../app/components/DarkSelect";
import { SPLIT_LAYOUT as SPLIT } from "../applications/wall/ApplicationSplitView";
import { WallPager } from "../applications/wall/CompanyWall";
import { useMediaQuery } from "../applications/wall/useMediaQuery";
import { SearchBox } from "../applications/wall/WallFilterBar";
import { EASE_OUT, PANEL, PRIMARY_BUTTON } from "../dashboard/dashboardStyles";
import { postingsApi } from "./api";
import type { PostingReading } from "./jobsParts";
import {
  LEVEL_META,
  PAGE_SIZES,
  activePostingFilterCount,
  defaultPostingFilters,
  paramsFromPostingFilters,
  postingFiltersFromParams,
  readingProblem,
} from "./jobsModel";
import { PostingDrawer } from "./PostingDrawer";
import { PostingPreview } from "./PostingPreview";
import { PostingRow } from "./PostingRow";
import type { PostingDetail, PostingFilters, PostingInsight, PostingList, PostingSummary } from "./types";
import { SharePostingDialog, type ShareProps } from "../huddle/SharePostingDialog";
import { SharedPostings } from "../huddle/SharedPostings";
import { BUTTON } from "../huddle/common";

// Tailwind's lg breakpoint, where the preview column appears.
const WIDE = "(min-width: 64rem)";
// How long a selection rests before an unread posting is read with AI.
const READ_AFTER_MS = 600;

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong.";
}

function JobFilters({
  filters,
  companies,
  onChange,
  onClear,
}: {
  filters: PostingFilters;
  companies: PostingList["companies"];
  onChange(changes: Partial<PostingFilters>): void;
  onClear(): void;
}) {
  const active = activePostingFilterCount(filters);
  return (
    <motion.div
      initial={{ opacity: 0, y: -8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: EASE_OUT, delay: 0.05 }}
      className="relative z-30 mb-8 flex flex-wrap items-center gap-2 rounded-2xl border border-border bg-card/85 p-2 shadow-[var(--shadow-raised)] backdrop-blur-md md:sticky md:top-[4.5rem]"
    >
      <div className="flex w-full min-w-0 sm:w-auto sm:flex-1 sm:max-w-64">
        <SearchBox
          value={filters.search}
          onChange={(search) => onChange({ search })}
          placeholder="Search role, company or place"
        />
      </div>
      <div className="min-w-0 flex-1 sm:w-40 sm:flex-none">
        <DarkSelect
          ariaLabel="Level"
          value={filters.level}
          onChange={(level) => onChange({ level: level as PostingFilters["level"] })}
          options={[
            { value: "", label: "Any level" },
            ...Object.entries(LEVEL_META).map(([value, { label }]) => ({ value, label })),
          ]}
        />
      </div>
      <div className="min-w-0 flex-1 sm:w-36 sm:flex-none">
        <DarkSelect
          ariaLabel="Work"
          value={filters.workArrangement}
          onChange={(value) => onChange({ workArrangement: value as PostingFilters["workArrangement"] })}
          options={[
            { value: "", label: "Anywhere" },
            { value: "remote", label: "Remote" },
            { value: "hybrid", label: "Hybrid" },
          ]}
        />
      </div>
      <div className="w-full sm:w-44">
        <DarkSelect
          ariaLabel="Company"
          value={filters.company}
          onChange={(company) => onChange({ company })}
          options={[
            { value: "", label: "All companies" },
            ...companies.map((company) => ({
              value: company.name,
              label: `${company.name} (${company.open_postings})`,
            })),
          ]}
        />
      </div>
      <button
        type="button"
        aria-pressed={filters.hideMayBeClosed}
        title="Leaves out jobs posted over 90 days ago with no stated deadline"
        onClick={() => onChange({ hideMayBeClosed: !filters.hideMayBeClosed })}
        className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg border px-3 py-2 text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 ${
          filters.hideMayBeClosed
            ? "border-primary/40 bg-accent font-medium text-primary"
            : "border-border text-muted-foreground hover:text-foreground"
        }`}
      >
        <EyeOff size={13} aria-hidden="true" /> Hide &ldquo;May be closed&rdquo;
      </button>
      {active ? (
        <button type="button" onClick={onClear} className="px-2 text-xs text-muted-foreground hover:text-primary md:ml-auto">
          Clear {active} filter{active === 1 ? "" : "s"}
        </button>
      ) : null}
    </motion.div>
  );
}

/** Nothing to show: either no sync has run yet, or the filters match nothing. */
function EmptyPostings({ filtered, onClear }: { filtered: boolean; onClear(): void }) {
  return (
    <div className={`${PANEL} flex flex-col items-center px-6 py-16 text-center`}>
      <SearchX size={22} aria-hidden="true" className="text-primary/70" />
      <p className="mt-3 text-sm font-medium text-foreground">
        {filtered ? "No postings match these filters" : "No postings yet"}
      </p>
      <p className="mt-1 max-w-sm text-xs text-muted-foreground">
        {filtered
          ? "Try another level, company or search."
          : "Postings appear here once the job board sync has run."}
      </p>
      {filtered ? (
        <div className="mt-5">
          <button type="button" onClick={onClear} className={PRIMARY_BUTTON}>
            Clear filters
          </button>
        </div>
      ) : null}
    </div>
  );
}

export function JobsPage(props: ShareProps) {
  const [params, setParams] = useSearchParams();
  const value = params.get("view");
  const view = value === "received" || value === "sent" ? value : "browse";
  return <>
    <nav aria-label="Jobs views" className="mx-auto flex max-w-[1380px] flex-wrap gap-2 px-4 pt-6 sm:px-6">
      {([["browse", "Browse"], ["received", "Shared with me"], ["sent", "Sent"]] as const).map(([choice, label]) => <button key={choice} type="button" className={BUTTON} aria-current={view === choice ? "page" : undefined} onClick={() => { const next = new URLSearchParams(params); next.delete("share"); if (choice === "browse") next.delete("view"); else next.set("view", choice); setParams(next); }}>{label}</button>)}
    </nav>
    {view === "browse" ? <JobsBrowse key={props.workspaceId} {...props} /> : <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6"><SharedPostings key={`${props.workspaceId}-${view}`} {...props} view={view} /></div>}
  </>;
}
function JobsBrowse({ client, workspaceId, userId, workspaceName }: ShareProps) {
  const [searchParams, setSearchParams] = useSearchParams();
  const filters = useMemo(() => postingFiltersFromParams(searchParams), [searchParams]);
  const wide = useMediaQuery(WIDE);
  const [list, setList] = useState<PostingList | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string>();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [details, setDetails] = useState<Record<string, PostingDetail>>({});
  const [detailErrors, setDetailErrors] = useState<Record<string, string>>({});
  // Readings made on this page, and why one failed.
  const [insights, setInsights] = useState<Record<string, PostingInsight>>({});
  const [readErrors, setReadErrors] = useState<Record<string, unknown>>({});
  const [readingId, setReadingId] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [sharing, setSharing] = useState<PostingSummary | null>(null);
  const opener = useRef<HTMLElement | null>(null);
  const listRef = useRef<HTMLUListElement>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(undefined);
    try {
      setList(await postingsApi.list(client, filters));
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setLoading(false);
    }
  }, [client, filters]);

  useEffect(() => void load(), [load]);

  const items = list?.items ?? [];
  // On wide screens something is always shown beside the list; paging or filtering may
  // remove the selection, so fall back to the first posting.
  const selected =
    items.find((posting) => posting.id === selectedId) ?? (wide ? items[0] : undefined);

  useEffect(() => {
    if (!selected || details[selected.id] || detailErrors[selected.id]) return;
    let current = true;
    postingsApi
      .get(client, selected.id)
      .then((detail) => {
        if (current) setDetails((known) => ({ ...known, [detail.id]: detail }));
      })
      .catch((caught: unknown) => {
        if (current) setDetailErrors((known) => ({ ...known, [selected.id]: errorMessage(caught) }));
      });
    return () => {
      current = false;
    };
  }, [client, selected, details, detailErrors]);

  // Read the selected posting with AI once it has rested there, one reading at a time.
  const selectedDetail = selected ? details[selected.id] : undefined;
  const unread =
    selectedDetail !== undefined &&
    selectedDetail.insight === null &&
    !(selectedDetail.id in insights) &&
    !(selectedDetail.id in readErrors);
  useEffect(() => {
    if (!unread || !selectedDetail || readingId !== null) return;
    const postingId = selectedDetail.id;
    const timer = window.setTimeout(() => {
      setReadingId(postingId);
      postingsApi
        .readInsight(client, workspaceId, postingId)
        .then((insight) => setInsights((known) => ({ ...known, [postingId]: insight })))
        .catch((caught: unknown) => setReadErrors((known) => ({ ...known, [postingId]: caught })))
        .finally(() => setReadingId(null));
    }, READ_AFTER_MS);
    return () => window.clearTimeout(timer);
  }, [client, workspaceId, unread, selectedDetail, readingId]);

  const readingFor = (postingId: string): PostingReading => {
    const insight = insights[postingId] ?? details[postingId]?.insight;
    const failed = postingId in readErrors;
    return {
      insight,
      // Waiting for the selection to rest counts as reading, so "nothing found" never flashes.
      reading: readingId === postingId || (postingId === selected?.id && unread),
      problem: failed ? readingProblem(readErrors[postingId]) : null,
      retry: () =>
        setReadErrors((known) => Object.fromEntries(Object.entries(known).filter(([id]) => id !== postingId))),
    };
  };

  const openDetails = (posting: PostingSummary, button: HTMLElement | null) => {
    opener.current = button;
    setOpenId(posting.id);
  };
  const closeDetails = useCallback(() => {
    setOpenId(null);
    opener.current?.focus();
  }, []);
  const opened = openId ? (items.find((posting) => posting.id === openId) ?? null) : null;

  const update = (changes: Partial<PostingFilters>, resetPage = true) => {
    setSelectedId(null);
    setSearchParams(
      paramsFromPostingFilters({ ...filters, ...changes, page: resetPage ? 1 : (changes.page ?? filters.page) }),
    );
  };
  const clear = () => update({ ...defaultPostingFilters, pageSize: filters.pageSize });

  // ↑/↓ move focus between rows, and on wide screens the preview follows it.
  const walk = (event: KeyboardEvent<HTMLUListElement>) => {
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    const rows = Array.from(listRef.current?.querySelectorAll<HTMLButtonElement>("button[data-row-id]") ?? []);
    const at = rows.findIndex((row) => row === document.activeElement);
    const next = rows[Math.min(rows.length - 1, Math.max(0, at + (event.key === "ArrowDown" ? 1 : -1)))];
    if (!next) return;
    event.preventDefault();
    next.focus();
    if (wide) setSelectedId(next.dataset.rowId ?? null);
  };
  const filtered = activePostingFilterCount(filters) > 0;

  return (
    <MotionConfig reducedMotion="user">
      <div className="mx-auto max-w-[1380px] px-4 py-8 sm:px-6">
        <motion.header
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, ease: EASE_OUT }}
          className="mb-6"
        >
          <h1 className="font-display flex items-baseline gap-3 text-2xl font-semibold tracking-tight text-foreground">
            Jobs
            {list ? (
              <span className="font-numeric rounded-full border border-border bg-card px-2.5 py-0.5 text-sm font-normal text-muted-foreground">
                {list.pagination.total_items}
              </span>
            ) : null}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Software postings from {list ? `${list.companies.length} company` : "company"} job boards, newest
            first. Apply on the company's site, then add it to your applications.
          </p>
        </motion.header>

        <JobFilters filters={filters} companies={list?.companies ?? []} onChange={update} onClear={clear} />

        {error ? (
          <div className={`${PANEL} flex flex-col items-center px-6 py-12 text-center`}>
            <p className="text-sm text-foreground">Postings couldn't load.</p>
            <p className="mt-1 text-xs text-muted-foreground">{error}</p>
            <button type="button" onClick={() => void load()} className={`${PRIMARY_BUTTON} mt-4`}>
              <RefreshCw size={13} aria-hidden="true" /> Try again
            </button>
          </div>
        ) : list === null ? (
          <div className={SPLIT} aria-busy="true" aria-label="Loading postings">
            <div className="flex flex-col gap-1">
              {Array.from({ length: 8 }, (_, index) => (
                <div key={index} className="flex animate-pulse items-center gap-3 rounded-xl px-3 py-2.5">
                  <div className="h-9 w-9 flex-none rounded-lg bg-secondary" />
                  <div className="flex-1 space-y-2">
                    <div className="h-3 w-2/3 rounded bg-secondary" />
                    <div className="h-2.5 w-1/3 rounded bg-secondary/70" />
                  </div>
                </div>
              ))}
            </div>
            <div className="hidden h-[34rem] animate-pulse rounded-2xl border border-border bg-card lg:block" />
          </div>
        ) : items.length === 0 ? (
          <EmptyPostings filtered={filtered} onClear={clear} />
        ) : !wide && selected ? (
          <div>
            <button
              type="button"
              onClick={() => setSelectedId(null)}
              className="mb-3 inline-flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground"
            >
              <ArrowLeft size={13} aria-hidden="true" /> All postings
            </button>
            <PostingPreview
              posting={selected}
              detail={details[selected.id]}
              error={detailErrors[selected.id]}
              reading={readingFor(selected.id)}
              onOpen={openDetails}
              onShare={setSharing}
            />
          </div>
        ) : (
          <div className={`${SPLIT} ${loading ? "opacity-70" : ""} transition-opacity`}>
            <ul ref={listRef} aria-label="Postings" onKeyDown={walk} className="flex flex-col gap-1">
              <AnimatePresence mode="popLayout">
                {items.map((posting, index) => (
                  <PostingRow
                    key={posting.id}
                    posting={posting}
                    index={index}
                    previews={wide}
                    selected={posting.id === selected?.id}
                    onActivate={(chosen) => setSelectedId(chosen.id)}
                  />
                ))}
              </AnimatePresence>
            </ul>
            {wide && selected ? (
              <div className="sticky top-6">
                <PostingPreview
                  posting={selected}
                  detail={details[selected.id]}
                  error={detailErrors[selected.id]}
                  reading={readingFor(selected.id)}
                  onOpen={openDetails}
                  onShare={setSharing}
                />
              </div>
            ) : null}
          </div>
        )}

        {items.length && list && (wide || !selected) ? (
          <WallPager
            pagination={list.pagination}
            pageSize={filters.pageSize}
            noun="posting"
            onPage={(page) => update({ page }, false)}
            onPageSize={(pageSize) => update({ pageSize: PAGE_SIZES.includes(pageSize) ? pageSize : 20 })}
          />
        ) : null}
      </div>
      <PostingDrawer
        client={client}
        workspaceId={workspaceId}
        posting={opened}
        detail={opened ? details[opened.id] : undefined}
        reading={readingFor(opened?.id ?? "")}
        onClose={closeDetails}
        onShare={setSharing}
      />
      {sharing && <SharePostingDialog key={`${workspaceId}-${sharing.id}`} client={client} workspaceId={workspaceId} userId={userId} workspaceName={workspaceName} source={{ posting_id: sharing.id }} initialPosting={{ company_name: sharing.company_name, job_title: sharing.title, job_posting_url: sharing.url, location: sharing.location, work_arrangement: sharing.work_arrangement, employment_type: sharing.employment_type, job_description: details[sharing.id]?.description }} onClose={() => setSharing(null)} />}
    </MotionConfig>
  );
}
