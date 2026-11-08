// Diagnostic transaction evaluated only in the already observed real worker.
// No chrome bindings, ordinary-page commands, or extension installation shim.
(config => {
  const state = {pending: null, badge: null, badgeIntent: false,
    markerIntent: false, ruleIntent: false, baseline: null, tabId: null};
  const rule = {id: config.ruleId, priority: 1, action: {type: 'block'},
    condition: {urlFilter: `|${config.resourceURL}|`, resourceTypes: ['xmlhttprequest']}};
  const inject = (func, args) => chrome.scripting.executeScript({
    target: {tabId: state.tabId, frameIds: [0]}, world: 'ISOLATED', func, args
  });
  const serial = action => {
    if (state.pending) throw new Error('Native probe operation is still pending');
    state.pending = action();
    return state.pending.finally(() => { state.pending = null; });
  };
  async function removeRule() {
    if (!state.ruleIntent) return true;
    await chrome.declarativeNetRequest.updateSessionRules({removeRuleIds: [config.ruleId]});
    const after = await chrome.declarativeNetRequest.getSessionRules();
    if (JSON.stringify(after) !== JSON.stringify(state.baseline))
      throw new Error('Session rules were not restored');
    state.ruleIntent = false;
    return true;
  }
  async function fetchResource() {
    try {
      const response = await fetch(config.resourceURL, {cache: 'no-store', credentials: 'omit'});
      return {ok: response.ok, status: response.status, body: await response.text()};
    } catch (error) {
      return {ok: false, errorName: error.name, error: String(error).slice(0, 1024)};
    }
  }
  return {
    setup: () => serial(async () => {
      if (chrome.runtime.id !== config.extensionId ||
          location.href !== `chrome-extension://${config.extensionId}/background.js` ||
          !(self instanceof ServiceWorkerGlobalScope)) throw new Error('Wrong real worker');
      const tabs = await chrome.tabs.query({});
      const own = tabs.filter(tab => tab.url === config.pageURL);
      if (own.length !== 1) throw new Error('Controlled logical tab is missing or ambiguous');
      const tab = await chrome.tabs.get(own[0].id);
      if (tab.url !== config.pageURL || tab.id !== own[0].id || tab.windowId !== own[0].windowId)
        throw new Error('tabs.get disagrees with query');
      state.tabId = tab.id;
      const window = await chrome.windows.getCurrent({populate: true});
      const title = await chrome.action.getTitle({tabId: tab.id});
      state.badge = await chrome.action.getBadgeText({tabId: tab.id});
      state.badgeIntent = true;
      await chrome.action.setBadgeText({tabId: tab.id, text: config.badge});
      const badge = await chrome.action.getBadgeText({tabId: tab.id});
      state.markerIntent = true;
      const injection = await inject((slot, attribute, marker, expectedURL) => {
        if (location.href !== expectedURL || document.documentElement.hasAttribute(attribute) ||
            Object.hasOwn(globalThis, slot)) throw new Error('Controlled marker target changed');
        globalThis[slot] = marker;
        document.documentElement.setAttribute(attribute, marker);
        return {url: location.href, extensionId: chrome.runtime.id, marker: globalThis[slot],
          mainCanaryAbsent: typeof globalThis.__penMainWorldCanary === 'undefined'};
      }, [config.slot, config.attribute, config.run, config.pageURL]);
      return {identity: {id: chrome.runtime.id, url: location.href, serviceWorker: true},
        resourceURL: chrome.runtime.getURL('background.js'),
        tab: {id: tab.id, windowId: tab.windowId, url: tab.url, incognito: tab.incognito},
        window: {id: window.id, containsTab: window.tabs.some(row => row.id === tab.id)},
        action: {title, before: state.badge, badge}, injection};
    }),
    dnr: () => serial(async () => {
      const result = {rule};
      try {
        state.baseline = await chrome.declarativeNetRequest.getSessionRules();
        result.baseline = state.baseline;
        if (state.baseline.length !== 0) throw new Error('Pre-existing rules: refusing mutation');
        result.control = await fetchResource();
        if (!result.control.ok || result.control.status !== 200) throw new Error('DNR control was not HTTP 200');
        state.ruleIntent = true;
        await chrome.declarativeNetRequest.updateSessionRules({addRules: [rule]});
        result.added = await chrome.declarativeNetRequest.getSessionRules();
        result.blocked = await fetchResource();
      } catch (error) {
        result.error = String(error).slice(0, 1024);
      } finally {
        try {
          await removeRule();
          result.after = await chrome.declarativeNetRequest.getSessionRules();
          if (result.control?.ok && result.blocked) result.unblocked = await fetchResource();
        } catch (error) { result.cleanupError = String(error).slice(0, 1024); }
      }
      return result;
    }),
    cleanup: async () => {
      if (state.pending) await state.pending.catch(() => {});
      const result = {run: config.run, ruleRestored: false, badgeRestored: false, markerRemoved: false};
      const errors = [];
      try { result.ruleRestored = await removeRule(); }
      catch (error) { errors.push(String(error)); }
      try {
        if (state.badgeIntent) {
          await chrome.action.setBadgeText({tabId: state.tabId, text: state.badge});
          if (await chrome.action.getBadgeText({tabId: state.tabId}) !== state.badge)
            throw new Error('Badge was not restored');
          state.badgeIntent = false;
        }
        result.badgeRestored = true;
      } catch (error) { errors.push(String(error)); }
      try {
        if (state.markerIntent) {
          const removed = await inject((slot, attribute, marker, expectedURL) => {
            if (location.href !== expectedURL) throw new Error('Marker page changed');
            const element = document.documentElement;
            if (element.hasAttribute(attribute)) {
              if (element.getAttribute(attribute) !== marker) throw new Error('Marker ownership changed');
              element.removeAttribute(attribute);
            }
            if (Object.hasOwn(globalThis, slot)) {
              if (globalThis[slot] !== marker) throw new Error('Isolated marker ownership changed');
              delete globalThis[slot];
            }
            return !element.hasAttribute(attribute) && !Object.hasOwn(globalThis, slot);
          }, [config.slot, config.attribute, config.run, config.pageURL]);
          if (removed.length !== 1 || removed[0].frameId !== 0 || removed[0].result !== true)
            throw new Error('Marker cleanup did not confirm top-frame removal');
          state.markerIntent = false;
        }
        result.markerRemoved = true;
      } catch (error) { errors.push(String(error)); }
      result.errors = errors.map(error => error.slice(0, 1024));
      return result;
    }
  };
})
