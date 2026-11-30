/**
 * Authentication endpoint contracts and adapters. Accepts a small client interface so
 * pages and AuthProvider can use cookie-backed login, signup, email verification, password
 * reset, and password changes without handling JWTs.
 */

import type { CurrentUser, Workspace } from "../applications/types";

/**
 * The small portion of the API client that the authentication boundary owns.
 * It deliberately excludes development-identity concerns and token handling.
 */
export interface AuthClient {
  get<T>(
    path: string,
    query?: Record<string, string | number | undefined | null>,
  ): Promise<T>;
  post<T>(
    path: string,
    body?: unknown,
    behavior?: AuthRequestBehavior,
  ): Promise<T>;
  setAuthenticationFailureHandler(
    handler: (() => void) | undefined,
  ): void;
}

/**
 * Opt-outs used by public credential endpoints: they must not require an existing CSRF
 * cookie or retry a rejected login through refresh.
 */
export interface AuthRequestBehavior {
  includeCsrf?: boolean;
  retryOnUnauthorized?: boolean;
}

/**
 * Password-login input only; tokens are transported by cookies and are never returned
 * into this object.
 */
export interface LoginCredentials {
  email: string;
  password: string;
}

/**
 * Browser naming for password-change fields; authApi translates them into the backend
 * snake_case contract.
 */
export interface ChangePasswordInput {
  currentPassword: string;
  newPassword: string;
}

/**
 * Local signup values plus an optional challenge proof. Confirm-password is UI validation
 * state and is not sent to the backend.
 */
export interface SignupInput {
  displayName: string;
  email: string;
  password: string;
  workspaceName: string;
  challengeToken?: string;
}

/**
 * One-time emailed token and replacement password for the public reset endpoint.
 */
export interface ResetPasswordInput {
  token: string;
  password: string;
}

/**
 * Generic acknowledgment used when revealing account existence would be inappropriate.
 */
export interface MessageResponse {
  message: string;
}

/**
 * Email verification acknowledgment; it does not contain or establish an authenticated
 * browser session.
 */
export interface VerificationResponse {
  status: "verified";
}

/**
 * Convenience session shape pairing the public user with an available workspace.
 */
export interface AuthenticatedSession {
  user: CurrentUser;
  workspace: Workspace;
}

/** Translate form naming into API payloads and keep public auth calls out of refresh recovery. */
export const authApi = {
  currentUser: (client: AuthClient) => client.get<CurrentUser>("/users/me"),
  workspaces: (client: AuthClient) =>
    client.get<{ items: Workspace[] }>("/workspaces"),
  // A rejected login is its own result, not a reason to refresh a prior session.
  login: (client: AuthClient, credentials: LoginCredentials) =>
    client.post<void>("/auth/login", credentials, {
      includeCsrf: false,
      retryOnUnauthorized: false,
    }),
  signup: (client: AuthClient, input: SignupInput) =>
    client.post<MessageResponse>(
      "/auth/signup",
      {
        display_name: input.displayName,
        email: input.email,
        password: input.password,
        workspace_name: input.workspaceName,
        ...(input.challengeToken ? { challenge_token: input.challengeToken } : {}),
      },
      {
        includeCsrf: false,
        retryOnUnauthorized: false,
      },
    ),
  verifyEmail: (client: AuthClient, token: string) =>
    client.post<VerificationResponse>(
      "/auth/verify-email",
      { token },
      {
        includeCsrf: false,
        retryOnUnauthorized: false,
      },
    ),
  resendVerification: (client: AuthClient, email: string) =>
    client.post<MessageResponse>(
      "/auth/resend-verification",
      { email },
      {
        includeCsrf: false,
        retryOnUnauthorized: false,
      },
    ),
  requestPasswordReset: (client: AuthClient, email: string) =>
    client.post<MessageResponse>(
      "/auth/forgot-password",
      { email },
      { includeCsrf: false, retryOnUnauthorized: false },
    ),
  resetPassword: (client: AuthClient, input: ResetPasswordInput) =>
    client.post<{ status: string }>(
      "/auth/reset-password",
      { token: input.token, password: input.password },
      { includeCsrf: false, retryOnUnauthorized: false },
    ),
  logout: (client: AuthClient) =>
    client.post<void>("/auth/logout", undefined, {
      retryOnUnauthorized: false,
    }),
  // This signed-in mutation uses normal CSRF handling; its success revokes sessions.
  changePassword: (client: AuthClient, input: ChangePasswordInput) =>
    client.post<void>("/auth/change-password", {
      current_password: input.currentPassword,
      new_password: input.newPassword,
    }),
};
