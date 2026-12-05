// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
importScripts('core.js')
const core = PbDouyinCore, app = chrome.runtime.getURL('app.html')
const queues = new Map()
let enabled = true, ready = Promise.resolve(), stateQueue = Promise.resolve(), session = chrome.storage.session
function serial(action) {
  const next = stateQueue.catch(() => {}).then(action)
  stateQueue = next.catch(() => {})
  return next
}
const ua = core.desktopUA(navigator.userAgent, navigator.platform)
function configure() { return serial(async () => {
  enabled = (await chrome.storage.local.get('enabled')).enabled !== false
  const headers = [{ header: 'User-Agent', operation: 'set', value: ua },
    { header: 'Sec-CH-UA-Mobile', operation: 'set', value: '?0' }, { header: 'Sec-CH-UA-Platform', operation: 'set', value: '"Linux"' }]
  await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds: [1, 2], addRules: !enabled ? [] : [
    { id: 1, priority: 1, action: { type: 'modifyHeaders', requestHeaders: headers }, condition: {
      requestDomains: ['www.douyin.com', 'm.douyin.com'], resourceTypes: ['main_frame', 'xmlhttprequest'] } },
    { id: 2, priority: 1, action: { type: 'modifyHeaders', requestHeaders: headers }, condition: {
      requestDomains: ['douyinvod.com', 'douyincdn.com'], initiatorDomains: ['www.douyin.com'], resourceTypes: ['media', 'xmlhttprequest'] } },
  ] })
  if (!enabled) { queues.clear(); if (session) await session.remove('queues').catch(() => { session = null }) }
}) }
const reconfigure = () => (ready = ready.catch(() => {}).then(configure))
reconfigure(); chrome.runtime.onInstalled.addListener(reconfigure); chrome.runtime.onStartup.addListener(reconfigure)
async function prune() {
  if (!queues.size && session) {
    let data
    try { data = (await session.get('queues')).queues } catch (_) { session = null }
    if (Array.isArray(data)) for (const entry of data.slice(-6)) {
      if (!Array.isArray(entry) || entry.length !== 2) continue
      const [key, value] = entry
      if (/^[0-9a-f]{32}$/.test(key) && value && Number.isFinite(value.at) && core.canonical(value.source) && Array.isArray(value.items))
        queues.set(key, { ...value, source: core.canonical(value.source), items: core.videos(value.items) })
    }
  }
  for (const [key, value] of queues) if (!value || !Number.isFinite(value.at) || value.at > Date.now() + 5000 || Date.now() - value.at > 10 * 60 * 1000) queues.delete(key)
  while (queues.size > 6) queues.delete(queues.keys().next().value)
}
async function persist() { if (session) await session.set({ queues: [...queues] }).catch(() => { session = null }) }
chrome.runtime.onMessage.addListener((message, sender, respond) => {
  const own = core.ownPage(sender.url || '', app), site = core.route(sender.url || '')
  let host = false
  try { const url = new URL(sender.url); host = url.protocol === 'https:' && core.hosts.has(url.hostname) && !url.username && !url.password && !url.port } catch (_) {}
  if (sender.id !== chrome.runtime.id || sender.frameId != null && sender.frameId !== 0 || !message || typeof message !== 'object' ||
      (!own && (!sender.tab || !site && !(host && message.op === 'bootstrap')))) return false
  ;(async () => {
    await ready
    if (message.op === 'bootstrap') return { enabled, app }
    if (message.op === 'setEnabled' && typeof message.enabled === 'boolean') {
      await chrome.storage.local.set({ enabled: message.enabled }); await reconfigure(); return { enabled }
    }
    return serial(async () => {
    if (!enabled) throw Error('插件已关闭')
    await prune()
    if (message.op === 'handoff' && !own && ['home', 'search'].includes(site.kind)) {
      const items = core.videos(message.items).slice(0, 40)
      if (!items.length) throw Error('尚未取得可用视频')
      const token = [...crypto.getRandomValues(new Uint8Array(16))].map(v => v.toString(16).padStart(2, '0')).join('')
      queues.set(token, { at: Date.now(), tab: sender.tab.id, source: core.canonical(sender.url), kind: site.kind, items })
      await prune(); await persist()
      return { url: app + '?route=' + site.kind + '&queue=' + token }
    }
    if (message.op === 'queue' && own && /^[0-9a-f]{32}$/.test(message.token || '')) {
      const value = queues.get(message.token)
      if (value && (sender.tab?.id == null || sender.tab.id === value.tab)) return { ...value, items: core.videos(value.items) }
      throw Error('推荐列表已过期，请重新打开抖音')
    }
    if (message.op === 'context' && !own && site.kind === 'video') {
      const entry = [...queues].reverse().find(([, q]) => q.tab === sender.tab.id && q.items.some(v => v.id === site.id))
      return entry ? { token: entry[0], items: core.videos(entry[1].items), source: entry[1].source } : { items: [], source: core.canonical('https://www.douyin.com/') }
    }
    throw Error('不支持的插件操作')
    })
  })().then(data => respond({ ok: true, data }), error => respond({ ok: false, error: core.text(error.message, 160) }))
  return true
})
chrome.tabs.onRemoved.addListener(tab => {
  serial(async () => {
    await prune()
    for (const [key, value] of queues) if (value.tab === tab) queues.delete(key)
    await persist()
  }).catch(() => {})
})
