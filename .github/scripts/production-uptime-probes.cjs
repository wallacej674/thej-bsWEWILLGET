// Public, fixed destinations only. Never send account credentials or follow redirects.
const WEBSITE = 'https://www.applyhuddle.com';
const API = 'https://thej-bs-wewillget.vercel.app';
const { setTimeout: delay } = require('node:timers/promises');

class ProbeFailure extends Error {
  constructor(reason) { super(reason); this.reason = reason; }
}

async function readBody(response, limit, truncate = false) {
  if (!response.body) throw new ProbeFailure('empty_response');
  const reader = response.body.getReader();
  const chunks = [];
  let size = 0;
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      if (size + value.length > limit && !truncate) throw new ProbeFailure('response_too_large');
      const part = value.slice(0, limit - size);
      chunks.push(part);
      size += part.length;
      if (size === limit && truncate) break;
    }
    return new TextDecoder().decode(Buffer.concat(chunks));
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}

async function request(fetchImpl, url, timeoutMs, status, type, limit, truncate = false) {
  const response = await fetchImpl(url, {
    method: 'GET', redirect: 'error', credentials: 'omit',
    signal: AbortSignal.timeout(timeoutMs),
    headers: { 'User-Agent': 'ApplyHuddle-Uptime/1.0', 'Cache-Control': 'no-cache' },
  });
  try {
    if (response.status !== status) throw new ProbeFailure(`HTTP_${response.status}`);
    const contentType = response.headers.get('content-type')?.split(';')[0].trim();
    if (!type.test(contentType ?? '')) throw new ProbeFailure('unexpected_content_type');
    return await readBody(response, limit, truncate);
  } finally {
    if (response.body && !response.body.locked) await response.body.cancel().catch(() => {});
  }
}

async function websiteProbe(fetchImpl, timeoutMs) {
  const html = await request(fetchImpl, WEBSITE, timeoutMs, 200, /^text\/html$/, 128 * 1024);
  if (!/<title>\s*ApplyHuddle\s*<\/title>/i.test(html) ||
      !/<div\b[^>]*\bid=["']root["']/i.test(html)) throw new ProbeFailure('unexpected_website_html');
  const moduleScript = [...html.matchAll(/<script\b([^>]*)>/gi)]
    .find(match => /\btype\s*=\s*["']module["']/i.test(match[1]));
  const source = moduleScript?.[1].match(/\bsrc\s*=\s*["']([^"']+)["']/i)?.[1];
  if (!source) throw new ProbeFailure('missing_website_entry_script');
  const asset = new URL(source, WEBSITE);
  if (asset.origin !== WEBSITE || !asset.pathname.startsWith('/assets/') || asset.username || asset.password) {
    throw new ProbeFailure('unexpected_website_entry_script');
  }
  const script = await request(fetchImpl, asset.href, timeoutMs, 200,
    /^(application|text)\/(javascript|ecmascript)$/, 4096, true);
  if (!script.trim() || /^\s*<(?:!doctype|html)/i.test(script)) throw new ProbeFailure('invalid_website_entry_script');
}

async function jsonProbe(fetchImpl, url, timeoutMs, status, validate) {
  const body = await request(fetchImpl, url, timeoutMs, status, /^application\/json$/, 16 * 1024);
  let data;
  try { data = JSON.parse(body); } catch { throw new ProbeFailure('invalid_json'); }
  if (!validate(data)) throw new ProbeFailure('unexpected_json_response');
}

async function safeProbe(name, probe) {
  try { await probe(); return { healthy: true, detail: `${name}: ok` }; }
  catch (error) {
    const reason = error instanceof ProbeFailure ? error.reason
      : ['TimeoutError', 'AbortError'].includes(error?.name) ? 'timeout' : 'network_or_tls_error';
    return { healthy: false, detail: `${name}: ${reason}` };
  }
}

async function checkProduction({ fetchImpl = fetch, sleep = delay, timeoutMs = 15000, retryDelayMs = 20000 } = {}) {
  const monitors = [
    { id: 'website', label: 'Website', url: WEBSITE, probe: () => safeProbe('Website HTML/JavaScript',
      () => websiteProbe(fetchImpl, timeoutMs)) },
    { id: 'api', label: 'API', url: `${API}/health/db`, probe: async () => {
      const checks = await Promise.all([
        safeProbe('API liveness', () => jsonProbe(fetchImpl, `${API}/health`, timeoutMs, 200, data => data?.status === 'ok')),
        safeProbe('Database readiness', () => jsonProbe(fetchImpl, `${API}/health/db`, timeoutMs, 200, data => data?.status === 'ok')),
        safeProbe('Website API routing', () => jsonProbe(fetchImpl, `${WEBSITE}/api/v1/users/me`, timeoutMs, 401,
          data => data?.error?.code === 'authentication_required')),
      ]);
      return { healthy: checks.every(check => check.healthy),
        detail: checks.filter(check => !check.healthy).map(check => check.detail).join('; ') || 'API and database: ok' };
    } },
  ];
  return Promise.all(monitors.map(async ({ probe, ...monitor }) => {
    let result = await probe();
    let attempts = 1;
    if (!result.healthy) {
      await sleep(retryDelayMs);
      result = await probe();
      attempts = 2;
    }
    return { ...monitor, ...result, attempts };
  }));
}

module.exports = { checkProduction, WEBSITE, API };
