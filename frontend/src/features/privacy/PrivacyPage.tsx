/**
 * Public explanation of account/application data, deliberate review audiences, and account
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
        Résumé reviews share only the selected text and question you preview.
        Choose one teammate for a direct review, or publish a workspace review to
        the current members of your workspace. Its audience is fixed when you
        publish; members who join later cannot see that review. Your stored résumé,
        PDF and tailoring results are not included.
      </p>
      <p>
        People in a review’s audience can discuss it in comments while it is open.
        You can close your review to stop new comments while keeping its text,
        feedback and discussion readable. Deleting your review removes those
        contents for its entire audience. Comment authors and the review requester
        can delete individual comments.
      </p>
      <p>
        Direct reviews stay visible only to the requester and chosen teammate;
        workspace owners do not get access through their role. Cancelling a direct
        request removes the helper’s access. Removing a member also revokes their
        access to reviews shared with them; rejoining does not restore it.
      </p>
      <p>
        Posting recommendations go to the audience you choose. Your save/pass choices
        and personal actions are private. Weekly check-ins are shared with your huddle
        only when you publish them, including your application count and goal at publication.
      </p>
      <p>
        Everyone in your workspace can read its chat, including people who join later.
        You can delete your own messages, and workspace owners can delete any message.
        Your messages stay if you leave the workspace.
      </p>
      <p>
        You can download your data or delete your account in Profile. Account
        deletion removes your résumé and tailoring results and removes your
        identity, job links, and free-text notes from retained team application records.
        It also clears your chat messages, review requests, private actions, check-ins and recommendation
        reasons, along with discussion comments you wrote on other reviews. Completed
        direct review feedback you gave another member remains with their review
        under a deleted-account identity. Public posting details may remain in the huddle.
      </p>
      <Link to="/" className="text-primary underline">Back to ApplyHuddle</Link>
    </main>
  );
}
