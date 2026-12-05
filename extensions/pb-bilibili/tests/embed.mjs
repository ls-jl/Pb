// Test the official iframe in a real extension origin, never strip response
// security headers, fake a player or claim anonymous playback proves login.
import { mkdtemp, mkdir, readFile, writeFile, rm } from 'node:fs/promises'
import { execFileSync } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { sourceHashes } from './source.mjs'
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const { chromium } = await import(process.env.PB_PLAYWRIGHT_MODULE || 'playwright-core')
const out = path.resolve(process.env.PB_BILI_EVIDENCE || '/srv/Pb-build/Pb/extensions/bilibili-embed')
await mkdir(out, { recursive: true })
const profile = await mkdtemp(path.join(out, 'profile-')), inputs = await sourceHashes(root)
const version = execFileSync(process.env.PB_CHROME || '/usr/bin/google-chrome', ['--product-version'], { encoding: 'utf8' }).trim().split('.')[0]
const context = await chromium.launchPersistentContext(profile, { executablePath: process.env.PB_CHROME || '/usr/bin/google-chrome', headless: true,
  viewport: { width: 960, height: 600 }, hasTouch: true,
  userAgent: `Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/${version}.0.0.0 Safari/537.36`,
  ignoreDefaultArgs: ['--disable-extensions'], args: ['--enable-unsafe-extension-debugging'] })
const cases = [], errors = []
let phase = '', cookieSamples = []
const cookieMarker = randomUUID()
await context.addCookies([{ name: 'pb_bili_embed_probe', value: cookieMarker, domain: '.bilibili.com', path: '/', httpOnly: true, secure: true, sameSite: 'Lax' }])
context.on('request', async request => {
  if (new URL(request.url()).hostname !== 'api.bilibili.com') return
  const stage = phase
  try {
    const headers = await request.allHeaders()
    cookieSamples.push({ phase: stage, carried: (headers.cookie || '').split(';').some(row => row.trim().startsWith('pb_bili_embed_probe=')) })
  } catch (_) {}
})
try {
  const browser = await context.browser().newBrowserCDPSession()
  const loaded = await browser.send('Extensions.loadUnpacked', { path: root })
  const page = await context.newPage()
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text().slice(0, 400)) })
  for (const part of [1, 2]) {
    phase = 'embed-p' + part
    const item = { part, loginEquivalent: null, qualityEquivalent: null }
    try {
      await page.goto(`chrome-extension://${loaded.id}/tests/player-probe.html?p=${part}`, { waitUntil: 'domcontentloaded', timeout: 20000 })
      await page.waitForTimeout(5000)
      const frame = page.frames().find(frame => frame.url().startsWith('https://player.bilibili.com/player.html'))
      if (!frame) { item.status = 'frame-unavailable'; cases.push(item); continue }
      await frame.waitForFunction(() => document.querySelector('video')?.readyState >= 2, null, { timeout: 20000 }).catch(() => {})
      item.observed = await frame.evaluate(() => ({
        path: location.origin + location.pathname, part: new URL(location.href).searchParams.get('p'),
        text: document.body?.innerText.slice(0, 2500), title: document.title,
        video: [...document.querySelectorAll('video')].map(video => ({ time: video.currentTime, width: video.videoWidth,
          height: video.videoHeight, ready: video.readyState, paused: video.paused, error: video.error?.code || null })),
        quality: [...document.querySelectorAll('[class*="quality"]')].map(node => node.textContent.trim()).filter(Boolean).slice(0, 15),
        danmaku: [...document.querySelectorAll('[class*="danmaku"], [class*="dm-switch"]')].slice(0, 20).map(node => ({
          tag: node.tagName, classes: typeof node.className === 'string' ? node.className : '', text: node.textContent.slice(0, 120),
        })),
        playerKeys: typeof window.player === 'object' && window.player ? Object.keys(window.player).slice(0, 40) : [],
      }))
      const before = item.observed.video[0]?.time
      await page.waitForTimeout(2000)
      item.advanced = before != null && await frame.evaluate(time => (document.querySelector('video')?.currentTime ?? -1) > time + .5, before)
      const switcher = frame.locator('.bpx-player-dm-switch input')
      if (await switcher.count()) {
        const before = await switcher.isChecked()
        await frame.locator('video').hover()
        await frame.locator('.bpx-player-dm-switch').click()
        const after = await switcher.isChecked()
        await frame.locator('.bpx-player-dm-switch').click()
        item.danmakuToggle = { before, after, restored: await switcher.isChecked() === before }
      }
      const free = frame.locator('.bpx-player-ctrl-quality-menu-item').filter({ hasText: /^360P/ })
      if (await free.count()) {
        await frame.locator('.bpx-player-ctrl-quality').hover()
        await free.first().click({ timeout: 5000 })
        item.selectedFreeQuality = await frame.evaluate(() => typeof window.player?.getQuality === 'function' ? window.player.getQuality() : null)
      }
      await page.screenshot({ path: path.join(out, 'official-embed-p' + part + '.png') })
      item.status = 'observed'
    } catch (error) { item.status = 'failed'; item.error = error.message.split('\n')[0] }
    cases.push(item)
  }
  phase = 'original-top-level'
  await page.goto('https://www.bilibili.com/video/BV1FR1azREux/', { waitUntil: 'domcontentloaded', timeout: 30000 })
  await page.waitForTimeout(5000)
} finally {
  const report = { inputs, cases, errors, cookieSamples, backend: 'original',
    reason: 'No authenticated account/quality equivalence evidence; do not replace the working original player.' }
  await writeFile(path.join(out, 'embed.json'), JSON.stringify(report, null, 2) + '\n')
  console.log(JSON.stringify(report, null, 2))
  await context.close(); await rm(profile, { recursive: true, force: true })
}
