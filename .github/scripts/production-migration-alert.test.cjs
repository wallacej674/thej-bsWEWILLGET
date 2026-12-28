const assert = require('node:assert/strict');
const test = require('node:test');
const notify = require('./production-migration-alert.cjs');

function fixture(patch = {}, pages = [[]]) {
  const created = [];
  const context = {
    repo: { owner: 'wallacej674', repo: 'thej-bsWEWILLGET' },
    ref: 'refs/heads/main', eventName: 'workflow_run', serverUrl: 'https://github.com',
    runId: 5678, runNumber: 10,
    payload: { workflow_run: {
      id: 1234, run_number: 9, run_attempt: 1,
      name: 'Production migrations', status: 'completed', conclusion: 'failure',
      event: 'push', head_branch: 'main', head_sha: 'a'.repeat(40),
      head_repository: { full_name: 'wallacej674/thej-bsWEWILLGET' },
      ...patch,
    } },
  };
  const github = {
    paginate: { iterator: async function* () {
      for (const data of pages) yield { data };
    } },
    rest: { issues: {
      listForRepo: () => {},
      create: async input => {
        created.push(input);
        return { data: { number: 99, html_url: 'https://github.com/issue/99',
          ...input, assignees: input.assignees.map(login => ({ login })) } };
      },
    } },
  };
  return { github, context, created };
}

test('a failed release assigns Jonathan an actionable alert without copying logs', async () => {
  const f = fixture();
  await notify(f);
  assert.equal(f.created.length, 1);
  assert.deepEqual(f.created[0].assignees, ['wallacej674']);
  assert.equal(f.created[0].labels, undefined); // Delivery does not depend on repository labels.
  assert.match(f.created[0].body, /actions\/runs\/1234/);
  assert.match(f.created[0].body, /backend validation/);
  assert.match(f.created[0].body, /do not bypass/);
});

test('timeouts, cancellations, and other blocked releases also alert', async () => {
  for (const conclusion of ['timed_out', 'cancelled', 'action_required', 'startup_failure', 'stale']) {
    const f = fixture({ conclusion });
    await notify(f);
    assert.equal(f.created.length, 1, conclusion);
  }
});

test('successful, unrelated, incomplete, and untrusted runs never alert', async () => {
  for (const patch of [
    { conclusion: 'success' }, { conclusion: null }, { name: 'Backend CI' },
    { status: 'in_progress' }, { head_branch: 'feature/test' },
    { event: 'pull_request' }, { head_repository: { full_name: 'someone/fork' } },
  ]) {
    const f = fixture(patch);
    assert.equal(await notify(f), null);
    assert.equal(f.created.length, 0);
  }
  const f = fixture();
  f.context.ref = 'refs/heads/feature/test';
  assert.equal(await notify(f), null);
  f.context.ref = 'refs/heads/main';
  f.context.eventName = 'pull_request';
  assert.equal(await notify(f), null);
});

test('rerunning the notifier finds the original alert even on later pages or closed', async () => {
  const existing = { number: 12, state: 'closed', assignees: [{ login: 'wallacej674' }],
    body: '<!-- production-migration-alert:failure:1234:1 -->' };
  const f = fixture({}, [[{ body: 'unrelated' }], [existing]]);
  assert.equal(await notify(f), existing);
  assert.equal(f.created.length, 0);
  f.context.payload.workflow_run.run_attempt = 2;
  await notify(f);
  assert.equal(f.created.length, 1);
  assert.match(f.created[0].title, /attempt 2/);
});

test('manual delivery tests are clearly labeled and restricted to main', async () => {
  const f = fixture();
  f.context.eventName = 'workflow_dispatch';
  f.context.payload = {};
  await notify(f);
  assert.match(f.created[0].title, /^\[TEST\]/);
  assert.match(f.created[0].body, /No migration failed/);
  assert.match(f.created[0].body, /actions\/runs\/5678/);
  f.context.ref = 'refs/heads/feature/test';
  assert.equal(await notify(f), null);
  assert.equal(f.created.length, 1);
});

test('invalid identity and unsuccessful delivery fail visibly', async () => {
  await assert.rejects(notify(fixture({ id: undefined })), /Invalid workflow run identity/);
  const f = fixture();
  f.github.rest.issues.create = async () => { throw new Error('API unavailable'); };
  await assert.rejects(notify(f), /API unavailable/);
  f.github.rest.issues.create = async () => ({ data: { number: 100, assignees: [] } });
  await assert.rejects(notify(f), /without its required recipient/);
});
