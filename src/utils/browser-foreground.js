// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
const APP_ID = /^[0-9]{1,64}$/
const SESSION_ID = /^[0-9a-f]{32}$/
const INPUT_CATEGORIES = ['IM_PANEL_DICT', 'Youdao_IM']

export function parseHomeConfiguration(raw) {
  try {
    const envelope = JSON.parse(raw)
    const registry = JSON.parse(envelope.registry)
    if (typeof envelope.appId !== 'string' || !APP_ID.test(envelope.appId) ||
        !Array.isArray(registry.PackageList) || registry.PackageList.length > 256) return null
    const homes = registry.PackageList.filter(item => item && item.Category === 'HOME')
    if (homes.length !== 1 || homes[0].SystemApp !== true || typeof homes[0].id !== 'string' ||
        !APP_ID.test(homes[0].id) || homes[0].id === envelope.appId) return null
    const configuration = { appId: envelope.appId, homeId: homes[0].id }
    let packages = registry.PackageList
    // Optional trusted read-only third-party registry supplied by JSAPI. Never
    // derive HOME from it or let its absence/malformation disable known HOME.
    if (envelope.inputRegistry !== undefined && envelope.inputRegistry !== '') {
      try {
        if (typeof envelope.inputRegistry !== 'string') return configuration
        const inputRegistry = JSON.parse(envelope.inputRegistry)
        if (!inputRegistry || !Array.isArray(inputRegistry.PackageList) ||
            inputRegistry.PackageList.length > 256) return configuration
        packages = packages.concat(inputRegistry.PackageList)
      } catch (error) { return configuration }
    }
    const inputs = packages.filter(item => item && INPUT_CATEGORIES.includes(item.Category))
    if (inputs.length && inputs.every(item => item.SystemApp === true && typeof item.id === 'string' &&
        APP_ID.test(item.id) && item.id === inputs[0].id && item.id !== configuration.appId &&
        item.id !== configuration.homeId) &&
        !packages.some(item => item && item.id === inputs[0].id && !INPUT_CATEGORIES.includes(item.Category))) {
      configuration.inputMethodId = inputs[0].id
    }
    return configuration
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

  observe(session, visible, keyboardActive, inputState = null, officialKeyboard = null) {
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
      let owner = this.captureOwner()
      let knownHome = false, knownInput = false
      try {
        const top = owner.manager && owner.configuration ? owner.manager.getTopApp() : null
        if (!this.ownsOwner(owner)) return false
        knownHome = !!(owner.configuration && top === owner.configuration.homeId)
        knownInput = !!(owner.configuration && owner.configuration.inputMethodId &&
          top === owner.configuration.inputMethodId)
      } catch (error) {
        if (!this.ownsOwner(owner)) return false
        this.manager = null
        owner = this.captureOwner()
      }
      // A global official editor is a separate system MiniApp. Its windows
      // need not appear in this process's scene sample. A bounded, still-owned
      // native request/IME may retain it; a boolean active flag alone cannot.
      // Configured HOME always takes precedence over the request exception.
      let retainedInput = false
      if (!knownHome && keyboardActive && officialKeyboard &&
          officialKeyboard.session === session && officialKeyboard.backend === 'global' &&
          typeof officialKeyboard.id === 'string' &&
          /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(officialKeyboard.id) &&
          typeof officialKeyboard.uuid === 'string' && officialKeyboard.uuid &&
          typeof officialKeyboard.current === 'function') {
        try { retainedInput = officialKeyboard.current() === true } catch (error) {}
        if (!this.ownsOwner(owner)) return false
      }
      if (retainedInput) {
        this.since = null
        this.departureKind = ''
        const evidence = `${officialKeyboard.id}:${knownInput ? 'registered_top_app' : 'owned_request'}`
        if (this.retainedInputEvidence !== evidence) {
          this.retainedInputEvidence = evidence
          console.warn(`browser official input retained evidence=${evidence}`)
        }
        return false
      }
      this.retainedInputEvidence = ''
      // A generic foreground transition can be a slow IME return. Keep the
      // existing 15s grace; only the configured system HOME gets fast exit.
      return this.confirmDeparture(knownHome ? 'home' : 'native', knownHome ? 1000 : 15000)
    }
    this.retainedInputEvidence = ''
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
    this.retainedInputEvidence = ''
  }
}
