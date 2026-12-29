const { RECIPIENT, createAssignedAlert } = require('./assigned-alert.cjs');
const { checkProduction, WEBSITE, API } = require('./production-uptime-probes.cjs');
const DOWN = '<!-- production-uptime-state:down -->';
const RECOVERED = '<!-- production-uptime-state:recovered -->';

async function botIssues(github, context) {
  const issues = [];
  for await (const page of github.paginate.iterator(github.rest.issues.listForRepo, {
    ...context.repo, state: 'all', creator: 'github-actions[bot]',
    sort: 'created', direction: 'desc', per_page: 100,
    headers: { 'Cache-Control': 'no-cache' },
  })) issues.push(...page.data.filter(issue => !issue.pull_request));
  return issues;
}

async function recordResults({ github, context, results, namespace, now, attempt, knownIssues }) {
  const issues = knownIssues ?? await botIssues(github, context);
  const repository = `${context.serverUrl}/${context.repo.owner}/${context.repo.repo}`;
  const runUrl = `${repository}/actions/runs/${context.runId}`;
  const test = namespace !== 'live';
  const actions = [];
  for (const result of results) {
    const monitorMarker = `<!-- production-uptime-monitor:${namespace}:${result.id} -->`;
    // A manually closed incident remains active until a real healthy check clears it.
    const incident = issues.find(issue => issue.body?.includes(monitorMarker) && issue.body.includes(DOWN));
    if (!result.healthy && !incident) {
      // A delivery-test replay must not reopen or duplicate its completed test.
      if (test && issues.some(issue => issue.body?.includes(monitorMarker))) continue;
      const marker = `<!-- production-uptime-incident:${namespace}:${result.id}:${context.runId}:${attempt} -->`;
      const title = `${test ? '[TEST] ' : ''}Production uptime alert: ${result.label}`;
      const body = [marker, monitorMarker, DOWN, `@${RECIPIENT}`, '',
        test ? '**Notification test only. Production was not taken down or changed.**'
          : `The production **${result.label}** check failed twice, with a 20-second retry delay.`,
        '', `[Checked service](${result.url})`, `Result: \`${result.detail}\`.`,
        `Observed at: ${now().toISOString()}.`, `[Open the monitoring run](${runUrl})`, '',
        'This incident suppresses repeat outage alerts until a healthy check confirms recovery.',
        'The monitor will post a recovery notice and close this issue automatically. Closing it manually does not reset the outage.',
        `[Uptime monitoring runbook](${repository}/blob/main/README.md#production-uptime-alerts)`,
      ].join('\n');
      const issue = await createAssignedAlert({ github, context, marker, title, body });
      issues.push(issue);
      actions.push({ monitor: result.id, action: 'alert', issue: issue.number });
    } else if (result.healthy && incident) {
      if (!incident.assignees?.some(user => user.login === RECIPIENT)) throw new Error('Uptime incident is missing its recipient.');
      const recoveryMarker = `<!-- production-uptime-recovery:${incident.number} -->`;
      let delivered = false;
      for await (const page of github.paginate.iterator(github.rest.issues.listComments, {
        ...context.repo, issue_number: incident.number, per_page: 100,
      })) if (page.data.some(comment => comment.user?.login === 'github-actions[bot]' && comment.body?.includes(recoveryMarker))) delivered = true;
      // Comment first, then resolve durable state. A failed update can retry safely.
      if (!delivered) await github.rest.issues.createComment({
        ...context.repo, issue_number: incident.number,
        body: [recoveryMarker, `@${RECIPIENT}`, '',
          test ? `**[TEST] Recovered: ${result.label}.** Simulated healthy result.`
            : `**Recovered: ${result.label}.** The current health checks pass.`,
          test ? 'This completes the simulated notification test; no real outage was created.' : `Confirmed at ${now().toISOString()}.`,
          `[Open the recovery check](${runUrl})`,
        ].join('\n'),
      });
      const { data: updated } = await github.rest.issues.update({
        ...context.repo, issue_number: incident.number, state: 'closed', state_reason: 'completed',
        body: incident.body.replace(DOWN, RECOVERED),
      });
      Object.assign(incident, updated);
      actions.push({ monitor: result.id, action: 'recovered', issue: incident.number });
    } else actions.push({ monitor: result.id, action: result.healthy ? 'healthy' : 'outage_already_reported' });
  }
  return actions;
}

async function monitor({ github, context, probe = checkProduction, now = () => new Date(), attempt = 1 }) {
  if (context.ref !== 'refs/heads/main') return null;
  if (!Number.isSafeInteger(context.runId) || context.runId <= 0) throw new Error('Invalid monitoring run identity.');
  if (!Number.isSafeInteger(attempt) || attempt <= 0) throw new Error('Invalid monitoring attempt.');
  const manual = context.eventName === 'workflow_dispatch';
  const deployment = context.eventName === 'repository_dispatch' &&
    context.payload.sender?.login === 'vercel[bot]' && context.payload.sender?.type === 'Bot' &&
    ['vercel.deployment.success', 'vercel.deployment.promoted'].includes(context.payload.action) &&
    context.payload.client_payload?.environment === 'production' &&
    ['thej-bs-wewillget', 'thej-bs-wewillget-lss1'].includes(context.payload.client_payload?.project?.name);
  if (!manual && context.eventName !== 'schedule' && !deployment) return null;
  if (manual && !['check', 'test-alert'].includes(context.payload.inputs?.mode)) throw new Error('Unknown monitoring mode.');
  if (manual && context.payload.inputs.mode === 'test-alert') {
    const namespace = `test-${context.runId}`;
    // Keep creation responses: GitHub's issue list can lag immediately after writes.
    const knownIssues = await botIssues(github, context);
    const results = [
      { id: 'website', label: 'Website', url: WEBSITE },
      { id: 'api', label: 'API', url: `${API}/health/db` },
    ].map(result => ({ ...result, healthy: false, detail: 'simulated_outage', attempts: 2 }));
    const down = await recordResults({ github, context, results, namespace, now, attempt, knownIssues });
    const recovered = await recordResults({ github, context, namespace, now, attempt, knownIssues,
      results: results.map(result => ({ ...result, healthy: true })) });
    return { test: true, actions: [...down, ...recovered] };
  }
  const results = await probe();
  if (results.length !== 2 || new Set(results.map(result => result.id)).size !== 2 ||
      !results.every(result => ['website', 'api'].includes(result.id) && typeof result.healthy === 'boolean')) {
    throw new Error('Incomplete production health check results.');
  }
  const actions = await recordResults({ github, context, results, namespace: 'live', now, attempt });
  return { test: false, results, actions };
}

module.exports = { monitor };
