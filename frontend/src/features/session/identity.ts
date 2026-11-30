/**
 * Explicit development-only identity adapter. Persists only configured seeded user IDs and
 * discards stale selections. SecureIntegratedApp enables it only with development mode and
 * an opt-in flag; normal login uses cookies.
 */

export interface DevelopmentIdentity {
  id: string;
  label: string;
}

interface IdentityStoreOptions {
  identities: DevelopmentIdentity[];
  storage: Storage;
}

const STORAGE_KEY = "applytogether.devUserId";

/**
 * Build a development identity store around an injected Storage. Only configured IDs may
 * be selected, and stale saved IDs are discarded.
 */
export function createIdentityStore({
  identities,
  storage,
}: IdentityStoreOptions) {
  const allowedIds = new Set(identities.map((identity) => identity.id));

  function current(): string | null {
    const stored = storage.getItem(STORAGE_KEY);
    if (stored && !allowedIds.has(stored)) {
      storage.removeItem(STORAGE_KEY);
      return null;
    }
    return stored;
  }

  function select(userId: string): void {
    if (!allowedIds.has(userId)) {
      throw new Error("Unknown development identity.");
    }
    storage.setItem(STORAGE_KEY, userId);
  }

  function clear(): void {
    storage.removeItem(STORAGE_KEY);
  }

  return { clear, current, identities, select };
}

/**
 * Read the optional seeded IDs from public build configuration and drop blank entries
 * before presenting the development switcher.
 */
export function configuredDevelopmentIdentities(): DevelopmentIdentity[] {
  return [
    { id: import.meta.env.VITE_JONATHAN_USER_ID ?? "", label: "Jonathan" },
    { id: import.meta.env.VITE_KAREEM_USER_ID ?? "", label: "Kareem" },
  ].filter((identity) => identity.id.trim().length > 0);
}
