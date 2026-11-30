/**
 * Check that the development identity store persists only configured seeded UUIDs and
 * discards a saved identity that is no longer allowed.
 */

import { describe, expect, it } from "vitest";

import { createIdentityStore } from "./identity";

/**
 * Implement the Storage interface with a Map so persistence and stale-ID cleanup can be
 * tested without shared browser storage.
 */
function memoryStorage(): Storage {
  const values = new Map<string, string>();
  return {
    get length() {
      return values.size;
    },
    clear: () => values.clear(),
    getItem: (key) => values.get(key) ?? null,
    key: (index) => [...values.keys()][index] ?? null,
    removeItem: (key) => values.delete(key),
    setItem: (key, value) => values.set(key, value),
  };
}

describe("development identity store", () => {
  it("persists only configured seeded user UUIDs", () => {
    const storage = memoryStorage();
    const store = createIdentityStore({
      storage,
      identities: [
        { id: "jonathan-uuid", label: "Jonathan" },
        { id: "kareem-uuid", label: "Kareem" },
      ],
    });

    store.select("kareem-uuid");

    expect(store.current()).toBe("kareem-uuid");
    expect(storage.getItem("applytogether.devUserId")).toBe("kareem-uuid");
    expect(() => store.select("unknown-uuid")).toThrow(
      "Unknown development identity.",
    );
  });

  it("discards a stale stored identity", () => {
    const storage = memoryStorage();
    storage.setItem("applytogether.devUserId", "removed-user");

    const store = createIdentityStore({
      storage,
      identities: [{ id: "jonathan-uuid", label: "Jonathan" }],
    });

    expect(store.current()).toBeNull();
    expect(storage.getItem("applytogether.devUserId")).toBeNull();
  });
});
