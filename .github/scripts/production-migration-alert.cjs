// Metadata-only notifier: no database credential, artifacts, or failed-run code.
const { RECIPIENT, createAssignedAlert } = require('./assigned-alert.cjs');

module.exports = async function notify({ github, context }) {
  const { owner, repo } = context.repo;
  const repository = `${owner}/${repo}`;
  const test = context.eventName === 'workflow_dispatch';
  const run = context.payload.workflow_run;

  if (context.ref !== 'refs/heads/main') return null;
  if (!test && (
    context.eventName !== 'workflow_run' ||
    run?.name !== 'Production migrations' ||
    run.status !== 'completed' ||
    run.head_branch !== 'main' ||
    run.head_repository?.full_name !== repository ||
    !['push', 'workflow_dispatch'].includes(run.event) ||
    !run.conclusion || run.conclusion === 'success'
  )) return null;

  const id = test ? context.runId : run.id;
  const number = test ? context.runNumber : run.run_number;
  const attempt = test ? 1 : run.run_attempt;
  if (![id, number, attempt].every(value => Number.isSafeInteger(value) && value > 0)) {
    throw new Error('Invalid workflow run identity; notification not sent.');
  }
  const marker = `<!-- production-migration-alert:${test ? 'test' : 'failure'}:${id}:${attempt} -->`;
  const runUrl = `${context.serverUrl}/${repository}/actions/runs/${id}`;
  const title = test
    ? `[TEST] Production migration failure notifications (run ${number})`
    : `Production migrations failed: run ${number}, attempt ${attempt}`;
  const body = [
    marker,
    `@${RECIPIENT}`,
    '',
    test
      ? '**Notification test only. No migration failed and no database changes were made by this test.**'
      : `The **Production migrations** workflow on \`main\` completed with result **${run.conclusion}**.`,
    '',
    `[Open the ${test ? 'notification test' : 'production workflow'} run](${runUrl})`,
    ...(test ? [] : [`Release commit: \`${run.head_sha}\``]),
    '',
    test
      ? 'This assigned issue tests the same GitHub and email delivery used for production failures.'
      : 'Review the failed job, including backend validation if migration was skipped. Both Vercel production promotion gates remain required; do not bypass them.',
    '',
    'Recovery: follow the production database runbook in README.md. After a successful retry, close this issue.',
    'Delivery: GitHub Settings → Notifications → Participating, @mentions and custom must include both On GitHub and Email.',
  ].join('\n');

  return createAssignedAlert({ github, context, marker, title, body });
};
