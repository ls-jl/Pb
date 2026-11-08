// No page bridge, rule-install shim, test API or externally_connectable entry.
chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (sender.id === chrome.runtime.id &&
      sender.url === chrome.runtime.getURL('private.html') &&
      message?.kind === 'pen-network-wake') {
    reply({ extensionId: chrome.runtime.id });
  }
});
