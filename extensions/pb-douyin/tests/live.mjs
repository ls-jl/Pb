// Real site, fresh anonymous profile, native extension. Never solve a challenge
// or borrow a signed-in browser. Closing the site's optional login is ordinary UI.
import { mkdtemp, mkdir, rm, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'
import { sourceHashes } from './source.mjs'
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const { chromium } = await import(process.env.PB_PLAYWRIGHT_MODULE || 'playwright-core')
const out = path.resolve(process.env.PB_DOUYIN_EVIDENCE || '/srv/Pb-build/Pb/extensions/douyin-live')
await mkdir(out, { recursive: true })
const profile = await mkdtemp(path.join(out, 'profile-')), inputs = await sourceHashes(root)
const context = await chromium.launchPersistentContext(profile, { executablePath: process.env.PB_CHROME || '/usr/bin/google-chrome',
  headless: process.env.PB_HEADLESS === '1', viewport: { width: 1210, height: 568 }, hasTouch: true,
  ignoreDefaultArgs: ['--disable-extensions'], args: ['--enable-unsafe-extension-debugging'] })
const records = []
const record = (name, fields = {}) => { records.push({ name, ...fields }); console.log(JSON.stringify(records.at(-1))) }
try {
  const browser = await context.browser().newBrowserCDPSession()
  const loaded = await browser.send('Extensions.loadUnpacked', { path: root }); record('native-load', loaded)
  const page = await context.newPage()
  page.on('pageerror', error => record('page-error', { error: error.message.slice(0, 180) }))
  await page.goto('https://www.douyin.com/', { waitUntil: 'domcontentloaded', timeout: 30000 })
  await page.waitForTimeout(3000)
  record('home', await page.evaluate(() => ({ title: document.title, protocol: location.protocol, path: location.pathname,
    light: location.protocol === 'chrome-extension:', originalVideo: document.querySelectorAll('video').length })))
  await page.screenshot({ path: path.join(out, 'home.png') })
  await page.goto('https://www.douyin.com/video/7356906132482428172', { waitUntil: 'domcontentloaded', timeout: 30000 })
  await page.waitForTimeout(6000)
  // Inspect the actual optional login close icon at the top-right of its panel.
  // Do not click through verification, submit credentials or delete the dialog.
  const close = await page.evaluate(() => [...document.querySelectorAll('[id^="login-full-panel-"] svg')].map(n => n.getBoundingClientRect())
    .filter(b => b.width >= 12 && b.width <= 40 && b.height >= 12 && b.height <= 40 && b.x > innerWidth * .7 && b.y < 120)
    .map(b => ({ x: b.x + b.width / 2, y: b.y + b.height / 2 }))[0] || null)
  if (close) { await page.mouse.click(close.x, close.y); record('closed-optional-official-login'); await page.waitForTimeout(1500) }
  const host = page.locator('#pb-douyin-host')
  if (!await host.count()) {
    record('video-not-activated', await page.evaluate(() => ({ title: document.title,
      videos: [...document.querySelectorAll('video')].map(v => ({ ready: v.readyState, width: v.videoWidth, time: v.currentTime })),
      recovery: document.getElementById('pb-douyin-recovery')?.textContent })))
    await page.screenshot({ path: path.join(out, 'video-blocked.png') })
  } else {
    const v = await page.locator('[data-pb-douyin-player] video').first().elementHandle()
    assert.ok(v, 'Original player not retained')
    if (await v.evaluate(v => v.paused)) await host.getByRole('button', { name: '播放', exact: true }).click()
    const before = await v.evaluate(v => v.currentTime)
    await page.waitForFunction(before => [...document.querySelectorAll('[data-pb-douyin-player] video')].some(v => v.currentTime > before + .5), before)
    record('official-video-advances', await v.evaluate(v => ({ time: v.currentTime, width: v.videoWidth, height: v.videoHeight, ready: v.readyState, error: v.error?.code || null })))
    for (const [w, h] of (process.env.PB_DOUYIN_CONTROLS_ONLY ? [[960,266]] : [[960,266],[936,280],[568,1210],[1210,568],[266,960],[280,936]])) {
      await page.setViewportSize({ width: w, height: h }); await page.waitForTimeout(400)
      const data = await page.evaluate(() => {
        const s = document.getElementById('pb-douyin-host')?.shadowRoot, box = node => node?.getBoundingClientRect().toJSON()
        return { main: box(s?.querySelector('main')), slot: box(s?.querySelector('.player-slot')),
          player: box(document.querySelector('[data-pb-douyin-player]')), video: box(document.querySelector('[data-pb-douyin-player] video')),
          computed: (() => { const p = document.querySelector('[data-pb-douyin-player]'); if (!p) return null; const s = getComputedStyle(p); return {
            position: s.position, left: s.left, top: s.top, width: s.width, height: s.height, x: getComputedStyle(document.documentElement).getPropertyValue('--pb-dy-x'),
            y: getComputedStyle(document.documentElement).getPropertyValue('--pb-dy-y'), w: getComputedStyle(document.documentElement).getPropertyValue('--pb-dy-w'),
            inline: p.getAttribute('style'), ancestors: [...(function*(){ let n=p.parentElement; for(let i=0;i<8&&n;i++,n=n.parentElement)yield n })()].map(n=>({cls:n.className,owned:n.hasAttribute('data-pb-douyin-ancestor'),transform:getComputedStyle(n).transform,will:getComputedStyle(n).willChange,contain:getComputedStyle(n).contain})) } })(),
          buttons: [...s?.querySelectorAll('.media-controls button') || []].map(n => ({ label: n.getAttribute('aria-label'), ...box(n) })) }
      })
      record('layout', { size: [w, h], ...data })
      assert.ok(data.main?.right <= w + 1 && data.main?.bottom <= h + 1)
      assert.ok(data.player?.width > 0 && data.player.right <= w + 1 && data.player.bottom <= h + 1)
      assert.ok(await v.evaluate(v => v.isConnected && v === document.querySelector('[data-pb-douyin-player] video')))
      await page.screenshot({ path: path.join(out, `video-${w}x${h}.png`) })
    }
    if (process.env.PB_DOUYIN_OBSERVE_ONLY) record('native-input-not-accepted', { reason: 'Unmodified official-page baseline also received no native input; observation is not interaction acceptance.' })
    else {
    await page.setViewportSize({ width: 960, height: 266 }); await page.waitForTimeout(300)
    await v.evaluate(v => { window.pbMediaEvents = []; for (const name of ['play', 'pause', 'ended']) v.addEventListener(name, () => window.pbMediaEvents.push({ name, time: v.currentTime, paused: v.paused })) })
    await host.getByRole('button', { name: '暂停', exact: true }).tap()
    record('pause-observation', await page.evaluate(() => ({ paused: document.querySelector('[data-pb-douyin-player] video')?.paused, events: window.pbMediaEvents })))
    assert.equal(await v.evaluate(v => v.paused), true)
    await host.getByRole('button', { name: '播放', exact: true }).tap()
    record('play-pause-controls')
    const muted = await v.evaluate(v => v.muted)
    await host.getByRole('button', { name: muted ? '恢复声音' : '静音', exact: true }).tap()
    assert.equal(await v.evaluate(v => v.muted), !muted)
    record('mute-control', { audibleConfirmation: 'not-tested' })
    await host.getByRole('button', { name: '全屏', exact: true }).tap()
    await page.waitForFunction(() => !!document.fullscreenElement)
    const full = page.locator('#pb-douyin-full-host')
    await full.getByRole('button', { name: '退出全屏', exact: true }).tap()
    await page.waitForFunction(() => !document.fullscreenElement)
    record('fullscreen-controls')
    }
  }
  await page.goto('https://www.douyin.com/search/' + encodeURIComponent('风景') + '?type=video', { waitUntil: 'domcontentloaded' })
  await page.waitForTimeout(7000)
  record('search', await page.evaluate(() => ({ title: document.title, protocol: location.protocol, path: location.pathname,
    cards: document.getElementById('pb-douyin-host')?.shadowRoot.querySelectorAll('.card').length ?? null,
    recovery: document.getElementById('pb-douyin-recovery')?.textContent })))
  await page.screenshot({ path: path.join(out, 'search.png') })
  assert.deepEqual(await sourceHashes(root), inputs)
} finally {
  await writeFile(path.join(out, 'live.json'), JSON.stringify({ inputs, records }, null, 2) + '\n')
  await context.close(); await rm(profile, { recursive: true, force: true })
}
