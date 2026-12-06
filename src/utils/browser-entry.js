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

// The synchronous entry root owns this guard before mounting table widgets.
export class BrowserEntry {
  constructor({ native, table, navigate, options, setTimeout: startTimer = setTimeout, clearTimeout: stopTimer = clearTimeout }) {
    Object.assign(this, { native, table, navigate, options })
    this.startTimer = startTimer
    this.stopTimer = stopTimer
    this.readTicket = null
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
    const ticket = { timer: null, cancel: null }
    this.readTicket = ticket
    try {
      if (typeof this.native.getStartupPreference !== 'function') throw new Error('启动偏好接口不可用')
      const raw = await Promise.race([
        new Promise(resolve => {
          ticket.cancel = () => resolve(null)
          ticket.timer = this.startTimer(ticket.cancel, 1000)
        }),
        Promise.resolve(this.native.getStartupPreference()),
      ])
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
    } finally {
      if (ticket.timer !== null) this.stopTimer(ticket.timer)
      if (this.readTicket === ticket) this.readTicket = null
      if (epoch === this.epoch) this.pending = false
    }
  }
  hide() {
    this.visible = false; this.pending = false; ++this.epoch
    const ticket = this.readTicket
    this.readTicket = null
    if (ticket) {
      if (ticket.timer !== null) this.stopTimer(ticket.timer)
      ticket.timer = null
      if (ticket.cancel) ticket.cancel()
    }
    if (!this.tableMounted) this.finished = false
  }
}
