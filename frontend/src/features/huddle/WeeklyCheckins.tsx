/** Author-controlled weekly text, previewed before publication to the active huddle. */
import { useCallback, useState } from "react";
import { motion } from "motion/react";
import { EASE_OUT, PANEL, PRIMARY_BUTTON } from "../dashboard/dashboardStyles";
import { CountUp, GrowBar, SpotlightTile } from "../dashboard/motion";
import { checkinsApi } from "./api";
import { BUTTON, FIELD, LoadNotice, Modal, PRIMARY, Pager } from "./common";
import { message, useAlive, useLoad } from "./hooks";
import { Avatar } from "./huddleParts";
import type { ShareProps } from "./SharePostingDialog";
import type { CurrentWeek, WeeklyCheckin } from "./types";

function CheckinEditor({ client, workspaceId, workspaceName = "this huddle", current, onClose, onPublished }: ShareProps & { current: CurrentWeek; onClose(): void; onPublished(): void }) {
  const [progress, setProgress] = useState(current.checkin?.progress ?? "");
  const [blocker, setBlocker] = useState(current.checkin?.blocker ?? "");
  const [next, setNext] = useState(current.checkin?.next_commitment ?? "");
  const [preview, setPreview] = useState(false); const [busy, setBusy] = useState(false); const [error, setError] = useState<string | null>(null); const alive = useAlive();
  const publish = async () => {
    setBusy(true); setError(null);
    try { await checkinsApi.publish(client, workspaceId, { progress: progress.trim(), blocker: blocker.trim() || null, next_commitment: next.trim() }); if (alive.current) { onPublished(); onClose(); } }
    catch (caught) { if (alive.current) setError(message(caught)); }
    finally { if (alive.current) setBusy(false); }
  };
  return <Modal title={preview ? "Preview weekly check-in" : "Your weekly check-in"} onClose={onClose}>
    <p className="mb-4 text-sm text-muted-foreground">Week of {shortDay(current.week_start)} – {shortDay(current.week_end)} · {current.timezone}</p>
    {preview ? <div className="space-y-4"><p className="text-sm">Visible to members of <strong>{workspaceName}</strong>.</p><CheckinText progress={progress} blocker={blocker} next={next} /><p className="text-xs text-muted-foreground">Your application count and current goal are captured when you publish. Your private notes, résumé and AI analyses are not included.</p>{error && <p role="alert" className="text-sm text-destructive">{error}</p>}<div className="flex gap-2"><button className={BUTTON} disabled={busy} onClick={() => setPreview(false)}>Back to edit</button><button className={PRIMARY} disabled={busy} onClick={() => void publish()}>{busy ? "Publishing…" : current.checkin ? "Publish updated check-in" : "Publish to huddle"}</button></div></div> : <form className="space-y-4" onSubmit={event => { event.preventDefault(); setPreview(true); }}>
      <label className="block text-sm">Progress this week<textarea className={FIELD} required rows={3} maxLength={2000} value={progress} onChange={event => setProgress(event.target.value)} /></label>
      <label className="block text-sm">Anything blocking you? <span className="text-muted-foreground">Optional</span><textarea className={FIELD} rows={2} maxLength={2000} value={blocker} onChange={event => setBlocker(event.target.value)} /></label>
      <label className="block text-sm">Your next commitment<textarea className={FIELD} required rows={2} maxLength={2000} value={next} onChange={event => setNext(event.target.value)} /></label>
      <button className={PRIMARY} disabled={!progress.trim() || !next.trim()}>Preview check-in</button>
    </form>}
  </Modal>;
}
function CheckinText({ progress, blocker, next }: { progress: string; blocker: string | null; next: string }) {
  return <dl className="space-y-3 text-sm"><div><dt className="text-xs font-semibold text-primary">Progress</dt><dd className="mt-1 whitespace-pre-wrap">{progress}</dd></div>{blocker && <div><dt className="text-xs font-semibold text-primary">Blocker</dt><dd className="mt-1 whitespace-pre-wrap">{blocker}</dd></div>}<div><dt className="text-xs font-semibold text-primary">Next commitment</dt><dd className="mt-1 whitespace-pre-wrap">{next}</dd></div></dl>;
}
const day = (value: string, options: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat("en-US", { ...options, timeZone: "UTC" }).format(new Date(`${value}T00:00:00Z`));
const shortDay = (value: string) => day(value, { month: "short", day: "numeric" });

/** One member's week, read across: what moved, what is stuck, what is next. */
function CheckinRow({ item, index, mine, remove }: { item: WeeklyCheckin; index: number; mine: boolean; remove(): Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const alive = useAlive();
  const hitGoal = item.weekly_goal_snapshot !== null && item.application_count_snapshot >= item.weekly_goal_snapshot;
  const onDelete = async () => {
    if (!window.confirm("Delete your weekly check-in from the huddle?")) return;
    setBusy(true);
    try { await remove(); }
    catch (caught) { if (alive.current) setError(message(caught)); }
    finally { if (alive.current) setBusy(false); }
  };
  return (
    <motion.li
      initial={{ opacity: 0, y: 14 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.45, ease: EASE_OUT, delay: Math.min(index, 8) * 0.06 }}
      className="group grid gap-x-6 gap-y-4 p-5 transition-colors first:rounded-t-xl last:rounded-b-xl hover:bg-accent/40 lg:grid-cols-[200px_repeat(3,minmax(0,1fr))]"
    >
      <div className="flex items-start gap-3">
        <span className="flex-none transition-transform duration-300 group-hover:scale-110">
          <Avatar id={item.user_id} name={item.author_name} size={40} />
        </span>
        <div className="min-w-0 flex-1">
          <h3 className="truncate text-sm font-semibold text-foreground">{item.author_name}{mine && <span className="font-normal text-primary"> · you</span>}</h3>
          <p className="mt-0.5 text-xs text-muted-foreground" title="Counted when this check-in was published">
            <span className={`font-numeric ${hitGoal ? "font-semibold text-success" : "text-foreground"}`}>
              <CountUp value={item.application_count_snapshot} />{item.weekly_goal_snapshot !== null && `/${item.weekly_goal_snapshot}`}
            </span>{" "}applied{item.weekly_goal_snapshot === null && ", no goal set"}
          </p>
          {item.weekly_goal_snapshot !== null && item.weekly_goal_snapshot > 0 && (
            <div aria-hidden="true" className="mt-2 h-1 max-w-[120px] overflow-hidden rounded-full bg-[var(--track)]">
              <GrowBar
                pct={(item.application_count_snapshot / item.weekly_goal_snapshot) * 100}
                color={hitGoal ? "var(--success)" : "var(--primary)"}
                delay={Math.min(index, 8) * 0.06 + 0.2}
              />
            </div>
          )}
          {mine && <button type="button" className="mt-1 text-xs text-muted-foreground hover:text-destructive disabled:opacity-50" disabled={busy} onClick={() => void onDelete()}>Delete my check-in</button>}
          {error && <p role="alert" className="mt-1 text-xs text-destructive">{error}</p>}
        </div>
      </div>
      <Entry label="Progress" text={item.progress} />
      <Entry label="Blocker" text={item.blocker} empty="Nothing in the way" stuck />
      <Entry label="Next commitment" text={item.next_commitment} />
    </motion.li>
  );
}
function Entry({ label, text, empty, stuck = false }: { label: string; text: string | null; empty?: string; stuck?: boolean }) {
  return (
    <div className={`min-w-0 ${stuck && text ? "rounded-lg bg-warning/10 p-3 lg:-my-1" : ""}`}>
      <p className={`text-[11px] font-medium ${stuck && text ? "text-warning" : "text-muted-foreground"}`}>{label}</p>
      <p className={`mt-1 whitespace-pre-wrap break-words text-sm leading-6 ${text ? "text-foreground" : "text-muted-foreground"}`}>{text || empty}</p>
    </div>
  );
}

export function WeeklyCheckins(props: ShareProps & { onChanged?(): void }) {
  const { client, workspaceId, userId, onChanged } = props;
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState(false);
  const current = useLoad(useCallback(() => checkinsApi.current(client, workspaceId), [client, workspaceId]));
  const list = useLoad(useCallback(() => checkinsApi.list(client, workspaceId, page), [client, workspaceId, page]));
  const reload = () => { current.reload(); list.reload(); };
  const changed = () => { reload(); onChanged?.(); };
  const week = current.data;
  const weeks = [...new Set(list.data?.items.map(item => item.week_start) ?? [])];

  return (
    <section className="space-y-6" aria-label="Weekly check-ins">
      <LoadNotice loading={(list.loading && !list.data) || (current.loading && !week)} error={list.error ?? current.error} retry={reload} />
      {week && (
        <SpotlightTile className={`p-5 ${week.checkin ? "" : "border-primary/30 bg-accent"}`}>
          <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="font-display text-lg font-semibold text-foreground">
              {week.checkin ? "You’ve checked in this week" : "Your check-in for this week"}
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">
              {week.checkin
                ? `You can keep editing it through ${day(week.week_end, { weekday: "long", month: "short", day: "numeric" })}.`
                : "Share what moved, what’s stuck and one thing you’ll do next."}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">Today is {day(week.today, { weekday: "short", month: "short", day: "numeric" })} ({week.timezone})</p>
          </div>
          <button type="button" className={week.checkin ? BUTTON : PRIMARY_BUTTON} onClick={() => setOpen(true)}>
            {week.checkin ? "Edit this week’s check-in" : "Write this week’s check-in"}
          </button>
          </div>
        </SpotlightTile>
      )}
      {list.data?.items.length === 0 && (
        <p className="rounded-xl border border-dashed border-border px-6 py-12 text-center text-sm text-muted-foreground">
          No published check-ins yet. Yours can be the first your huddle sees.
        </p>
      )}
      {weeks.map(start => (
        <section key={start} aria-label={`Week of ${shortDay(start)}`}>
          <h2 className="font-display mb-3 flex items-baseline gap-2 text-base font-semibold text-foreground">
            {start === week?.week_start ? "This week" : `Week of ${shortDay(start)}`}
            {start === week?.week_start && <span className="font-sans text-xs font-normal text-muted-foreground">{shortDay(week.week_start)} – {shortDay(week.week_end)}</span>}
          </h2>
          <ul className={`${PANEL} divide-y divide-border`}>
            {list.data?.items.filter(item => item.week_start === start).map((item, index) => (
              <CheckinRow key={item.id} item={item} index={index} mine={item.user_id === userId} remove={async () => { await checkinsApi.remove(client, workspaceId, item.id); changed(); }} />
            ))}
          </ul>
        </section>
      ))}
      {list.data && <Pager pagination={list.data.pagination} onPage={setPage} />}
      {open && week && <CheckinEditor {...props} current={week} onClose={() => setOpen(false)} onPublished={changed} />}
    </section>
  );
}
