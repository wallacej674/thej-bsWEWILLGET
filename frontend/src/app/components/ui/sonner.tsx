/**
 * Shared UI primitive: Sonner toast-host adapter using next-themes; the active App.tsx
 * also configures its own Sonner host. Feature code supplies business data and callbacks;
 * see docs/codebase/frontend.md for the component layer.
 */

"use client";

import { useTheme } from "next-themes";
import { Toaster as Sonner, ToasterProps } from "sonner";

/**
 * Adapt the next-themes value and shared CSS tokens to a Sonner toast host. App.tsx
 * separately creates the active application toast host.
 */
const Toaster = ({ ...props }: ToasterProps) => {
  const { theme = "system" } = useTheme();

  return (
    <Sonner
      theme={theme as ToasterProps["theme"]}
      className="toaster group"
      style={
        {
          "--normal-bg": "var(--popover)",
          "--normal-text": "var(--popover-foreground)",
          "--normal-border": "var(--border)",
        } as React.CSSProperties
      }
      {...props}
    />
  );
};

export { Toaster };
