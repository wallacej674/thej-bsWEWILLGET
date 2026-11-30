/**
 * Shared UI primitive: Pulsing placeholder surface for loading views. Feature code
 * supplies business data and callbacks; see docs/codebase/frontend.md for the component
 * layer.
 */

import { cn } from "./utils";

/**
 * Provide a pulsing loading placeholder whose dimensions are supplied by the caller
 * className.
 */
function Skeleton({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="skeleton"
      className={cn("bg-accent animate-pulse rounded-md", className)}
      {...props}
    />
  );
}

export { Skeleton };
