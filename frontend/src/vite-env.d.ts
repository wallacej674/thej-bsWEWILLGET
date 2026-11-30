/// <reference types="vite/client" />
/**
 * Type declarations for Vite client globals and project environment variables. These
 * declarations assist TypeScript; Vite still loads the actual values at development
 * startup or build time.
 */


// Public build inputs only. This declaration checks usage; it does not load
// variables or make values secret. The example environment documents defaults.
interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string;
  readonly VITE_TURNSTILE_SITE_KEY?: string;
  readonly VITE_JONATHAN_USER_ID?: string;
  readonly VITE_KAREEM_USER_ID?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
