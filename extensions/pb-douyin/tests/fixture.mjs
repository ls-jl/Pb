// Controlled origin/media fixtures exercise native MV3 transport and touch.
// They are not Douyin compatibility or account evidence, and never ship.
import { mkdtemp, mkdir, readFile, writeFile, rm } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { execFileSync } from 'node:child_process'
import assert from 'node:assert/strict'
import { sourceHashes } from './source.mjs'
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const { chromium } = await import(process.env.PB_PLAYWRIGHT_MODULE || 'playwright-core')
const out = path.resolve(process.env.PB_DOUYIN_EVIDENCE || '/srv/Pb-build/Pb/extensions/douyin-fixture')
await mkdir(out, { recursive: true })
const scratch = await mkdtemp(path.join(out, 'scratch-')), inputs = await sourceHashes(root)
const clip = path.join(scratch, 'fixture.mp4'), poster = path.join(scratch, 'poster.png')
execFileSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=360x640:rate=24', '-t', '12',
  '-c:v', 'libx264', '-preset', 'ultrafast', '-threads', '1', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', clip])
execFileSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-i', clip, '-frames:v', '1', '-threads', '1', poster])
const media = await readFile(clip), image = await readFile(poster)
const context = await chromium.launchPersistentContext(path.join(scratch, 'profile'), { executablePath: process.env.PB_CHROME || '/usr/bin/google-chrome',
  headless: true, viewport: { width: 960, height: 266 }, hasTouch: true,
  ignoreDefaultArgs: ['--disable-extensions'], args: ['--enable-unsafe-extension-debugging'] })
const records = []
const record = (name, value = {}) => { records.push({ name, ...value }); console.log(JSON.stringify(records.at(-1))) }
const base = 7356906132482428172n
const items = Array.from({ length: 8 }, (_, i) => ({ aweme_id: String(base + BigInt(i)), desc: '受控媒体夹具 ' + (i + 1) + '：竖屏短视频排版与触控',
  author: { nickname: '测试作者', token: 'private-account-token' }, authentication_token: 'private-authentication-token',
  video: { cover: { url_list: ['https://p3.douyinpic.com/pb-fixture.png'] }, play_addr: { url_list: ['never-expose-media-address'] }, width: 360, height: 640 },
  statistics: { digg_count: 120, comment_count: 8 } }))
function html(url) {
  if (url.pathname === '/pb-app-links') return '<!doctype html><title>受控 App 链接夹具</title>' +
    '<a id="deep" href="snssdk1128://feed">打开抖音 App</a> ' +
    '<a id="download" href="https://www.douyin.com/downloadpage/app">下载 App</a> ' +
    '<button id="popup" onclick="window.pbPopup=window.open(\'snssdk1128://feed\')">窗口入口夹具</button> ' +
    '<button id="assign" onclick="location.assign(\'snssdk1128://feed\')">导航入口夹具</button> ' +
    '<a id="login" href="https://www.douyin.com/user/self">网页登录夹具</a>' +
    '<script>window.pbBlocked=[];document.addEventListener("pb-douyin-app-blocked",e=>pbBlocked.push(JSON.parse(e.detail)));</script>'
  const id = /^\/video\/(\d+)/.exec(url.pathname)?.[1]
  const endpoint = id ? '/aweme/v1/web/aweme/detail/' : url.pathname.startsWith('/search/') ? '/aweme/v1/web/general/search/single/' : '/aweme/v1/web/tab/feed/'
  return '<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>受控媒体夹具 - 抖音</title></head><body style="margin:0">' +
    '<aside>受控媒体夹具，不是抖音实站截图</aside>' + (id ? '<div class="video_' + id + '" data-e2e="player-container"><div class="douyin-player" style="width:600px;height:400px;background:black"><div class="xg-video-container"><video src="/pb-fixture.mp4" muted autoplay loop playsinline style="width:100%;height:100%"></video></div></div></div>' : '<h1>原站数据入口夹具</h1>') +
    '<script>fetch(' + JSON.stringify(endpoint) + ').then(r=>r.json()).then(()=>{});</script></body></html>'
}
try {
  await context.route('https://www.douyin.com/**', async route => {
    const url = new URL(route.request().url())
    if (url.pathname === '/pb-fixture.mp4') {
      const match = /^bytes=(\d+)-(\d*)$/.exec(route.request().headers().range || '')
      if (match) {
        const start = Number(match[1]), end = Math.min(media.length - 1, match[2] ? Number(match[2]) : media.length - 1)
        return route.fulfill({ status: 206, headers: { 'content-type': 'video/mp4', 'accept-ranges': 'bytes',
          'content-range': `bytes ${start}-${end}/${media.length}`, 'content-length': String(end - start + 1) }, body: media.subarray(start, end + 1) })
      }
      return route.fulfill({ contentType: 'video/mp4', body: media })
    }
    if (url.pathname.startsWith('/aweme/')) {
      const current = items.find(row => row.aweme_id === new URL(route.request().headers().referer || 'https://www.douyin.com/').pathname.split('/')[2]) || items[0]
      const value = url.pathname.includes('/detail') ? { status_code: 0, aweme_detail: current } : { status_code: 0, aweme_list: items }
      return route.fulfill({ contentType: 'application/json', body: JSON.stringify(value) })
    }
    return route.fulfill({ contentType: 'text/html', body: html(url) })
  })
  await context.route('https://p3.douyinpic.com/pb-fixture.png', route => route.fulfill({ contentType: 'image/png', body: image }))
  const cdp = await context.browser().newBrowserCDPSession()
  const loaded = await cdp.send('Extensions.loadUnpacked', { path: root }); record('native-load', loaded)
  const page = await context.newPage(), session = await context.newCDPSession(page)
  const errors = []; page.on('pageerror', error => errors.push(error.message))
  await page.goto('https://www.douyin.com/pb-app-links')
  for (const selector of ['#deep', '#download', '#popup', '#assign']) await page.locator(selector).click()
  assert.equal(page.url(), 'https://www.douyin.com/pb-app-links')
  assert.equal(await page.evaluate(() => window.pbPopup), null)
  const blocked = await page.evaluate(() => window.pbBlocked)
  assert.equal(blocked.length, 4, 'A real native Navigation API event was not cancelled')
  assert.equal(context.pages().length, 2, 'App window.open created a new page')
  await page.locator('#login').click()
  await page.waitForURL('https://www.douyin.com/user/self')
  record('app-link-window-open-location-and-download-blocked', { categories: blocked.map(v => v.category), webLogin: 'preserved', realSite: false })
  await page.goto('https://www.douyin.com/?recommend=1', { waitUntil: 'domcontentloaded' })
  await page.waitForURL(url => url.protocol === 'chrome-extension:', { timeout: 15000 })
  const home = page.url(), host = page.locator('#pb-douyin-host')
  await host.locator('.poster > img').waitFor()
  assert.equal(await page.locator('video').count(), 0, 'Old site media remained in the light document')
  assert.equal(await page.evaluate(() => performance.getEntriesByType('resource').some(r => r.initiatorType === 'script' && !r.name.startsWith('chrome-extension://'))), false)
  const projected = await context.serviceWorkers()[0].evaluate(async () => JSON.stringify((await chrome.storage.session.get('queues')).queues))
  assert.ok(!projected.includes('private-') && !projected.includes('never-expose-'))
  record('light-handoff-and-projection')
  for (const [w, h] of [[960,266],[936,280],[568,1210],[1210,568],[266,960],[280,936]]) {
    await page.setViewportSize({ width: w, height: h }); await page.waitForTimeout(200)
    const bounds = await host.locator('main').boundingBox()
    assert.ok(bounds.x >= 0 && bounds.x + bounds.width <= w + 1 && bounds.y + bounds.height <= h + 1)
    await page.screenshot({ path: path.join(out, `fixture-home-${w}x${h}.png`) })
  }
  await page.goto('https://www.douyin.com/search/' + encodeURIComponent('测试') + '?type=video')
  await page.waitForURL(url => url.protocol === 'chrome-extension:' && url.searchParams.get('route') === 'search')
  await host.locator('.card').first().waitFor()
  assert.equal(await host.locator('.card').count(), 8)
  for (const [w, h] of [[960,266],[936,280],[568,1210],[1210,568],[266,960],[280,936]]) {
    await page.setViewportSize({ width: w, height: h }); await page.waitForTimeout(200)
    const bounds = await host.locator('main').boundingBox()
    assert.ok(bounds.x >= 0 && bounds.x + bounds.width <= w + 1 && bounds.y + bounds.height <= h + 1)
    const columns = await host.locator('.results').evaluate(n => getComputedStyle(n).gridTemplateColumns.split(/\s+/).length)
    assert.equal(columns, h > w && w <= 420 ? 1 : 2)
    await page.screenshot({ path: path.join(out, `fixture-search-${w}x${h}.png`) })
  }
  await host.getByRole('searchbox').fill('新的测试')
  await host.getByRole('searchbox').press('Enter')
  await page.waitForFunction(() => document.querySelector('#pb-douyin-host')?.shadowRoot.querySelector('input[type=search]')?.value === '新的测试')
  record('search-input-and-new-document-handoff')
  await host.locator('.card').first().click()
  await page.waitForSelector('[data-pb-douyin-player] video')
  const v = await page.locator('[data-pb-douyin-player] video').elementHandle()
  for (const [w, h] of [[960,266],[936,280],[568,1210],[1210,568],[266,960],[280,936]]) {
    await page.setViewportSize({ width: w, height: h }); await page.waitForTimeout(250)
    const player = await page.locator('[data-pb-douyin-player]').boundingBox()
    assert.ok(player.x >= -1 && player.x + player.width <= w + 1 && player.y + player.height <= h + 1)
    assert.ok(await v.evaluate(v => v.isConnected && v.parentElement.classList.contains('xg-video-container')))
    const buttons = await host.locator('.media-controls button').evaluateAll(nodes => nodes.map(n => n.getBoundingClientRect().toJSON()))
    assert.ok(buttons.every(b => b.x >= 0 && b.right <= w + 1 && b.bottom <= h + 1))
    await page.screenshot({ path: path.join(out, `fixture-video-${w}x${h}.png`) })
  }
  await page.setViewportSize({ width: 960, height: 266 }); await page.waitForTimeout(200)
  const videoURL = page.url()
  await page.evaluate(() => history.pushState({}, '', '/user/self'))
  await page.waitForFunction(() => !document.querySelector('[data-pb-douyin-player], #pb-douyin-host'))
  await page.waitForTimeout(1100)
  assert.equal(await page.locator('#pb-douyin-host').count(), 0, 'Unsupported SPA route reacquired the old decoded video')
  assert.ok(await page.locator('video').count(), 'The test must retain the old decoded element')
  await page.goBack(); await page.waitForURL(videoURL)
  await page.waitForSelector('[data-pb-douyin-player]')
  record('unsupported-SPA-route-releases-ownership-and-back-restores')
  const swipe = async (dx, dy, multi = false) => {
    const rect = await page.locator('#pb-douyin-gesture-host').locator('.touch-zone').boundingBox()
    const p = { x: rect.x + rect.width / 2, y: rect.y + rect.height / 2, id: 1, radiusX: 2, radiusY: 2, force: 1 }
    await session.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [p] })
    if (multi) await session.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [p, { ...p, x: p.x + 15, id: 2 }] })
    else for (let i = 1; i <= 6; i++) { await session.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ ...p, x: p.x + dx * i / 6, y: p.y + dy * i / 6 }] }); await page.waitForTimeout(20) }
    await session.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] })
  }
  const first = page.url()
  await swipe(75, 8); await page.waitForTimeout(200); assert.equal(page.url(), first)
  await swipe(0, -90, true); await page.waitForTimeout(200); assert.equal(page.url(), first)
  await swipe(0, -90); await page.waitForURL(url => url.pathname === '/video/' + String(base + 1n))
  record('native-touch-next-horizontal-and-multi-cancel')
  await page.waitForSelector('[data-pb-douyin-player]')
  await host.getByRole('button', { name: '全屏', exact: true }).click()
  await page.waitForSelector('#pb-douyin-full-host')
  await page.locator('#pb-douyin-full-host').getByRole('button', { name: '暂停', exact: true }).click()
  assert.equal(await page.locator('video').evaluate(v => v.paused), true)
  await page.locator('#pb-douyin-full-host').getByRole('button', { name: '退出全屏', exact: true }).click()
  await page.waitForFunction(() => !document.fullscreenElement && !document.querySelector('#pb-douyin-full-host'))
  record('fullscreen-controls-and-release')
  await host.getByRole('link', { name: '原版', exact: true }).click()
  await page.waitForSelector('#pb-douyin-recovery')
  assert.equal(await page.locator('[data-pb-douyin-player], [data-pb-douyin-hidden], #pb-douyin-gesture-host').count(), 0)
  record('disable-restores-original')
  assert.deepEqual(errors, [])
  assert.deepEqual(await sourceHashes(root), inputs)
  record('fixture-completed', { realSite: false })
} finally {
  await writeFile(path.join(out, 'fixture.json'), JSON.stringify({ inputs, records }, null, 2) + '\n')
  await context.close(); await rm(scratch, { recursive: true, force: true })
}
