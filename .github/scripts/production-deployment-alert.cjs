const { RECIPIENT, createAssignedAlert } = require('./assigned-alert.cjs');

const PROJECTS = new Map([
  ['thej-bs-wewillget', 'API'],
  ['thej-bs-wewillget-lss1', 'Frontend'],
]);
const DASHBOARD = 'https://vercel.com/jonathan-s-team1';
const FAILURE_EVENTS = new Set(['vercel.deployment.error', 'vercel.deployment.failed']);

module.exports = async function notify({ github, context }) {
  if (context.ref !== 'refs/heads/main') return null;
  const test = context.eventName === 'workflow_dispatch';
  const payload = context.payload.client_payload;
  const project = test ? context.payload.inputs?.project : payload?.project?.name;
  const label = PROJECTS.get(project);

  if (!test && (
    context.eventName !== 'repository_dispatch' ||
    !FAILURE_EVENTS.has(context.payload.action) ||
    context.payload.sender?.login !== 'vercel[bot]' ||
    context.payload.sender?.type !== 'Bot' ||
    context.payload.repository?.full_name !== `${context.repo.owner}/${context.repo.repo}` ||
    payload?.environment !== 'production' || !label ||
    !['error', 'failed'].includes(payload.state?.type) ||
    payload.state?.detail === 'deployment_deleted'
  )) return null;
  if (!label) throw new Error('Select one of the two production projects for the delivery test.');

  let key;
  let deploymentUrl = `${DASHBOARD}/${project}/deployments`;
  if (test) {
    if (!Number.isSafeInteger(context.runId) || context.runId <= 0) {
      throw new Error('Invalid notification test identity.');
    }
    key = `test:${project}:${context.runId}`;
  } else {
    if (!/^prj_[A-Za-z0-9]+$/.test(payload.project.id) ||
        !/^[a-f0-9]{40}$/i.test(payload.git?.sha) ||
        (payload.id != null && !/^dpl_[A-Za-z0-9]+$/.test(payload.id))) {
      throw new Error('Invalid Vercel deployment identity; notification not sent.');
    }
    // Vercel may fail before creating a deployment; those events have no id/url.
    key = `failure:${payload.project.id}:${payload.id ?? `commit-${payload.git.sha}`}`;
    if (payload.id) deploymentUrl = `${DASHBOARD}/${project}/${payload.id.slice(4)}`;
  }
  const marker = `<!-- production-deployment-alert:${key} -->`;
  const title = test
    ? `[TEST] Production deployment failure notifications: ${label} (${context.runId})`
    : `Production deployment failed: ${label} (${payload.git.sha.slice(0, 7)})`;
  const repository = `${context.serverUrl}/${context.repo.owner}/${context.repo.repo}`;
  const body = [
    marker, `@${RECIPIENT}`, '',
    test
      ? '**Notification test only. No production deployment failed and this test does not deploy or modify the database.**'
      : `The **${label}** production deployment for \`${project}\` failed.`,
    '',
    `[Open ${test ? 'the production project' : 'the failed deployment'} in Vercel](${deploymentUrl})`,
    ...(test ? [
      `[Open the notification test run](${repository}/actions/runs/${context.runId})`,
    ] : [
      `[Release commit: ${payload.git.sha}](${repository}/commit/${payload.git.sha})`,
      `Vercel result: \`${payload.state.type}\`${payload.state.detail ? ` (\`${String(payload.state.detail).replace(/[^a-z_]/g, '')}\`)` : ''}.`,
    ]),
    '',
    test
      ? 'This assigned issue uses the same GitHub and email delivery as real deployment failures.'
      : 'Review the Vercel build logs and deployment checks, correct the cause, and redeploy. Keep both production migration gates required; do not bypass them. Close this issue after recovery.',
    '',
    `[Production deployment alert runbook](${repository}/blob/main/README.md#production-deployment-failure-alerts)`,
  ].join('\n');
  return createAssignedAlert({ github, context, marker, title, body });
};
