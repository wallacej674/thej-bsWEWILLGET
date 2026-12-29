/**
 * Shared HTTP transport used by feature API adapters. Builds versioned URLs, sends cookies
 * and CSRF proofs, preserves backend error details, and shares one refresh attempt across
 * concurrent 401 responses. It does not store JWTs in JavaScript.
 */

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details: unknown;
  };
}

/**
 * Preserve HTTP status and domain code separately so pages can distinguish validation,
 * authentication, and connectivity failures.
 */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;

  constructor(status: number, code: string, message: string, details: unknown = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

/**
 * Names and reader for a readable CSRF proof cookie; it is separate from the HTTP-only
 * authentication token.
 */
interface CsrfConfig {
  cookieName: string;
  headerName: string;
  readCookie: (name: string) => string | null;
}

/**
 * Client construction dependencies. fetcher and cookie/identity readers can be injected
 * by tests without changing request behavior.
 */
interface ApiClientOptions {
  baseUrl: string;
  developmentIdentity?: {
    enabled: boolean;
    getUserId: () => string | null;
  };
  csrf?: CsrfConfig;
  refreshCsrf?: CsrfConfig;
  fetcher?: typeof fetch;
}

/**
 * Per-request payload/query and recovery controls. FormData passes through unchanged so
 * the browser chooses its multipart boundary.
 */
interface RequestOptions {
  body?: unknown;
  query?: Record<string, string | number | undefined | null>;
  includeCsrf?: boolean;
  retryOnUnauthorized?: boolean;
}

type RequestBehavior = Pick<RequestOptions, "includeCsrf" | "retryOnUnauthorized">;

/** Accept a server origin or the same-origin /api base; add the version once. */
function buildUrl(
  baseUrl: string,
  path: string,
  query?: RequestOptions["query"],
): string {
  const normalizedBase = baseUrl.replace(/\/+$/, "");
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const apiBase =
    normalizedBase === "/api"
      ? "/api/v1"
      : `${normalizedBase}/api/v1`;
  const url = new URL(`${apiBase}${normalizedPath}`, window.location.origin);

  Object.entries(query ?? {}).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      url.searchParams.set(key, String(value));
    }
  });

  return normalizedBase === "/api"
    ? `${url.pathname}${url.search}`
    : url.toString();
}

/**
 * Recognize the backend error shape before accessing it. Unknown/non-JSON responses use
 * the generic failure path instead of trusting their fields.
 */
function isErrorEnvelope(value: unknown): value is ApiErrorEnvelope {
  if (typeof value !== "object" || value === null || !("error" in value)) {
    return false;
  }
  const error = value.error;
  return (
    typeof error === "object" &&
    error !== null &&
    "code" in error &&
    typeof error.code === "string" &&
    "message" in error &&
    typeof error.message === "string"
  );
}

/** Build an isolated client; refresh coordination is shared within this instance. */
export function createApiClient({
  baseUrl,
  developmentIdentity,
  csrf,
  refreshCsrf,
  fetcher = fetch,
}: ApiClientOptions) {
  let refreshInFlight: Promise<void> | null = null;
  let authenticationFailureHandler: ((error: ApiError) => void) | undefined;

  // One HTTP attempt. Recovery belongs to request() so retries cannot recurse.
  async function execute<T>(
    method: string,
    path: string,
    options: RequestOptions = {},
  ): Promise<T> {
    const userId = developmentIdentity?.enabled
      ? developmentIdentity.getUserId()
      : null;
    const headers: Record<string, string> = { Accept: "application/json" };
    if (userId) {
      headers["X-User-Id"] = userId;
    }
    if (
      options.includeCsrf !== false &&
      ["POST", "PUT", "PATCH", "DELETE"].includes(method)
    ) {
      const csrfConfigs =
        path === "/auth/logout"
          ? [csrf, refreshCsrf]
          : [path === "/auth/refresh" ? refreshCsrf ?? csrf : csrf];
      for (const config of csrfConfigs) {
        const token = config?.readCookie(config.cookieName);
        if (config && token) headers[config.headerName] = token;
      }
    }

    if (options.body !== undefined) {
      if (!(options.body instanceof FormData)) {
        headers["Content-Type"] = "application/json";
      }
    }

    let response: Response;
    try {
      response = await fetcher(buildUrl(baseUrl, path, options.query), {
        method,
        headers,
        credentials: "include",
        body:
          options.body === undefined
            ? undefined
            : options.body instanceof FormData
              ? options.body
              : JSON.stringify(options.body),
      });
    } catch (error) {
      throw new ApiError(
        0,
        "network_error",
        "The API could not be reached. Check that the backend is running.",
        error,
      );
    }

    if (response.status === 204) {
      return undefined as T;
    }

    const contentType = response.headers.get("content-type") ?? "";
    const payload: unknown = contentType.includes("application/json")
      ? await response.json()
      : null;

    if (!response.ok) {
      if (isErrorEnvelope(payload)) {
        throw new ApiError(
          response.status,
          payload.error.code,
          payload.error.message,
          payload.error.details,
        );
      }
      throw new ApiError(
        response.status,
        "unexpected_response",
        "The API returned an unexpected response.",
      );
    }

    return payload as T;
  }

  function isAuthenticationEndpoint(path: string): boolean {
    return [
      "/auth/login",
      "/auth/refresh",
      "/auth/logout",
      "/auth/signup",
      "/auth/verify-email",
      "/auth/resend-verification",
    ].includes(path);
  }

  // Refresh rotates a cookie-backed credential. Sharing the pending promise
  // avoids concurrent requests racing to rotate the same refresh token.
  async function refresh(): Promise<void> {
    if (!refreshInFlight) {
      refreshInFlight = execute<void>("POST", "/auth/refresh").finally(() => {
        refreshInFlight = null;
      });
    }
    return refreshInFlight;
  }

  async function request<T>(
    method: string,
    path: string,
    options: RequestOptions = {},
  ): Promise<T> {
    try {
      return await execute<T>(method, path, options);
    } catch (error) {
      const shouldRefresh =
        error instanceof ApiError &&
        error.status === 401 &&
        options.retryOnUnauthorized !== false &&
        !isAuthenticationEndpoint(path);

      if (!shouldRefresh) {
        throw error;
      }

      try {
        await refresh();
      } catch {
        authenticationFailureHandler?.(error);
        throw error;
      }

      // Retry directly once: another 401 must reach the caller, not refresh again.
      return execute<T>(method, path, options);
    }
  }

  return {
    get: <T>(path: string, query?: RequestOptions["query"]) =>
      request<T>("GET", path, { query }),
    post: <T>(path: string, body?: unknown, behavior?: RequestBehavior) =>
      request<T>("POST", path, { body, ...behavior }),
    patch: <T>(path: string, body: unknown) =>
      request<T>("PATCH", path, { body }),
    put: <T>(path: string, body: unknown) =>
      request<T>("PUT", path, { body }),
    delete: (path: string, body?: unknown) => request<void>("DELETE", path, { body }),
    login: (credentials: { email: string; password: string }) =>
      request<void>("POST", "/auth/login", {
        body: credentials,
        includeCsrf: false,
        retryOnUnauthorized: false,
      }),
    refresh,
    logout: () => request<void>("POST", "/auth/logout", { retryOnUnauthorized: false }),
    setAuthenticationFailureHandler: (
      handler: ((error: ApiError) => void) | undefined,
    ) => {
      authenticationFailureHandler = handler;
    },
  };
}
