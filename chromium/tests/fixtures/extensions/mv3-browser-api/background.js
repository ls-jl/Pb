// Diagnostic fixture. Only the explicitly attached worker CDP can drive commands.
// Website messages can wake this worker, never select or invoke an API operation.
const events = [];
function record(kind, id, info = null) {
  if (events.length < 128) events.push({kind, id, info});
}
chrome.tabs.onCreated.addListener(tab => record('created', tab.id));
chrome.tabs.onRemoved.addListener(id => record('removed', id));
chrome.tabs.onActivated.addListener(info => record('activated', info.tabId));
chrome.tabs.onUpdated.addListener((id, info) => record('updated', id, info));
chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (message?.kind !== 'pen-browser-api-wake' || !sender.tab || !sender.url) return;
  const url = new URL(sender.url);
  if (url.protocol !== 'http:' || !['127.0.0.1', 'localhost'].includes(url.hostname) ||
      !url.pathname.startsWith('/__pen_extension_browser_api__/page/')) return;
  reply({extensionId: chrome.runtime.id});
});

function token(value) {
  if (!/^[a-f0-9]{32}$/.test(value || '')) throw new Error('Invalid diagnostic token');
  return value;
}
function tabId(value) {
  if (!Number.isSafeInteger(value) || value <= 0) throw new Error('Invalid diagnostic tab ID');
  return value;
}
function pageURL(value) {
  const url = new URL(value);
  if (url.protocol !== 'http:' || !['127.0.0.1', 'localhost'].includes(url.hostname) ||
      !/^\/__pen_extension_browser_api__\/page\/[a-f0-9]{32}$/.test(url.pathname)) {
    throw new Error('Only controlled diagnostic URLs are allowed');
  }
  return url.href;
}
function storageKey(value) {
  if (!/^pen-browser-api-trial:[a-f0-9]{32}$/.test(value || '')) throw new Error('Invalid owned key');
  return value;
}

globalThis.penBrowserApiTrial = async command => {
  try {
    let value;
    switch (command.op) {
      case 'query': value = await chrome.tabs.query(command.none ? {windowId: -1} : {}); break;
      case 'get': value = await chrome.tabs.get(tabId(command.id)); break;
      case 'create': value = await chrome.tabs.create({url: pageURL(command.url), active: true}); break;
      case 'update': value = await chrome.tabs.update(tabId(command.id), {url: pageURL(command.url), active: true}); break;
      case 'remove': value = await chrome.tabs.remove(tabId(command.id)); break;
      case 'reload': value = await chrome.tabs.reload(tabId(command.id), {bypassCache: true}); break;
      case 'permissions':
        value = {
          required: await chrome.permissions.contains({permissions: ['tabs', 'scripting', 'storage']}),
          optional: await chrome.permissions.contains({permissions: ['alarms']})
        };
        break;
      case 'requestOptional': value = await chrome.permissions.request({permissions: ['alarms']}); break;
      case 'syncRead': {
        const key = storageKey(command.key);
        const stored = await chrome.storage.sync.get(key);
        value = stored[key] ?? null;
        break;
      }
      case 'syncWrite':
        await chrome.storage.sync.set({[storageKey(command.key)]: token(command.marker)});
        break;
      case 'syncRemove': await chrome.storage.sync.remove(storageKey(command.key)); break;
      case 'actionRead': {
        const details = command.id == null ? {} : {tabId: tabId(command.id)};
        value = {
          title: await chrome.action.getTitle(details),
          badge: await chrome.action.getBadgeText(details),
          color: await chrome.action.getBadgeBackgroundColor(details),
          popup: await chrome.action.getPopup(details),
          enabled: command.id == null ? await chrome.action.isEnabled() :
            await chrome.action.isEnabled(tabId(command.id))
        };
        break;
      }
      case 'actionWrite': {
        const id = tabId(command.id);
        const marker = token(command.marker);
        await chrome.action.setTitle({tabId: id, title: marker});
        await chrome.action.setBadgeText({tabId: id, text: marker.slice(0, 4)});
        await chrome.action.setBadgeBackgroundColor({tabId: id, color: [17, 96, 143, 255]});
        await chrome.action.setPopup({tabId: id, popup: 'popup.html?nonce=' + marker});
        break;
      }
      case 'actionEnabled':
        if (command.enabled === true) await chrome.action.enable(tabId(command.id));
        else if (command.enabled === false) await chrome.action.disable(tabId(command.id));
        else throw new Error('Expected an explicit action state');
        break;
      case 'script':
        value = await chrome.scripting.executeScript({
          target: {tabId: tabId(command.id), frameIds: [0]},
          world: 'ISOLATED',
          func: (nonce, marker) => {
            if (document.querySelector('meta[name="pen-api-nonce"]')?.content !== nonce) {
              throw new Error('Wrong controlled document');
            }
            globalThis.__penBrowserApiInjected = marker;
            document.documentElement.dataset.penApiInjected = marker;
            return {nonce, marker, url: location.href, extensionId: chrome.runtime.id,
              mainWorldAbsent: typeof globalThis.__penBrowserApiMain === 'undefined'};
          },
          args: [token(command.nonce), token(command.marker)]
        });
        break;
      case 'events': value = events.slice(); break;
      default: throw new Error('Unknown diagnostic operation');
    }
    return {ok: true, value: value ?? null};
  } catch (error) {
    return {ok: false, error: String(error?.message || error)};
  }
};
