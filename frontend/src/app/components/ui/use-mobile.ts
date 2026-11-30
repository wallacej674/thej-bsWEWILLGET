/**
 * Shared UI primitive: React matchMedia hook for the shared sidebar mobile breakpoint;
 * subscribes to viewport changes. Feature code supplies business data and callbacks; see
 * docs/codebase/frontend.md for the component layer.
 */

import * as React from "react";

const MOBILE_BREAKPOINT = 768;

/**
 * Subscribe to the shared mobile breakpoint through matchMedia and remove the listener on
 * unmount; browser measurement updates React state.
 */
export function useIsMobile() {
  const [isMobile, setIsMobile] = React.useState<boolean | undefined>(
    undefined,
  );

  React.useEffect(() => {
    const mql = window.matchMedia(`(max-width: ${MOBILE_BREAKPOINT - 1}px)`);
    const onChange = () => {
      setIsMobile(window.innerWidth < MOBILE_BREAKPOINT);
    };
    mql.addEventListener("change", onChange);
    setIsMobile(window.innerWidth < MOBILE_BREAKPOINT);
    return () => mql.removeEventListener("change", onChange);
  }, []);

  return !!isMobile;
}
