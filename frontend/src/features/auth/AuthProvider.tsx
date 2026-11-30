/**
 * Shared authentication state machine and action context. Restores the user before
 * requesting workspaces, distinguishes signed-out from recoverable connection failures,
 * and invalidates stale restoration results after logout or a newer attempt.
 */

import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import {
  authApi,
  type AuthClient,
  type AuthenticatedSession,
  type ChangePasswordInput,
  type LoginCredentials,
  type MessageResponse,
  type ResetPasswordInput,
  type SignupInput,
  type VerificationResponse,
} from "./authApi";

/**
 * Initialization and recoverable failures are separate from signed-out state so
 * connection errors do not masquerade as rejected credentials.
 */
export type AuthStatus =
  | "initializing"
  | "authenticated"
  | "unauthenticated"
  | "recoverable-error";

/**
 * Current authentication snapshot. User/workspace data is meaningful only after
 * successful restoration.
 */
export interface AuthState {
  status: AuthStatus;
  user?: AuthenticatedSession["user"];
  workspace?: AuthenticatedSession["workspace"];
  error?: unknown;
}

export interface LoginOptions {
  /**
   * Runs once the credentials are accepted, before the session loads and the
   * sign-in page is replaced, so the page can show that sign in worked.
   */
  onAccepted?(): Promise<void> | void;
}

/**
 * Public auth boundary consumed by pages: state, a small HTTP client, and session/account
 * actions.
 */
export interface AuthContextValue extends AuthState {
  client: AuthClient;
  login(credentials: LoginCredentials, options?: LoginOptions): Promise<void>;
  signup(input: SignupInput): Promise<MessageResponse>;
  verifyEmail(token: string): Promise<VerificationResponse>;
  resendVerification(email: string): Promise<MessageResponse>;
  requestPasswordReset(email: string): Promise<MessageResponse>;
  resetPassword(input: ResetPasswordInput): Promise<void>;
  logout(): Promise<void>;
  changePassword(input: ChangePasswordInput): Promise<void>;
  retry(): Promise<void>;
}

interface AuthProviderProps {
  client: AuthClient;
  children: ReactNode;
}

const AuthContext = createContext<AuthContextValue | null>(null);

/**
 * Identify a missing/expired session by HTTP status without assuming every thrown value
 * is an ApiError instance.
 */
function isUnauthorized(error: unknown): boolean {
  return (
    typeof error === "object" &&
    error !== null &&
    "status" in error &&
    error.status === 401
  );
}

/**
 * Own session restoration and auth actions for the component tree. Sequence counters
 * discard stale responses and a shared promise coalesces duplicate login attempts.
 */
export function AuthProvider({ client, children }: AuthProviderProps) {
  const [state, setState] = useState<AuthState>({ status: "initializing" });
  const restoreSequence = useRef(0);
  const loginInFlight = useRef<Promise<void> | null>(null);

  const clearAuthenticatedState = useCallback(() => {
    restoreSequence.current += 1;
    setState({ status: "unauthenticated" });
  }, []);

  const restoreSession = useCallback(async (): Promise<void> => {
    // A new attempt supersedes every earlier response, including one that
    // finishes after logout has cleared the authenticated state.
    const sequence = ++restoreSequence.current;
    setState({ status: "initializing" });

    try {
      // The user lookup intentionally precedes the workspace request: neither
      // application data nor workspace membership is requested before auth.
      const user = await authApi.currentUser(client);
      const workspaces = await authApi.workspaces(client);
      const workspace = workspaces.items[0];

      if (sequence !== restoreSequence.current) return;

      setState({ status: "authenticated", user, workspace });
    } catch (error) {
      if (sequence !== restoreSequence.current) return;
      setState(
        isUnauthorized(error)
          ? { status: "unauthenticated" }
          : { status: "recoverable-error", error },
      );
    }
  }, [client]);

  const login = useCallback(
    (credentials: LoginCredentials, options?: LoginOptions): Promise<void> => {
      // Repeated clicks share one credential attempt and acceptance callback.
      if (loginInFlight.current) return loginInFlight.current;

      const attempt = (async () => {
        try {
          await authApi.login(client, credentials);
          await options?.onAccepted?.();
          await restoreSession();
        } finally {
          loginInFlight.current = null;
        }
      })();

      loginInFlight.current = attempt;
      return attempt;
    },
    [client, restoreSession],
  );

  const logout = useCallback(async (): Promise<void> => {
    try {
      await authApi.logout(client);
    } finally {
      // Local navigation must leave the signed-in tree even if server logout
      // fails; server-side cookie/session expiry remains a separate concern.
      clearAuthenticatedState();
    }
  }, [client, clearAuthenticatedState]);

  const signup = useCallback(
    (input: SignupInput) => authApi.signup(client, input),
    [client],
  );

  const verifyEmail = useCallback(
    (token: string) => authApi.verifyEmail(client, token),
    [client],
  );

  const resendVerification = useCallback(
    (email: string) => authApi.resendVerification(client, email),
    [client],
  );

  const requestPasswordReset = useCallback(
    (email: string) => authApi.requestPasswordReset(client, email),
    [client],
  );

  const resetPassword = useCallback(
    async (input: ResetPasswordInput): Promise<void> => {
      await authApi.resetPassword(client, input);
    },
    [client],
  );

  const changePassword = useCallback(
    async (input: ChangePasswordInput): Promise<void> => {
      await authApi.changePassword(client, input);
      // A successful change revokes server sessions, so the next view must be
      // the sign-in boundary even if the old access cookie remains briefly.
      clearAuthenticatedState();
    },
    [client, clearAuthenticatedState],
  );

  useEffect(() => {
    client.setAuthenticationFailureHandler(clearAuthenticatedState);
    return () => client.setAuthenticationFailureHandler(undefined);
  }, [client, clearAuthenticatedState]);

  useEffect(() => {
    void restoreSession();
    return () => {
      restoreSequence.current += 1;
    };
  }, [restoreSession]);

  const value = useMemo<AuthContextValue>(
    () => ({
      ...state,
      client,
      login,
      signup,
      verifyEmail,
      resendVerification,
      requestPasswordReset,
      resetPassword,
      logout,
      changePassword,
      retry: restoreSession,
    }),
    [
      changePassword,
      client,
      login,
      logout,
      requestPasswordReset,
      resendVerification,
      resetPassword,
      restoreSession,
      signup,
      state,
      verifyEmail,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// This hook intentionally shares the provider module so the authentication
// boundary keeps one public import surface.
/**
 * Require an enclosing AuthProvider and expose its shared auth state/actions to pages;
 * fail immediately when mounted outside the boundary.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return context;
}
