// Served website code, not injected by CDP. Never defines extension namespaces.
(async () => {
  const query = new URL(location.href).searchParams;
  const run = query.get('run');
  const nonce = query.get('nonce');
  const extensionId = query.get('extension');
  if (!/^[a-f0-9]{32}$/.test(run || '') || !/^[a-f0-9]{32}$/.test(nonce || '') ||
      !/^[a-p]{32}$/.test(extensionId || '')) return;
  const result = {
    url: location.href,
    namespaces: Object.fromEntries(['runtime', 'storage', 'scripting', 'management',
      'declarativeNetRequest'].map(name => [name, typeof globalThis.chrome?.[name]])),
    requests: {}, complete: false
  };
  globalThis.__penNetworkProbe = result;
  const privateUrl = `chrome-extension://${extensionId}/private.html`;
  const urls = Object.fromEntries(['control', 'static-block', 'session-block'].map(name =>
    [name, `${location.origin}/__pen_extension_network__/${name}/${run}/${nonce}`]));
  urls.private = privateUrl;
  await Promise.all(Object.entries(urls).map(async ([name, url]) => {
    try {
      const response = await fetch(url, { cache: 'no-store', credentials: 'omit' });
      result.requests[name] = { url, ok: response.ok, status: response.status,
        body: await response.text() };
    } catch (error) {
      result.requests[name] = { url, ok: false, error: error.name };
    }
  }));
  const frame = document.createElement('iframe');
  frame.src = privateUrl;
  frame.title = 'Unauthorized extension navigation';
  document.body.append(frame);
  result.complete = true;
})();
