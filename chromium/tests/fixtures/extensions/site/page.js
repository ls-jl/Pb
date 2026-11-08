// Ordinary website main world; no extension API calls or content-script bridge.
globalThis.__penMainWorldCanary = new URL(location.href).searchParams.get('nonce');
document.addEventListener('DOMContentLoaded', () => {
  document.querySelector('#seat').textContent = `Trial ${globalThis.__penMainWorldCanary}`;
});
