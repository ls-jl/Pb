let sequence = 0

export function browserLaunchOptions(native, options = {}, owner = '', direct = false) {
  if (native.launchDiagnostics) {
    try {
      if (!owner) {
        const raw = native.launchDiagnostics({ operation: 'open' })
        const status = typeof raw === 'string' ? JSON.parse(raw) : raw
        owner = status && status.owner || ''
      }
      native.launchDiagnostics({ operation: 'start', owner })
    } catch (_) { /* Logging must not prevent a browser launch. */ }
  }
  return Object.assign({}, options, {
    engine: options.engine === undefined ? 'chromium' : options.engine,
    browserMode: direct ? 'last' : options.browserMode || 'last',
    observeLaunch: owner,
    returnPage: 'browser',
    directLaunch: direct,
    launchIntent: `launch-${Date.now()}-${++sequence}`,
  })
}

// The entry Page owns this guard, before mounting any periodic-table widgets.
export class BrowserEntry {
  constructor({ native, table, navigate, options }) {
    Object.assign(this, { native, table, navigate, options })
    this.visible = false
    this.pending = false
    this.finished = false
    this.tableMounted = false
    this.epoch = 0
  }
  async show() {
    this.visible = true
    if (this.finished || this.pending) return
    this.pending = true
    const epoch = ++this.epoch
    try {
      if (typeof this.native.getStartupPreference !== 'function') throw new Error('启动偏好接口不可用')
      const raw = await this.native.getStartupPreference()
      if (!this.visible || epoch !== this.epoch) return
      const state = typeof raw === 'string' ? JSON.parse(raw) : raw
      if (!state || typeof state.directBrowser !== 'boolean') throw new Error('无法读取启动偏好')
      this.finished = true
      if (state.directBrowser) {
        const options = browserLaunchOptions(this.native, this.options(), '', true)
        this.navigate('frame', options)
      } else { this.tableMounted = true; this.table() }
    } catch (error) {
      if (!this.visible || epoch !== this.epoch) return
      this.finished = true
      // Unknown preferences never authorize direct entry. The offline table
      // remains usable even when the optional native preference reader fails.
      if (!this.tableMounted) { this.tableMounted = true; this.table() }
    } finally { if (epoch === this.epoch) this.pending = false }
  }
  hide() {
    this.visible = false; this.pending = false; ++this.epoch
    if (!this.tableMounted) this.finished = false
  }
}
