/**
 * External React store for the saved light/dark preference. Synchronizes the HTML class,
 * native color scheme, local storage, and subscribers. public/theme-init.js applies the
 * same saved choice before React starts.
 */

import { useSyncExternalStore } from "react";

export type ThemeMode = "light" | "dark";

// Keep this key aligned with public/theme-init.js, which applies the saved
// mode before React mounts so the initial palette matches the stored choice.
export const THEME_STORAGE_KEY = "applytogether-theme";

/**
 * Read only the supported dark preference; unknown values and unavailable storage fall
 * back to light.
 */
function readStoredTheme(): ThemeMode {
  try {
    return window.localStorage.getItem(THEME_STORAGE_KEY) === "dark" ? "dark" : "light";
  } catch {
    return "light";
  }
}

/**
 * Apply the CSS class and native form-control color scheme together so browser controls
 * follow the selected palette.
 */
function applyTheme(mode: ThemeMode) {
  const root = document.documentElement;
  root.classList.toggle("dark", mode === "dark");
  root.style.colorScheme = mode;
}

let current: ThemeMode = typeof window === "undefined" ? "light" : readStoredTheme();
const listeners = new Set<() => void>();

/**
 * Expose the current in-memory snapshot for useSyncExternalStore.
 */
export function getTheme(): ThemeMode {
  return current;
}

/**
 * Update the DOM and memory first, persist best-effort, then notify subscribers even when
 * local storage is unavailable.
 */
export function setTheme(mode: ThemeMode) {
  current = mode;
  applyTheme(mode);
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, mode);
  } catch {
    // Storage can be unavailable (private windows); the choice still applies.
  }
  listeners.forEach((listener) => listener());
}

/**
 * Register one React store listener and return the exact unsubscribe cleanup for that
 * listener.
 */
function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** The active colour mode; re-renders when it changes. */
export function useTheme(): ThemeMode {
  return useSyncExternalStore(subscribe, getTheme, () => "light");
}
