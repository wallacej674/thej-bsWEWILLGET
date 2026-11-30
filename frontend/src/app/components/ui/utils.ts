/**
 * Shared UI primitive: Class-name composition helper: clsx handles conditional classes and
 * tailwind-merge resolves utility conflicts. Feature code supplies business data and
 * callbacks; see docs/codebase/frontend.md for the component layer.
 */

import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

/**
 * Compose conditional class names with clsx, then resolve conflicting Tailwind utilities
 * so caller overrides remain predictable.
 */
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
