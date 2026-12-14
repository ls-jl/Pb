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
let nextTouchPage = 0

// Falcon only supplies window/lifecycle facts. Coordinates still go directly
// from the configured evdev device to Weston's native seat.
export class BrowserHostPlatform {
  constructor(component, browserPlayer, { getState, workdir, supported, keyboardActive, configureGestures }) {
    Object.assign(this, { component, browserPlayer, getState, workdir, supported, keyboardActive, configureGestures })
    this.page = ++nextTouchPage
    this.sequence = 0
  }

  refreshHostScene(override) {
    if (!this.supported() || !this.getState().session || !this.browserPlayer.refreshHostScene) return
    const sequence = ++this.sequence
    const session = this.getState().session
    const ime = !!(this.keyboardActive())
    const visible = override !== false && !this.getState().leaving && this.getState().running &&
      this.component.pageVisible === true && !ime
    const displayVisible = override !== false && !this.getState().leaving &&
      (this.getState().running || this.getState().awaitingReady || this.getState().starting) &&
      this.component.pageVisible === true && !ime
    let focus = -1
    if (!this.nativeFocus) {
      try {
        const value = this.component.hostWindowManager().hasWindowFocus()
        focus = value === true ? 1 : value === false ? 0 : -1
      } catch (_) {}
    }
    if (sequence !== this.sequence || session !== this.getState().session) return
    try {
      this.browserPlayer.refreshHostScene({ workdir: this.workdir(), session, visible, displayVisible, ime,
        focus, element: this.component.$refs && this.component.$refs.browserRoot, page: this.page, sequence })
    } catch (error) {
      // Native evidence expires independently. A failed heartbeat cannot keep
      // a stale exception to the upper-plane transparency check alive.
      console.warn('browser host scene refresh unavailable')
    }
  }

  observeProvider(status) {
    if (this.providerSession !== status.session) {
      this.providerSession = status.session
      this.nativeFocus = false
      this.focusState = ''
    }
    const value = status.platformFocus
    if (!value || !['native-root', 'legacy-am'].includes(value.provider)) return
    this.nativeFocus = value.provider === 'native-root'
    if (value.state && value.state !== this.focusState) {
      this.focusState = value.state
      console.warn(`browser platform focus provider=${value.provider} state=${value.state}`)
    }
  }

  startHostSceneObserver() {
    if (!this.supported() || !this.getState().session || !this.browserPlayer.refreshHostScene) return
    if (this.hostSceneSession === this.getState().session && this.hostSceneTimer != null) return
    this.stopHostSceneObserver()
    const session = this.getState().session
    this.hostSceneSession = session
    const token = this.hostSceneToken
    const changed = () => {
      if (token === this.hostSceneToken && session === this.getState().session && !this.getState().leaving)
        this.refreshHostScene()
    }
    try {
      const manager = this.component.hostWindowManager()
      this.focusSubscription = { manager, changed }
      for (const event of ['topApp', 'windowAttachState']) {
        try { manager.on(event, changed) } catch (_) {}
      }
    } catch (_) {}
    const tick = () => {
      if (token !== this.hostSceneToken || this.getState().session !== session || this.getState().leaving) return
      this.hostSceneTimer = null
      this.configureGestures()
      this.refreshHostScene()
      if (token === this.hostSceneToken && this.getState().session === session && !this.getState().leaving) {
        // Leave room for both UI observation and caller-looper publication.
        // The native 300ms expiry remains authoritative under a stalled host.
        this.hostSceneTimer = setTimeout(tick, 100)
      }
    }
    tick()
  }

  stopHostSceneObserver() {
    this.hostSceneToken = (this.hostSceneToken || 0) + 1
    if (this.focusSubscription) {
      const { manager, changed } = this.focusSubscription
      this.focusSubscription = null
      for (const event of ['topApp', 'windowAttachState']) {
        try { manager.off(event, changed) } catch (_) {}
      }
    }
    if (this.hostSceneTimer != null) clearTimeout(this.hostSceneTimer)
    this.hostSceneTimer = null
    this.hostSceneSession = ''
  }
}
