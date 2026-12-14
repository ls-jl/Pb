// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 以下双授权仅适用于 ls-jl 的 Pb 原创贡献。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// Only original Pb contributions by ls-jl are covered below.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
// Pb: ls-jl's original contributions only. Earlier PenChat Apache-2.0
// grants and third-party terms are unchanged. See docs/licensing/penchat-scope.md.
// Adapted from PenChat's update coordinator; see PenChat-Update-NOTICE.
// Falcon Page coordinates native-only operations. It supplies no package path,
// application identity or resource-release receipt to the installation bridge.
export class UpdateInstallCoordinator {
  constructor(adapter) {
    this.adapter = adapter
    this.snapshot = { stage: 'idle', operation: '' }
    this.disposed = false
    this.visible = true
    this.active = false
    this.polling = false
    this.started = new Set()
    this.timer = null
    this.interval = 0
    this.epoch = 0
    this.pollAgain = false
    this.reopening = false
    this.cancelWait = null
  }

  async call(action, operation = this.snapshot.operation, session = '') {
    const request = { action, operation }
    if (session) request.session = session
    const value = await this.adapter.native(request)
    return typeof value === 'string' ? JSON.parse(value) : value
  }

  owns() {
    return !['idle', 'cancelled', 'failed', 'complete'].includes(this.snapshot.stage)
  }

  describe() {
    return {
      prepared: '正在保存浏览会话并确认旧版退出…',
      stopping: '旧版已退出，正在校验安装包…',
      accepted: '更新请求已接受，正在安装…',
      submitted: '正在安装更新，请稍候…',
      unknown: '安装结果尚未确认，请核对更新结果。',
      installed: '新版已安装，正在恢复浏览会话…',
      failed: '更新安装未成功，安装包和浏览数据已保留。',
      cancelled: '本次更新已取消，安装包和浏览数据已保留。',
      complete: '更新与浏览会话恢复已完成。',
    }[this.snapshot.stage] || ''
  }

  async initialize() {
    if (!this.adapter.native) return false
    const epoch = this.epoch
    let status
    try { status = await this.call('status', '') } catch (_) { return false }
    if (this.disposed || epoch !== this.epoch) return false
    this.publish(status, true)
    return this.owns()
  }

  publish(status, force = false) {
    const before = this.snapshot
    this.snapshot = status
    if (this.timer !== null) this.start()
    if (force || Object.keys(status).length !== Object.keys(before).length ||
        Object.keys(status).some(key => status[key] !== before[key])) {
      this.adapter.changed(status)
    }
  }

  start() {
    if (this.disposed || !this.adapter.native) return
    const interval = this.owns() ? 500 : 3000
    if (this.timer !== null) {
      if (this.interval === interval) return
      this.adapter.clearInterval(this.timer)
    }
    this.interval = interval
    this.timer = this.adapter.setInterval(() => this.poll(), interval)
  }

  async poll(immediate = false) {
    if (this.disposed || this.active || !this.visible) return
    if (this.polling) {
      if (immediate) this.pollAgain = true
      return
    }
    const epoch = this.epoch
    this.polling = true
    try {
      const status = await this.call('status', '')
      if (this.disposed || epoch !== this.epoch) return
      this.publish(status)
      if (['prepared', 'stopping'].includes(status.stage) && !this.started.has(status.operation)) {
        await this.install(status.operation)
      }
    } catch (_) { /* A busy journal does not turn an unknown operation into failure. */ }
    finally {
      this.polling = false
      if (this.pollAgain) {
        this.pollAgain = false
        this.poll()
      }
    }
  }

  async install(operation) {
    if (this.active || this.disposed || !this.visible || this.started.has(operation)) return
    this.started.add(operation)
    this.active = true
    this.adapter.pause()
    try {
      await this.call('prepare', operation)
      if (this.disposed || !this.visible) return
      this.adapter.message('正在安装更新，请稍候…')
      let timeout
      await Promise.race([
        this.call('submit', operation).catch(() => null),
        new Promise(resolve => { timeout = this.adapter.setTimeout(resolve, 120000) }),
        new Promise(resolve => { this.cancelWait = resolve }),
      ])
      this.adapter.clearTimeout(timeout)
      this.cancelWait = null
      if (this.disposed || !this.visible) return
      await this.reconcile(operation, true)
    } catch (_) {
      if (!this.disposed) this.adapter.message('更新交接未完成，安装包已保留。可核对结果或返回。')
    } finally { this.active = false }
  }

  async reconcile(operation = this.snapshot.operation, reopen = false, manual = false) {
    if (this.disposed || !operation || operation !== this.snapshot.operation) return false
    this.adapter.pause()
    let installed
    try {
      installed = this.adapter.packageInfo()
      if (typeof installed === 'string') installed = JSON.parse(installed)
    } catch (_) {}
    if (!installed || String(installed.appid) !== this.adapter.appid || installed.version !== this.snapshot.target) {
      try {
        const status = await this.call('unknown', operation)
        if (this.disposed || operation !== this.snapshot.operation) return false
        this.publish(status)
      } catch (_) {}
      if (this.disposed || operation !== this.snapshot.operation) return false
      this.adapter.message(this.snapshot.stage === 'failed'
        ? '安装未成功，旧版已核对完整；可返回启动后重新更新。'
        : '安装结果尚未确认，安装包和浏览数据已保留。请稍后核对结果。')
      return false
    }
    try {
      const status = await this.call('reconcile', operation)
      if (this.disposed || operation !== this.snapshot.operation) return false
      this.publish(status)
      if (reopen && !this.disposed && this.visible && (this.snapshot.reopen === true || manual)) {
        this.adapter.message('更新已安装，正在重新打开…')
        this.reopening = true
        try { await this.call(manual ? 'open' : 'reopen', operation) }
        catch (error) { this.reopening = false; throw error }
        // Falcon closes Page asynchronously after accepting the reopen action.
        // Keep this Page marked as being replaced until its expected hide/GC;
        // clearing it when the Promise resolves would cancel the new Page.
      }
      return true
    } catch (_) {
      if (this.disposed || operation !== this.snapshot.operation) return false
      this.adapter.message('新版构建尚未核对完成，请稍后核对结果。')
      return false
    }
  }

  hide() {
    ++this.epoch
    this.pollAgain = false
    this.visible = false
    if (this.cancelWait) this.cancelWait()
    if (!this.reopening) {
      const session = this.adapter.session ? this.adapter.session() : this.snapshot.session
      if (this.owns()) this.call('cancel').catch(() => {})
      else if (session) this.call('cancel', '', session).catch(() => {})
    }
  }

  show() {
    this.visible = true
    if (this.timer !== null) this.poll(true)
  }

  dispose() {
    if (this.disposed) return
    this.hide()
    this.disposed = true
    if (this.timer !== null) this.adapter.clearInterval(this.timer)
    this.timer = null
  }
}
