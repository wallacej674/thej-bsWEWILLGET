// Shared GitHub/email delivery. No external credentials or application data.
const RECIPIENT = 'wallacej674';

function requireRecipient(issue) {
  if (!issue.assignees?.some(user => user.login === RECIPIENT)) {
    throw new Error(`Alert issue ${issue.number} was created without its required recipient.`);
  }
  return issue;
}

async function createAssignedAlert({ github, context, marker, title, body }) {
  const { owner, repo } = context.repo;
  // Include closed issues: replaying an event must not repeat a delivered alert.
  for await (const page of github.paginate.iterator(github.rest.issues.listForRepo, {
    owner, repo, state: 'all', creator: 'github-actions[bot]', per_page: 100,
  })) {
    const existing = page.data.find(issue => !issue.pull_request && issue.body?.includes(marker));
    if (existing) return requireRecipient(existing);
  }
  const { data: issue } = await github.rest.issues.create({
    owner, repo, title, body, assignees: [RECIPIENT],
  });
  return requireRecipient(issue);
}

module.exports = { RECIPIENT, createAssignedAlert };
