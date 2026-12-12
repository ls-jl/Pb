// Native MV3 and native touch dispatch (CDP Input.dispatchTouchEvent) on the
// real official player: one touch control set inline and in fullscreen, plus
// site-dialog handling. Inspector evaluation only observes state, except for
// the two injected dialog fixtures that stand in for the site's login prompt.
import { mkdtemp, mkdir, writeFile, rm } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'
import { sourceHashes } from './source.mjs'
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const { chromium } = await import(process.env.PB_PLAYWRIGHT_MODULE || 'playwright-core')
const sizes = (process.env.PB_BILI_SIZES || '960x266,936x280').split(',').map(size => size.split('x').map(Number))
const schemes = (process.env.PB_BILI_SCHEMES || 'light').split(',')
const out = path.resolve(process.env.PB_BILI_EVIDENCE || '/srv/Pb-build/Pb/extensions/bilibili-touch')
await mkdir(out, { recursive: true })
const inputs = await sourceHashes(root), records = []
const add = (name, data = {}) => { records.push({ name, ...data }); console.log(name, JSON.stringify(data)) }
for (const scheme of schemes) for (const [width, height] of sizes) {
  const tag = `${width}x${height}-${scheme}`
  const profile = await mkdtemp(path.join(out, 'profile-'))
  const context = await chromium.launchPersistentContext(profile, { executablePath: process.env.PB_CHROME || '/usr/bin/google-chrome',
    headless: true, viewport: { width, height }, hasTouch: true, locale: 'zh-CN', colorScheme: scheme,
    ignoreDefaultArgs: ['--disable-extensions'], args: ['--enable-unsafe-extension-debugging', '--lang=zh-CN', '--autoplay-policy=no-user-gesture-required'] })
  let page
  try {
    const browser = await context.browser().newBrowserCDPSession()
    await browser.send('Extensions.loadUnpacked', { path: root })
    await new Promise(resolve => setTimeout(resolve, 1500))
    page = await context.newPage()
    const failures = []
    page.on('pageerror', error => { if (/pb-bili|chrome-extension/.test(error.stack || '')) failures.push(error.message) })
    const session = await context.newCDPSession(page)
    const touch = async (type, points) => session.send('Input.dispatchTouchEvent', { type, touchPoints: points.map(([x, y]) => ({ x, y })) })
    const tap = async (x, y) => { await touch('touchStart', [[x, y]]); await touch('touchEnd', []) }
    await page.goto('https://www.bilibili.com/video/BV1FR1azREux/', { waitUntil: 'commit' })
    const overlay = page.locator('#pb-bili-touch')
    await overlay.waitFor({ state: 'attached', timeout: 30000 })
    await page.waitForFunction(() => document.querySelector('video')?.readyState >= 2, null, { timeout: 30000 })
    add('startup-' + tag, { url: page.url(), timing: JSON.parse(await page.evaluate(() => document.documentElement.dataset.pbBiliTiming)) })
    const video = await page.locator('video').elementHandle()
    const state = () => page.evaluate(() => {
      const layer = document.getElementById('pb-bili-touch'), v = document.querySelector('video')
      const sliders = [document, document.getElementById('pb-bili-host').shadowRoot, layer.shadowRoot]
        .flatMap(rootNode => [...rootNode.querySelectorAll('input[type=range]')]).filter(n => n.getBoundingClientRect().width > 0)
      return { hidden: layer.hasAttribute('data-hidden'), mode: layer.shadowRoot.querySelector('.tp').dataset.mode,
        time: v.currentTime, paused: v.paused, rate: v.playbackRate, full: !!document.fullscreenElement,
        visibleSliders: sliders.length,
        nativeBars: [...document.querySelectorAll('.bpx-player-control-wrap')].filter(n => getComputedStyle(n).visibility !== 'hidden').length }
    })
    const surface = async () => {
      const box = await overlay.boundingBox()
      return { x: box.x, y: box.y, w: box.width, h: box.height }
    }
    const reveal = async () => { if ((await state()).hidden) { const s = await surface(); await tap(s.x + s.w * .5, s.y + s.h * .3); await page.waitForTimeout(350) } }
    for (const mode of ['inline', 'full']) {
      if (mode === 'full') {
        await reveal(); await overlay.getByRole('button', { name: '全屏', exact: true }).tap()
        await page.waitForFunction(() => document.fullscreenElement?.contains(document.getElementById('pb-bili-touch')), null, { timeout: 5000 })
        assert.ok(await video.evaluate(v => v === document.querySelector('video') && document.fullscreenElement.contains(v)), 'Fullscreen replaced the video node')
        await page.waitForTimeout(400)
      }
      let s = await surface(), now = await state()
      assert.equal(now.mode, mode); assert.equal(now.nativeBars, 0, 'Official desktop bar is visible')
      assert.equal(now.visibleSliders, now.hidden ? 0 : 1, 'More than one progress bar is visible')
      // Single tap toggles the controls.
      const before = now.hidden
      await tap(s.x + s.w * .5, s.y + s.h * .3); await page.waitForTimeout(400)
      assert.equal((await state()).hidden, !before, 'Tap did not toggle controls')
      // Double tap on the right seeks forward 10 s once (paused for determinism).
      await reveal()
      if (!(await state()).paused) await overlay.getByRole('button', { name: '暂停', exact: true }).tap()
      await page.waitForFunction(() => document.querySelector('video').paused)
      await video.evaluate(v => { v.currentTime = Math.min(20, v.duration / 4) }); await page.waitForTimeout(300)
      // Double tap anywhere (sides included) toggles playback; it never seeks.
      const t0 = (await state()).time
      const doubleTap = async x => { await tap(s.x + s.w * x, s.y + s.h * .35); await page.waitForTimeout(80); await tap(s.x + s.w * x, s.y + s.h * .35); await page.waitForTimeout(700) }
      await doubleTap(.85)
      const afterRight = await state()
      assert.equal(afterRight.paused, false, 'Double tap on the right did not play'); assert.ok(afterRight.time < t0 + 3, `Double tap seeked ${t0} -> ${afterRight.time}`)
      await doubleTap(.15)
      const afterLeft = await state()
      assert.equal(afterLeft.paused, true, 'Double tap on the left did not pause'); assert.ok(afterLeft.time >= t0 - .5, `Double tap seeked back ${t0} -> ${afterLeft.time}`)
      const t1 = afterLeft.time
      // Horizontal drag scrubs and seeks on release.
      await page.waitForTimeout(400)
      const y = s.y + s.h * .4
      await touch('touchStart', [[s.x + s.w * .2, y]])
      for (let i = 1; i <= 8; i++) { await touch('touchMove', [[s.x + s.w * (.2 + .05 * i), y]]); await page.waitForTimeout(16) }
      const preview = await overlay.evaluate(n => n.shadowRoot.querySelector('.tp-feedback').textContent)
      await touch('touchEnd', []); await page.waitForTimeout(400)
      const t2 = (await state()).time
      assert.ok(t2 > t1 + 3, `Drag seek ${t1} -> ${t2}`); assert.match(preview, /\d+:\d{2} \/ \d+:\d{2}/)
      // Long press plays at 2x while held and restores the previous rate.
      await reveal(); await overlay.getByRole('button', { name: '播放', exact: true }).tap()
      await page.waitForFunction(() => !document.querySelector('video').paused, null, { timeout: 8000 })
      const rate0 = (await state()).rate
      await touch('touchStart', [[s.x + s.w * .5, s.y + s.h * .45]]); await page.waitForTimeout(900)
      const held = (await state()).rate
      await touch('touchEnd', []); await page.waitForTimeout(300)
      const released = (await state()).rate
      assert.equal(held, 2); assert.equal(released, rate0)
      await page.waitForTimeout(200); await reveal()
      await page.screenshot({ path: path.join(out, `touch-${mode}-${tag}.png`) })
      add(`gestures-${mode}-${tag}`, { doubleTap: [t0, afterRight.paused, afterLeft.paused, t1], drag: [t1, t2], preview, longPress: [rate0, held, released] })
      if (mode === 'full') {
        await overlay.getByRole('button', { name: '播放选项', exact: true }).tap(); await page.waitForTimeout(500)
        await page.screenshot({ path: path.join(out, `touch-sheet-${tag}.png`) })
        await overlay.getByRole('button', { name: '关闭播放选项', exact: true }).tap()
        await reveal(); await overlay.getByRole('button', { name: '退出全屏', exact: true }).tap()
        await page.waitForFunction(() => !document.fullscreenElement && !document.documentElement.hasAttribute('data-pb-bili-fullscreen'), null, { timeout: 5000 })
        await page.waitForTimeout(300)
        const after = await state()
        assert.equal(after.mode, 'inline'); assert.equal(await page.locator('#pb-bili-touch').count(), 1)
        assert.ok(await video.evaluate(v => v === document.querySelector('video') && v.isConnected))
        add('fullscreen-roundtrip-' + tag)
      }
    }
    // Site dialogs. The fixture mirrors the site's mini login markup.
    const inject = (classes, modal) => page.evaluate(([classes, modal]) => {
      const mask = document.createElement('div'); mask.className = classes
      if (modal) { mask.setAttribute('role', 'dialog'); mask.setAttribute('aria-modal', 'true') }
      mask.style.cssText = 'position:fixed;inset:0;z-index:10000;background:#0006'
      const close = document.createElement('div'); close.className = 'bili-mini-close-icon'; close.style.cssText = 'width:30px;height:30px'
      close.addEventListener('click', () => mask.remove())
      mask.append(close); document.body.append(mask)
    }, [classes, modal])
    await inject('bili-mini-mask', false)
    await page.waitForFunction(() => !document.querySelector('.bili-mini-mask'), null, { timeout: 3000 })
    assert.ok(await page.evaluate(() => document.documentElement.hasAttribute('data-pb-bili-active') && !!document.getElementById('pb-bili-host')))
    add('unsolicited-login-closed-' + tag)
    // A dialog that follows the user's own action on the site is lifted.
    await page.evaluate(() => document.body.firstElementChild.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, composed: true })))
    await inject('bili-mini-mask', false)
    await page.waitForFunction(() => document.querySelector('.bili-mini-mask')?.hasAttribute('data-pb-bili-dialog'), null, { timeout: 3000 })
    const lifted = await page.evaluate(() => {
      const mask = document.querySelector('.bili-mini-mask'), box = mask.getBoundingClientRect()
      return { zIndex: getComputedStyle(mask).zIndex, top: mask.contains(document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2)) }
    })
    assert.equal(lifted.zIndex, '2147483647'); assert.ok(lifted.top, 'Lifted dialog is not on top')
    await page.screenshot({ path: path.join(out, `dialog-lifted-${tag}.png`) })
    await page.evaluate(() => document.querySelector('.bili-mini-mask').remove())
    await page.waitForTimeout(400)
    assert.ok(await page.evaluate(() => document.documentElement.hasAttribute('data-pb-bili-active') && !document.getElementById('pb-bili-recovery')))
    add('user-initiated-dialog-lifted-' + tag, lifted)
    await inject('site-other', true)
    await page.waitForFunction(() => document.querySelector('.site-other')?.hasAttribute('data-pb-bili-dialog'), null, { timeout: 3000 })
    await page.evaluate(() => document.querySelector('.site-other').remove())
    add('generic-modal-lifted-' + tag)
    assert.deepEqual(failures, [])
  } catch (error) {
    records.push({ name: 'failure-' + tag, error: error.message.split('\n')[0] })
    if (page && !page.isClosed()) await page.screenshot({ path: path.join(out, `failure-${tag}.png`) }).catch(() => {})
    throw error
  } finally { await context.close(); await rm(profile, { recursive: true, force: true }) }
}
assert.deepEqual(await sourceHashes(root), inputs, 'Source changed during the native run')
await writeFile(path.join(out, 'touch.json'), JSON.stringify({ inputs, records }, null, 2) + '\n')
