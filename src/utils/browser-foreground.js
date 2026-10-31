const APP_ID = /^[0-9]{1,64}$/
const SESSION_ID = /^[0-9a-f]{32}$/

export function parseHomeConfiguration(raw) {
  try {
    const envelope = JSON.parse(raw)
    const registry = JSON.parse(envelope.registry)
    if (typeof envelope.appId !== 'string' || !APP_ID.test(envelope.appId) ||
        !Array.isArray(registry.PackageList) || registry.PackageList.length > 256) return null
    const homes = registry.PackageList.filter(item => item && item.Category === 'HOME')
    if (homes.length !== 1 || homes[0].SystemApp !== true || typeof homes[0].id !== 'string' ||
        !APP_ID.test(homes[0].id) || homes[0].id === envelope.appId) return null
    return { appId: envelope.appId, homeId: homes[0].id }
  } catch (error) { return null }
}

export class SystemHomeObserver {
  constructor(readConfiguration, loadManager = () => import('$am'), now = () => Date.now()) {
    this.readConfiguration = readConfiguration
    this.loadManager = loadManager
    this.now = now
    this.generation = 0
    this.stop()
  }

  start(session) {
    if (typeof session !== 'string' || !SESSION_ID.test(session) || this.session === session) return
    this.stop()
    this.session = session
    const owner = this.captureOwner()
    let configuration = null
    try { configuration = parseHomeConfiguration(this.readConfiguration()) } catch (error) {}
    if (!this.ownsOwner(owner)) return
    this.configuration = configuration
    if (!this.configuration) { console.warn('browser system Home registry unavailable'); return }
    const importing = this.captureOwner()
    Promise.resolve().then(() => {
      if (!this.ownsOwner(importing)) return null
      return this.loadManager()
    }).then(module => {
      if (!this.ownsOwner(importing)) return
      const manager = module && (module.default || module)
      const available = manager && typeof manager.getTopApp === 'function'
      if (this.ownsOwner(importing) && available) this.manager = manager
    }).catch(() => {
      if (this.ownsOwner(importing)) console.warn('browser system Home module unavailable')
    })
  }

  captureOwner() {
    // Native getters may reenter stop/start before returning to this stack.
    return { generation: this.generation, session: this.session,
      manager: this.manager, configuration: this.configuration }
  }

  ownsOwner(owner) {
    return this.generation === owner.generation && this.session === owner.session &&
      this.manager === owner.manager && this.configuration === owner.configuration
  }

  observe(session, visible, keyboardActive, inputState = null) {
    if (this.session !== session || this.confirmed) return false
    const nativeReady = inputState && inputState.status === 'ready' && inputState.session === session &&
      typeof inputState.id === 'string' && inputState.id.length > 0 &&
      Number.isFinite(inputState.ageMs) && inputState.ageMs >= 0 && inputState.ageMs <= 500
    if (visible && nativeReady && inputState.foreground === true) this.ownerSeen = true
    // Native status is bound to the browser session, not the shorter-lived
    // keyboard request. A completed keyboard must not erase departure proof.
    const departed = nativeReady && inputState.foreground === false &&
      inputState.keyboard === false && inputState.controlCenter === false
    if (!visible && this.ownerSeen && departed) {
      const owner = this.captureOwner()
      let knownHome = false
      try {
        const top = owner.manager && owner.configuration ? owner.manager.getTopApp() : null
        if (!this.ownsOwner(owner)) return false
        knownHome = !!(owner.configuration && top === owner.configuration.homeId)
      } catch (error) {
        if (!this.ownsOwner(owner)) return false
        this.manager = null
      }
      // A generic foreground transition can be a slow IME return. Keep the
      // existing 15s grace; only the configured system HOME gets fast exit.
      return this.confirmDeparture(knownHome ? 'home' : 'native', knownHome ? 1000 : 15000)
    }
    if (!this.manager || !this.configuration || (visible && this.ownerSeen) || (!visible && !keyboardActive)) {
      this.since = null; return false
    }
    const owner = this.captureOwner()
    let top
    try { top = owner.manager.getTopApp() } catch (error) {
      if (!this.ownsOwner(owner)) return false
      this.since = null; this.manager = null
      console.warn('browser system Home query unavailable')
      return false
    }
    if (!this.ownsOwner(owner)) return false
    if (visible && top === this.configuration.appId) this.ownerSeen = true
    // Legacy firmware without native scene proof retains the narrow HOME
    // registry fallback. An arbitrary top-app mismatch never suffices.
    if (visible || !this.ownerSeen || !keyboardActive || top !== this.configuration.homeId) {
      this.since = null
      return false
    }
    return this.confirmDeparture('home', 1000)
  }

  confirmDeparture(kind, grace) {
    const owner = this.captureOwner()
    const now = this.now()
    if (!this.ownsOwner(owner)) return false
    if (!Number.isFinite(now)) { this.since = null; return false }
    if (this.departureKind !== kind || this.since == null || now < this.since) {
      this.departureKind = kind; this.since = now; return false
    }
    if (now - this.since < grace) return false
    this.confirmed = true
    return true
  }

  stop() {
    this.generation += 1
    this.session = ''
    this.configuration = null
    this.manager = null
    this.ownerSeen = false
    this.since = null
    this.departureKind = ''
    this.confirmed = false
  }
}
