/**
 * Application composition and page orchestration. App installs the router and toast host;
 * SecureIntegratedApp builds the cookie-aware client; AuthenticatedApp restores identity
 * and selects a workspace; AppShell hosts the signed-in routes. Dashboard, list, detail,
 * form, and workspace page controllers also live here. Feature folders contain their
 * reusable views and pure rules.
 */

import {
  AlertCircle,
  ArrowLeft,
  Briefcase,
  Building2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  FileText,
  LayoutDashboard,
  LoaderCircle,
  Menu,
  Mail,
  Plus,
  Search,
  Shield,
  Trash,
  User,
  UserPlus,
  UserMinus,
  MessagesSquare,
  Users,
  X,
} from "lucide-react";
import {
  type FormEvent,
  type ReactNode,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  BrowserRouter,
  Link,
  Navigate,
  NavLink,
  Route,
  Routes,
  useLocation,
  useNavigate,
  useParams,
  useSearchParams,
} from "react-router";
import { Toaster, toast } from "sonner";

import { ApiError, createApiClient } from "../api/client";
import { DarkSelect } from "./components/DarkSelect";
import { SignedOutRoutes } from "./SignedOutRoutes";import { ThemeToggle } from "./theme/ThemeToggle";
import { useTheme } from "./theme/themeStore";
import { CompanyWall } from "../features/applications/wall/CompanyWall";
import { postingsApi } from "../features/jobs/api";
import { JobsPage } from "../features/jobs/JobsPage";
import { JobPostingCompensation, JobPostingReview } from "../features/applications/JobPostingReview";
import { DeadlineBanner } from "../features/applications/DeadlineNote";
import { applicationDeadlineNote } from "../features/applications/deadlineModel";
import { PostingHighlightsView } from "../features/applications/PostingHighlightsView";
import {
  hasHighlights,
  highlightsForSaving,
  highlightsFromDetails,
} from "../features/applications/postingHighlightsModel";
import { ProfileHub } from "../features/profile/ProfileHub";
import {
  applicationsApi,
  sessionApi,
  type ApiClient,
  workspaceApi,
} from "../features/applications/api";
import {
  MAX_SALARY_AMOUNT,
  validateSalaryAmount,
} from "../features/applications/formValidation";
import type {
  ApplicationFilters,
  ApplicationPayload,
  ApplicationStatus,
  ApplicationSummary,
  CurrentUser,
  EmploymentType,
  JobApplication,
  JobPostingAutofillFields,
  JobPostingSalaryOption,
  JobPostingDetails,
  PaginatedApplications,
  PostingHighlights,
  SalaryPeriod,
  SortField,
  TeamAccountabilityRow,
  TeamAccountabilitySort,
  WorkArrangement,
  Workspace,
  WorkspaceInvitation,
  WorkspaceMember,
} from "../features/applications/types";
import {
  AuthProvider,
  useAuth,
} from "../features/auth/AuthProvider";
import { authApi } from "../features/auth/authApi";
import { ResetPasswordPage } from "../features/auth/ResetPasswordPage";
import { VerifyEmailPage } from "../features/auth/VerifyEmailPage";
import {
  BentoDashboard,
  BentoDashboardSkeleton,
} from "../features/dashboard/BentoDashboard";
import type { DashboardData } from "../features/dashboard/dashboardModel";
import { InvitationInbox } from "../features/invitations/InvitationInbox";
import { avatarColor, initials } from "../features/members/avatar";
import { ResumeTailorWorkspace } from "../features/resume/ResumeTailorWorkspace";
import {
  applyTooWithToast,
  bringBackWithToast,
  passWithUndo,
} from "../features/applications/postingActions";
import { canApplyToo } from "../features/applications/wall/wallModel";
import {
  configuredDevelopmentIdentities,
  createIdentityStore,
  type DevelopmentIdentity,
} from "../features/session/identity";
import logoUrl from "../assets/applyhuddle-logo.png";
import { PrivacyPage } from "../features/privacy/PrivacyPage";
import { AccountData } from "../features/profile/AccountData";
import { HuddlePage } from "../features/huddle/HuddlePage";
import { NextActionsHome } from "../features/huddle/NextActionsHome";
import { SharePostingButton } from "../features/huddle/SharePostingDialog";
import { RequestHelpButton } from "../features/huddle/HelpRequests";
import { AddActionButton } from "../features/huddle/PersonalActions";

interface SessionState {
  user: CurrentUser;
  workspace: Workspace;
}

interface DevelopmentIdentityControls {
  identities: DevelopmentIdentity[];
  selectedUserId: string;
  switchIdentity(userId: string): void;
}

interface AppContext {
  client: ApiClient;
  session: SessionState;
  workspaces: Workspace[];
  switchWorkspace(workspace: Workspace): void;
  refreshWorkspaces(): Promise<Workspace[]>;
  developmentIdentity?: DevelopmentIdentityControls;
  logout(): Promise<void>;
  changePassword(input: { currentPassword: string; newPassword: string }): Promise<void>;
  identities?: DevelopmentIdentity[];
  selectedUserId?: string;
  switchIdentity?: (userId: string) => void;
}

const statusLabels: Record<ApplicationStatus, string> = {
  applied: "Applied",
  rejected: "Rejected",
  withdrawn: "Withdrawn",
  closed: "Closed",
};

const arrangementLabels: Record<WorkArrangement, string> = {
  remote: "Remote",
  hybrid: "Hybrid",
  onsite: "Onsite",
  unknown: "Unknown",
};

const employmentLabels: Record<EmploymentType, string> = {
  full_time: "Full-time",
  part_time: "Part-time",
  contract: "Contract",
  internship: "Internship",
  temporary: "Temporary",
  unknown: "Unknown",
};

const salaryPeriodLabels: Record<SalaryPeriod, string> = {
  hourly: "hour",
  monthly: "month",
  yearly: "year",
};

const defaultFilters: ApplicationFilters = {
  view: "all",
  search: "",
  ownerId: "",
  status: "",
  workArrangement: "",
  employmentType: "",
  sortBy: "application_date",
  sortOrder: "desc",
  page: 1,
  pageSize: 10,
};

/**
 * Format date-only values at local noon so a UTC conversion cannot move the displayed
 * application date to the previous day.
 */
function formatDate(value: string): string {
  const date = new Date(value.includes("T") ? value : `${value}T12:00:00`);
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(date);
}

/**
 * Render the saved decimal salary bounds as currency and append the saved pay period when
 * present. Missing bounds produce the explicit empty-state label.
 */
function formatSalary(application: JobApplication): string {
  if (!application.salary_min && !application.salary_max) return "Not provided";
  const currency = application.salary_currency ?? "USD";
  const formatter = new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    maximumFractionDigits: 2,
  });
  const range = [application.salary_min, application.salary_max]
    .filter(Boolean)
    .map((value) => formatter.format(Number(value)))
    .join(" – ");
  return application.salary_period
    ? `${range} / ${salaryPeriodLabels[application.salary_period]}`
    : range;
}

/**
 * Render initials with a deterministic member color; the same ID keeps the same color
 * across the shell and dashboard.
 */
function Avatar({
  id,
  name,
  size = "sm",
}: {
  id: string;
  name: string;
  size?: "sm" | "md" | "lg";
}) {
  const sizes = {
    sm: "h-6 w-6 text-[10px]",
    md: "h-8 w-8 text-xs",
    lg: "h-12 w-12 text-base",
  };
  return (
    <span
      className={`${sizes[size]} inline-flex flex-shrink-0 items-center justify-center rounded-full font-semibold text-white`}
      style={{ backgroundColor: avatarColor(id) }}
      aria-hidden="true"
    >
      {initials(name)}
    </span>
  );
}

/**
 * Map the API status enum to a visible label and theme-aware badge colors.
 */
function StatusPill({ status }: { status: ApplicationStatus }) {
  const colors: Record<ApplicationStatus, string> = {
    applied: "border-primary/30 bg-primary/[0.12] text-primary",
    rejected: "border-destructive/30 bg-destructive/[0.12] text-destructive",
    withdrawn: "border-border bg-secondary text-muted-foreground",
    closed: "border-warning/45 bg-warning/20 text-warning",
  };
  return (
    <span
      className={`inline-flex rounded border px-2 py-0.5 text-xs font-medium ${colors[status]}`}
    >
      {statusLabels[status]}
    </span>
  );
}

/**
 * Align a page title and description with an optional caller-supplied action.
 */
function PageHeader({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-foreground">{title}</h1>
        <p className="mt-1 text-sm text-muted-foreground">{description}</p>
      </div>
      {action}
    </div>
  );
}

/**
 * Explain a successful query with no records and optionally offer the next useful action.
 */
function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-5 py-16 text-center">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-secondary">
        <FileText size={22} className="text-muted-foreground" />
      </div>
      <h2 className="text-base font-semibold text-foreground">{title}</h2>
      <p className="mb-5 mt-2 max-w-md text-sm leading-relaxed text-muted-foreground">
        {description}
      </p>
      {action}
    </div>
  );
}

/**
 * Announce pending data separately from an empty result so a slow request does not look
 * like missing records.
 */
function LoadingState({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="flex min-h-52 items-center justify-center gap-2 text-sm text-muted-foreground">
      <LoaderCircle className="animate-spin" size={17} />
      {label}
    </div>
  );
}

/**
 * Present an unknown failure safely, using an Error message when available and a retry
 * control only when the caller provides one.
 */
function ErrorState({
  error,
  onRetry,
}: {
  error: unknown;
  onRetry?: () => void;
}) {
  const message =
    error instanceof Error ? error.message : "Something unexpected happened.";
  return (
    <div
      className="rounded-xl border border-destructive/20 bg-destructive/5 p-5"
      role="alert"
    >
      <div className="flex items-start gap-3">
        <AlertCircle className="mt-0.5 flex-shrink-0 text-destructive" size={16} />
        <div className="flex-1">
          <h2 className="text-sm font-semibold text-destructive">
            Couldn’t load this view
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">{message}</p>
          {onRetry && (
            <button
              className="mt-3 rounded-lg border border-destructive/20 px-3 py-1.5 text-xs font-medium text-destructive hover:bg-destructive/10"
              onClick={onRetry}
            >
              Try again
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

/**
 * Shared page action styling; defaults to a non-submit button to avoid submitting
 * enclosing forms accidentally.
 */
function PrimaryButton({
  children,
  disabled,
  onClick,
  type = "button",
}: {
  children: ReactNode;
  disabled?: boolean;
  onClick?: () => void;
  type?: "button" | "submit";
}) {
  return (
    <button
      type={type}
      disabled={disabled}
      onClick={onClick}
      className="inline-flex items-center justify-center gap-2 rounded-lg border border-primary bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition-colors hover:border-primary/90 hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 disabled:cursor-not-allowed disabled:opacity-50"
    >
      {children}
    </button>
  );
}

/**
 * Choose among explicitly configured seeded identities in the legacy development flow. It
 * does not verify a password or grant server authorization.
 */
function IdentityGate({
  identities,
  onSelect,
}: {
  identities: DevelopmentIdentity[];
  onSelect: (id: string) => void;
}) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-background p-6">
      <div className="w-full max-w-lg rounded-2xl border border-border bg-card p-7 shadow-2xl shadow-black/30">
        <div className="mb-6 flex h-11 w-11 items-center justify-center rounded-xl bg-primary">
          <Briefcase className="text-white" size={20} />
        </div>
        <p className="mb-2 text-xs font-semibold uppercase tracking-[0.18em] text-primary">
          Development identity
        </p>
        <h1 className="text-2xl font-bold tracking-tight text-foreground">
          Who are you testing as?
        </h1>
        <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
          ApplyHuddle uses the seeded backend UUIDs during Milestone 2. This
          selector disappears when production authentication replaces it.
        </p>
        {identities.length > 0 ? (
          <div className="mt-6 grid gap-3 sm:grid-cols-2">
            {identities.map((identity) => (
              <button
                key={identity.id}
                className="flex items-center gap-3 rounded-xl border border-border bg-secondary/50 p-4 text-left text-subtle transition hover:border-primary/30 hover:bg-primary/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                onClick={() => onSelect(identity.id)}
              >
                <Avatar id={identity.id} name={identity.label} size="md" />
                <span>
                  <span className="block text-sm font-semibold">
                    {identity.label}
                  </span>
                  <span className="mt-0.5 block text-xs text-muted-foreground">
                    Seeded user
                  </span>
                </span>
              </button>
            ))}
          </div>
        ) : (
          <div className="mt-6 rounded-xl border border-warning/20 bg-warning/5 p-4 text-sm text-warning">
            Add the UUIDs printed by the backend seed command to{" "}
            <code>frontend/.env</code>, using the names in{" "}
            <code>.env.example</code>.
          </div>
        )}
      </div>
    </div>
  );
}

/** Signed-in navigation and route composition for the active workspace. */
function AppShell({ context }: { context: AppContext }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const nav = [
    { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
    { to: "/applications", label: "Applications", icon: FileText },
    { to: "/jobs", label: "Jobs", icon: Briefcase },
    { to: "/huddle", label: "Huddle", icon: MessagesSquare },
    { to: "/workspace", label: "Workspace", icon: Users },
    { to: "/profile", label: "Profile", icon: User },
  ];

  return (
    <div className="min-h-screen bg-background text-foreground">
      <nav className="sticky top-0 z-50 border-b border-border bg-card">
        <div className="mx-auto flex h-14 max-w-[1280px] items-center gap-3 px-4 sm:px-6 md:h-16">
          <Link
            to="/"
            className="flex flex-shrink-0 items-center gap-2.5 rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            <span className="flex h-9 w-9 items-center justify-center overflow-hidden rounded-md bg-black">
              <img src={logoUrl} alt="" className="h-full w-full object-contain p-0.5" />
            </span>
            <span className="hidden text-base font-semibold tracking-tight text-foreground sm:block md:hidden lg:block">
              ApplyHuddle
            </span>
          </Link>
          <span className="hidden text-xs text-muted-foreground sm:block md:hidden lg:block">/</span>
          <div className="hidden w-40 shrink-0 sm:block">
            <DarkSelect
              ariaLabel="Active workspace"
            value={context.session.workspace.id}
              onChange={(workspaceId) => {
              const workspace = context.workspaces.find(
                  (item) => item.id === workspaceId,
              );
              if (workspace) context.switchWorkspace(workspace);
            }}
              options={context.workspaces.map((workspace) => ({
                value: workspace.id,
                label: workspace.name,
              }))}
              className="min-h-7 py-1.5"
              contentClassName="duration-300 data-[state=open]:animate-in data-[state=open]:fade-in-0 data-[state=open]:slide-in-from-top-2 data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=closed]:slide-out-to-top-2"
              header="Switch workspace"
              footer={(close) => (
                <Link
                  to="/workspace?create=1"
                  onClick={close}
                  className="flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-primary transition-colors hover:bg-primary/15"
                >
                  <Plus size={13} /> Create workspace
                </Link>
              )}
            />
          </div>
          {/* The bar is capped at 1280px. Five labelled tabs only fit from xl, so
              narrower desktops show icons with accessible names, and md-lg drops the
              wordmark text. */}
          <div className="hidden h-full items-center gap-0.5 self-stretch md:flex">
            {nav.map(({ to, label, icon: Icon, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                title={label}
                className={({ isActive }) =>
                  `nav-tab relative flex h-full items-center gap-2 whitespace-nowrap border-b-2 px-2.5 text-sm font-medium transition ${
                    isActive
                      ? "border-primary text-primary"
                      : "border-transparent text-muted-foreground hover:text-foreground"
                  }`
                }
              >
                {({ isActive }) => (
                  <>
                    <Icon size={16} aria-hidden="true" />
                    {isActive ? (
                      <span className="sr-only xl:not-sr-only">{label}</span>
                    ) : (
                      <span className="nav-hover-underline sr-only xl:not-sr-only">{label}</span>
                    )}
                  </>
                )}
              </NavLink>
            ))}
          </div>
          <Link
            to="/applications/new"
            aria-label="Add application"
            title="Add application"
            className="ml-auto hidden shrink-0 items-center gap-1.5 whitespace-nowrap rounded-lg border border-primary bg-primary px-2.5 py-2 text-sm font-medium text-primary-foreground transition hover:border-primary/90 hover:bg-primary/90 md:flex xl:px-3.5"
          >
            <Plus size={13} aria-hidden="true" />
            <span className="hidden xl:inline">Add</span>
          </Link>
          <div className="ml-auto flex items-center gap-2 md:ml-0">
            <ThemeToggle />
            <InvitationInbox
              client={context.client}
              onAccepted={async () => {
                await context.refreshWorkspaces();
              }}
            />
          </div>
          {context.developmentIdentity ? (
            <label className="hidden text-xs text-warning lg:block">
              <span className="sr-only">Active developer identity</span>
              <select
                value={context.developmentIdentity.selectedUserId}
                onChange={(event) =>
                  context.developmentIdentity?.switchIdentity(event.target.value)
                }
                className="max-w-28 rounded-lg border border-warning/20 bg-warning/5 px-2 py-1.5 text-xs text-warning focus:outline-none focus:ring-2 focus:ring-warning/40"
              >
                {context.developmentIdentity.identities.map((identity) => (
                  <option key={identity.id} value={identity.id}>
                    Dev: {identity.label}
                  </option>
                ))}
              </select>
            </label>
          ) : null}
          <div className="hidden shrink-0 items-center gap-2 md:flex">
            <Avatar
              id={context.session.user.id}
              name={context.session.user.display_name}
              size="md"
            />
            <span className="hidden max-w-28 truncate text-sm text-foreground 2xl:block">
              {context.session.user.display_name}
            </span>
            <button
              type="button"
              onClick={() => void context.logout()}
              className="shrink-0 whitespace-nowrap rounded-lg px-2.5 py-2 text-sm font-medium text-muted-foreground transition hover:bg-secondary hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
            >
              Log out
            </button>
          </div>
          <button
            className="rounded p-1.5 text-muted-foreground hover:bg-secondary md:hidden"
            onClick={() => setMobileOpen((open) => !open)}
            aria-label="Toggle navigation"
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <X size={18} /> : <Menu size={18} />}
          </button>
        </div>
        {mobileOpen && (
          <div className="border-t border-border px-4 py-3 md:hidden">
            <div className="grid gap-1">
              {nav.map(({ to, label, icon: Icon, end }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-2 rounded-lg px-3 py-2 text-sm ${
                      isActive
                        ? "bg-primary/15 text-primary"
                        : "text-muted-foreground"
                    }`
                  }
                >
                  <Icon size={15} /> {label}
                </NavLink>
              ))}
            </div>
          </div>
        )}
      </nav>
      <main className="min-h-[calc(100vh-3.5rem)] md:min-h-[calc(100vh-4rem)]">
        <Routes>
          <Route path="/" element={<DashboardPage key={`${context.session.workspace.id}-${context.session.user.id}`} context={context} />} />
          <Route
            path="/applications"
            element={<ApplicationsPage key={`${context.session.workspace.id}-${context.session.user.id}`} context={context} />}
          />
          <Route
            path="/applications/new"
            element={<ApplicationFormPage key={`new-${context.session.workspace.id}-${context.session.user.id}`} context={context} mode="create" />}
          />
          <Route
            path="/applications/:applicationId"
            element={<ApplicationDetailPage key={`${context.session.workspace.id}-${context.session.user.id}`} context={context} />}
          />
          <Route
            path="/applications/:applicationId/edit"
            element={<ApplicationFormPage key={`edit-${context.session.workspace.id}-${context.session.user.id}`} context={context} mode="edit" />}
          />
          {/* "To apply" became the Applications page's Not applied view. */}
          <Route
            path="/to-apply"
            element={<Navigate to="/applications?view=not_applied" replace />}
          />
          {/* The bin moved into Profile; keep old links working. */}
          <Route path="/deleted" element={<Navigate to="/profile?bin=open" replace />} />
          <Route
            path="/workspace"
            element={<WorkspacePage context={context} />}
          />
          <Route path="/jobs" element={<JobsPage key={`${context.session.workspace.id}-${context.session.user.id}`} client={context.client} workspaceId={context.session.workspace.id} userId={context.session.user.id} workspaceName={context.session.workspace.name} />} />
          <Route path="/huddle" element={<HuddlePage key={`${context.session.workspace.id}-${context.session.user.id}`} client={context.client} workspaceId={context.session.workspace.id} userId={context.session.user.id} workspaceName={context.session.workspace.name} />} />
          <Route path="/profile" element={<ProfilePage context={context} />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </main>
    </div>
  );
}

// Raised surface treatment shared across dashboard modules: a soft drop shadow
// lifts the tile off the near-black background, and an inset white ring fakes a lit
// top edge — the standard dark-UI elevation trick — so panels read as distinct tiles
// instead of dissolving into the page.
const PANEL =
  "rounded-xl border border-border bg-card shadow-[var(--shadow-panel)] ring-1 ring-inset ring-white/[0.03]";

// Team rows loaded for the dashboard's member rings (sorted by this week).
const DASHBOARD_TEAM_SAMPLE = 50;

// Loads the overview data and hands it to the Bento dashboard. The full,
// searchable team table renders under the tiles and re-pulls whenever the
// member saves a new weekly goal.
/** Load workspace aggregates and personal progress, then pass them to the dashboard. */
function DashboardPage({ context }: { context: AppContext }) {
  const [data, setData] = useState<DashboardData | null>(null);
  const [goalRefresh, setGoalRefresh] = useState(0);
  const [error, setError] = useState<unknown>();
  const [loading, setLoading] = useState(true);
  const workspaceId = context.session.workspace.id;
  const userId = context.session.user.id;

  const load = useCallback(async () => {
    setLoading(true);
    setError(undefined);
    try {
      const [summary, myWeek, team] = await Promise.all([
        applicationsApi.summary(context.client, workspaceId),
        applicationsApi.myWeek(context.client, workspaceId),
        // The ring tile only needs the busiest members; the table below
        // pages through everyone.
        applicationsApi.teamAccountability(context.client, workspaceId, {
          sort: "this_week",
          order: "desc",
          pageSize: DASHBOARD_TEAM_SAMPLE,
        }),
      ]);
      setData({ summary, myWeek, team: team.items });
    } catch (caught) {
      setError(caught);
    } finally {
      setLoading(false);
    }
  }, [context.client, workspaceId]);

  useEffect(() => void load(), [load]);

  const handleSetGoal = useCallback(
    async (goal: number) => {
      const updated = await applicationsApi.setWeeklyGoal(
        context.client,
        workspaceId,
        goal,
      );
      setData((current) =>
        current
          ? {
              ...current,
              myWeek: updated,
              team: current.team.map((row) =>
                row.owner.id === userId
                  ? { ...row, weekly_goal: updated.weekly_goal }
                  : row,
              ),
            }
          : current,
      );
      setGoalRefresh((count) => count + 1);
    },
    [context.client, workspaceId, userId],
  );

  if (loading) return <BentoDashboardSkeleton />;
  if (error || !data) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        <ErrorState error={error} onRetry={load} />
      </div>
    );
  }

  return (
    <BentoDashboard
      data={data}
      user={context.session.user}
      onSetGoal={handleSetGoal}
      nextActions={<NextActionsHome key={`${workspaceId}-${userId}`} client={context.client} workspaceId={workspaceId} userId={userId} workspaceName={context.session.workspace.name} />}
      teamDetails={
        // Remount when the member saves a new goal so the goal column re-pulls.
        <TeamAccountabilityCard key={goalRefresh} context={context} />
      }
    />
  );
}

const teamAccountabilityColumns: {
  key: TeamAccountabilitySort;
  label: string;
  align: "left" | "center";
}[] = [
  { key: "name", label: "Member", align: "left" },
  { key: "active", label: "Active", align: "center" },
  { key: "this_week", label: "This wk", align: "center" },
  { key: "rejected", label: "Rejected", align: "center" },
];

/** Paginated team table; request sequencing keeps older searches from winning. */
export function TeamAccountabilityCard({ context }: { context: AppContext }) {
  const [rows, setRows] = useState<TeamAccountabilityRow[]>([]);
  const [pagination, setPagination] = useState<
    PaginatedApplications["pagination"]
  >({ page: 1, page_size: 10, total_items: 0, total_pages: 0 });
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState<TeamAccountabilitySort>("active");
  const [order, setOrder] = useState<"asc" | "desc">("desc");
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>();
  const latestRequest = useRef(0);

  // Debounce typing, and snap back to the first page whenever the query changes.
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(search.trim());
      setPage(1);
    }, 250);
    return () => clearTimeout(timer);
  }, [search]);

  const load = useCallback(async () => {
    const requestId = ++latestRequest.current;
    setLoading(true);
    setError(undefined);
    try {
      const response = await applicationsApi.teamAccountability(
        context.client,
        context.session.workspace.id,
        { sort, order, page, pageSize: 10, search: debouncedSearch || undefined },
      );
      if (requestId !== latestRequest.current) return;
      setRows(response.items);
      setPagination(response.pagination);
    } catch (caught) {
      if (requestId !== latestRequest.current) return;
      setError(caught);
    } finally {
      if (requestId === latestRequest.current) setLoading(false);
    }
  }, [
    context.client,
    context.session.workspace.id,
    sort,
    order,
    page,
    debouncedSearch,
  ]);

  useEffect(() => {
    void load();
    return () => {
      // Invalidate work from the previous query or an unmounted card.
      latestRequest.current += 1;
    };
  }, [load]);

  const sortBy = (key: TeamAccountabilitySort) => {
    if (key === sort) {
      setOrder((current) => (current === "asc" ? "desc" : "asc"));
    } else {
      setSort(key);
      setOrder(key === "name" ? "asc" : "desc");
    }
    setPage(1);
  };

  return (
    <section>
      <h2 className="mb-3 text-[10px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
        Team accountability
      </h2>
      <div className={`${PANEL} overflow-hidden`}>
        {/* In-card toolbar: search + count sit in the same box as the list. */}
        <div className="flex items-center justify-between gap-3 border-b border-border px-5 py-3">
          <span className="text-[11px] text-muted-foreground">
            {pagination.total_items} member
            {pagination.total_items === 1 ? "" : "s"}
          </span>
          <div className="relative">
            <Search
              size={13}
              className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-muted-foreground"
            />
            <input
              type="text"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search members"
              aria-label="Search members"
              className="h-8 w-40 rounded-lg border border-border bg-input pl-7 pr-2 text-xs text-foreground placeholder:text-muted-foreground focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/40 sm:w-48"
            />
          </div>
        </div>
        {/* Cap the visible list at ~8 rows; the header stays put while scrolling. */}
        <div className="scrollbar-slim max-h-[544px] overflow-y-auto">
          <table className="w-full border-collapse text-sm">
            <thead className="[&_th]:sticky [&_th]:top-0 [&_th]:z-10 [&_th]:border-b [&_th]:border-border [&_th]:bg-card">
            <tr className="border-b border-border text-left text-[10px] uppercase tracking-[0.08em] text-muted-foreground">
              {teamAccountabilityColumns.map((column) => (
                <th
                  key={column.key}
                  className={`px-4 py-3 font-medium ${
                    column.align === "center" ? "text-center" : "px-5"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => sortBy(column.key)}
                    className={`inline-flex items-center gap-1 whitespace-nowrap text-[10px] font-medium uppercase leading-none tracking-[0.08em] transition-colors hover:text-foreground ${
                      sort === column.key ? "text-foreground" : ""
                    }`}
                  >
                    {column.label}
                    <ChevronDown
                      size={12}
                      aria-hidden="true"
                      className={`transition-all duration-200 ${
                        sort === column.key
                          ? `opacity-100 ${order === "asc" ? "rotate-180" : ""}`
                          : "opacity-0"
                      }`}
                    />
                  </button>
                </th>
              ))}
              <th className="w-[34%] px-5 py-3 font-medium">Weekly goal</th>
            </tr>
          </thead>
          {/* Keyed by the sort so a re-sort remounts the rows and replays the
              fade/slide-in — the visible feedback when a header is clicked. */}
          <tbody key={`${sort}-${order}-${page}`} className="divide-y divide-border">
            {rows.map((item) => {
              const goal = item.weekly_goal;
              const hasGoal = goal != null && goal > 0;
              const goalProgress = hasGoal
                ? Math.min(100, Math.round((item.this_week / goal) * 100))
                : 0;
              const isCurrentUser = item.owner.id === context.session.user.id;
              return (
                <tr
                  key={item.owner.id}
                  className="animate-in fade-in-0 slide-in-from-bottom-1 duration-300 transition-colors hover:bg-muted"
                >
                  <td className="px-5 py-3.5">
                    <div className="flex items-center gap-3">
                      <Avatar id={item.owner.id} name={item.owner.display_name} />
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="truncate font-medium text-foreground">
                            {item.owner.display_name}
                          </span>
                          {isCurrentUser && (
                            <span className="rounded-full border border-primary/30 bg-primary/10 px-2 py-0.5 text-[10px] text-primary">
                              You
                            </span>
                          )}
                        </div>
                        <p className="mt-0.5 whitespace-nowrap text-[11px] text-muted-foreground">
                          {item.last_applied
                            ? `Last applied ${formatDate(item.last_applied)}`
                            : "No applications yet"}
                        </p>
                      </div>
                    </div>
                  </td>
                  <td className="font-numeric px-4 py-3.5 text-center text-foreground">
                    {item.active}
                  </td>
                  <td className="font-numeric px-4 py-3.5 text-center text-success">
                    {item.this_week}
                  </td>
                  <td className="font-numeric px-4 py-3.5 text-center text-destructive">
                    {item.rejected}
                  </td>
                  <td className="px-5 py-3.5">
                    {hasGoal ? (
                      <div className="flex items-center gap-3">
                        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-secondary">
                          <div
                            className="h-full rounded-full bg-primary transition-[width]"
                            style={{ width: `${goalProgress}%` }}
                          />
                        </div>
                        <span className="font-numeric whitespace-nowrap text-xs text-muted-foreground">
                          <span className="text-foreground">{item.this_week}</span>{" "}
                          / {goal}
                        </span>
                      </div>
                    ) : (
                      <span className="text-xs text-muted-foreground">
                        No goal set
                      </span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
          </table>
        </div>
        {loading ? (
          <div className="px-5 py-6">
            <LoadingState label="Loading team…" />
          </div>
        ) : error ? (
          <div className="px-5 py-6">
            <ErrorState error={error} onRetry={load} />
          </div>
        ) : rows.length === 0 ? (
          <p className="px-5 py-8 text-center text-sm text-muted-foreground">
            {debouncedSearch ? `No members match “${debouncedSearch}”.` : "No members yet."}
          </p>
        ) : null}
      </div>
      {pagination.total_pages > 1 && (
        <PaginationBar
          pagination={pagination}
          onPage={setPage}
          pageSize={pagination.page_size}
          noun="member"
        />
      )}
    </section>
  );
}

/**
 * Restore shareable list state from the URL. Bounds page/page size and defaults ordering;
 * enum-like strings still require server validation.
 */
function filtersFromSearchParams(params: URLSearchParams): ApplicationFilters {
  const page = Number(params.get("page") ?? "1");
  const pageSize = Number(params.get("page_size") ?? "10");
  const view = params.get("view");
  return {
    view: view === "not_applied" || view === "passed" ? view : "all",
    search: params.get("search") ?? "",
    ownerId: params.get("owner_id") ?? "",
    status: (params.get("status") as ApplicationStatus | null) ?? "",
    workArrangement:
      (params.get("work_arrangement") as WorkArrangement | null) ?? "",
    employmentType:
      (params.get("employment_type") as EmploymentType | null) ?? "",
    sortBy:
      (params.get("sort_by") as SortField | null) ?? "application_date",
    sortOrder:
      params.get("sort_order") === "asc" ? "asc" : "desc",
    page: Number.isFinite(page) && page > 0 ? page : 1,
    pageSize: [10, 20, 50].includes(pageSize) ? pageSize : 10,
  };
}

/**
 * Serialize UI filters to the URL contract, keeping empty optional values out while
 * preserving sort and pagination state.
 */
function searchParamsFromFilters(filters: ApplicationFilters): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.view !== "all") params.set("view", filters.view);
  if (filters.search) params.set("search", filters.search);
  if (filters.ownerId) params.set("owner_id", filters.ownerId);
  if (filters.status) params.set("status", filters.status);
  if (filters.workArrangement)
    params.set("work_arrangement", filters.workArrangement);
  if (filters.employmentType)
    params.set("employment_type", filters.employmentType);
  params.set("sort_by", filters.sortBy);
  params.set("sort_order", filters.sortOrder);
  params.set("page", String(filters.page));
  params.set("page_size", String(filters.pageSize));
  return params;
}

// Loads the workspace's applications for the URL's filters and renders them
// as the company wall. Deleting asks first and moves the record to the
// member's Recently deleted bin (on their Profile).
/** Keep list filters in the URL and connect loaded records to the company wall. */
function ApplicationsPage({ context }: { context: AppContext }) {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const filters = useMemo(
    () => filtersFromSearchParams(searchParams),
    [searchParams],
  );
  const [result, setResult] = useState<PaginatedApplications | null>(null);
  const [summary, setSummary] = useState<ApplicationSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>();
  const workspaceId = context.session.workspace.id;

  const load = useCallback(async () => {
    setLoading(true);
    setError(undefined);
    try {
      const [list, nextSummary] = await Promise.all([
        applicationsApi.list(context.client, workspaceId, filters),
        applicationsApi.summary(context.client, workspaceId),
      ]);
      setResult(list);
      setSummary(nextSummary);
    } catch (caught) {
      setError(caught);
    } finally {
      setLoading(false);
    }
  }, [context.client, workspaceId, filters]);

  useEffect(() => void load(), [load]);

  const update = useCallback(
    (changes: Partial<ApplicationFilters>, resetPage = true) => {
      setSearchParams(
        searchParamsFromFilters({
          ...filters,
          ...changes,
          page: resetPage ? 1 : (changes.page ?? filters.page),
        }),
      );
    },
    [filters, setSearchParams],
  );

  const remove = async (application: JobApplication): Promise<boolean> => {
    if (
      !window.confirm(
        `Move ${application.company_name} — ${application.job_title} to Recently deleted? You can restore it from your Profile.`,
      )
    ) {
      return false;
    }
    try {
      await applicationsApi.delete(context.client, workspaceId, application.id);
      toast.success("Moved to Recently deleted. Restore it from your Profile.");
      void load();
      return true;
    } catch (caught) {
      toast.error(caught instanceof Error ? caught.message : "Delete failed.");
      return false;
    }
  };

  return (
    <CompanyWall
      applications={result?.items ?? null}
      pagination={result?.pagination ?? null}
      loading={loading}
      error={error ? <ErrorState error={error} onRetry={load} /> : null}
      filters={filters}
      facets={
        summary
          ? {
              statusCounts: summary.status_counts,
              owners: summary.top_applicants.map((item) => item.owner),
              total: Object.values(summary.status_counts).reduce(
                (sum, count) => sum + count,
                0,
              ),
            }
          : null
      }
      userId={context.session.user.id}
      canModerate={["owner", "admin"].includes(context.session.workspace.role)}
      onFiltersChange={update}
      // Clearing keeps the view: it's where you are, not a filter you set.
      onClearFilters={() =>
        setSearchParams(
          searchParamsFromFilters({ ...defaultFilters, view: filters.view }),
        )
      }
      onDelete={remove}
      viewCounts={result?.view_counts ?? null}
      renderExtraActions={application => (
        <>
          <SharePostingButton
            client={context.client}
            workspaceId={workspaceId}
            userId={context.session.user.id}
            workspaceName={context.session.workspace.name}
            source={{ application_id: application.id }}
            posting={application}
          />
          <RequestHelpButton
            client={context.client}
            workspaceId={workspaceId}
            userId={context.session.user.id}
            workspaceName={context.session.workspace.name}
            context={{ application_id: application.id }}
          />
          <AddActionButton client={context.client} workspaceId={workspaceId} context={{ application_id: application.id }} />
        </>
      )}
      onPostingAction={async (application, action) => {
        if (action === "pass") {
          return passWithUndo(context.client, workspaceId, application, () => void load());
        }
        const done =
          action === "apply"
            ? (await applyTooWithToast(context.client, workspaceId, application, navigate)) !==
              "failed"
            : await bringBackWithToast(context.client, workspaceId, application);
        // Reload either way after "I applied too": the new record joins the list, or
        // the flag was stale.
        if (done) void load();
        return done;
      }}
      renderSidePanel={(application, canEdit) => (
        <ResumeTailorWorkspace
          // Fresh state per application.
          key={application.id}
          client={context.client}
          workspaceId={workspaceId}
          application={application}
          canEdit={canEdit}
        />
      )}
    />
  );
}

/**
 * Show server-reported pagination and emit page/page-size changes. The parent reloads
 * records; this component never slices the current page locally.
 */
function PaginationBar({
  pagination,
  onPage,
  pageSize,
  onPageSize,
  noun = "application",
}: {
  pagination: PaginatedApplications["pagination"];
  onPage: (page: number) => void;
  pageSize: number;
  onPageSize?: (size: number) => void;
  noun?: string;
}) {
  return (
    <div className="mt-4 flex flex-col items-center justify-between gap-3 sm:flex-row">
      <p className="text-xs text-muted-foreground">
        {pagination.total_items} {noun}
        {pagination.total_items === 1 ? "" : "s"}
      </p>
      <div className="flex items-center gap-2">
        {onPageSize && (
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <span>Per page</span>
            <div className="w-20">
              <DarkSelect
                ariaLabel="Applications per page"
                value={String(pageSize)}
                onChange={(value) => onPageSize(Number(value))}
                options={[
                  { value: "10", label: "10" },
                  { value: "20", label: "20" },
                  { value: "50", label: "50" },
                ]}
                className="min-h-7 py-1.5"
              />
            </div>
          </div>
        )}
        <button
          aria-label="Previous page"
          disabled={pagination.page <= 1}
          onClick={() => onPage(pagination.page - 1)}
          className="rounded border border-border p-1.5 text-muted-foreground disabled:opacity-30"
        >
          <ChevronLeft size={14} />
        </button>
        <span className="text-xs text-muted-foreground">
          Page {pagination.page} of {Math.max(pagination.total_pages, 1)}
        </span>
        <button
          aria-label="Next page"
          disabled={pagination.page >= pagination.total_pages}
          onClick={() => onPage(pagination.page + 1)}
          className="rounded border border-border p-1.5 text-muted-foreground disabled:opacity-30"
        >
          <ChevronRight size={14} />
        </button>
      </div>
    </div>
  );
}

/** Load one workspace record and compose details, permitted actions, and tailoring. */
function ApplicationDetailPage({ context }: { context: AppContext }) {
  const { applicationId = "" } = useParams();
  const navigate = useNavigate();
  const [application, setApplication] = useState<JobApplication | null>(null);
  const [error, setError] = useState<unknown>();
  const [loading, setLoading] = useState(true);
  const [applying, setApplying] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setApplication(
        await applicationsApi.get(
          context.client,
          context.session.workspace.id,
          applicationId,
        ),
      );
      setError(undefined);
    } catch (caught) {
      setError(caught);
    } finally {
      setLoading(false);
    }
  }, [applicationId, context.client, context.session.workspace.id]);

  useEffect(() => void load(), [load]);

  if (loading) return <LoadingState label="Loading application…" />;
  if (error || !application) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-8">
        <ErrorState error={error ?? new Error("Application was not found.")} />
      </div>
    );
  }

  const owned = application.owner.id === context.session.user.id;
  const canModerate = ["owner", "admin"].includes(
    context.session.workspace.role,
  );
  const offersApplyToo = canApplyToo(application, context.session.user.id);
  const deadline = applicationDeadlineNote(application, context.session.user.id);
  const applyToo = async () => {
    if (applying) return;
    setApplying(true);
    try {
      const outcome = await applyTooWithToast(
        context.client,
        context.session.workspace.id,
        application,
        navigate,
      );
      // Either way you now have a record of this posting.
      if (outcome !== "failed") setApplication({ ...application, viewer_applied: true });
    } finally {
      setApplying(false);
    }
  };
  const remove = async () => {
    if (!window.confirm("Move this application to Recently deleted? You can restore it from your Profile.")) return;
    try {
      await applicationsApi.delete(
        context.client,
        context.session.workspace.id,
        application.id,
      );
      toast.success("Moved to Recently deleted. Restore it from your Profile.");
      navigate("/applications");
    } catch (caught) {
      toast.error(caught instanceof Error ? caught.message : "Delete failed.");
    }
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <Link
        to="/applications"
        className="mb-6 inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft size={12} /> Applications
      </Link>
      <div className="mb-6 flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
        <div>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-bold tracking-tight text-foreground">
              {application.company_name}
            </h1>
            <StatusPill status={application.status} />
          </div>
          <p className="mt-1 text-muted-foreground">{application.job_title}</p>
        </div>
        <div className="flex flex-wrap gap-2">
            <SharePostingButton key={`${context.session.workspace.id}-${application.id}`} client={context.client} workspaceId={context.session.workspace.id} userId={context.session.user.id} workspaceName={context.session.workspace.name} source={{ application_id: application.id }} posting={application} />
            <RequestHelpButton client={context.client} workspaceId={context.session.workspace.id} userId={context.session.user.id} workspaceName={context.session.workspace.name} context={{ application_id: application.id }} />
            <AddActionButton client={context.client} workspaceId={context.session.workspace.id} context={{ application_id: application.id }} />
            {offersApplyToo && (
              <PrimaryButton disabled={applying} onClick={() => void applyToo()}>
                {applying ? "Saving…" : "I applied too"}
              </PrimaryButton>
            )}
            {owned && (
              <Link to={`/applications/${application.id}/edit`}>
                <PrimaryButton>Edit application</PrimaryButton>
              </Link>
            )}
            {(owned || canModerate) && (
              <button
                className="rounded-lg border border-destructive/30 px-4 py-2 text-sm font-medium text-destructive hover:bg-destructive/10"
                onClick={() => void remove()}
              >
                Delete
              </button>
            )}
          </div>
      </div>
      {!owned && (
        <div className="mb-5 flex items-start gap-3 rounded-xl border border-primary/20 bg-primary/[0.06] p-4 text-sm text-subtle">
          <Shield size={15} className="mt-0.5 flex-shrink-0 text-primary" />
          <span>
            This record belongs to {application.owner.display_name}. You can
            view it but cannot edit it.
            {canModerate &&
              " As a workspace owner, you may remove it if it does not belong in this workspace."}
          </span>
        </div>
      )}
      <div className="space-y-4">
        {deadline ? <DeadlineBanner note={deadline} /> : null}
        <DetailCard
          title="Application"
          items={[
            ["Owner", application.owner.display_name],
            ["Location", application.location],
            ["Work arrangement", arrangementLabels[application.work_arrangement]],
            ["Employment type", employmentLabels[application.employment_type]],
            ["Application date", formatDate(application.application_date)],
            ["Salary", formatSalary(application)],
          ]}
        />
        <DetailCard
          title="Job posting"
          items={[
            [
              "Original posting",
              <a
                key="posting"
                href={application.job_posting_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-primary hover:text-primary"
              >
                Open posting <ExternalLink size={12} />
              </a>,
            ],
          ]}
        />
        {hasHighlights(application.posting_highlights) && (
          <section className="rounded-xl border border-border bg-card p-5">
            <h2 className="mb-4 border-b border-border pb-3 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              What they&rsquo;re looking for
            </h2>
            <PostingHighlightsView highlights={application.posting_highlights} />
          </section>
        )}
        {(application.job_description || application.notes) && (
          <>
            <NoteCard title="Job description" text={application.job_description} />
            <NoteCard title="Personal notes" text={application.notes} />
          </>
        )}
      </div>
    </div>
  );
}

/**
 * Render labeled detail rows supplied by the record page without owning fetch or
 * permission state.
 */
function DetailCard({
  title,
  items,
}: {
  title: string;
  items: [string, ReactNode][];
}) {
  return (
    <section className="rounded-xl border border-border bg-card p-5">
      <h2 className="mb-4 border-b border-border pb-3 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
        {title}
      </h2>
      <dl className="grid gap-x-8 gap-y-5 sm:grid-cols-2">
        {items.map(([label, value]) => (
          <div key={label}>
            <dt className="mb-1 text-[11px] uppercase tracking-wider text-muted-foreground">
              {label}
            </dt>
            <dd className="whitespace-pre-wrap text-sm leading-relaxed text-foreground">
              {value}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

// A full-width detail box (matching DetailCard's surface) whose body is a
// collapsible text snippet — used to stack Job description over Personal notes.
/**
 * Display optional saved prose with an explicit missing-value state and expandable long
 * text.
 */
function NoteCard({ title, text }: { title: string; text: string | null }) {
  return (
    <section className="rounded-xl border border-border bg-card p-5">
      <h2 className="mb-4 border-b border-border pb-3 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
        {title}
      </h2>
      {text ? (
        <ExpandableText text={text} />
      ) : (
        <p className="text-sm text-muted-foreground">Not provided</p>
      )}
    </section>
  );
}

// Collapsed ≈ 6 lines. CSS line-clamp gives an ellipsis but can't be
// height-animated, so the snippet uses a line-aligned max-height clip and
// eases to the measured full height for a smooth open/close.
const EXPANDABLE_COLLAPSED_PX = 136;

/**
 * Measure rendered text and offer expansion only when it exceeds the collapsed height.
 * ResizeObserver remeasures after responsive wrapping changes.
 */
export function ExpandableText({ text }: { text: string }) {
  const [expanded, setExpanded] = useState(false);
  const [overflows, setOverflows] = useState(false);
  const [contentHeight, setContentHeight] = useState(EXPANDABLE_COLLAPSED_PX);
  const ref = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;

    const measure = () => {
      const height = el.scrollHeight;
      setContentHeight(height);
      setOverflows(height > EXPANDABLE_COLLAPSED_PX + 4);
    };

    measure();
    if (typeof ResizeObserver === "undefined") return;

    const observer = new ResizeObserver(measure);
    observer.observe(el);
    return () => observer.disconnect();
  }, [text]);

  const clamp = overflows && !expanded;

  return (
    <div>
      <p
        ref={ref}
        className="overflow-hidden whitespace-pre-wrap text-sm leading-relaxed text-foreground motion-safe:transition-[max-height] motion-safe:duration-500 motion-safe:ease-in-out"
        style={{
          maxHeight: `${clamp ? EXPANDABLE_COLLAPSED_PX : contentHeight}px`,
        }}
      >
        {text}
      </p>
      {overflows && (
        <button
          type="button"
          aria-expanded={expanded}
          onClick={() => setExpanded((value) => !value)}
          className="mt-2 text-xs font-medium text-primary transition-colors hover:text-primary"
        >
          {expanded ? "Show less" : "Read more"}
        </button>
      )}
    </div>
  );
}

interface FormValues {
  company_name: string;
  job_title: string;
  job_posting_url: string;
  location: string;
  work_arrangement: WorkArrangement;
  employment_type: EmploymentType;
  application_date: string;
  status: ApplicationStatus;
  salary_min: string;
  salary_max: string;
  salary_currency: string;
  salary_period: SalaryPeriod | "";
  job_description: string;
  notes: string;
}

const emptyForm: FormValues = {
  company_name: "",
  job_title: "",
  job_posting_url: "",
  location: "",
  work_arrangement: "unknown",
  employment_type: "unknown",
  application_date: "",
  status: "applied",
  salary_min: "",
  salary_max: "",
  salary_currency: "USD",
  salary_period: "",
  job_description: "",
  notes: "",
};

/**
 * Build the browser-local calendar date without toISOString, which can cross midnight in
 * a different timezone.
 */
function localToday(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

/**
 * Create a new form snapshot with a fresh local date each time; a module-level default
 * would become stale after midnight.
 */
function createEmptyForm(): FormValues {
  return { ...emptyForm, application_date: localToday() };
}

/**
 * Convert nullable API fields into controlled-input strings. The submit handler later
 * converts empty optional values back to null.
 */
function applicationToForm(application: JobApplication): FormValues {
  return {
    company_name: application.company_name,
    job_title: application.job_title,
    job_posting_url: application.job_posting_url,
    location: application.location,
    work_arrangement: application.work_arrangement,
    employment_type: application.employment_type,
    application_date: application.application_date,
    status: application.status,
    salary_min: application.salary_min ?? "",
    salary_max: application.salary_max ?? "",
    salary_currency: application.salary_currency ?? "USD",
    salary_period: application.salary_period ?? "",
    job_description: application.job_description ?? "",
    notes: application.notes ?? "",
  };
}

const autofillKeys = [
  "company_name",
  "job_title",
  "location",
  "work_arrangement",
  "employment_type",
  "salary_min",
  "salary_max",
  "salary_currency",
  "salary_period",
  "job_description",
] as const;
type AutofillKey = (typeof autofillKeys)[number];

/**
 * Merge suggestions using field provenance, not just whether a value is empty.
 * A manual edit, including deliberate clearing, wins over later suggestions.
 * Untouched earlier suggestions may be replaced or cleared by the new result.
 * Salary fields stay together when any part of the compensation was edited.
 */
function mergeAutofillFields(
  current: FormValues,
  fields: JobPostingAutofillFields,
  edited: ReadonlySet<keyof FormValues>,
  previous: ReadonlySet<AutofillKey>,
) {
  let values = { ...current };
  const autofilled = new Set<AutofillKey>();
  let appliedCount = 0;
  const manualSalary = autofillKeys.some(
    (key) => key.startsWith("salary_") && edited.has(key),
  );
  for (const key of autofillKeys) {
    if (edited.has(key)) continue;
    if (key.startsWith("salary_") && manualSalary) {
      if (previous.has(key)) autofilled.add(key);
      continue;
    }
    if (!previous.has(key) && current[key] !== emptyForm[key]) continue;
    const value = fields[key];
    if (value !== undefined && value !== null && String(value).trim()) {
      if (String(value) !== current[key]) appliedCount += 1;
      values = { ...values, [key]: String(value) };
      autofilled.add(key);
    } else if (previous.has(key)) {
      values = { ...values, [key]: emptyForm[key] };
    }
  }
  return { values, autofilled, appliedCount };
}

function applicationErrorMessage(error: ApiError): string {
  return error.code === "deleted_application_exists"
    ? "A deleted application already uses this posting URL. Restore it from Profile → Recently deleted."
    : error.message;
}

/** Create/edit controller: maintains form values, suggestion provenance, and save errors. */
export function ApplicationFormPage({
  context,
  mode,
}: {
  context: AppContext;
  mode: "create" | "edit";
}) {
  const { applicationId = "" } = useParams();
  const navigate = useNavigate();
  const [form, setForm] = useState<FormValues>(createEmptyForm);
  // Async autofill must merge into values edited since the request began.
  // The ref holds that latest snapshot; React state drives rendering.
  const formRef = useRef<FormValues>(form);
  const editedFields = useRef(new Set<keyof FormValues>());
  const autofilledFields = useRef(new Set<AutofillKey>());
  // Changing URL, workspace, identity, or page invalidates outstanding suggestions.
  const autofillRequest = useRef(0);
  const updateForm = useCallback((values: FormValues) => {
    formRef.current = values;
    setForm(values);
  }, []);
  const [loading, setLoading] = useState(mode === "edit");
  const [submitting, setSubmitting] = useState(false);
  const [autofilling, setAutofilling] = useState(false);
  const [salaryOptions, setSalaryOptions] = useState<JobPostingSalaryOption[]>([]);
  const [postingDetails, setPostingDetails] = useState<JobPostingDetails | null>(null);
  // What the posting asks for, as it will be saved: autofill proposes it, the author
  // may remove items, and edit mode starts from the saved record.
  const [highlights, setHighlights] = useState<PostingHighlights | null>(null);
  const [autofillNotice, setAutofillNotice] = useState<{
    kind: "success" | "warning";
    message: string;
    warnings: string[];
  }>();
  const [formError, setFormError] = useState<string>();
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [searchParams] = useSearchParams();
  const fromPosting = mode === "create" ? searchParams.get("posting") : null;

  useEffect(() => {
    autofillRequest.current += 1;
    setAutofilling(false);
    setAutofillNotice(undefined);
    setSalaryOptions([]);
    setPostingDetails(null);
    setHighlights(null);
    updateForm(mode === "create" ? createEmptyForm() : formRef.current);
    editedFields.current.clear();
    autofilledFields.current.clear();
    return () => {
      autofillRequest.current += 1;
    };
  }, [
    context.session.workspace.id,
    context.session.user.id,
    mode,
    applicationId,
    updateForm,
  ]);

  // "Add to my applications" on the Jobs page: start from the posting's own details, and
  // from what AI read in it (highlights and salary) when it has been read. The reset
  // above runs first, so this fills a fresh form.
  useEffect(() => {
    if (!fromPosting) return;
    let current = true;
    postingsApi
      .get(context.client, fromPosting)
      .then((posting) => {
        if (!current) return;
        const insight = posting.insight;
        const salary: Partial<FormValues> =
          insight && (insight.salary_min || insight.salary_max)
            ? {
                salary_min: insight.salary_min ?? "",
                salary_max: insight.salary_max ?? "",
                salary_currency: insight.salary_currency ?? "USD",
                salary_period: insight.salary_period ?? "",
              }
            : {};
        updateForm({
          ...formRef.current,
          company_name: posting.company_name,
          job_title: posting.title.slice(0, 200),
          job_posting_url: posting.url,
          location: posting.location.slice(0, 200),
          work_arrangement: posting.work_arrangement,
          employment_type: posting.employment_type,
          job_description: posting.description,
          ...salary,
        });
        if (insight?.highlights) setHighlights(insight.highlights);
      })
      .catch(() => {
        if (current) {
          setFormError("That posting couldn't be loaded. Fill the form in by hand.");
        }
      });
    return () => {
      current = false;
    };
  }, [fromPosting, context.client, updateForm]);

  useEffect(() => {
    if (mode !== "edit") return;
    applicationsApi
      .get(context.client, context.session.workspace.id, applicationId)
      .then((application) => {
        if (application.owner.id !== context.session.user.id) {
          throw new Error("Only the application owner may edit this record.");
        }
        updateForm(applicationToForm(application));
        setHighlights(application.posting_highlights ?? null);
      })
      .catch((error: unknown) =>
        setFormError(error instanceof Error ? error.message : "Load failed."),
      )
      .finally(() => setLoading(false));
  }, [
    applicationId,
    context.client,
    context.session.user.id,
    context.session.workspace.id,
    mode,
    updateForm,
  ]);

  const set = (key: keyof FormValues, value: string) => {
    let values = formRef.current;
    if (key === "job_posting_url" && value.trim() !== values.job_posting_url.trim()) {
      autofillRequest.current += 1;
      setAutofilling(false);
      setAutofillNotice(undefined);
      setSalaryOptions([]);
      setPostingDetails(null);
      setHighlights(null);
      setFormError(undefined);
      setFieldErrors((current) => {
        const next = { ...current };
        delete next.job_posting_url;
        return next;
      });
      for (const field of autofilledFields.current) {
        if (!editedFields.current.has(field)) {
          values = { ...values, [field]: emptyForm[field] };
        }
      }
      autofilledFields.current.clear();
    }
    editedFields.current.add(key);
    updateForm({ ...values, [key]: value });
  };

  const autofill = async () => {
    setFormError(undefined);
    setFieldErrors((current) => {
      const next = { ...current };
      delete next.job_posting_url;
      return next;
    });
    setAutofillNotice(undefined);

    const url = form.job_posting_url.trim();
    try {
      const parsed = new URL(url);
      if (!["http:", "https:"].includes(parsed.protocol)) {
        throw new Error("Use an http or https job posting URL.");
      }
    } catch {
      setFieldErrors((current) => ({
        ...current,
        job_posting_url: "Enter a valid job posting URL.",
      }));
      setFormError("Add a valid job-posting URL before autofill.");
      return;
    }

    setAutofilling(true);
    const requestId = ++autofillRequest.current;
    try {
      const response = await applicationsApi.autofill(
        context.client,
        context.session.workspace.id,
        url,
      );
      // The URL/workspace may have changed while the request was in flight.
      if (requestId !== autofillRequest.current) return;
      const suggestedCount = Object.values(response.fields).filter(
        (value) => value !== null && value !== undefined && String(value).trim(),
      ).length;
      const merged = mergeAutofillFields(
        formRef.current,
        response.fields,
        editedFields.current,
        autofilledFields.current,
      );
      if (response.posting_details && (response.fields.salary_min || response.fields.salary_max) &&
          !response.fields.salary_currency && !editedFields.current.has("salary_currency")) {
        merged.values.salary_currency = "";
      }
      updateForm({
        ...merged.values,
        application_date: editedFields.current.has("application_date")
          ? merged.values.application_date
          : localToday(),
      });
      setSalaryOptions(response.salary_options ?? []);
      setPostingDetails(response.posting_details ?? null);
      setHighlights(response.posting_details ? highlightsFromDetails(response.posting_details) : null);
      autofilledFields.current = merged.autofilled;
      setAutofillNotice({
        kind:
          response.warnings.length > 0 || suggestedCount === 0
            ? "warning"
            : "success",
        message:
          merged.appliedCount > 0
            ? `Autofill updated ${merged.appliedCount} ${merged.appliedCount === 1 ? "field" : "fields"}. Review everything before saving.`
            : suggestedCount > 0
              ? "No fields changed. Your entries were kept."
              : "We could not find job details on this page. You can still fill the form manually.",
        warnings: response.warnings,
      });
    } catch (error) {
      if (requestId !== autofillRequest.current) return;
      if (
        error instanceof ApiError &&
        ["duplicate_application", "deleted_application_exists"].includes(error.code)
      ) {
        setFieldErrors((current) => ({
          ...current,
          job_posting_url: applicationErrorMessage(error),
        }));
      }
      setFormError(
        error instanceof ApiError
          ? applicationErrorMessage(error)
          : error instanceof Error
            ? error.message
            : "Autofill failed.",
      );
    } finally {
      if (requestId === autofillRequest.current) setAutofilling(false);
    }
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setFormError(undefined);
    setFieldErrors({});

    const required: (keyof FormValues)[] = [
      "company_name",
      "job_title",
      "job_posting_url",
      "location",
      "work_arrangement",
      "employment_type",
    ];
    const nextErrors = Object.fromEntries(
      required
        .filter((key) => !form[key].trim())
        .map((key) => [key, "This field is required."]),
    );
    if ((form.salary_min || form.salary_max) && !form.salary_period) {
      nextErrors.salary_period = "Choose a salary period.";
    }
    const salaryMinError = validateSalaryAmount(form.salary_min);
    const salaryMaxError = validateSalaryAmount(form.salary_max);
    if (salaryMinError) nextErrors.salary_min = salaryMinError;
    if (salaryMaxError) nextErrors.salary_max = salaryMaxError;
    if (Object.keys(nextErrors).length > 0) {
      setFieldErrors(nextErrors);
      setFormError("Review the highlighted fields.");
      return;
    }

    // Controlled inputs hold strings. Optional blank values become explicit
    // nulls here; the backend assigns ownership and validates cross-field rules.
    const payload: ApplicationPayload = {
      company_name: form.company_name.trim(),
      job_title: form.job_title.trim(),
      job_posting_url: form.job_posting_url.trim(),
      location: form.location.trim(),
      work_arrangement: form.work_arrangement,
      employment_type: form.employment_type,
      application_date: form.application_date,
      status: form.status,
      salary_min: form.salary_min || null,
      salary_max: form.salary_max || null,
      salary_currency: form.salary_currency || null,
      salary_period: form.salary_period || null,
      job_description: form.job_description.trim() || null,
      posting_highlights: highlightsForSaving(highlights),
      notes: form.notes.trim() || null,
    };

    setSubmitting(true);
    try {
      const saved =
        mode === "create"
          ? await applicationsApi.create(
              context.client,
              context.session.workspace.id,
              payload,
            )
          : await applicationsApi.update(
              context.client,
              context.session.workspace.id,
              applicationId,
              payload,
            );
      toast.success(mode === "create" ? "Application saved." : "Changes saved.");
      navigate(`/applications/${saved.id}`);
    } catch (error) {
      if (error instanceof ApiError) {
        setFormError(applicationErrorMessage(error));
        setFieldErrors(validationFieldErrors(error.details));
      } else {
        setFormError(error instanceof Error ? error.message : "Save failed.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingState label="Loading form…" />;

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <button
        onClick={() => navigate(-1)}
        className="mb-6 inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft size={12} /> Back
      </button>
      <PageHeader
        title={mode === "create" ? "Add application" : "Edit application"}
        description={
          mode === "create"
            ? "Record a job you applied to. Ownership is assigned by the backend."
            : "Update the fields on your application record."
        }
      />
      <form onSubmit={(event) => void submit(event)} className="space-y-4">
        {formError && (
          <div
            role="alert"
            className="rounded-xl border border-destructive/25 bg-destructive/10 p-4 text-sm text-destructive"
          >
            {formError}
          </div>
        )}
        <FormSection title="Role">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
                <div className="flex-1">
                  <FormField
                    label="Job-posting URL"
                    name="job_posting_url"
                    type="url"
                    value={form.job_posting_url}
                    error={fieldErrors.job_posting_url}
                    onChange={(value) => set("job_posting_url", value)}
                    required
                  />
                </div>
                {mode === "create" && (
                  <button
                    type="button"
                    onClick={() => void autofill()}
                    disabled={autofilling || submitting}
                    className="inline-flex min-h-10 items-center justify-center gap-2 rounded-lg border border-warning/30 bg-warning/10 px-4 py-2 text-sm font-medium text-warning transition hover:bg-warning/15 disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    {autofilling && (
                      <LoaderCircle className="animate-spin" size={14} />
                    )}
                    Autofill
                  </button>
                )}
              </div>
              {autofillNotice && (
                <div
                  aria-live="polite"
                  className={`mt-3 rounded-lg border p-3 text-sm ${
                    autofillNotice.kind === "success"
                      ? "border-success/20 bg-success/10 text-success"
                      : "border-warning/25 bg-warning/10 text-warning"
                  }`}
                >
                  <p>{autofillNotice.message}</p>
                  {autofillNotice.warnings.length > 0 && (
                    <ul className="mt-2 list-disc space-y-1 pl-5 text-xs opacity-90">
                      {autofillNotice.warnings.map((warning) => (
                        <li key={warning}>{warning}</li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </div>
            <FormField
              label="Company name"
              name="company_name"
              value={form.company_name}
              error={fieldErrors.company_name}
              onChange={(value) => set("company_name", value)}
              required
            />
            <FormField
              label="Job title"
              name="job_title"
              value={form.job_title}
              error={fieldErrors.job_title}
              onChange={(value) => set("job_title", value)}
              required
            />
            <FormField
              label="Location"
              name="location"
              value={form.location}
              error={fieldErrors.location}
              onChange={(value) => set("location", value)}
              required
            />
            <FormSelect
              label="Work arrangement"
              name="work_arrangement"
              value={form.work_arrangement}
              onChange={(value) =>
                set("work_arrangement", value as WorkArrangement)
              }
              options={Object.entries(arrangementLabels)}
            />
            <FormSelect
              label="Employment type"
              name="employment_type"
              value={form.employment_type}
              onChange={(value) =>
                set("employment_type", value as EmploymentType)
              }
              options={Object.entries(employmentLabels)}
            />
            <FormField
              label="Application date"
              name="application_date"
              type="date"
              value={form.application_date}
              onChange={(value) => set("application_date", value)}
              required
            />
            <FormSelect
              label="Status"
              name="status"
              value={form.status}
              onChange={(value) => set("status", value as ApplicationStatus)}
              options={Object.entries(statusLabels)}
            />
          </div>
        </FormSection>
        <FormSection title="Salary">
          {postingDetails && <JobPostingCompensation details={postingDetails} onSelect={(range) => {
            set("salary_min", range.salary_min ?? "");
            set("salary_max", range.salary_max ?? "");
            set("salary_currency", range.salary_currency ?? "");
            set("salary_period", range.salary_period ?? "");
          }} />}
          {!postingDetails && salaryOptions.length > 1 && (
            <div role="group" aria-label="Posted salary ranges" className="mb-4 space-y-2">
              <p className="text-sm text-muted-foreground">
                This posting lists multiple pay ranges. Choose the one for your location to fill the salary fields.
              </p>
              {salaryOptions.map((option, index) => (
                <button
                  key={`${index}-${option.label}`}
                  type="button"
                  aria-pressed={form.salary_min === option.salary_min && form.salary_max === option.salary_max && form.salary_currency === option.salary_currency && form.salary_period === option.salary_period}
                  onClick={() => {
                    set("salary_min", option.salary_min);
                    set("salary_max", option.salary_max);
                    set("salary_currency", option.salary_currency);
                    set("salary_period", option.salary_period);
                  }}
                  className="block w-full rounded-lg border border-border p-3 text-left text-sm hover:border-primary aria-pressed:border-primary aria-pressed:bg-primary/10"
                >
                  <span className="block font-medium">{option.label}</span>
                  <span className="text-muted-foreground">
                    {option.salary_currency} {Number(option.salary_min).toLocaleString()}–{Number(option.salary_max).toLocaleString()} / {salaryPeriodLabels[option.salary_period]}
                  </span>
                </button>
              ))}
            </div>
          )}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <FormField
              label="Minimum"
              name="salary_min"
              type="number"
              max={MAX_SALARY_AMOUNT}
              value={form.salary_min}
              error={fieldErrors.salary_min}
              onChange={(value) => set("salary_min", value)}
            />
            <FormField
              label="Maximum"
              name="salary_max"
              type="number"
              max={MAX_SALARY_AMOUNT}
              value={form.salary_max}
              error={fieldErrors.salary_max}
              onChange={(value) => set("salary_max", value)}
            />
            <FormField
              label="Currency"
              name="salary_currency"
              value={form.salary_currency}
              error={fieldErrors.salary_currency}
              onChange={(value) => set("salary_currency", value.toUpperCase())}
            />
            <FormSelect
              label="Period"
              name="salary_period"
              value={form.salary_period}
              error={fieldErrors.salary_period}
              onChange={(value) => set("salary_period", value)}
              options={[
                ["", "Not specified"],
                ["hourly", "Hourly"],
                ["monthly", "Monthly"],
                ["yearly", "Yearly"],
              ]}
            />
          </div>
        </FormSection>
        <FormSection title="Context">
          <div className="grid gap-4">
            {(postingDetails || hasHighlights(highlights)) && (
              <JobPostingReview
                details={postingDetails}
                highlights={highlights}
                onChange={setHighlights}
              />
            )}
            <FormTextarea
              label="Job description"
              name="job_description"
              value={form.job_description}
              onChange={(value) => set("job_description", value)}
            />
            <FormTextarea
              label="Notes"
              name="notes"
              value={form.notes}
              onChange={(value) => set("notes", value)}
            />
          </div>
        </FormSection>
        <div className="flex justify-end gap-3">
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="rounded-lg border border-border px-4 py-2 text-sm text-muted-foreground hover:bg-secondary hover:text-foreground"
          >
            Cancel
          </button>
          <PrimaryButton type="submit" disabled={submitting}>
            {submitting && <LoaderCircle className="animate-spin" size={14} />}
            {mode === "create" ? "Save application" : "Save changes"}
          </PrimaryButton>
        </div>
      </form>
    </div>
  );
}

/**
 * Map Pydantic error locations to their final field name, tolerating malformed details so
 * an unexpected response cannot break error rendering.
 */
function validationFieldErrors(details: unknown): Record<string, string> {
  if (!Array.isArray(details)) return {};
  return Object.fromEntries(
    details.flatMap((detail) => {
      if (typeof detail !== "object" || detail === null) return [];
      const location = "loc" in detail && Array.isArray(detail.loc) ? detail.loc : [];
      const field = location.at(-1);
      const message = "msg" in detail ? String(detail.msg) : "Invalid value.";
      return typeof field === "string" ? [[field, message]] : [];
    }),
  );
}

/**
 * Group related form controls under one labeled section while leaving their values with
 * ApplicationFormPage.
 */
function FormSection({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="rounded-xl border border-border bg-card p-6">
      <h2 className="mb-5 border-b border-border pb-3 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
        {title}
      </h2>
      {children}
    </section>
  );
}

/**
 * Bind a controlled scalar input to its visible label and field error, including
 * aria-invalid and the error description ID.
 */
function FormField({
  label,
  name,
  value,
  onChange,
  type = "text",
  error,
  required,
  wide,
  max,
}: {
  label: string;
  name: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  error?: string;
  required?: boolean;
  wide?: boolean;
  max?: number;
}) {
  const errorId = `${name}-error`;
  return (
    <label className={wide ? "sm:col-span-2" : ""} htmlFor={name}>
      <span className="mb-1.5 block text-xs font-medium text-muted-foreground">
        {label} {required && <span className="text-destructive">*</span>}
      </span>
      <input
        id={name}
        name={name}
        type={type}
        step={type === "number" ? "0.01" : undefined}
        min={type === "number" ? "0" : undefined}
        max={max}
        value={value}
        required={required}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? errorId : undefined}
        onChange={(event) => onChange(event.target.value)}
        className={`w-full rounded-lg border bg-input px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none ${
          error
            ? "border-destructive/50 focus:border-destructive"
            : "border-border focus:border-primary/60 focus:ring-2 focus:ring-primary/15"
        }`}
      />
      {error && (
        <span id={errorId} className="mt-1 block text-xs text-destructive">
          {error}
        </span>
      )}
    </label>
  );
}

/**
 * Adapt form option tuples to the themed dropdown and display the field-level validation
 * message.
 */
function FormSelect({
  label,
  name,
  value,
  onChange,
  options,
  error,
}: {
  label: string;
  name: string;
  value: string;
  onChange: (value: string) => void;
  options: [string, string][];
  error?: string;
}) {
  return (
    <label htmlFor={name}>
      <span className="mb-1.5 block text-xs font-medium text-muted-foreground">
        {label}
      </span>
      <DarkSelect
        ariaLabel={label}
        value={value}
        onChange={onChange}
        options={options.map(([optionValue, optionLabel]) => ({
          value: optionValue,
          label: optionLabel,
        }))}
        className={error ? "border-destructive/40" : ""}
      />
      {error && <span className="mt-1 block text-xs text-destructive">{error}</span>}
    </label>
  );
}

/**
 * Render a labeled controlled multiline input for descriptions or notes; callers supply
 * the string state.
 */
function FormTextarea({
  label,
  name,
  value,
  onChange,
}: {
  label: string;
  name: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label htmlFor={name}>
      <span className="mb-1.5 block text-xs font-medium text-muted-foreground">
        {label}
      </span>
      <textarea
        id={name}
        rows={5}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="w-full resize-y rounded-lg border border-border bg-input px-3 py-2 text-sm leading-relaxed text-foreground focus:border-primary/60 focus:outline-none focus:ring-2 focus:ring-primary/15"
      />
    </label>
  );
}

/** Workspace administration UI; service-side role checks decide permitted changes. */
export function WorkspacePage({ context }: { context: AppContext }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const [members, setMembers] = useState<WorkspaceMember[]>([]);
  const [memberPagination, setMemberPagination] = useState<
    PaginatedApplications["pagination"]
  >({ page: 1, page_size: 20, total_items: 0, total_pages: 0 });
  const [memberCount, setMemberCount] = useState(0);
  const [memberSearch, setMemberSearch] = useState("");
  const [debouncedMemberSearch, setDebouncedMemberSearch] = useState("");
  const [memberPage, setMemberPage] = useState(1);
  const [invitations, setInvitations] = useState<WorkspaceInvitation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>();
  const latestMemberRequest = useRef(0);
  const loadedInvitationWorkspace = useRef<string | null>(null);
  const [showCreate, setShowCreate] = useState(
    () => searchParams.get("create") === "1",
  );
  const [workspaceName, setWorkspaceName] = useState("");
  const [creating, setCreating] = useState(false);
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviting, setInviting] = useState(false);
  const isOwner = context.session.workspace.role === "owner";

  useEffect(() => {
    if (searchParams.get("create") === "1") {
      setSearchParams({}, { replace: true });
    }
  }, [searchParams, setSearchParams]);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedMemberSearch(memberSearch.trim());
    }, 250);
    return () => clearTimeout(timer);
  }, [memberSearch]);

  const load = useCallback(async () => {
    const requestId = ++latestMemberRequest.current;
    const workspaceId = context.session.workspace.id;
    const shouldLoadInvitations =
      isOwner && loadedInvitationWorkspace.current !== workspaceId;
    if (shouldLoadInvitations) loadedInvitationWorkspace.current = workspaceId;
    setLoading(true);
    try {
      const [memberResponse, invitationResponse] = await Promise.all([
        workspaceApi.members(context.client, context.session.workspace.id, {
          search: debouncedMemberSearch || undefined,
          page: memberPage,
          pageSize: 20,
        }),
        shouldLoadInvitations
          ? workspaceApi.invitations(
              context.client,
              context.session.workspace.id,
              { pageSize: 100 },
            )
          : Promise.resolve(null),
      ]);
      if (
        invitationResponse &&
        loadedInvitationWorkspace.current === workspaceId
      ) {
        setInvitations(invitationResponse.items);
      }
      if (requestId !== latestMemberRequest.current) return;
      setMembers(memberResponse.items);
      setMemberPagination(memberResponse.pagination);
      setMemberCount(memberResponse.member_count);
      setError(undefined);
    } catch (caught) {
      if (
        shouldLoadInvitations &&
        loadedInvitationWorkspace.current === workspaceId
      ) {
        loadedInvitationWorkspace.current = null;
      }
      if (requestId !== latestMemberRequest.current) return;
      setError(caught);
    } finally {
      if (requestId === latestMemberRequest.current) setLoading(false);
    }
  }, [
    context.client,
    context.session.workspace.id,
    isOwner,
    debouncedMemberSearch,
    memberPage,
  ]);

  useEffect(() => {
    void load();
    return () => {
      latestMemberRequest.current += 1;
    };
  }, [load]);

  const createWorkspace = async (event: FormEvent) => {
    event.preventDefault();
    if (!workspaceName.trim()) return;
    setCreating(true);
    try {
      const workspace = await workspaceApi.create(
        context.client,
        workspaceName,
      );
      await context.refreshWorkspaces();
      context.switchWorkspace(workspace);
      setWorkspaceName("");
      setShowCreate(false);
      toast.success(`${workspace.name} created.`);
    } catch (caught) {
      toast.error(
        caught instanceof Error ? caught.message : "Workspace creation failed.",
      );
    } finally {
      setCreating(false);
    }
  };

  const inviteGuest = async (event: FormEvent) => {
    event.preventDefault();
    if (!inviteEmail.trim()) return;
    setInviting(true);
    try {
      const invitation = await workspaceApi.invite(
        context.client,
        context.session.workspace.id,
        inviteEmail,
      );
      setInviteEmail("");
      setInvitations((current) => [...current, invitation]);
      toast.success(`Invitation sent to ${invitation.email}.`);
    } catch (caught) {
      toast.error(
        caught instanceof Error ? caught.message : "Invitation failed.",
      );
    } finally {
      setInviting(false);
    }
  };

  const removeMember = async (member: WorkspaceMember) => {
    if (
      !window.confirm(
        `Remove ${member.user.display_name} from ${context.session.workspace.name}? They will immediately lose access to this workspace.`,
      )
    ) {
      return;
    }
    try {
      await workspaceApi.removeMember(
        context.client,
        context.session.workspace.id,
        member.user.id,
      );
      toast.success(`${member.user.display_name} removed from the workspace.`);
      await load();
    } catch (caught) {
      toast.error(caught instanceof Error ? caught.message : "Removal failed.");
    }
  };

  const revokeInvitation = async (invitation: WorkspaceInvitation) => {
    try {
      await workspaceApi.revokeInvitation(
        context.client,
        context.session.workspace.id,
        invitation.id,
      );
      setInvitations((current) =>
        current.filter((item) => item.id !== invitation.id),
      );
      toast.success(`Invitation to ${invitation.email} revoked.`);
    } catch (caught) {
      toast.error(
        caught instanceof Error
          ? caught.message
          : "The invitation could not be revoked.",
      );
    }
  };

  const updateMemberRole = async (
    member: WorkspaceMember,
    role: "admin" | "member",
  ) => {
    try {
      await workspaceApi.updateMemberRole(
        context.client,
        context.session.workspace.id,
        member.user.id,
        role,
      );
      toast.success(
        role === "admin"
          ? `${member.user.display_name} can now moderate applications.`
          : `${member.user.display_name} is now a general member.`,
      );
      await load();
    } catch (caught) {
      toast.error(
        caught instanceof Error ? caught.message : "Role update failed.",
      );
    }
  };

  const deleteWorkspace = async () => {
    if (
      !window.confirm(
        `Delete ${context.session.workspace.name}? Everyone will lose access. Existing records will be retained for administrative recovery.`,
      )
    ) {
      return;
    }
    try {
      await workspaceApi.delete(
        context.client,
        context.session.workspace.id,
      );
      const remaining = await context.refreshWorkspaces();
      const nextWorkspace = remaining[0];
      if (nextWorkspace) context.switchWorkspace(nextWorkspace);
      toast.success("Workspace deleted.");
    } catch (caught) {
      toast.error(
        caught instanceof Error ? caught.message : "Workspace deletion failed.",
      );
    }
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <PageHeader
        title="Workspace"
        description="Your shared workspace settings and members."
        action={
          <button
            onClick={() => setShowCreate((visible) => !visible)}
            className="inline-flex items-center justify-center gap-2 rounded-lg border border-primary bg-primary px-3.5 py-2 text-xs font-semibold text-primary-foreground transition-colors hover:border-primary/90 hover:bg-primary/90"
          >
            <Plus size={14} /> Create workspace
          </button>
        }
      />
      {showCreate && (
        <form
          onSubmit={(event) => void createWorkspace(event)}
          className="mb-4 grid gap-4 rounded-2xl border border-primary/20 bg-gradient-to-br from-primary/[0.07] to-card p-5 sm:grid-cols-[auto_1fr_auto] sm:items-center"
        >
          <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-primary/25 bg-primary/15 text-primary">
            <Building2 size={19} />
          </div>
          <label className="min-w-0">
            <span className="mb-1.5 block text-xs font-semibold text-foreground">
              Name your new workspace
            </span>
            <input
              autoFocus
              value={workspaceName}
              onChange={(event) => setWorkspaceName(event.target.value)}
              maxLength={200}
              placeholder="Example: Product search"
              className="w-full rounded-lg border border-border bg-input px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:border-primary/60 focus:outline-none focus:ring-2 focus:ring-primary/15"
            />
          </label>
          <div className="flex items-center gap-2 sm:self-end">
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="px-3 py-2 text-xs font-medium text-muted-foreground hover:text-foreground"
            >
              Cancel
            </button>
            <button
              disabled={creating || !workspaceName.trim()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:border-primary/90 hover:bg-primary/90 disabled:opacity-40"
            >
              {creating && <LoaderCircle size={13} className="animate-spin" />}
              Create
            </button>
          </div>
        </form>
      )}
      <section className="rounded-2xl border border-border bg-card p-6 shadow-[var(--shadow-raised)]">
        <div className="flex items-center gap-4">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-br from-primary to-primary/70 text-primary-foreground shadow-lg shadow-black/30">
            <Briefcase size={20} />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-foreground">
              {context.session.workspace.name}
            </h2>
            <div className="mt-1.5 flex items-center gap-2">
              <span className="inline-flex rounded border border-primary/30 bg-primary/15 px-2 py-0.5 text-[11px] font-medium capitalize text-primary">
                {context.session.workspace.role}
              </span>
              <span className="text-xs text-muted-foreground">
                Your role in this workspace
              </span>
            </div>
          </div>
        </div>

        <div className="mt-6 border-t border-border pt-5">
          <div className="mb-3 flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
            <div>
              <h3 className="text-[11px] font-semibold uppercase tracking-[0.09em] text-muted-foreground">
                Members
              </h3>
              <p className="mt-1 text-xs text-muted-foreground">
                {memberCount} active {memberCount === 1 ? "member" : "members"}
              </p>
            </div>
            {isOwner && (
              <form
                onSubmit={(event) => void inviteGuest(event)}
                className="flex w-full gap-2 sm:w-auto"
              >
                <label className="relative min-w-0 flex-1 sm:w-64">
                  <Mail
                    size={13}
                    className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground"
                  />
                  <span className="sr-only">Guest email</span>
                  <input
                    type="email"
                    value={inviteEmail}
                    onChange={(event) => setInviteEmail(event.target.value)}
                    placeholder="guest@example.com"
                    className="w-full rounded-lg border border-border bg-input py-2 pl-8 pr-3 text-xs text-foreground placeholder:text-muted-foreground focus:border-primary/60 focus:outline-none focus:ring-2 focus:ring-primary/15"
                  />
                </label>
                <button
                  disabled={inviting || !inviteEmail.trim()}
                  className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-primary/30 bg-primary/10 px-3 py-2 text-xs font-semibold text-primary hover:bg-primary/15 disabled:opacity-40"
                >
                  {inviting ? (
                    <LoaderCircle size={13} className="animate-spin" />
                  ) : (
                    <UserPlus size={13} />
                  )}
                  Invite
                </button>
              </form>
            )}
          </div>
          <label className="relative mb-3 block">
            <span className="sr-only">Search members</span>
            <Search
              className="absolute left-3 top-2.5 text-muted-foreground"
              size={14}
            />
            <input
              value={memberSearch}
              onChange={(event) => {
                setMemberSearch(event.target.value);
                setMemberPage(1);
              }}
              placeholder="Search members by name or email"
              className="w-full rounded-lg border border-border bg-input py-2 pl-9 pr-3 text-xs text-foreground placeholder:text-muted-foreground focus:border-primary/60 focus:outline-none focus:ring-2 focus:ring-primary/15"
            />
          </label>
          {loading ? (
            <LoadingState label="Loading workspace members..." />
          ) : error ? (
            <ErrorState error={error} onRetry={load} />
          ) : members.length === 0 ? (
            <p className="rounded-xl border border-border bg-input px-4 py-8 text-center text-sm text-muted-foreground">
              {memberSearch.trim()
                ? "No members match your search."
                : "No members yet."}
            </p>
          ) : (
            <div className="space-y-2">
              {members.map((member) => {
                const isCurrentUser =
                  member.user.id === context.session.user.id;
                const canManage = isOwner && member.role !== "owner";
                return (
                  <div
                    key={member.user.id}
                    className="flex items-center justify-between gap-4 rounded-xl border border-border bg-input px-4 py-3 transition-colors hover:border-primary/20 hover:bg-secondary"
                  >
                    <div className="flex min-w-0 items-center gap-3">
                      <Avatar
                        id={member.user.id}
                        name={member.user.display_name}
                      />
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5">
                          <span className="truncate text-sm font-semibold text-foreground">
                            {member.user.display_name}
                          </span>
                          {isCurrentUser && (
                            <span className="text-[11px] font-medium text-primary">
                              (You)
                            </span>
                          )}
                        </div>
                        {member.user.email ? (
                          <p className="truncate text-xs text-muted-foreground">
                            {member.user.email}
                          </p>
                        ) : null}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      {canManage ? (
                        <div className="w-28">
                          <DarkSelect
                            ariaLabel={`${member.user.display_name} workspace role`}
                            value={member.role}
                            onChange={(role) =>
                              void updateMemberRole(
                                member,
                                role as "admin" | "member",
                              )
                            }
                            options={[
                              { value: "member", label: "Member" },
                              { value: "admin", label: "Admin" },
                            ]}
                            className="min-h-7 py-1.5"
                          />
                        </div>
                      ) : (
                        <span className="rounded-md border border-border bg-secondary px-2 py-1 text-[11px] font-medium capitalize text-subtle">
                          {member.role}
                        </span>
                      )}
                      {canManage && (
                        <button
                          onClick={() => void removeMember(member)}
                          className="inline-flex items-center gap-1.5 rounded-md border border-destructive/20 px-2.5 py-1 text-[11px] font-medium text-destructive transition-colors hover:bg-destructive/10"
                        >
                          <UserMinus size={12} /> Remove
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
              {invitations.map((invitation) => (
                <div
                  key={invitation.id}
                  className="flex items-center justify-between gap-4 rounded-xl border border-dashed border-warning/15 bg-warning/[0.025] px-4 py-3"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-warning/10 text-warning">
                      <Mail size={14} />
                    </div>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-foreground">
                        {invitation.email}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        Waiting for acceptance
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="rounded-md border border-warning/15 bg-warning/[0.06] px-2 py-1 text-[11px] font-medium text-warning">
                      Awaiting acceptance
                    </span>
                    <button
                      type="button"
                      aria-label={`Revoke invitation to ${invitation.email}`}
                      title="Revoke invitation"
                      onClick={() => void revokeInvitation(invitation)}
                      className="flex h-7 w-7 items-center justify-center rounded-md border border-border text-muted-foreground transition hover:border-destructive/25 hover:bg-destructive/10 hover:text-destructive focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-destructive/50"
                    >
                      <X size={13} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
          {memberPagination.total_pages > 1 && (
            <PaginationBar
              pagination={memberPagination}
              onPage={setMemberPage}
              pageSize={memberPagination.page_size}
              noun="member"
            />
          )}
        </div>

        <div className="mt-6 flex items-start gap-3 border-t border-border pt-5 text-sm leading-relaxed text-muted-foreground">
          <Shield size={15} className="mt-0.5 flex-shrink-0" />
          <p>
            {isOwner
              ? "Owners manage workspace access, assign admins, moderate applications, and can delete the workspace. Admins may remove unrelated applications, but cannot manage members or delete the workspace."
              : context.session.workspace.role === "admin"
                ? "Admins may remove applications that do not belong in the workspace. Workspace membership, invitations, and workspace deletion remain owner-only."
                : "Members may add applications, view everyone’s applications, and edit or delete only applications they authored."}
          </p>
        </div>
      </section>

      {isOwner && (
        <section className="mt-4 flex flex-col justify-between gap-4 rounded-2xl border border-destructive/20 bg-destructive/[0.04] p-5 sm:flex-row sm:items-center">
          <div>
            <h2 className="text-sm font-semibold text-foreground">
              Delete workspace
            </h2>
            <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
              Removes access for every member. Application records are retained
              for administrative recovery.
            </p>
          </div>
          <button
            onClick={() => void deleteWorkspace()}
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-2 text-xs font-semibold text-destructive transition-colors hover:bg-destructive/15"
          >
            <Trash size={14} /> Delete workspace
          </button>
        </section>
      )}
    </div>
  );
}

// The profile hub. Deleted applications live here too (the old /deleted page
// redirects to this page with the bin open).
/**
 * Pass the active identity/workspace and account actions to ProfileHub, including
 * development-only identity controls when enabled.
 */
function ProfilePage({ context }: { context: AppContext }) {
  const identity = context.developmentIdentity;
  return (
    <ProfileHub
      client={context.client}
      user={context.session.user}
      workspace={context.session.workspace}
      workspaces={context.workspaces}
      changePassword={context.changePassword}
      logout={context.logout}
      developerTools={
        identity ? (
          <div>
            <p className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-warning">
              <Shield size={13} /> Developer-only identity adapter
            </p>
            <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
              This build explicitly enables the development identity header.
              Cookie sessions take precedence in normal builds.
            </p>
            <select
              aria-label="Developer identity"
              className="mt-4 w-full max-w-sm rounded-lg border border-border bg-input px-3 py-2 text-sm text-foreground"
              value={identity.selectedUserId}
              onChange={(event) => identity.switchIdentity(event.target.value)}
            >
              {identity.identities.map((option) => (
                <option key={option.id} value={option.id}>
                  Switch to {option.label}
                </option>
              ))}
            </select>
          </div>
        ) : undefined
      }
    />
  );
}


/**
 * Provide recovery navigation when no signed-in browser route matches.
 */
function NotFoundPage() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-20">
      <EmptyState
        title="Page not found"
        description="That route does not exist in the ApplyHuddle workspace."
        action={
          <Link to="/">
            <PrimaryButton>Return to dashboard</PrimaryButton>
          </Link>
        }
      />
    </div>
  );
}

/** Older seeded-identity entry retained for development; App uses SecureIntegratedApp. */
export function LegacyDevelopmentIdentityApp() {
  const identities = useMemo(configuredDevelopmentIdentities, []);
  const identityStore = useMemo(
    () => createIdentityStore({ identities, storage: window.localStorage }),
    [identities],
  );
  const [selectedUserId, setSelectedUserId] = useState(identityStore.current());
  const [session, setSession] = useState<SessionState | null>(null);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [loading, setLoading] = useState(Boolean(selectedUserId));
  const [error, setError] = useState<unknown>();

  const client = useMemo(
    () =>
      createApiClient({
        baseUrl: import.meta.env.VITE_API_BASE_URL ?? "/api",
        developmentIdentity: { enabled: true, getUserId: () => selectedUserId },
      }),
    [selectedUserId],
  );

  const switchIdentity = (userId: string) => {
    identityStore.select(userId);
    setLoading(true);
    setSelectedUserId(userId);
    setSession(null);
    setWorkspaces([]);
    toast.success(
      `Switched to ${identities.find((identity) => identity.id === userId)?.label ?? "user"}.`,
    );
  };

  const refreshWorkspaces = useCallback(async () => {
    const response = await sessionApi.workspaces(client);
    setWorkspaces(response.items);
    return response.items;
  }, [client]);

  const switchWorkspace = (workspace: Workspace) => {
    if (!session) return;
    window.localStorage.setItem(
      `applytogether.workspace.${selectedUserId}`,
      workspace.id,
    );
    setSession({ ...session, workspace });
    toast.success(`Switched to ${workspace.name}.`);
  };

  useEffect(() => {
    if (!selectedUserId) return;
    let active = true;
    setLoading(true);
    Promise.all([authApi.currentUser(client), authApi.workspaces(client)])
      .then(([user, workspaceResponse]) => {
        if (!active) return;
        setWorkspaces(workspaceResponse.items);
        const preferredWorkspaceId = window.localStorage.getItem(
          `applytogether.workspace.${selectedUserId}`,
        );
        const workspace =
          workspaceResponse.items.find(
            (item) => item.id === preferredWorkspaceId,
          ) ?? workspaceResponse.items[0];
        if (!workspace) {
          throw new Error("This user does not have an active workspace.");
        }
        setSession({ user, workspace });
        setError(undefined);
      })
      .catch((caught: unknown) => {
        if (active) setError(caught);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [client, selectedUserId]);

  if (!selectedUserId) {
    return <IdentityGate identities={identities} onSelect={switchIdentity} />;
  }
  if (loading) {
    return (
      <div className="min-h-screen bg-background text-foreground">
        <LoadingState label="Discovering your workspace…" />
      </div>
    );
  }
  if (error || !session) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background p-6 text-foreground">
        <div className="w-full max-w-lg">
          <ErrorState error={error ?? new Error("Session could not be loaded.")} />
          <button
            className="mt-4 text-sm text-primary"
            onClick={() => {
              identityStore.clear();
              setSelectedUserId(null);
              setError(undefined);
            }}
          >
            Choose another development identity
          </button>
        </div>
      </div>
    );
  }

  return (
    <AppShell
      context={{
        client,
        identities,
        selectedUserId,
        session,
        workspaces,
        switchIdentity,
        switchWorkspace,
        refreshWorkspaces,
        logout: async () => undefined,
        changePassword: async () => undefined,
      }}
    />
  );
}

/**
 * Read one URL-encoded, JavaScript-readable cookie by name. This is used for CSRF proofs;
 * HTTP-only JWT cookies remain inaccessible here.
 */
function readCookie(name: string): string | null {
  const encodedName = `${encodeURIComponent(name)}=`;
  const value = document.cookie
    .split("; ")
    .find((entry) => entry.startsWith(encodedName))
    ?.slice(encodedName.length);
  return value ? decodeURIComponent(value) : null;
}

/**
 * Translate auth state into public routes, recovery screens, or the signed-in shell.
 * Maintains workspace selection separately from the restored session.
 */
function AuthenticatedApp({
  client,
  developmentIdentity,
}: {
  client: ApiClient;
  developmentIdentity?: DevelopmentIdentityControls;
}) {
  const auth = useAuth();
  const location = useLocation();
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [workspacesLoaded, setWorkspacesLoaded] = useState(false);
  const [activeWorkspaceId, setActiveWorkspaceId] = useState<string>();

  const refreshWorkspaces = useCallback(async () => {
    const response = await authApi.workspaces(client);
    setWorkspaces(response.items);
    setWorkspacesLoaded(true);
    return response.items;
  }, [client]);

  const switchWorkspace = useCallback((workspace: Workspace) => {
    setActiveWorkspaceId(workspace.id);
  }, []);

  useEffect(() => {
    if (auth.status !== "authenticated" || !auth.workspace) {
      setWorkspaces([]);
      setWorkspacesLoaded(false);
      setActiveWorkspaceId(undefined);
      return;
    }

    void refreshWorkspaces().then((items) => {
      setActiveWorkspaceId((current) =>
        current && items.some((workspace) => workspace.id === current)
          ? current
          : auth.workspace?.id,
      );
    });
  }, [auth.status, auth.workspace, refreshWorkspaces]);

  // Reset links work whether or not this browser is signed in (SEC-10).
  if (location.pathname === "/reset-password") {
    return <ResetPasswordPage onReset={auth.resetPassword} />;
  }
  if (location.pathname === "/privacy") return <PrivacyPage />;

  if (location.pathname === "/verify-email") {
    return (
      <VerifyEmailPage
        onVerify={auth.verifyEmail}
        onResend={auth.resendVerification}
      />
    );
  }

  if (auth.status === "initializing") {
    return (
      <div className="min-h-screen bg-background text-foreground">
        <LoadingState label="Restoring your secure session…" />
      </div>
    );
  }

  if (auth.status === "recoverable-error") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background p-6 text-foreground">
        <div className="w-full max-w-lg">
          <ErrorState
            error={auth.error ?? new Error("Session could not be restored.")}
            onRetry={() => void auth.retry()}
          />
        </div>
      </div>
    );
  }

  if (auth.status === "unauthenticated") {
    return (
      <SignedOutRoutes
        onLogin={auth.login}
        onSignup={auth.signup}
        onResend={auth.resendVerification}
        onRequestReset={auth.requestPasswordReset}
      />
    );
  }

  if (auth.user && (!auth.workspace || (workspacesLoaded && workspaces.length === 0))) {
    return (
      <main className="mx-auto max-w-2xl space-y-4 p-6">
        <h1 className="font-display text-3xl font-semibold">Your account</h1>
        <p>You do not have an active workspace.</p>
        <AccountData client={client} onDeleted={auth.logout} />
        <button className="text-primary underline" type="button" onClick={() => void auth.logout()}>
          Sign out
        </button>
      </main>
    );
  }

  if (!auth.user || !auth.workspace) {
    return (
      <div className="min-h-screen bg-background text-foreground">
        <LoadingState label="Loading your workspace…" />
      </div>
    );
  }

  if (location.pathname === "/login" || location.pathname === "/signup") {
    return <Navigate to="/" replace />;
  }

  const workspace =
    workspaces.find((item) => item.id === activeWorkspaceId) ?? auth.workspace;
  const availableWorkspaces = workspaces.length > 0 ? workspaces : [auth.workspace];

  return (
    <AppShell
      context={{
        client,
        session: { user: auth.user, workspace },
        workspaces: availableWorkspaces,
        switchWorkspace,
        refreshWorkspaces,
        developmentIdentity,
        logout: async () => {
          try {
            await auth.logout();
          } catch {
            // Clearing the local authenticated state remains intentional when
            // a best-effort server logout cannot complete.
          }
        },
        changePassword: auth.changePassword,
      }}
    />
  );
}

/** Assemble cookie/CSRF transport and the optional development identity adapter. */
function SecureIntegratedApp() {
  const developmentIdentityEnabled =
    import.meta.env.DEV &&
    import.meta.env.VITE_ENABLE_DEV_IDENTITY_SWITCHER === "true";
  const identities = useMemo(
    () => (developmentIdentityEnabled ? configuredDevelopmentIdentities() : []),
    [developmentIdentityEnabled],
  );
  const identityStore = useMemo(
    () =>
      developmentIdentityEnabled
        ? createIdentityStore({ identities, storage: window.localStorage })
        : null,
    [developmentIdentityEnabled, identities],
  );
  const [selectedUserId, setSelectedUserId] = useState<string | null>(
    () => identityStore?.current() ?? null,
  );

  const client = useMemo(
    () =>
      createApiClient({
        baseUrl: import.meta.env.VITE_API_BASE_URL ?? "/api",
        csrf: {
          cookieName: import.meta.env.VITE_CSRF_COOKIE_NAME ?? "applytogether_csrf",
          headerName: import.meta.env.VITE_CSRF_HEADER_NAME ?? "X-CSRF-Token",
          readCookie,
        },
        refreshCsrf: {
          cookieName:
            import.meta.env.VITE_REFRESH_CSRF_COOKIE_NAME ??
            "applytogether_refresh_csrf",
          headerName:
            import.meta.env.VITE_REFRESH_CSRF_HEADER_NAME ??
            "X-Refresh-CSRF-Token",
          readCookie,
        },
        developmentIdentity:
          developmentIdentityEnabled && selectedUserId
            ? { enabled: true, getUserId: () => selectedUserId }
            : undefined,
      }),
    [developmentIdentityEnabled, selectedUserId],
  );

  const switchIdentity = (userId: string) => {
    identityStore?.select(userId);
    setSelectedUserId(userId);
    toast.success(
      `Switched developer identity to ${identities.find((identity) => identity.id === userId)?.label ?? "user"}.`,
    );
  };
  const developmentIdentity =
    developmentIdentityEnabled && selectedUserId
      ? { identities, selectedUserId, switchIdentity }
      : undefined;

  return (
    <AuthProvider client={client}>
      <AuthenticatedApp client={client} developmentIdentity={developmentIdentity} />
    </AuthProvider>
  );
}

/**
 * Install the browser router, theme-aware toast host, and secure application boundary
 * once at the root.
 */
export default function App() {
  const theme = useTheme();
  return (
    <BrowserRouter>
      <Toaster
        position="top-right"
        theme={theme}
        toastOptions={{
          style: {
            background: "var(--popover)",
            border: "1px solid var(--border)",
            color: "var(--popover-foreground)",
            boxShadow: "var(--shadow-raised)",
            fontSize: "13px",
          },
        }}
      />
      <SecureIntegratedApp />
    </BrowserRouter>
  );
}
