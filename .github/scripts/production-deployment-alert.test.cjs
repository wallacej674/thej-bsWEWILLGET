const assert = require('node:assert/strict');
const test = require('node:test');
const notify = require('./production-deployment-alert.cjs');

function fixture(patch = {}, pages = [[]]) {
  const created = [];
  const context = {
    repo: { owner: 'wallacej674', repo: 'thej-bsWEWILLGET' },
    ref: 'refs/heads/main', eventName: 'repository_dispatch',
    serverUrl: 'https://github.com', runId: 5678,
    payload: {
      action: 'vercel.deployment.error',
      repository: { full_name: 'wallacej674/thej-bsWEWILLGET' },
      sender: { login: 'vercel[bot]', type: 'Bot' },
      client_payload: {
        environment: 'production', project: { name: 'thej-bs-wewillget', id: 'prj_API123' },
        id: 'dpl_ABC123', git: { sha: 'a'.repeat(40), ref: 'main' },
        state: { type: 'error' }, ...patch,
      },
    },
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

test('either production project sends an assigned alert with its own deployment link', async () => {
  for (const [name, label] of [['thej-bs-wewillget', 'API'], ['thej-bs-wewillget-lss1', 'Frontend']]) {
    const f = fixture({ project: { name, id: 'prj_PROJECT1' } });
    await notify(f);
    assert.equal(f.created.length, 1);
    assert.deepEqual(f.created[0].assignees, ['wallacej674']);
    assert.ok(f.created[0].title.includes(label));
    assert.ok(f.created[0].body.includes(`${name}/ABC123`));
    assert.match(f.created[0].body, /do not bypass/);
  }
});

test('failures before a deployment exists link the project and release commit', async () => {
  const f = fixture({ id: undefined, state: { type: 'failed', detail: 'aliasing_failed' },
    error: 'Private provider error text must not be copied into an issue.' });
  f.context.payload.action = 'vercel.deployment.failed';
  await notify(f);
  assert.match(f.created[0].body, /thej-bs-wewillget\/deployments/);
  assert.match(f.created[0].body, /aliasing_failed/);
  assert.match(f.created[0].body, /\/commit\/aaaaaaaa/);
  assert.doesNotMatch(f.created[0].body, /Private provider error/);
});

test('previews, other projects, normal lifecycle events, and deletion do not alert', async () => {
  for (const patch of [
    { environment: 'preview' }, { environment: 'staging' },
    { project: { name: 'unrelated-project', id: 'prj_OTHER1' } },
    { state: { type: 'success' } }, { state: { type: 'pending' } },
    { state: { type: 'canceled' } }, { state: { type: 'ignored' } },
    { state: { type: 'skipped' } }, { state: { type: 'error', detail: 'deployment_deleted' } },
  ]) {
    const f = fixture(patch);
    assert.equal(await notify(f), null);
    assert.equal(f.created.length, 0);
  }
  const f = fixture();
  f.context.payload.action = 'vercel.deployment.success';
  assert.equal(await notify(f), null);
});

test('non-Vercel senders, different repositories, and non-main workflow code cannot alert', async () => {
  for (const sender of [{ login: 'someone', type: 'User' }, { login: 'vercel[bot]', type: 'User' }]) {
    const f = fixture();
    f.context.payload.sender = sender;
    assert.equal(await notify(f), null);
  }
  const f = fixture();
  f.context.payload.repository.full_name = 'someone/fork';
  assert.equal(await notify(f), null);
  f.context.payload.repository.full_name = 'wallacej674/thej-bsWEWILLGET';
  f.context.ref = 'refs/heads/feature/untrusted';
  assert.equal(await notify(f), null);
  f.context.ref = 'refs/heads/main';
  f.context.eventName = 'pull_request';
  assert.equal(await notify(f), null);
});

test('duplicate error and failed events reuse the original issue, even after closure', async () => {
  const existing = { number: 12, state: 'closed', assignees: [{ login: 'wallacej674' }],
    body: '<!-- production-deployment-alert:failure:prj_API123:dpl_ABC123 -->' };
  const f = fixture({}, [[{ body: 'unrelated' }], [existing]]);
  assert.equal(await notify(f), existing);
  f.context.payload.action = 'vercel.deployment.failed';
  f.context.payload.client_payload.state.type = 'failed';
  assert.equal(await notify(f), existing);
  assert.equal(f.created.length, 0);
  f.context.payload.client_payload.id = 'dpl_RETRY2';
  await notify(f);
  assert.equal(f.created.length, 1);
});

test('manual tests are labeled, select a real project, and never need deployment data', async () => {
  const f = fixture();
  f.context.eventName = 'workflow_dispatch';
  f.context.payload = { inputs: { project: 'thej-bs-wewillget-lss1' } };
  await notify(f);
  assert.match(f.created[0].title, /^\[TEST\].*Frontend/);
  assert.match(f.created[0].body, /No production deployment failed/);
  assert.match(f.created[0].body, /actions\/runs\/5678/);
  f.context.payload.inputs.project = 'unknown';
  await assert.rejects(notify(f), /Select one of the two production projects/);
});

test('malformed identities, API errors, and missing recipient assignment fail visibly', async () => {
  for (const patch of [
    { id: 'invalid' }, { git: { sha: 'not-a-sha' } },
    { project: { name: 'thej-bs-wewillget', id: 'not-a-project-id' } },
  ]) await assert.rejects(notify(fixture(patch)), /Invalid Vercel deployment identity/);
  const f = fixture();
  f.github.rest.issues.create = async () => { throw new Error('API unavailable'); };
  await assert.rejects(notify(f), /API unavailable/);
  f.github.rest.issues.create = async () => ({ data: { number: 100, assignees: [] } });
  await assert.rejects(notify(f), /without its required recipient/);
});
