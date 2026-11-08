// Diagnostic-only MV3 worker. No externally_connectable or page command bridge.
const bootId = crypto.randomUUID();
const hex = value => /^[a-f0-9]{32}$/.test(value || '');
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

async function exercise(message, sender) {
  const page = new URL(sender.url);
  if (sender.id !== chrome.runtime.id || page.protocol !== 'http:' ||
      !['127.0.0.1', 'localhost'].includes(page.hostname) ||
      !page.pathname.startsWith('/__pen_extensions__/page/')) throw new Error('untrusted sender');
  const nonce = page.searchParams.get('nonce');
  const run = page.searchParams.get('run');
  const value = page.searchParams.get('marker');
  if (!hex(nonce) || !hex(run) || !hex(value) || message.nonce !== nonce)
    throw new Error('invalid trial coordinates');
  const key = `pen-extension-acceptance:${run}`;
  let challenge;
  // The host attaches to the real worker and independently reads storage before
  // releasing this server gate. No stored state is changed before release.
  for (let attempt = 0; attempt < 240; ++attempt) {
    const response = await fetch(`${page.origin}/__pen_extensions__/challenge/${nonce}`,
      { method: 'POST', body: '', headers: { 'Content-Type': 'text/plain' },
        cache: 'no-store', credentials: 'omit' });
    if (response.status === 425) { await sleep(250); continue; }
    if (!response.ok) throw new Error(`challenge HTTP ${response.status}`);
    challenge = (await response.json()).challenge;
    break;
  }
  if (!hex(challenge)) throw new Error('challenge not released');
  const before = (await chrome.storage.local.get(key))[key];
  const previous = before === undefined ? null : before.value;
  const count = before === undefined ? 1 : before.count + 1;
  await chrome.storage.local.set({ [key]: { value, count } });
  const stored = (await chrome.storage.local.get(key))[key];
  if (stored.value !== value || stored.count !== count) throw new Error('storage readback mismatch');
  const bytes = new TextEncoder().encode(JSON.stringify([nonce, challenge, previous, value, count, bootId]));
  const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)),
    byte => byte.toString(16).padStart(2, '0')).join('');
  const proof = { nonce, run, extension_id: chrome.runtime.id, previous, value, count, boot_id: bootId, digest };
  const response = await fetch(`${page.origin}/__pen_extensions__/proof/${nonce}`, {
    method: 'POST', credentials: 'omit', cache: 'no-store',
    headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(proof)
  });
  if (!response.ok) throw new Error(`proof HTTP ${response.status}`);
  return { ok: true, nonce };
}

chrome.runtime.onMessage.addListener((message, sender, respond) => {
  if (!message || message.kind !== 'pen-extension-acceptance') return false;
  exercise(message, sender).then(respond, error => respond({ ok: false, error: String(error) }));
  return true;
});
