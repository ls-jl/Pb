// Real native MV3/browser/network flows. Inspector evaluation only observes
// geometry, media and process counters; it never installs replacement logic.
import { mkdtemp, mkdir, writeFile, readFile, rm } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { sourceHashes } from './source.mjs'
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const { chromium } = await import(process.env.PB_PLAYWRIGHT_MODULE || 'playwright-core')
const [width, height] = (process.env.PB_BILI_SIZE || '960x266').split('x').map(Number)
const out = path.resolve(process.env.PB_BILI_EVIDENCE || '/srv/Pb-build/Pb/extensions/bilibili-flows', `flows-${width}x${height}`)
await mkdir(out, { recursive: true })
const profile = await mkdtemp(path.join(out, 'profile-'))
const inputs = await sourceHashes(root)
const version = execFileSync(process.env.PB_CHROME || '/usr/bin/google-chrome', ['--product-version'], { encoding: 'utf8' }).trim()
const context = await chromium.launchPersistentContext(profile, { executablePath: process.env.PB_CHROME || '/usr/bin/google-chrome', headless: true,
  userAgent: 'Mozilla/5.0 (Linux; Android 10; Dictpen) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/' + version + ' Mobile Safari/537.36',
  viewport: { width, height }, hasTouch: true, locale: 'zh-CN', ignoreDefaultArgs: ['--disable-extensions'],
  args: ['--enable-unsafe-extension-debugging', '--lang=zh-CN', '--autoplay-policy=no-user-gesture-required'] })
const records = []
const add = (name, data = {}) => { records.push({ name, ...data }); console.log(name, JSON.stringify(data)) }
let page
try {
  const browser = await context.browser().newBrowserCDPSession()
  const loaded = await browser.send('Extensions.loadUnpacked', { path: root }); add('native-load', loaded)
  // An injected unknown cookie trips the site's search risk control, so the
  // credential check follows the site's own device cookie instead.
  let apiCookieObserved = null, observedDevice = null
  context.on('request', async request => {
    if (new URL(request.url()).hostname !== 'api.bilibili.com') return
    try {
      const headers = await request.allHeaders()
      const device = (headers.cookie || '').split(';').map(row => row.trim()).find(row => row.startsWith('buvid3='))
      if (device) observedDevice = device.slice(7)
      apiCookieObserved = apiCookieObserved === true || !!device
    } catch (_) {}
  })
  page = await context.newPage()
  const host = page.locator('#pb-bili-host')
  const network = await context.newCDPSession(page)
  await network.send('Network.enable')
  network.on('Network.responseReceived', e => {
    if (e.response.status >= 400) add('http-error', { status: e.response.status,
      path: new URL(e.response.url).origin + new URL(e.response.url).pathname })
  })
  network.on('Network.loadingFailed', e => {
    if (!e.canceled) add('network-error', { type: e.type, error: e.errorText })
  })
  const wire = []
  const requests = new Map()
  network.on('Network.requestWillBeSent', e => requests.set(e.requestId, { url: e.request.url, type: e.type }))
  network.on('Network.requestWillBeSentExtraInfo', e => {
    const ua = e.headers['User-Agent'] || e.headers['user-agent']
    if (ua) wire.push({ requestId: e.requestId, ua, mobile: e.headers['Sec-CH-UA-Mobile'] || e.headers['sec-ch-ua-mobile'], platform: e.headers['Sec-CH-UA-Platform'] || e.headers['sec-ch-ua-platform'] })
  })
  const enter = async url => {
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 30000 })
    await page.waitForFunction(() => document.documentElement.hasAttribute('data-pb-bili-active') || document.getElementById('pb-bili-recovery'), null, { timeout: 30000 })
    const error = await page.locator('#pb-bili-recovery').textContent().catch(() => null)
    assert.ok(!error, error)
  }
  if (!process.env.PB_BILI_WATCH_ONLY) {
  await enter('https://m.bilibili.com/')
  assert.equal(new URL(page.url()).protocol, 'chrome-extension:')
  assert.equal(new URL(page.url()).searchParams.get('route'), 'home')
  await host.locator('.card[href]').first().waitFor()
  const resourceRequests = []
  const capture = request => resourceRequests.push(request.url())
  page.on('request', capture)
  const inert = await page.evaluate(() => {
    const rows = PbBiliCore.markupCards('<script>globalThis.pbBiliUnsafe=true</script><img src="https://example.com/pb-bili-never-fetch"><iframe src="https://example.com/pb-bili-never-frame"></iframe><div class="video-item"><a href="https://www.bilibili.com/video/BV1FR1azREux/" title="Safe title"><img src="//i0.hdslb.com/test.jpg" onerror="globalThis.pbBiliUnsafe=true"></a></div>', 'https://www.bilibili.com/')
    return { rows, executed: globalThis.pbBiliUnsafe === true }
  })
  await page.waitForTimeout(200); page.off('request', capture)
  assert.equal(inert.executed, false); assert.equal(inert.rows[0].title, 'Safe title')
  assert.ok(!resourceRequests.some(url => url.includes('pb-bili-never-') || url.includes('/test.jpg')))
  add('server-markup-parser-is-inert')
  assert.equal(await page.evaluate(() => performance.getEntriesByType('resource').filter(r => r.initiatorType === 'script' && !r.name.startsWith('chrome-extension://')).length), 0)
  add('mobile-entry-to-light-document', { url: page.url() })
  const initialCards = await host.locator('.card[href]').count()
  await host.getByRole('button', { name: '加载更多', exact: true }).scrollIntoViewIfNeeded()
  await page.waitForFunction(n => document.querySelector('#pb-bili-host').shadowRoot.querySelectorAll('.card[href]').length > n, initialCards, { timeout: 20000 })
  add('home-next-batch', { before: initialCards, after: await host.locator('.card[href]').count() })
  await enter('https://search.bilibili.com/all?keyword=Chromium')
  const initialDocument = await page.evaluate(() => performance.timeOrigin)
  await host.getByRole('searchbox').fill('浏览器')
  await host.getByRole('searchbox').press('Enter')
  await page.waitForFunction(() => new URL(location.href).searchParams.get('keyword') === '浏览器' && document.querySelector('#pb-bili-host').shadowRoot.querySelectorAll('.card[href]').length > 0)
  assert.equal(await page.evaluate(() => performance.timeOrigin), initialDocument)
  await host.getByRole('button', { name: '最新', exact: true }).click()
  await page.waitForFunction(() => new URL(location.href).searchParams.get('order') === 'pubdate' && document.querySelector('#pb-bili-host').shadowRoot.querySelectorAll('.card[href]').length > 0)
  assert.equal(await page.evaluate(() => performance.timeOrigin), initialDocument)
  add('search-and-sort-without-document-reload', { cards: await host.locator('.card[href]').count() })
  const serverPages = await page.evaluate(async () => {
    const { searchRows } = await import(chrome.runtime.getURL('state.mjs'))
    const pages = []
    for (const page of [1, 2]) {
      const response = await chrome.runtime.sendMessage({ op: 'listingMarkup', kind: 'search', keyword: '浏览器', order: 'pubdate', page, id: String(900000000 + page) })
      if (!response.ok) throw Error(response.error)
      const listing = PbBiliCore.markupListing(response.data.html, response.data.source)
      const rows = searchRows(listing.state, page)
      if (!rows) throw Error('No verified server video page')
      pages.push(rows.map(row => ({ bvid: row.bvid, published: row.pubdate })))
    }
    return pages
  })
  assert.ok(serverPages.every(rows => rows.length > 0 && rows.every(row => Number.isFinite(row.published))))
  assert.ok(serverPages.every(rows => rows.every((row, index) => !index || row.published <= rows[index - 1].published)), 'Server response did not use the requested publication sort')
  assert.notEqual(serverPages[0][0].bvid, serverPages[1][0].bvid, 'Server pagination repeated the first page')
  add('static-server-search-sort-and-pagination', { counts: serverPages.map(rows => rows.length) })
  await page.goBack({ waitUntil: 'domcontentloaded' })
  await page.waitForURL(url => url.searchParams.get('keyword') === 'Chromium', { timeout: 10000 })
  await page.waitForFunction(() => document.documentElement.hasAttribute('data-pb-bili-active'))
  await page.waitForFunction(previous => performance.timeOrigin !== previous, initialDocument)
  assert.equal(new URL(page.url()).searchParams.get('keyword'), 'Chromium')
  add('browser-back-restores-search')
  }
  await enter('https://www.bilibili.com/video/BV1FR1azREux/')
  assert.equal(new URL(page.url()).hostname, 'www.bilibili.com', 'Unaccepted embed must retain the original player context')
  const documents = wire.filter(h => requests.get(h.requestId)?.type === 'Document' && requests.get(h.requestId)?.url.includes('/video/BV1FR1azREux/'))
  assert.ok(documents.some(h => h.ua.includes('Chrome/') && !/Mobile|Android|Headless/.test(h.ua)), 'No post-DNR desktop video document UA observed')
  add('original-player-fallback-and-wire-identity')
  await page.waitForFunction(() => document.querySelector('#pb-bili-host').shadowRoot.querySelectorAll('.comment').length > 0, null, { timeout: 20000 })
  // Retain actual ElementHandles to prove rotation does not replace the video.
  const video = await page.locator('video').elementHandle()
  // One control set: the add-on touch layer inside the official player.
  const touch = page.locator('#pb-bili-touch')
  await touch.waitFor({ state: 'attached', timeout: 20000 })
  add('single-control-set', await page.evaluate(() => ({
    nativeBarsVisible: [...document.querySelectorAll('[data-pb-bili-player] .bpx-player-control-wrap')].filter(n => getComputedStyle(n).visibility !== 'hidden').length,
    addonSliders: document.getElementById('pb-bili-touch').shadowRoot.querySelectorAll('input[type=range]').length,
    hostSliders: document.getElementById('pb-bili-host').shadowRoot.querySelectorAll('input[type=range]').length,
  })))
  assert.deepEqual(records.at(-1), { name: 'single-control-set', nativeBarsVisible: 0, addonSliders: 1, hostSliders: 0 })
  const reveal = async () => { if (await touch.evaluate(n => n.hasAttribute('data-hidden'))) await touch.locator('.tp-surface').tap({ position: { x: 40, y: 30 } }) }
  await page.waitForFunction(() => document.querySelector('video')?.readyState >= 2, null, { timeout: 20000 })
  await reveal()
  if (await video.evaluate(v => v.paused)) await touch.getByRole('button', { name: '播放', exact: true }).tap()
  const start = await video.evaluate(v => ({ time: v.currentTime, width: v.videoWidth, height: v.videoHeight }))
  await page.waitForFunction(time => document.querySelector('video')?.currentTime > time + .5, start.time, { timeout: 20000 })
  const finish = await video.evaluate(v => ({ time: v.currentTime, width: v.videoWidth, height: v.videoHeight, error: v.error?.code || null }))
  add('original-video-advances', { start, finish })
  assert.ok(finish.time > start.time && finish.width > 0 && finish.error === null)
  await reveal()
  await page.screenshot({ path: path.join(out, 'touch-controls-landscape.png') })
  {
    await reveal(); await touch.getByRole('button', { name: '暂停', exact: true }).tap({ timeout: 5000 })
    await page.waitForFunction(() => document.querySelector('video')?.paused)
    const beforeSeek = await video.evaluate(v => v.currentTime)
    await touch.getByRole('slider', { name: '播放进度' }).focus()
    for (let i = 0; i < 12; i++) await page.keyboard.press('ArrowRight')
    await page.waitForFunction(before => document.querySelector('video')?.currentTime > before + .8, beforeSeek)
    const afterSeek = await video.evaluate(v => v.currentTime)
    assert.ok(afterSeek < beforeSeek + 3, 'Original global arrow shortcuts escaped the addon slider')
    add('seek-through-visible-control', { before: beforeSeek, after: afterSeek })
    await reveal(); await touch.getByRole('button', { name: '播放', exact: true }).tap({ timeout: 5000 })
    await page.waitForFunction(() => !document.querySelector('video')?.paused)
    add('original-video-play-pause-controls')
  }
  await reveal(); await touch.getByRole('button', { name: '播放选项', exact: true }).tap()
  const sheet = touch.getByRole('dialog', { name: '播放选项' })
  const muted = await video.evaluate(v => v.muted)
  await sheet.getByRole('button', { name: muted ? '已静音' : '静音', exact: true }).tap()
  assert.equal(await video.evaluate(v => v.muted), !muted)
  await sheet.getByRole('button', { name: muted ? '静音' : '已静音', exact: true }).tap()
  assert.equal(await video.evaluate(v => v.muted), muted)
  await sheet.getByRole('button', { name: '1.5×', exact: true }).tap()
  const rate = await video.evaluate(v => v.playbackRate)
  await sheet.getByRole('button', { name: '1×', exact: true }).tap()
  add('mute-restore-and-speed', { rateAfterChoosing: rate })
  await page.waitForFunction(() => document.querySelectorAll('.bpx-player-ctrl-quality-menu-item').length > 0, null, { timeout: 15000 }).catch(() => {})
  await page.waitForTimeout(500)
  add('official-quality-options', { options: await sheet.getByRole('group', { name: '清晰度' }).getByRole('button').allTextContents() })
  await sheet.getByRole('button', { name: '关闭播放选项' }).tap()
  await host.locator('.related-item[href]').first().waitFor({ timeout: 15000 })
  add('related-tab', { count: await host.locator('.related-item[href]').count() })
  await host.getByRole('tab', { name: /评论/ }).click()
  assert.ok(await host.locator('.comments').isVisible()); assert.ok(!(await host.locator('.related').isVisible()))
  await host.locator('.comments .comment:not(.skeleton), .comments > .status:not(:empty)').first().waitFor({ timeout: 15000 })
  const reply = host.locator('.comment-actions button').first()
  if (await reply.count()) {
    await reply.click()
    try {
      await host.locator('.replies .comment').first().waitFor({ timeout: 10000 })
      add('comment-replies', { count: await host.locator('.replies .comment').count() })
    } catch (_) { add('comment-replies-not-accepted', { message: await host.locator('.replies').first().innerText() }) }
  }
  const beforeComments = await page.evaluate(() => performance.timeOrigin)
  await host.getByRole('group', { name: '评论排序' }).getByRole('button', { name: '时间', exact: true }).click()
  await page.waitForFunction(() => document.querySelector('#pb-bili-host').shadowRoot.querySelector('.comments .more')?.disabled === false)
  assert.equal(await page.evaluate(() => performance.timeOrigin), beforeComments)
  add('comments-sort-without-reload', { count: await host.locator('.comments > div > .comment').count(),
    message: await host.locator('.comments > .status').innerText() })
  await page.setViewportSize({ width: 568, height: 1210 })
  await page.waitForTimeout(400)
  assert.ok(await video.evaluate(v => v === document.querySelector('video') && v.isConnected))
  assert.ok(await host.locator('.details').isVisible()); assert.ok(await host.locator('.comments').isVisible())
  await host.getByRole('tab', { name: '推荐', exact: true }).click()
  assert.ok(await host.locator('.related').isVisible())
  // Nothing of the original page may paint over the add-on.
  assert.ok(await page.evaluate(() => [450, 700, 1000].every(y => document.elementFromPoint(100, y)?.id === 'pb-bili-host')), 'Original page shows over the add-on')
  await page.screenshot({ path: path.join(out, 'portrait-watch.png') })
  add('rotation-preserves-original-video-node-and-portrait-layout')
  await page.setViewportSize({ width, height })
  await page.waitForTimeout(400)
  {
    await reveal(); await touch.getByRole('button', { name: '全屏', exact: true }).tap()
    await page.waitForFunction(() => document.fullscreenElement?.contains(document.getElementById('pb-bili-touch')), null, { timeout: 5000 })
    assert.ok(await video.evaluate(v => v === document.querySelector('video') && document.fullscreenElement.contains(v)))
    await page.screenshot({ path: path.join(out, 'touch-fullscreen.png') })
    await reveal(); await touch.getByRole('button', { name: '退出全屏', exact: true }).tap()
    await page.waitForFunction(() => !document.fullscreenElement && !document.documentElement.hasAttribute('data-pb-bili-fullscreen'), null, { timeout: 5000 })
    assert.ok(await video.evaluate(v => v === document.querySelector('video') && v.isConnected))
    add('touch-fullscreen-roundtrip')
  }
  const first = await browser.send('SystemInfo.getProcessInfo'), startAt = performance.now()
  await page.waitForTimeout(2000)
  const second = await browser.send('SystemInfo.getProcessInfo'), seconds = (performance.now() - startAt) / 1000
  const memory = []
  for (const process of second.processInfo) {
    try {
      const raw = await readFile('/proc/' + process.id + '/smaps_rollup', 'utf8')
      const pss = /^Pss:\s+(\d+)/m.exec(raw), swap = /^SwapPss:\s+(\d+)/m.exec(raw)
      const previous = first.processInfo.find(p => p.id === process.id)
      memory.push({ type: process.type, pssKiB: pss ? Number(pss[1]) : null, swapPssKiB: swap ? Number(swap[1]) : null,
        cpuOneCorePercent: previous ? 100 * (process.cpuTime - previous.cpuTime) / seconds : null })
    } catch (_) { memory.push({ type: process.type, pssKiB: null, swapPssKiB: null, cpuOneCorePercent: null }) }
  }
  add('isolated-host-browser-resource-sample', { seconds, processes: memory })
  const part = host.locator('.part').filter({ hasText: /^P2 / })
  if (await part.count()) {
    await part.click()
    await page.waitForURL(url => url.searchParams.get('p') === '2')
    await page.waitForFunction(() => document.documentElement.hasAttribute('data-pb-bili-active'), null, { timeout: 25000 })
    assert.equal(await page.locator('video').count(), 1)
    add('part-navigation', { part: new URL(page.url()).searchParams.get('p') })
  }
  await host.getByRole('link', { name: '主页', exact: true }).click()
  await page.waitForFunction(() => document.documentElement.hasAttribute('data-pb-bili-active') && !!document.querySelector('#pb-bili-host').shadowRoot.querySelector('.grid'))
  await host.getByRole('link', { name: '我', exact: true }).click()
  await host.getByText('尚未登录', { exact: true }).waitFor()
  add('anonymous-account-state')
  await host.getByRole('link', { name: '设置', exact: true }).click()
  await host.getByRole('heading', { name: '插件设置', exact: true }).waitFor()
  add('same-origin-account-and-settings-navigation')
  await host.getByRole('button', { name: '返回原版', exact: true }).click()
  await page.waitForFunction(() => !document.documentElement.hasAttribute('data-pb-bili-active') && document.querySelector('#pb-bili-recovery button'))
  assert.equal(await page.locator('[data-pb-bili-player]').count(), 0)
  add('disable-restores-original')
  await page.getByRole('button', { name: '启用 Pb Bilibili' }).click()
  await page.waitForFunction(() => document.documentElement.hasAttribute('data-pb-bili-active'), null, { timeout: 25000 })
  add('re-enable-restores-plugin')
  await enter('https://www.bilibili.com/')
  await context.setOffline(true)
  await host.getByRole('button', { name: '换一批' }).click()
  await host.locator('.status.error').waitFor({ timeout: 18000 })
  add('offline-error-visible', { message: await host.locator('.status.error').innerText() })
  await context.setOffline(false)
  await host.getByRole('button', { name: '重试', exact: true }).click()
  await page.waitForFunction(() => document.querySelector('#pb-bili-host').shadowRoot.querySelectorAll('.card[href]').length > 0 && !document.querySelector('#pb-bili-host').shadowRoot.querySelector('.status.error'))
  add('online-retry-restores-data')
  await page.goto('https://example.com/', { waitUntil: 'domcontentloaded', timeout: 20000 })
  assert.equal(await page.locator('#pb-bili-host').count(), 0)
  assert.equal(await page.evaluate(() => typeof globalThis.PbBiliCore), 'undefined')
  add('unrelated-site-unchanged')
  assert.ok(apiCookieObserved, 'API requests did not carry the site cookie')
  assert.equal((await context.cookies('https://api.bilibili.com/')).find(cookie => cookie.name === 'buvid3')?.value, observedDevice)
  add('native-cookie-store-preserved', { apiCookieObserved, authenticatedAccount: 'not-tested' })
  assert.deepEqual(await sourceHashes(root), inputs, 'Source changed during the native run')
} finally {
  if (page && !page.isClosed()) {
    records.push({ name: 'final-observed-state', ...await page.evaluate(() => ({
      path: location.origin + location.pathname + location.search, active: document.documentElement.hasAttribute('data-pb-bili-active'),
      fullscreen: !!document.fullscreenElement, recovery: document.querySelector('#pb-bili-recovery')?.textContent,
      videos: [...document.querySelectorAll('video')].map(v => ({ paused: v.paused, ready: v.readyState,
        time: v.currentTime, duration: v.duration, error: v.error?.code || null, ended: v.ended,
        width: v.videoWidth, height: v.videoHeight })),
    })).catch(() => ({ unavailable: true })) })
    await page.screenshot({ path: path.join(out, 'final-observed.png') }).catch(() => {})
  }
  await writeFile(path.join(out, 'source.sha256.json'), JSON.stringify(inputs, null, 2) + '\n')
  await writeFile(path.join(out, 'flows.json'), JSON.stringify(records, null, 2) + '\n')
  await context.close(); await rm(profile, { recursive: true, force: true })
}
