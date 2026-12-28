# ApplyHuddle

A shared job-application tracker where a huddle keeps each other applying, and where each member finds postings that match them.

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

**Job board**:
One company's board on a hiring system such as Greenhouse, Lever or Ashby, where ApplyHuddle finds postings.
_Avoid_: Job source, feed, careers page
