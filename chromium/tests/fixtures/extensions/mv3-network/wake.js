chrome.runtime.sendMessage({ kind: 'pen-network-wake' }, () => {
  if (chrome.runtime.lastError) document.body.dataset.error = chrome.runtime.lastError.message;
});
