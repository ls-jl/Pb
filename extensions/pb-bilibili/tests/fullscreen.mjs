// Native MV3 and native touch dispatch on the real official player.
import { mkdtemp, mkdir, writeFile, rm } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'
import { sourceHashes } from './source.mjs'
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const { chromium } = await import(process.env.PB_PLAYWRIGHT_MODULE || 'playwright-core')
const out = path.resolve(process.env.PB_BILI_EVIDENCE || '/srv/Pb-build/Pb/extensions/bilibili-fullscreen')
await mkdir(out, { recursive: true })
const inputs = await sourceHashes(root), records = []
const profile = await mkdtemp(path.join(out, 'profile-'))
const context = await chromium.launchPersistentContext(profile, { executablePath: process.env.PB_CHROME || '/usr/bin/google-chrome',
  headless: true, viewport: { width: 960, height: 266 }, hasTouch: true,
  ignoreDefaultArgs: ['--disable-extensions'], args: ['--enable-unsafe-extension-debugging'] })
let page
try {
  const browser = await context.browser().newBrowserCDPSession()
  await browser.send('Extensions.loadUnpacked', { path: root })
  page = await context.newPage()
  await page.goto('https://www.bilibili.com/video/BV1FR1azREux/', { waitUntil: 'commit' })
  const host = page.locator('#pb-bili-host')
  await host.getByRole('button', { name: '全屏', exact: true }).waitFor({ timeout: 30000 })
  const video = await page.locator('video').elementHandle()
  await page.waitForFunction(() => document.querySelector('video')?.readyState >= 2, null, { timeout: 30000 })
  for (const [width, height] of [[960, 266], [568, 1210], [1210, 568]]) {
    await page.setViewportSize({ width, height })
    await host.getByRole('button', { name: '全屏', exact: true }).click()
    const full = page.locator('#pb-bili-full-controls')
    await full.waitFor({ timeout: 5000 })
    assert.ok(await full.evaluate(node => document.fullscreenElement?.contains(node)))
    assert.ok(await video.evaluate(v => v === document.querySelector('video')))
    if (!await video.evaluate(v => v.paused)) await full.getByRole('button', { name: '暂停', exact: true }).tap()
    await page.waitForFunction(() => document.querySelector('video')?.paused)
    const before = await video.evaluate(v => v.currentTime)
    const surface = await full.locator('.full-surface').boundingBox()
    await page.touchscreen.tap(surface.x + surface.width * .8, surface.y + surface.height * .35)
    await page.touchscreen.tap(surface.x + surface.width * .8, surface.y + surface.height * .35)
    const after = await video.evaluate(v => v.currentTime)
    assert.ok(after >= before + 9 && after <= before + 11, 'Double tap must seek once, not toggle the original player')
    const slider = full.getByRole('slider', { name: '播放进度' })
    const box = await slider.boundingBox()
    assert.ok(box.height >= 44)
    const session = await context.newCDPSession(page)
    const point = fraction => ({ x: box.x + box.width * fraction, y: box.y + box.height / 2, id: 1 })
    await session.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [point(.1)] })
    for (const fraction of [.14, .18, .22, .26, .3]) {
      await session.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [point(fraction)] })
      await page.waitForTimeout(30)
    }
    await session.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] })
    await session.detach()
    const seeked = await video.evaluate(v => v.currentTime)
    assert.ok(Math.abs(seeked - after) > 3, 'Native touch slider did not seek')
    await page.screenshot({ path: path.join(out, `fullscreen-${width}x${height}.png`) })
    await full.getByRole('button', { name: '退出全屏', exact: true }).tap()
    await page.waitForFunction(() => !document.fullscreenElement && !document.getElementById('pb-bili-full-controls'))
    assert.equal(await page.locator('video').count(), 1)
    assert.equal(await page.locator('[data-pb-bili-touch-fullscreen]').count(), 0)
    records.push({ width, height, before, afterDoubleTap: after, afterSlider: seeked, status: 'passed' })
    console.log(JSON.stringify(records.at(-1)))
  }
  assert.deepEqual(await sourceHashes(root), inputs)
} finally {
  if (page && !page.isClosed()) {
    await page.screenshot({ path: path.join(out, 'final-observed.png'), timeout: 5000 }).catch(() => {})
    records.push({ finalState: await page.evaluate(() => ({ full: !!document.fullscreenElement,
      controls: !!document.getElementById('pb-bili-full-controls'),
      recovery: document.getElementById('pb-bili-recovery')?.textContent,
      video: [...document.querySelectorAll('video')].map(v => ({ ready: v.readyState, paused: v.paused, time: v.currentTime, error: v.error?.code || null })),
    })).catch(() => null) })
  }
  await writeFile(path.join(out, 'fullscreen.json'), JSON.stringify({ inputs, records }, null, 2) + '\n')
  await context.close(); await rm(profile, { recursive: true, force: true })
}
