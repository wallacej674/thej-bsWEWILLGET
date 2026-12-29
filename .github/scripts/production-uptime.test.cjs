const assert = require('node:assert/strict');
const test = require('node:test');
const { checkProduction, WEBSITE, API } = require('./production-uptime-probes.cjs');
const { monitor } = require('./production-uptime-monitor.cjs');

const HTML = '<html><head><title>ApplyHuddle</title><script type="module" crossorigin src="/assets/index-test.js"></script></head><body><div id="root"></div></body></html>';
const health = () => new Response('{"status":"ok"}', { headers: { 'content-type': 'application/json' } });
function healthyFetch(url) {
  if (url === WEBSITE) return new Response(HTML, { headers: { 'content-type': 'text/html' } });
  if (url === `${WEBSITE}/assets/index-test.js`) return new Response('console.log("app");', { headers: { 'content-type': 'text/javascript' } });
  if (url === `${WEBSITE}/api/v1/users/me`) return new Response('{"error":{"code":"authentication_required"}}', {
    status: 401, headers: { 'content-type': 'application/json' },
  });
  if ([`${API}/health`, `${API}/health/db`].includes(url)) return health();
  throw new Error(`Unexpected test request: ${url}`);
}

test('healthy production checks include the entry asset, database, and real unauthenticated API routing', async () => {
  const requests = [];
  const results = await checkProduction({ fetchImpl: async (url, options) => {
    requests.push(url);
    assert.equal(options.redirect, 'error');
    assert.equal(options.credentials, 'omit');
    assert.equal(options.headers.Authorization, undefined);
    return healthyFetch(url);
  }, sleep: async () => { throw new Error('Healthy checks must not retry.'); } });
  assert.equal(results.length, 2);
  assert.ok(results.every(result => result.healthy && result.attempts === 1));
  assert.equal(requests.length, 5);
});

test('transient failure is retried after the delay and does not become an outage', async () => {
  let attempts = 0;
  const delays = [];
  const results = await checkProduction({ fetchImpl: async url => {
    if (url === WEBSITE && ++attempts === 1) throw new Error('Transient DNS issue');
    return healthyFetch(url);
  }, sleep: async ms => delays.push(ms) });
  assert.equal(results[0].healthy, true);
  assert.equal(results[0].attempts, 2);
  assert.deepEqual(delays, [20000]);
});

test('persistent API/database and proxy failures are reported without copying response data', async () => {
  for (const failingUrl of [`${API}/health`, `${API}/health/db`, `${WEBSITE}/api/v1/users/me`]) {
    const results = await checkProduction({ fetchImpl: async url => url === failingUrl
      ? new Response('private error detail', { status: 503 }) : healthyFetch(url), sleep: async () => {} });
    assert.equal(results[0].healthy, true);
    assert.equal(results[1].healthy, false);
    assert.equal(results[1].attempts, 2);
    assert.match(results[1].detail, /HTTP_503/);
    assert.doesNotMatch(results[1].detail, /private error detail/);
  }
});

test('a 200 error page, missing/foreign entry asset, and HTML masquerading as JavaScript fail safely', async () => {
  const variants = [
    ['<html>Provider error</html>', 'text/html', null],
    [HTML.replace('/assets/index-test.js', 'https://untrusted.example/steal.js'), 'text/html', null],
    [HTML.replace('type="module"', 'type="text/plain"'), 'text/html', null],
    [HTML, 'text/html', 'text/html'],
    [HTML, 'text/html', 'text/javascript'],
  ];
  for (const [html, type, assetType] of variants) {
    const requests = [];
    const results = await checkProduction({ fetchImpl: async url => {
      requests.push(url);
      if (url === WEBSITE) return new Response(html, { headers: { 'content-type': type } });
      if (url.includes('/assets/') && assetType) return new Response('<html>fallback</html>', { headers: { 'content-type': assetType } });
      return healthyFetch(url);
    }, sleep: async () => {} });
    assert.equal(results[0].healthy, false);
    assert.ok(requests.every(url => url.startsWith(WEBSITE) || url.startsWith(API)));
  }
});

test('invalid health JSON, timeouts, and oversized bodies become bounded failures', async () => {
  for (const replacement of [
    () => new Response('{bad', { headers: { 'content-type': 'application/json' } }),
    () => new Response('{"status":"down"}', { headers: { 'content-type': 'application/json' } }),
    () => new Response('x'.repeat(20000), { headers: { 'content-type': 'application/json' } }),
    () => { throw new DOMException('Do not expose this internal URL or exception.', 'TimeoutError'); },
  ]) {
    const results = await checkProduction({ fetchImpl: async url => url === `${API}/health/db`
      ? replacement() : healthyFetch(url), sleep: async () => {} });
    assert.equal(results[1].healthy, false);
    assert.doesNotMatch(results[1].detail, /internal URL|exception/);
  }
});

function fixture() {
  const issues = [];
  const comments = [];
  const calls = { create: 0, comment: 0, update: 0 };
  let staleIndex = false;
  const listIssues = () => {};
  const listComments = () => {};
  const github = {
    paginate: { iterator: async function* (method, args) {
      if (method === listIssues) yield { data: staleIndex ? [] : [...issues].reverse() };
      else if (method === listComments) yield { data: comments.filter(comment => comment.issue_number === args.issue_number) };
      else throw new Error('Unexpected pagination method');
    } },
    rest: { issues: {
      listForRepo: listIssues, listComments,
      create: async input => {
        calls.create++;
        const issue = { ...input, number: issues.length + 1, state: 'open',
          html_url: `https://github.com/issues/${issues.length + 1}`,
          assignees: input.assignees.map(login => ({ login })) };
        issues.push(issue);
        return { data: issue };
      },
      createComment: async input => {
        calls.comment++;
        const comment = { ...input, user: { login: 'github-actions[bot]' } };
        comments.push(comment);
        return { data: comment };
      },
      update: async input => {
        calls.update++;
        Object.assign(issues.find(issue => issue.number === input.issue_number), input);
        return { data: issues.find(issue => issue.number === input.issue_number) };
      },
    } },
  };
  const context = { repo: { owner: 'wallacej674', repo: 'thej-bsWEWILLGET' },
    ref: 'refs/heads/main', eventName: 'schedule', payload: {},
    serverUrl: 'https://github.com', runId: 5678 };
  let down = [];
  const probe = async () => ['website', 'api'].map(id => ({ id, label: id === 'api' ? 'API' : 'Website',
    url: id === 'api' ? `${API}/health/db` : WEBSITE,
    healthy: !down.includes(id), attempts: down.includes(id) ? 2 : 1, detail: down.includes(id) ? 'HTTP_503' : 'ok' }));
  return { github, context, probe, now: () => new Date('2026-12-28T12:00:00Z'),
    issues, comments, calls, setDown: ids => { down = ids; },
    setStaleIndex: value => { staleIndex = value; } };
}

test('healthy checks are quiet; one sustained outage creates one assigned incident', async () => {
  const f = fixture();
  await monitor(f);
  assert.equal(f.calls.create, 0);
  f.setDown(['website']);
  await monitor(f);
  assert.equal(f.calls.create, 1);
  assert.deepEqual(f.issues[0].assignees, [{ login: 'wallacej674' }]);
  assert.match(f.issues[0].body, /failed twice/);
  f.context.runId++;
  await monitor(f);
  assert.equal(f.calls.create, 1);
  f.issues[0].state = 'closed';
  f.context.runId++;
  await monitor(f);
  assert.equal(f.calls.create, 1); // Manual closure cannot turn each poll into another email.
});

test('recovery notifies once, closes the incident, and a later outage creates a new incident', async () => {
  const f = fixture();
  f.setDown(['api']);
  await monitor(f);
  f.setDown([]);
  f.context.runId++;
  await monitor(f);
  assert.equal(f.calls.comment, 1);
  assert.match(f.comments[0].body, /@wallacej674/);
  assert.match(f.comments[0].body, /Recovered: API/);
  assert.equal(f.issues[0].state, 'closed');
  assert.match(f.issues[0].body, /production-uptime-state:recovered/);
  await monitor(f);
  assert.equal(f.calls.comment, 1);
  f.context.runId++;
  f.setDown(['api']);
  await monitor(f);
  assert.equal(f.calls.create, 2);
});

test('partial recovery resolves only the healthy component', async () => {
  const f = fixture();
  f.setDown(['website', 'api']);
  await monitor(f);
  f.setDown(['api']);
  await monitor(f);
  assert.equal(f.issues[0].state, 'closed');
  assert.equal(f.issues[1].state, 'open');
  assert.equal(f.calls.comment, 1);
});

test('recovery delivery is not duplicated when closing the issue fails and is retried', async () => {
  const f = fixture();
  f.setDown(['api']);
  await monitor(f);
  f.setDown([]);
  const update = f.github.rest.issues.update;
  f.github.rest.issues.update = async () => { throw new Error('Temporary API failure'); };
  await assert.rejects(monitor(f), /Temporary API failure/);
  assert.equal(f.calls.comment, 1);
  f.github.rest.issues.update = update;
  await monitor(f);
  assert.equal(f.calls.comment, 1);
  assert.equal(f.issues[0].state, 'closed');
});

test('delivery test simulates and resolves both incidents without probes or touching live incident state', async () => {
  const f = fixture();
  f.setDown(['api']);
  await monitor(f);
  const live = { ...f.issues[0] };
  f.context.eventName = 'workflow_dispatch';
  f.context.payload.inputs = { mode: 'test-alert' };
  f.probe = async () => { throw new Error('Test mode must not make real health requests.'); };
  await monitor(f);
  assert.deepEqual(f.issues[0], live);
  assert.equal(f.calls.create, 3);
  assert.ok(f.issues.slice(1).every(issue => issue.title.startsWith('[TEST]') && issue.state === 'closed'));
  assert.equal(f.calls.comment, 2);
  await monitor(f);
  assert.equal(f.calls.create, 3);
  assert.equal(f.calls.comment, 2);
});

test('untrusted events and branches do not probe or send alerts; production deploys do check', async () => {
  const f = fixture();
  f.probe = async () => { throw new Error('No untrusted probing'); };
  f.context.eventName = 'pull_request';
  assert.equal(await monitor(f), null);
  f.context.eventName = 'schedule';
  f.context.ref = 'refs/heads/feature/test';
  assert.equal(await monitor(f), null);
  f.context.ref = 'refs/heads/main';
  f.context.eventName = 'repository_dispatch';
  f.context.payload = { sender: { login: 'someone', type: 'User' }, action: 'vercel.deployment.success',
    client_payload: { environment: 'production', project: { name: 'thej-bs-wewillget' } } };
  assert.equal(await monitor(f), null);
  f.context.payload.sender = { login: 'vercel[bot]', type: 'Bot' };
  await assert.rejects(monitor(f), /No untrusted probing/); // Trusted event reached its probe.
  f.context.payload.client_payload.environment = 'preview';
  assert.equal(await monitor(f), null);
});

test('immediate test recovery uses creation responses when GitHub issue listing is delayed', async () => {
  const f = fixture();
  f.context.eventName = 'workflow_dispatch';
  f.context.payload.inputs = { mode: 'test-alert' };
  f.setStaleIndex(true);
  const result = await monitor(f);
  assert.equal(f.calls.create, 2);
  assert.equal(f.calls.comment, 2);
  assert.ok(f.issues.every(issue => issue.state === 'closed'));
  assert.deepEqual(result.actions.map(action => action.action), ['alert', 'alert', 'recovered', 'recovered']);
});

test('invalid results, missing assignment, and delivery API failures fail visibly', async () => {
  const f = fixture();
  f.probe = async () => [];
  await assert.rejects(monitor(f), /Incomplete production health check results/);
  const g = fixture();
  g.setDown(['api']);
  g.github.rest.issues.create = async () => { throw new Error('API unavailable'); };
  await assert.rejects(monitor(g), /API unavailable/);
  const h = fixture();
  h.setDown(['api']);
  await monitor(h);
  h.issues[0].assignees = [];
  h.setDown([]);
  await assert.rejects(monitor(h), /missing its recipient/);
});
