<!--
Pb-specific modifications only: Copyright (c) 2026 ls-jl.
仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
或取得相关权利人的单独书面授权，仅限明确授予的范围。
框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
Separate written authorization is limited to expressly granted rights.
Framework templates, third-party material and test inputs retain their own terms.
See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
-->
<template>
  <div ref="browserRoot" class="frame-page">
    <browser-terms v-if="termsPending && pageVisible && !termsReturning" :key="termsEpoch" :no-sandbox="noSandbox" :mali-only="maliOnly"
      :decision-epoch="termsEpoch" @decision="decideTerms"></browser-terms>
    <hole v-if="!termsPending" ref="browserHole" class="browser-hole" @touchstart="observeHole('holeStart')"
      @touchend="observeHole('holeEnd')" @touchcancel="observeHole('holeCancel')"></hole>
    <div v-if="updateInstallBusy" class="update-install-status">
      <text>{{ updateInstallMessage }}</text>
      <text class="update-install-action" @click="reconcileUpdate">核对更新结果</text>
      <text class="update-install-action" @click="cancelUpdateInstall">取消并返回启动页</text>
    </div>
    <textarea
      v-if="systemKeyboardEnabled && keyboard.textareaVisible"
      :key="keyboard.activeRequest && keyboard.activeRequest.id"
      ref="keyboardTextarea"
      class="keyboard-bridge-textarea"
      :value="keyboard.textareaValue"
      :focus="keyboard.textareaFocused"
      :maxlength="keyboard.textareaMaxlength"
      :inputType="keyboard.textareaInputType"
      :showCursor="true"
      :softInputEnable="true"
      placeholder="请输入内容"
      placeholderColor="#878A99"
      cursorColor="#008CFF"
      :cursorSize="3"
      @input="onKeyboardTextareaInput"
      @confirm="onKeyboardTextareaConfirm"
      @textChanged="onKeyboardTextareaInput"
      @textEditFinished="onKeyboardTextareaFinished"
      @focus="onKeyboardTextareaFocus"
      @blur="onKeyboardTextareaBlur"
    ></textarea>
    <div v-if="systemKeyboardEnabled && keyboardEditorEnabled && keyboard.textareaVisible && keyboard.activeBackend === 'textarea'" class="keyboard-editor-actions">
      <text class="keyboard-editor-cancel" @click="onKeyboardCancel">收起</text>
      <text class="keyboard-editor-confirm" @click="onKeyboardConfirm">{{ keyboard.textareaCommitPending || keyboard.phase === 'responding' ? '处理中' : keyboard.textareaCommitError ? '重试' : '完成' }}</text>
    </div>
  </div>
</template>

<script>
import { browserPlayer } from 'browser'
import am from '$am'
import pm from 'pm'
import { UpdateInstallCoordinator } from '../../utils/update-install'
import { BrowserLifecycle, createBrowserLifecycleState } from '../../utils/browser-lifecycle'
import { browserSessionDataPath } from '../../utils/display-resolver'
import { KeyboardBridge, createKeyboardBridgeState } from '../../utils/keyboard-bridge'
import appConfig from '../../app.json'
import BrowserTerms from './terms.vue'

export default {
  name: 'frame',
  components: { BrowserTerms },
  data() {
    const keyboard = createKeyboardBridgeState()
    Object.defineProperty(keyboard, 'session', { value: null, writable: true, configurable: true, enumerable: false })
    return {
      browser: createBrowserLifecycleState(),
      keyboard,
      keyboardEditorEnabled: true,
      // Availability is not activation: only a session-bound native mailbox
      // request can mount/focus the official editor.
      systemKeyboardEnabled: true,
      pageVisible: true,
      termsPending: true,
      termsReturning: false,
      termsIntent: '',
      termsEpoch: 0,
      enteringFrame: false,
      frameInitialized: false,
      noSandbox: appConfig.props.development_no_sandbox === true,
      maliOnly: appConfig.props.browser_distribution_target === 'mali-only',
      launchOwner: '',
      keyboardHideTimer: null,
      keyboardReturnPending: false,
      updateInstallBusy: false,
      updateInitializing: true,
      frameDisposed: false,
      updateRestoreOperation: '',
      updateInstallMessage: '正在保存并退出浏览器…',
      updateDisplayKey: '',
      diagnosticPollTimer: null,
    }
  },
  mounted() {
    if (this.$page && this.$page.traceLifecycle) this.$page.traceLifecycle('root_mounted')
    if (!this.enteringFrame) this.checkTerms()
  },
  beforeDestroy() {
    this.teardownControllers()
  },
  methods: {
    currentIntent() {
      const options = this.$page && this.$page.options
      return (options && options.launchIntent) || ''
    },
    termsRecord(confirmed) {
      // The native record owns the terms revision (1.1); the bridge operation is stable.
      try {
        return browserPlayer.launchDiagnostics({
          operation: 'browserTermsV1', confirmed,
          noSandbox: this.noSandbox, maliOnly: this.maliOnly,
        }) === true
      } catch (_) { return false }
    },
    checkTerms() {
      this.termsEpoch++
      this.enteringFrame = false
      this.termsIntent = this.currentIntent()
      this.launchOwner = (this.$page && this.$page.options && this.$page.options.observeLaunch) || ''
      this.termsReturning = false
      this.termsPending = true
      if (this.termsRecord(false)) this.enterFrame()
    },
    decideTerms(accepted, epoch) {
      if (epoch !== this.termsEpoch) return
      if (!this.termsPending || !this.pageVisible || this.frameDisposed || this.termsReturning) return
      if (this.termsIntent !== this.currentIntent()) return this.checkTerms()
      if (accepted !== true) {
        this.termsReturning = true
        try { $falcon.navTo('index', { termsReturn: 'table' }) }
        catch (_) {
          // Remount the finished prompt without turning a refusal into a new entry.
          this.termsEpoch++
          this.termsReturning = false
        }
        return
      }
      // A failed write covers this launch only. No persisted consent is inferred.
      this.termsRecord(true)
      this.enterFrame()
    },
    enterFrame() {
      this.termsPending = false
      this.enteringFrame = true
      const epoch = this.termsEpoch
      this.$nextTick(() => {
        if (epoch !== this.termsEpoch || this.termsPending || !this.pageVisible || this.frameDisposed) return
        this.enteringFrame = false
        if (this.termsIntent !== this.currentIntent()) return this.checkTerms()
        try {
          if (!this.launchOwner) {
            const raw = browserPlayer.launchDiagnostics({ operation: 'open' })
            const status = typeof raw === 'string' ? JSON.parse(raw) : raw
            this.launchOwner = status && status.owner || ''
          }
          browserPlayer.launchDiagnostics({ operation: 'start', owner: this.launchOwner })
        } catch (_) { /* Diagnostic availability never determines access. */ }
        if (this.frameInitialized) this.resumeFrame()
        else this.initializeFrame()
      })
    },
    initializeFrame() {
      this.frameInitialized = true
      this.ensureControllers()
      if (this.systemKeyboardEnabled && this.browserWorkdir()) {
        this.keyboardBridge.setup()
        const backend = appConfig.props && appConfig.props.keyboard_backend
        if (backend === 'textarea' || backend === 'global') {
          this.keyboard.profileOverride = backend
          this.keyboard.profileMode = backend
          this.keyboard.profileSource = 'app_override'
        }
      }
      const start = () => {
        this.updateInitializing = false
        if (!this.frameDisposed && this.pageVisible && !this.termsPending && !this.updateInstallBusy) {
          this.startDiagnosticPoll()
          this.browserLifecycle.start()
        }
      }
      if (typeof browserPlayer.updateInstall === 'function') {
        const pending = this.initializeUpdateCoordinator()
        const owner = this.updateCoordinator
        pending.then(() => { if (this.updateCoordinator === owner) start() })
      } else start()
    },
    async initializeUpdateCoordinator() {
      if (typeof browserPlayer.updateInstall !== 'function') return
      const coordinator = new UpdateInstallCoordinator({
        appid: '8001237796221269',
        session: () => this.browser.session,
        native: request => browserPlayer.updateInstall(request),
        packageInfo: () => pm.getPackageInfo('8001237796221269'),
        setTimeout, clearTimeout, setInterval, clearInterval,
        changed: status => {
          const wasBusy = this.updateInstallBusy
          const key = `${status.operation}:${status.stage}`
          if (key !== this.updateDisplayKey) {
            this.updateDisplayKey = key
            this.updateInstallMessage = coordinator.describe() || this.updateInstallMessage
          }
          const restoring = status.stage === 'installed' && status.target === status.current
          this.updateInstallBusy = coordinator.owns() && !restoring
          if (restoring) this.updateRestoreOperation = status.operation
          if (wasBusy && ['failed', 'cancelled'].includes(status.stage) && this.pageVisible) {
            this.browserLifecycle.leaveFrame('更新未完成，安装包和浏览数据已保留')
          }
        },
        pause: () => {
          this.updateInstallBusy = true
          this.browserLifecycle.publishVisibility(false)
          this.browserLifecycle.stopWatchdog()
          this.browserLifecycle.cancelPendingStart()
          this.clearKeyboardHideTimer()
          this.keyboardBridge.teardown()
        },
        message: text => { this.updateInstallBusy = true; this.updateInstallMessage = text },
      })
      Object.defineProperty(this, 'updateCoordinator', { value: coordinator, configurable: true })
      await coordinator.initialize()
      coordinator.start()
    },
    onNativeUpdateExit() {
      this.updateInstallBusy = true
      this.browserLifecycle.stopWatchdog()
      if (this.updateCoordinator) this.updateCoordinator.poll(true)
    },
    reconcileUpdate() {
      if (this.updateCoordinator) this.updateCoordinator.reconcile(undefined, true, true)
    },
    async cancelUpdateInstall() {
      if (this.updateCoordinator) {
        try { await this.updateCoordinator.call('cancel') } catch (_) { return }
      }
      this.browserLifecycle.leaveFrame('更新已取消或暂停，安装结果可在启动页核对')
    },
    hostWindowManager() { return am },
    observeHole(operation) {
      // Observation only: never synthesise a Wayland event or claim ownership.
      const owner = this.launchOwner
      if ((this.pageVisible || operation === 'end') && owner && browserPlayer.launchDiagnostics)
        browserPlayer.launchDiagnostics({ operation, owner })
    },
    startDiagnosticPoll() {
      if (this.diagnosticPollTimer !== null || !this.pageVisible || this.frameDisposed) return
      const poll = () => {
        if (this.pageVisible && !this.frameDisposed) this.observeHole('poll')
      }
      poll()
      this.diagnosticPollTimer = setInterval(poll, 500)
    },
    stopDiagnosticPoll() {
      if (this.diagnosticPollTimer !== null) clearInterval(this.diagnosticPollTimer)
      this.diagnosticPollTimer = null
    },
    ensureControllers() {
      for (const name of ['keyboardBridge', 'browserLifecycle']) {
        if (!Object.prototype.hasOwnProperty.call(this, name)) {
          Object.defineProperty(this, name, { value: null, writable: true, configurable: true, enumerable: false })
        }
      }
      if (!this.keyboardBridge) {
        this.keyboardBridge = new KeyboardBridge(
          this,
          browserPlayer,
          () => this.browserWorkdir(),
          () => this.systemKeyboardEnabled && (this.browser.running || this.browser.starting || this.browser.awaitingReady),
        )
      }
      if (!this.browserLifecycle) {
        this.browserLifecycle = new BrowserLifecycle(this, browserPlayer, this.keyboardBridge)
      }
    },
    teardownControllers() {
      this.frameDisposed = true
      this.stopDiagnosticPoll()
      if (this.updateCoordinator) this.updateCoordinator.dispose()
      this.clearKeyboardHideTimer()
      if (this.browserLifecycle) {
        this.browserLifecycle.stop()
      }
      if (this.keyboardBridge) {
        this.keyboardBridge.teardown()
      }
      if (this.browserLifecycle) {
        this.browserLifecycle.stopWatchdog()
      }
    },
    pageOptions() {
      const options = this.$page && this.$page.options ? this.$page.options : {}
      const props = appConfig.props || {}
      return Object.assign({}, options, {
        engine: options.engine !== undefined ? options.engine : props.browser_engine === undefined ? 'chromium' : props.browser_engine,
        developmentNoSandbox: props.development_no_sandbox === true,
        diagnosticCapture: props.browser_diagnostic_capture === true,
        diagnostics: props.browser_diagnostics === true,
        webglSyncTiming: props.browser_webgl_sync_timing === true,
        webglSyncExperiment: props.browser_webgl_sync_experiment || '',
        updateDownloadTrial: props.browser_diagnostics === true ? props.browser_update_download_trial : '',
        updateInstallTrial: props.browser_diagnostics === true ? props.browser_update_install_trial : '',
        updateConnections: props.browser_update_connections,
        diagnosticTimeoutSeconds: props.browser_diagnostic_timeout_seconds,
        inputEnabled: props.browser_input_enabled === true,
        url: props.browser_test_url && (!options.url || options.url === 'about:blank')
          ? props.browser_test_url : options.url || '',
        gpuMode: options.gpuMode || props.browser_gpu_mode || 'auto',
        gpuStartupOverride: props.browser_gpu_startup_override || '',
        workdir: options.workdir || browserSessionDataPath(props),
        resumeSession: !!this.updateRestoreOperation || options.resumeSession === true,
      })
    },
    browserWorkdir() {
      const options = this.pageOptions()
      return options.workdir || browserSessionDataPath(appConfig.props || {})
    },
    closeBrowserApplication() {
      if (am.closeApp('8001237796221269', false) === false) throw new Error('返回系统桌面失败')
    },
    onKeyboardTextareaInput(value) {
      this.ensureControllers()
      this.keyboardBridge.onTextareaInput(value)
    },
    onKeyboardTextareaConfirm(value) {
      this.ensureControllers()
      this.keyboardBridge.onTextareaConfirm(value)
    },
    onKeyboardTextareaFinished(value) {
      this.ensureControllers()
      this.keyboardBridge.onTextareaFinished(value)
    },
    onKeyboardTextareaFocus() {
      this.ensureControllers()
      this.keyboardBridge.onTextareaFocus()
    },
    onKeyboardTextareaBlur() {
      this.ensureControllers()
      this.keyboardBridge.onTextareaBlur()
    },
    onKeyboardConfirm() {
      this.ensureControllers()
      this.keyboardBridge.confirmTextarea()
    },
    onKeyboardCancel() {
      this.ensureControllers()
      this.keyboardBridge.cancelTextarea()
    },
    clearKeyboardHideTimer() {
      if (!this.keyboardHideTimer) return
      clearTimeout(this.keyboardHideTimer)
      this.keyboardHideTimer = null
    },
    onKeyboardBridgeInactive() {
      if (this.pageVisible) this.keyboardReturnPending = false
      if (this.browserLifecycle) this.browserLifecycle.publishVisibility()
      this.scheduleHiddenReturn()
    },
    scheduleHiddenReturn() {
      this.clearKeyboardHideTimer()
      const session = this.browser.session
      const token = this.browser.startToken
      const timer = setTimeout(() => {
        if (this.keyboardHideTimer !== timer) return
        this.keyboardHideTimer = null
        if (this.browser.session !== session || this.browser.startToken !== token) return
        if (this.pageVisible || this.keyboardBridge.isActive()) return
        if (['freeze', 'slow'].includes(this.browser.backgroundMode)) return
        const returning = this.keyboardReturnPending && this.browserLifecycle.isKeyboardHostReturnPending()
        if (this.browser.session !== session || this.browser.startToken !== token || this.browser.leaving) return
        if (this.pageVisible || this.keyboardBridge.isActive()) return
        if (returning) {
          this.scheduleHiddenReturn()
          return
        }
        console.warn('browser hidden return timed out; stopping browser')
        this.browserLifecycle.leaveFrame('浏览器已关闭')
      }, 15000)
      this.keyboardHideTimer = timer
    },
    onKeyboardBridgeActive() {
      this.keyboardReturnPending = true
      if (this.browserLifecycle) this.browserLifecycle.publishVisibility(false)
    },
    onShow() {
      this.pageVisible = true
      const intent = this.currentIntent()
      if (intent !== this.termsIntent || this.termsReturning) {
        this.frameDisposed = false
        this.checkTerms()
        return
      }
      if (this.enteringFrame || this.termsPending || !this.frameInitialized) return
      this.resumeFrame()
    },
    resumeFrame() {
      this.ensureControllers()
      this.startDiagnosticPoll()
      const newLaunch = this.browserLifecycle.acceptLaunchIntent()
      if (newLaunch && this.updateCoordinator && this.updateCoordinator.disposed) {
        this.frameDisposed = false
        this.updateInitializing = true
        const pending = this.initializeUpdateCoordinator()
        const owner = this.updateCoordinator
        pending.then(() => {
          if (this.updateCoordinator !== owner || this.frameDisposed) return
          this.updateInitializing = false
          if (this.pageVisible && !this.termsPending && !this.updateInstallBusy) {
            this.startDiagnosticPoll()
            this.browserLifecycle.start()
          }
        })
        return
      }
      if (this.updateCoordinator) this.updateCoordinator.show()
      if (this.updateInstallBusy || (this.updateInitializing && !this.browser.session)) return
      this.keyboardReturnPending = false
      this.clearKeyboardHideTimer()
      this.keyboardBridge.onPageShow()
      this.keyboardBridge.reconcileActiveRequest()
      if (!this.browser.leaving) {
        // A retained session may have exited while hidden. Observe it without
        // letting start() replace a stopped native browser with a new session.
        if (this.browser.session) this.browserLifecycle.watch()
        else this.browserLifecycle.start()
      } else {
        this.browserLifecycle.scheduleReturn()
      }
    },
    onHide() {
      this.pageVisible = false
      if (this.enteringFrame) {
        this.termsEpoch++
        this.enteringFrame = false
        this.termsReturning = true
        this.termsPending = true
      }
      if (this.termsPending || !this.frameInitialized) {
        this.observeHole('end')
        this.launchOwner = ''
        return
      }
      console.warn('chromium frame onHide')
      this.ensureControllers()
      this.stopDiagnosticPoll()
      if (this.updateCoordinator) this.updateCoordinator.hide()
      if (this.updateInstallBusy) {
        if ((!this.updateCoordinator || !this.updateCoordinator.reopening) && this.browser.session) {
          this.browserLifecycle.stop()
        }
        return
      }
      const retain = this.browser.running && !this.browser.starting &&
        !this.browser.awaitingReady && !this.browser.leaving && !!this.browser.session
      this.browserLifecycle.publishVisibility(false)
      this.browserLifecycle.cancelPendingStart()
      if (this.keyboardBridge.onPageHide()) {
        this.keyboardReturnPending = true
        console.warn('chromium frame onHide ignored while keyboard active')
        return
      }
      this.observeHole('end')
      if (retain && ['freeze', 'slow'].includes(this.browser.backgroundMode)) return
      if (retain) this.scheduleHiddenReturn()
      else this.browserLifecycle.leaveFrame('浏览器已关闭')
    },
    onUnload() {
      if (!this.frameInitialized) {
        this.pageVisible = false
        this.frameDisposed = true
        return
      }
      console.warn('chromium frame onUnload')
      this.ensureControllers()
      this.pageVisible = false
      this.keyboardReturnPending = false
      this.clearKeyboardHideTimer()
      this.observeHole('end')
      this.teardownControllers()
    },
  },
}
</script>

<style lang="less" scoped>
.frame-page {
  width: 100vw;
  height: 100vh;
  background-color: #000000;
}

.browser-hole {
  width: 100vw;
  height: 100vh;
}
.update-install-status {
  position: absolute;
  left: 0;
  top: 0;
  width: 100vw;
  height: 100vh;
  padding: 20px;
  background-color: #0c1014;
  color: #f5f7fa;
  flex-direction: column;
}
.update-install-action { margin-top: 16px; padding: 10px; background-color: #26323d; }

.keyboard-bridge-textarea {
  position: absolute;
  left: 0;
  top: 0;
  width: 2px;
  height: 2px;
  opacity: 0.01;
  color: transparent;
  background-color: transparent;
  font-size: 1px;
}

.keyboard-editor-actions {
  position: absolute;
  left: 0;
  top: 0;
  width: 100vw;
  height: 48px;
  background-color: #eef1f5;
}

.keyboard-editor-cancel, .keyboard-editor-confirm {
  position: absolute;
  top: 0;
  width: 50vw;
  height: 48px;
  line-height: 48px;
  text-align: center;
  font-size: 20px;
}

.keyboard-editor-cancel { left: 0; color: #202124; }
.keyboard-editor-confirm { right: 0; color: #1769d2; }
</style>
