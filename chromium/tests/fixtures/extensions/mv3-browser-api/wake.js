// No page-message listener and no command forwarding.
chrome.runtime.sendMessage({kind: 'pen-browser-api-wake'}, () => {
  void chrome.runtime.lastError;
});
