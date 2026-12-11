// Sequential real-extension A/B against the unchanged published 0.1.0 ZIP.
// No network mocking, forced GC, heap limits or device operations.
import { mkdtemp, mkdir, readFile, writeFile, rm } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { execFileSync } from 'node:child_process'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'
import { sourceHashes } from './source.mjs'
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const { chromium } = await import(process.env.PB_PLAYWRIGHT_MODULE || 'playwright-core')
const out = path.resolve(process.env.PB_BILI_EVIDENCE || '/srv/Pb-build/Pb/extensions/bilibili-performance')
await mkdir(out, { recursive: true })
const scratch = await mkdtemp(path.join(out, 'scratch-'))
const archive = process.env.PB_BILI_BASELINE_ZIP || '/srv/Pb-build/Pb/extensions/bilibili-20261204/package/pb-bilibili-0.1.0.zip'
const baselineHash = createHash('sha256').update(await readFile(archive)).digest('hex')
assert.equal(baselineHash, 'c12df985e394efc397037d13bd2c54669337a9000312e04fe9b457019b0b2bb6')
const baseline = path.join(scratch, 'baseline')
execFileSync('unzip', ['-q', archive, '-d', baseline])
const inputs = await sourceHashes(root), records = []
const rounds = Math.min(3, Math.max(1, Number(process.env.PB_BILI_ROUNDS) || 3))
try {
  for (let round = 1; round <= rounds; round++) for (const [name, url] of [
    ['home', 'https://www.bilibili.com/'], ['search', 'https://search.bilibili.com/all?keyword=Chromium'],
  ]) for (const mode of round % 2 ? ['baseline', 'candidate'] : ['candidate', 'baseline']) {
    const profile = await mkdtemp(path.join(scratch, 'profile-'))
    const context = await chromium.launchPersistentContext(profile, { executablePath: process.env.PB_CHROME || '/usr/bin/google-chrome',
      headless: true, viewport: { width: 960, height: 266 }, hasTouch: true,
      ignoreDefaultArgs: ['--disable-extensions'], args: ['--enable-unsafe-extension-debugging'] })
    const entry = { round, name, mode }
    let page
    try {
      const browser = await context.browser().newBrowserCDPSession()
      await browser.send('Extensions.loadUnpacked', { path: mode === 'baseline' ? baseline : root })
      page = await context.newPage()
      const session = await context.newCDPSession(page)
      await session.send('Performance.enable')
      const at = performance.now()
      await page.goto(url, { waitUntil: 'commit', timeout: 30000 })
      await page.waitForFunction(() => {
        const host = document.getElementById('pb-bili-host')
        return host && getComputedStyle(host).visibility === 'visible'
      }, null, { timeout: 30000 })
      entry.shellMs = performance.now() - at
      // An API timeout followed by the bounded SSR fallback may take 30s.
      await page.locator('#pb-bili-host').locator('.card[href]').first().waitFor({ timeout: 40000 })
      entry.dataMs = performance.now() - at
      await page.waitForLoadState('domcontentloaded', { timeout: 30000 })
      entry.documentMilestoneMs = performance.now() - at
      await page.waitForTimeout(5000)
      entry.document = await page.evaluate(() => ({ readyState: document.readyState,
        scripts: document.scripts.length, resources: performance.getEntriesByType('resource').length,
        scriptResources: performance.getEntriesByType('resource').filter(r => r.initiatorType === 'script').length,
        cards: document.querySelector('#pb-bili-host')?.shadowRoot.querySelectorAll('.card[href]').length,
        dataSource: document.querySelector('#pb-bili-host')?.shadowRoot.querySelector('.grid')?.dataset.source || 'unrecorded',
      }))
      entry.dom = await session.send('Memory.getDOMCounters')
      const metrics = (await session.send('Performance.getMetrics')).metrics
      entry.jsHeapUsedBytes = metrics.find(v => v.name === 'JSHeapUsedSize')?.value ?? null
      const before = await browser.send('SystemInfo.getProcessInfo'), sampleAt = performance.now()
      await page.waitForTimeout(2000)
      const after = await browser.send('SystemInfo.getProcessInfo'), seconds = (performance.now() - sampleAt) / 1000
      entry.processes = []
      for (const process of after.processInfo) {
        const previous = before.processInfo.find(p => p.id === process.id)
        let pssKiB = null, swapPssKiB = null
        try {
          const data = await readFile('/proc/' + process.id + '/smaps_rollup', 'utf8')
          pssKiB = Number(/^Pss:\s+(\d+)/m.exec(data)?.[1] ?? NaN)
          swapPssKiB = Number(/^SwapPss:\s+(\d+)/m.exec(data)?.[1] ?? NaN)
          if (!Number.isFinite(pssKiB)) pssKiB = null
          if (!Number.isFinite(swapPssKiB)) swapPssKiB = null
        } catch (_) {}
        entry.processes.push({ type: process.type, pssKiB, swapPssKiB,
          cpuOneCorePercent: previous ? 100 * (process.cpuTime - previous.cpuTime) / seconds : null })
      }
      await page.screenshot({ path: path.join(out, `${round}-${name}-${mode}.png`) })
      entry.status = 'measured'
    } catch (error) {
      entry.status = 'failed'; entry.error = error.message.split('\n')[0]
      if (page) {
        entry.observed = await page.evaluate(() => ({ url: location.origin + location.pathname,
          message: document.querySelector('#pb-bili-host')?.shadowRoot.querySelector('.status')?.textContent,
          recovery: document.getElementById('pb-bili-recovery')?.textContent })).catch(() => null)
        await page.screenshot({ path: path.join(out, `${round}-${name}-${mode}-failed.png`) }).catch(() => {})
      }
    }
    finally { await context.close(); await rm(profile, { recursive: true, force: true }) }
    records.push(entry)
    await writeFile(path.join(out, 'performance.json'), JSON.stringify({ baselineHash, inputs, records }, null, 2) + '\n')
    console.log(JSON.stringify({ ...entry, processes: undefined }))
  }
  assert.deepEqual(await sourceHashes(root), inputs)
  assert.ok(records.every(r => r.status === 'measured'), 'Failed cases remain failed, not valid memory samples')
} finally {
  await writeFile(path.join(out, 'performance.json'), JSON.stringify({ baselineHash, inputs, records }, null, 2) + '\n')
  await rm(scratch, { recursive: true, force: true })
}
console.log('PERFORMANCE_DRIVER_COMPLETED')
