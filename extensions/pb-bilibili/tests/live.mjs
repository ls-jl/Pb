// Real extension loading in an isolated Chromium profile. No injected addon
// implementation, no fake chrome APIs and no request interception.
import { mkdtemp, mkdir, writeFile, rm } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'
import { sourceHashes } from './source.mjs'
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const { chromium } = await import(process.env.PB_PLAYWRIGHT_MODULE || 'playwright-core')
const sizes = (process.env.PB_BILI_SIZES || '960x266,936x280,568x1210,1210x568,266x960,280x936').split(',').map(size => size.split('x').map(Number))
const out = path.resolve(process.env.PB_BILI_EVIDENCE || '/srv/Pb-build/Pb/extensions/bilibili-live')
await mkdir(out, { recursive: true })
const profile = await mkdtemp(path.join(out, 'profile-'))
const inputs = await sourceHashes(root)
const context = await chromium.launchPersistentContext(profile, { executablePath: process.env.PB_CHROME || '/usr/bin/google-chrome',
  headless: true, viewport: { width: sizes[0][0], height: sizes[0][1] }, hasTouch: true, locale: 'zh-CN',
  ignoreDefaultArgs: ['--disable-extensions'],
  args: ['--enable-unsafe-extension-debugging'], acceptDownloads: false })
const records = [], failures = []
try {
  const cdp = await context.browser().newBrowserCDPSession()
  const loaded = await cdp.send('Extensions.loadUnpacked', { path: root })
  records.push({ kind: 'native-extension-load', ...loaded })
  context.on('serviceworker', worker => {
    worker.on('console', entry => failures.push('worker: ' + entry.text().slice(0, 500)))
  })
  const page = await context.newPage()
  page.on('pageerror', error => failures.push(error.message))
  const headers = []
  page.on('request', r => { if (r.isNavigationRequest()) headers.push({ url: new URL(r.url()).origin + new URL(r.url()).pathname,
    ua: r.headers()['user-agent'], mobile: r.headers()['sec-ch-ua-mobile'], platform: r.headers()['sec-ch-ua-platform'] }) })
  for (const [name, url] of [['home', 'https://www.bilibili.com/'], ['search', 'https://search.bilibili.com/all?keyword=Chromium'],
    ['video', 'https://www.bilibili.com/video/BV1FR1azREux/']]) {
    await page.goto(url, { waitUntil: 'commit', timeout: 30000 })
    try { await page.waitForFunction(() => document.documentElement.hasAttribute('data-pb-bili-active') || document.querySelector('#pb-bili-recovery'), null, { timeout: 35000 }) }
    catch (error) {
      records.push({ kind: 'startup-failure', name, error: error.message,
        worker: context.serviceWorkers().map(w => w.url()),
        observed: await page.evaluate(() => ({ title: document.title, host: !!document.getElementById('pb-bili-host'),
          ua: navigator.userAgent, text: document.body.innerText.slice(0, 250) })) })
    }
    if (name === 'video') await page.waitForTimeout(5000)
    else await page.waitForFunction(() => {
      const root = document.querySelector('#pb-bili-host')?.shadowRoot
      return root?.querySelector('.card[href]') || root?.querySelector('.status.error') || document.getElementById('pb-bili-recovery')
    }, null, { timeout: 25000 })
    for (const [w, h] of sizes) {
      await page.setViewportSize({ width: w, height: h }); await page.waitForTimeout(350)
      await page.waitForFunction(() => {
        const root = document.querySelector('#pb-bili-host')?.shadowRoot
        return !root || [...root.querySelectorAll('.cover img')].slice(0, 2).every(img => img.complete)
      }, null, { timeout: 8000 }).catch(() => {})
      const result = await page.evaluate(() => {
        const root = document.querySelector('#pb-bili-host')?.shadowRoot
        const box = node => node?.getBoundingClientRect().toJSON()
        return { active: document.documentElement.hasAttribute('data-pb-bili-active'), viewport: [innerWidth, innerHeight], url: location.href,
          scripts: [...document.scripts].map(script => script.src),
          externalScriptResources: performance.getEntriesByType('resource').filter(r => r.initiatorType === 'script' && !r.name.startsWith('chrome-extension://')).length,
          identity: { ua: navigator.userAgent, mobile: navigator.userAgentData?.mobile },
          recovery: document.querySelector('#pb-bili-recovery')?.textContent,
          images: root && [...root.querySelectorAll('.cover img')].slice(0, 2).map(img => ({ complete: img.complete, width: img.naturalWidth })),
          text: root?.textContent.slice(0, 2500), cards: root?.querySelectorAll('.card[href]').length,
          emptyTitles: root && [...root.querySelectorAll('.card-title')].filter(node => !node.textContent.trim()).length,
          nav: box(root?.querySelector('.nav')), main: box(root?.querySelector('main')), grid: box(root?.querySelector('.grid')),
          gridColumns: root?.querySelector('.grid') && getComputedStyle(root.querySelector('.grid')).gridTemplateColumns,
          watch: box(root?.querySelector('.watch')), side: box(root?.querySelector('.side')),
          slot: box(root?.querySelector('.player-slot')), player: box(document.querySelector('[data-pb-bili-player]')),
          videos: [...document.querySelectorAll('video')].map(v => ({ ready: v.readyState, paused: v.paused, currentTime: v.currentTime, muted: v.muted, error: v.error?.code || null, rect: box(v) })),
        }
      })
      records.push({ kind: 'page', name, width: w, height: h, ...result })
      await page.screenshot({ path: path.join(out, name + '-' + w + 'x' + h + '.png') })
    }
  }
  records.push({ kind: 'headers', values: headers }, { kind: 'page-errors', values: failures })
  await writeFile(path.join(out, 'results.json'), JSON.stringify(records, null, 2) + '\n')
  console.log(JSON.stringify({ extension: loaded.id, pages: records.filter(r => r.kind === 'page').map(r => ({ page: r.name, size: [r.width, r.height], active: r.active, cards: r.cards,
    images: r.images, recovery: r.recovery, main: r.main, player: r.player })), errors: failures }, null, 2))
  assert.ok(records.filter(r => r.kind === 'page').every(r => r.active), 'Some pages did not activate; see real-site errors in evidence')
  assert.deepEqual(await sourceHashes(root), inputs, 'Source changed during the native run')
  for (const r of records.filter(r => r.kind === 'page')) {
    assert.ok(r.main && r.main.x >= 0 && r.main.right <= r.width + 1 && r.main.bottom <= r.height + 1, 'Main content escaped the viewport')
    if (r.name !== 'video') {
      assert.equal(new URL(r.url).protocol, 'chrome-extension:', 'Listing still retained the original site document')
      assert.equal(r.externalScriptResources, 0, 'Standalone listing loaded remote page scripts')
      assert.ok(r.scripts.every(src => src.startsWith('chrome-extension://')))
      const columns = r.gridColumns.trim().split(/\s+/).length
      // Narrow portrait: one column; short landscape strips and wide windows: three.
      const expected = r.height > r.width && r.width <= 420 ? 1 : r.width > r.height && r.height <= 310 || r.width >= 900 ? 3 : 2
      assert.equal(columns, expected, 'Wrong feed column count at ' + r.width + 'x' + r.height)
      assert.ok(r.cards > 0 && r.images.every(img => img.complete && img.width > 0), 'Real video thumbnails did not load')
      assert.equal(r.emptyTitles, 0, 'A placeholder was shown as a video')
    }
    // Landscape watch: the player fills the left column top to bottom.
    if (r.width > r.height && r.name === 'video') {
      assert.ok(Math.abs(r.slot.height - r.watch.height) <= 1, 'Player does not fill the column height')
      assert.ok(r.side.width >= r.width * .3, 'Side column is too narrow')
    }
  }
  for (const r of records.filter(r => r.kind === 'page' && r.name === 'video')) {
    const v = r.videos[0]?.rect, slot = r.slot
    assert.ok(v && slot && v.width > 0 && v.height > 0 && v.x >= slot.x - 1 && v.y >= slot.y - 1 && v.right <= slot.right + 1 && v.bottom <= slot.bottom + 1,
      'Official video escaped its slot at ' + r.width + 'x' + r.height)
  }
} finally {
  await writeFile(path.join(out, 'source.sha256.json'), JSON.stringify(inputs, null, 2) + '\n')
  await writeFile(path.join(out, 'results.json'), JSON.stringify([...records, { kind: 'errors', values: failures }], null, 2) + '\n')
  await context.close(); await rm(profile, { recursive: true, force: true })
}
