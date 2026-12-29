# ApplyHuddle

A shared job search where a huddle recommends postings, reviews selected résumé text, and keeps each other taking the next step. Applications record actual submissions.

## Language

### Postings and applications

**Posting**:
One job advertisement, identified by its posting key, or by its link when it has none.
_Avoid_: Discovered posting, found posting, listing, job ad

**Closed posting**:
A posting its job board no longer lists. A passed application deadline or old age alone doesn't close one.
_Avoid_: Expired posting, archived posting

**Application deadline**:
The last day to apply that a posting itself states. Most postings state none.
_Avoid_: Closing date, expiry date

**Posting key**:
A posting's identity on its job board: the hiring system, the company's board, and the job's number on that board. Different links to the same job share one posting key.
_Avoid_: Job ID, posting URL

**Application**:
A member's record that they applied to a posting.
_Avoid_: Tracked posting, saved posting

**Shared posting**:
A durable copy of public posting details in a huddle, recommended by a member with a reason. Sharing or saving it does not record an application.

**Résumé review**:
A request to review a fixed, previewed excerpt of résumé text, shared with one selected teammate or the workspace's current members. The requester chooses the audience before publishing. Closing stops replies and keeps the discussion readable; deletion removes the shared text and feedback.

**Review comment**:
A member's response in a résumé review discussion, visible to that review's chosen audience. Members can remove their own comments; the requester can remove comments or the whole review.

**Personal action**:
A private next step with an optional due date and explicit completion. An old application alone does not create a due action.

**Weekly check-in**:
A member's deliberately published progress, blocker and next commitment, with their application count and goal captured at publication.

**Chat message**:
A note in the workspace's one general chat, readable by every current member, including people who join later. It cannot be edited; its author or a workspace owner can delete it.
_Avoid_: Comment (that belongs to a résumé review)

**Job board**:
One company's board on a hiring system such as Greenhouse, Lever or Ashby, where ApplyHuddle finds postings.
_Avoid_: Job source, feed, careers page
