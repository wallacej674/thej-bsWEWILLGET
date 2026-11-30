/**
 * Cloudflare Turnstile integration for signup. Shares script loading, mounts and removes
 * the widget, and reports challenge tokens or expiry to the form; the backend verifies the
 * proof.
 */

import { useEffect, useRef, useState } from "react";

interface Turnstile {
  render(container: HTMLElement, options: {
    sitekey: string;
    action: string;
    callback(token: string): void;
    "expired-callback"(): void;
    "error-callback"(): void;
  }): string;
  remove(id: string): void;
}

const scriptUrl = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
let loading: Promise<Turnstile> | undefined;

/**
 * Share one script-loading promise across mounted challenges. Failed loads clear the
 * cached promise and script so a later attempt can retry.
 */
function loadWidget(): Promise<Turnstile> {
  const cloudflare = window as Window & { turnstile?: Turnstile };
  if (cloudflare.turnstile) return Promise.resolve(cloudflare.turnstile);
  // Several forms can request the widget before the script has finished.
  // One shared promise avoids appending duplicate external scripts.
  loading ??= new Promise<Turnstile>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = scriptUrl;
    script.async = true;
    script.onload = () => {
      if (cloudflare.turnstile) resolve(cloudflare.turnstile);
      else reject(new Error("Signup challenge unavailable"));
    };
    script.onerror = () => reject(new Error("Signup challenge unavailable"));
    document.head.appendChild(script);
  }).catch((error: unknown) => {
    loading = undefined;
    document.querySelector(`script[src="${scriptUrl}"]`)?.remove();
    throw error;
  });
  return loading;
}

/**
 * Mount a challenge widget and clear its proof when expired, failed, or unmounted. The
 * active flag prevents a late script load from mounting an abandoned widget.
 */
export function SignupChallenge({
  siteKey,
  onToken,
}: {
  siteKey: string;
  onToken(token: string | undefined): void;
}) {
  const container = useRef<HTMLDivElement>(null);
  const [unavailable, setUnavailable] = useState(false);
  useEffect(() => {
    let active = true;
    let cleanup: (() => void) | undefined;
    loadWidget().then((widget) => {
      // Loading can finish after unmount; never attach to a stale container.
      if (!active || !container.current) return;
      const id = widget.render(container.current, {
        sitekey: siteKey,
        action: "signup",
        callback: (token) => { if (active) onToken(token); },
        "expired-callback": () => { if (active) onToken(undefined); },
        "error-callback": () => { if (active) onToken(undefined); },
      });
      cleanup = () => widget.remove(id);
    }).catch(() => { if (active) setUnavailable(true); });
    return () => {
      active = false;
      cleanup?.();
      onToken(undefined);
    };
  }, [siteKey, onToken]);

  return (
    <div className="mt-4">
      <div ref={container} />
      {unavailable && <p role="alert">The security check could not load. Reload to try again.</p>}
    </div>
  );
}
