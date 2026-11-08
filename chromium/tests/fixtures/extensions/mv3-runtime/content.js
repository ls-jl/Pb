// Diagnostic fixture only. Never bridge page messages to extension APIs.
(() => {
  const nonce = new URL(location.href).searchParams.get('nonce');
  if (!/^[a-f0-9]{32}$/.test(nonce || '')) return;
  globalThis.__penIsolatedCanary = nonce;
  const isolated = typeof globalThis.__penMainWorldCanary === 'undefined';
  const root = document.documentElement;
  root.dataset.penExtensionNonce = nonce;
  root.dataset.penExtensionIsolated = String(isolated);
  root.dataset.penExtensionId = chrome.runtime.id;
  chrome.runtime.sendMessage({ kind: 'pen-extension-acceptance', nonce }, reply => {
    const error = chrome.runtime.lastError;
    if (error || !reply || reply.nonce !== nonce || reply.ok !== true) {
      root.dataset.penExtensionError = error ? error.message : 'worker response rejected';
      return;
    }
    root.dataset.penExtensionWorkerAck = nonce;
  });
})();
