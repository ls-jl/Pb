// Local origin and media only. Load the unchanged MV3 manifest in a temporary profile.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { sourceHashes } from './source.mjs'

const root = fileURLToPath(new URL('../', import.meta.url))
const { chromium } = await import(process.env.PB_PLAYWRIGHT_MODULE || 'playwright-core')
const inputs = await sourceHashes(root)
const scratch = await mkdtemp(path.join(tmpdir(), 'pb-bili-fixture-'))
let context
try {
  const clip = path.join(scratch, 'clip.mp4')
  execFileSync('ffmpeg', ['-loglevel', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=160x90:rate=12', '-t', '40',
    '-c:v', 'libx264', '-threads', '1', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', clip])
  const html = '<!doctype html><meta charset="utf-8"><div id="bilibili-player"><div class="bpx-player-container">' +
    '<video muted playsinline preload="auto" src="data:video/mp4;base64,' + await readFile(clip, 'base64') + '"></video></div></div>'
  context = await chromium.launchPersistentContext(path.join(scratch, 'profile'), {
    executablePath: process.env.PB_CHROME || '/usr/bin/google-chrome', headless: true,
    viewport: { width: 960, height: 266 }, hasTouch: true, ignoreDefaultArgs: ['--disable-extensions'],
    args: ['--enable-unsafe-extension-debugging', '--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND'],
  })
  await context.route(/^https?:/, route => {
    const url = new URL(route.request().url())
    if (url.hostname === 'www.bilibili.com') return route.fulfill({ contentType: 'text/html', body: html })
    if (url.hostname !== 'api.bilibili.com') return route.abort()
    const data = url.pathname === '/x/web-interface/view' ?
      { aid: 12345, title: 'Fixture', pages: [{ page: 1, part: 'A' }, { page: 2, part: 'B' }] } : { replies: [] }
    return route.fulfill({ json: { code: 0, data } })
  })
  const browser = await context.browser().newBrowserCDPSession()
  const loaded = await browser.send('Extensions.loadUnpacked', { path: root })
  assert.equal(loaded.id, 'jfpjoamibgicgjeciekphcomefcdiloc')
  const page = await context.newPage(), session = await context.newCDPSession(page)
  page.setDefaultTimeout(5000)
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('https://www.bilibili.com/zh-Hans/video/BV1FR1azREux/?p=1')
  const overlay = page.locator('#pb-bili-touch'), seek = overlay.locator('.tp-seek')
  const video = page.locator('video'), parts = page.locator('#pb-bili-host .part')
  const ready = () => page.waitForFunction(() => document.querySelector('video')?.readyState >= 2 &&
    document.querySelector('#pb-bili-touch')?.shadowRoot.querySelector('.tp-seek').max === '40')
  const touch = (type, point) => session.send('Input.dispatchTouchEvent', { type, touchPoints: point ? [point] : [] })
  const checkSync = async time => {
    await video.evaluate((v, t) => { v.currentTime = t; v.dispatchEvent(new Event('timeupdate')) }, time)
    assert.equal(await seek.inputValue(), String(time))
    assert.equal(await overlay.locator('.tp-feedback').textContent(), '')
  }
  await ready()
  await checkSync(8)
  const box = await seek.boundingBox()
  const slider = ratio => ({ x: box.x + box.width * ratio, y: box.y + box.height / 2 })
  await touch('touchStart', slider(.2))
  await touch('touchMove', slider(.7))
  assert.ok(Number(await seek.inputValue()) > 20)
  await touch('touchCancel')
  assert.equal(await video.evaluate(v => v.currentTime), 8)
  await checkSync(9)
  await seek.evaluate(input => {
    input.value = '23'
    input.dispatchEvent(new Event('input'))
    input.dispatchEvent(new PointerEvent('lostpointercapture'))
  })
  assert.equal(await seek.inputValue(), '9')
  await touch('touchStart', slider(.25))
  await touch('touchMove', slider(.65))
  await touch('touchEnd')
  assert.ok(await video.evaluate(v => v.currentTime > 20))
  await seek.focus()
  const before = Number(await seek.inputValue())
  await page.keyboard.press('ArrowRight')
  assert.ok(await video.evaluate((v, before) => v.currentTime > before, before))
  console.log('range cancel, subsequent touch seek and keyboard seek')

  const bounds = await overlay.boundingBox()
  const point = ratio => ({ x: bounds.x + bounds.width * ratio, y: bounds.y + bounds.height * .4 })
  const replace = async () => {
    await video.evaluate(v => {
      const next = v.cloneNode(true)
      next.playbackRate = next.defaultPlaybackRate = 1.5
      v.replaceWith(next)
    })
    await ready()
  }
  await touch('touchStart', slider(.4))
  await touch('touchMove', slider(.6))
  await replace()
  await touch('touchMove', slider(.8))
  await touch('touchEnd')
  assert.equal(await video.evaluate(v => v.currentTime), 0, 'old range pointer sought on the replacement')
  await checkSync(7)
  await touch('touchStart', point(.15))
  await touch('touchMove', point(.5))
  assert.match(await overlay.locator('.tp-feedback').textContent(), /\d+:\d+/)
  await replace()
  await touch('touchEnd')
  assert.equal(await video.evaluate(v => v.currentTime), 0)
  await checkSync(5)
  const hold = async () => {
    await video.evaluate(async v => { v.playbackRate = 1.25; await v.play() })
    await touch('touchStart', point(.3))
    await page.waitForFunction(() => document.querySelector('video').playbackRate === 2)
  }
  await hold()
  const old = await video.elementHandle()
  await replace()
  await touch('touchEnd')
  assert.equal(await old.evaluate(v => v.playbackRate), 1.25)
  assert.equal(await video.evaluate(v => v.playbackRate), 1.5)
  await hold()
  await touch('touchCancel')
  assert.equal(await video.evaluate(v => v.playbackRate), 1.25)
  console.log('replace during scrub and hold, long-press cancel')

  // Headless Playwright keeps tabs visible. Drive visibility in the isolated
  // world and check restoration before the pointer is released.
  let contextId
  session.on('Runtime.executionContextCreated', ({ context }) => {
    if (context.origin === 'chrome-extension://' + loaded.id) contextId = context.id
  })
  await session.send('Runtime.enable')
  assert.ok(contextId)
  const visibility = async hidden => {
    const { result } = await session.send('Runtime.evaluate', { contextId,
      expression: (hidden ? 'Object.defineProperty(document, "hidden", { configurable: true, value: true })' : 'delete document.hidden') +
        '; document.dispatchEvent(new Event("visibilitychange")); document.hidden' })
    assert.equal(result.value, hidden)
  }
  await hold()
  await visibility(true)
  assert.equal(await video.evaluate(v => v.playbackRate), 1.25)
  await visibility(false)
  await touch('touchEnd')
  await video.evaluate(v => v.pause())
  await checkSync(6)
  await touch('touchStart', slider(.3))
  await touch('touchMove', slider(.5))
  await visibility(true)
  await visibility(false)
  await touch('touchEnd')
  assert.equal(await video.evaluate(v => v.currentTime), 6)
  await checkSync(8)
  await overlay.locator('.tp-more').tap()
  await overlay.locator('.tp-sheet').waitFor()
  await overlay.getByRole('button', { name: '关闭播放选项' }).tap()
  await overlay.locator('.tp-sheet').waitFor({ state: 'hidden' })
  await overlay.getByRole('button', { name: '全屏', exact: true }).tap()
  await overlay.getByRole('button', { name: '退出全屏' }).tap()
  await page.waitForFunction(() => !document.fullscreenElement)
  console.log('simulated visibility, consecutive buttons and fullscreen')

  await parts.nth(1).click()
  await page.waitForURL(url => url.searchParams.get('p') === '2')
  await ready()
  await parts.nth(1).waitFor()
  assert.equal(await parts.nth(1).getAttribute('aria-current'), 'page')
  assert.equal(await video.count(), 1)
  assert.equal(await overlay.count(), 1)
  await hold()
  await page.evaluate(() => window.dispatchEvent(new PageTransitionEvent('pagehide')))
  assert.equal(await overlay.count(), 0)
  assert.ok(await video.evaluate(v => v.paused && v.playbackRate === 1.25))
  await touch('touchEnd')
  assert.deepEqual(errors, [])
  assert.deepEqual(await sourceHashes(root), inputs)
  console.log('part navigation, single player and pagehide cleanup', loaded.id)
} finally {
  await context?.close()
  await rm(scratch, { recursive: true, force: true })
}
