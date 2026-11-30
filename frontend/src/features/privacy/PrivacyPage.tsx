/**
 * Public explanation of stored account/application data, workspace visibility, and account
 * data controls. App.tsx allows access regardless of authentication state.
 */

import { Link } from "react-router";

/**
 * Present the public data-visibility/account-controls explanation; its route is reachable
 * without an authenticated session.
 */
export function PrivacyPage() {
  return (
    <main className="mx-auto max-w-2xl space-y-4 p-6 text-foreground">
      <h1 className="font-display text-3xl font-semibold">Privacy</h1>
      <p>
        ApplyHuddle stores your account details and job applications. Active
        members of your workspace can see applications you share there.
      </p>
      <p>
        When you upload a résumé, ApplyHuddle extracts and stores its text.
        When you request résumé tailoring, ApplyHuddle sends the extracted
        text and job details to OpenAI for analysis with response storage
        disabled. Your résumé and tailoring results are private to your account.
      </p>
      <p>
        You can download your data or delete your account in Profile. Account
        deletion removes your résumé and tailoring results and removes your
        identity, job links, and free-text notes from retained team application records.
      </p>
      <Link to="/" className="text-primary underline">Back to ApplyHuddle</Link>
    </main>
  );
}
