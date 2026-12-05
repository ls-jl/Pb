// Read-only observations in a fresh anonymous desktop profile. No page edits,
// cookie export, response-body archive, device operation or verification bypass.
import { mkdtemp, mkdir, writeFile, rm } from 'node:fs/promises'
import path from 'node:path'
const { chromium } = await import(process.env.PB_PLAYWRIGHT_MODULE || 'playwright-core')
const out = path.resolve(process.env.PB_DOUYIN_EVIDENCE || '/srv/Pb-build/Pb/extensions/douyin-inspect')
await mkdir(out, { recursive: true })
const profile = await mkdtemp(path.join(out, 'profile-'))
const context = await chromium.launchPersistentContext(profile, { executablePath: process.env.PB_CHROME || '/usr/bin/google-chrome',
  headless: process.env.PB_HEADLESS !== '0', viewport: { width: 1210, height: 568 }, hasTouch: true })
const records = [], network = [], pending = new Set()
function shape(value, depth = 0) {
  if (depth > 3 || !value || typeof value !== 'object') return typeof value
  if (Array.isArray(value)) return { length: value.length, first: shape(value[0], depth + 1) }
  return Object.fromEntries(Object.entries(value).slice(0, 35).map(([key, value]) => [key, shape(value, depth + 1)]))
}
try {
  const page = await context.newPage()
  page.on('response', response => {
    const url = new URL(response.url())
    if (url.hostname !== 'www.douyin.com' || !url.pathname.startsWith('/aweme/v1/web/') || network.length >= 30) return
    const job = (async () => {
      const item = { path: url.pathname, status: response.status() }
      if (response.headers()['content-type']?.includes('json') && Number(response.headers()['content-length'] || 0) <= 2 * 1024 * 1024) {
        try { item.shape = shape(await response.json()) } catch (_) {}
      }
      network.push(item)
    })()
    pending.add(job); job.finally(() => pending.delete(job))
  })
  for (const [kind, url] of [['home', 'https://www.douyin.com/'], ['search', 'https://www.douyin.com/search/' + encodeURIComponent('风景') + '?type=video']]) {
    const row = { kind }
    try {
      await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 30000 })
      await page.waitForTimeout(10000)
      Object.assign(row, await page.evaluate(() => ({
        title: document.title, path: location.origin + location.pathname,
        text: document.body.innerText.slice(0, 1200),
        scripts: [...document.scripts].map(s => ({ id: s.id, type: s.type, bytes: s.textContent.length,
          source: s.src ? new URL(s.src).origin + new URL(s.src).pathname : '' })).slice(0, 45),
        globals: Object.keys(window).filter(k => /RENDER|ROUTER|SSR|INITIAL|STORE/i.test(k)).slice(0, 30),
        links: [...document.querySelectorAll('a[href]')].filter(a => /^https:\/\/www\.douyin\.com\/video\/\d+/.test(a.href)).slice(0, 12)
          .map(a => ({ url: a.href.split('?')[0], text: a.textContent.slice(0, 80) })),
        videos: [...document.querySelectorAll('video')].slice(0, 8).map(v => ({
          ready: v.readyState, time: v.currentTime, paused: v.paused, width: v.videoWidth, height: v.videoHeight,
          classes: v.parentElement?.className, ancestors: Array.from((function*(){let n=v;for(let i=0;i<5&&n;i++,n=n.parentElement)yield n})()).map(n=>({tag:n.tagName,cls:n.className,id:n.id})) })),
      })))
      await page.screenshot({ path: path.join(out, kind + '.png') })
    } catch (error) { row.error = error.message.split('\n')[0] }
    records.push(row); console.log(JSON.stringify(row))
  }
} finally {
  await Promise.allSettled([...pending])
  await writeFile(path.join(out, 'observed.json'), JSON.stringify({ records, network }, null, 2) + '\n')
  console.log(JSON.stringify({ network }))
  await context.close(); await rm(profile, { recursive: true, force: true })
}
