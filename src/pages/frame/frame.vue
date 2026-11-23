<template>
  <div class="frame-page">
    <hole ref="browserHole" class="browser-hole" @touchstart="observeHole('holeStart')"
      @touchend="observeHole('holeEnd')" @touchcancel="observeHole('holeCancel')"></hole>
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
import { BrowserLifecycle, createBrowserLifecycleState } from '../../utils/browser-lifecycle'
import { browserSessionDataPath } from '../../utils/display-resolver'
import { KeyboardBridge, createKeyboardBridgeState } from '../../utils/keyboard-bridge'
import appConfig from '../../app.json'

export default {
  name: 'frame',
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
      keyboardHideTimer: null,
      keyboardReturnPending: false,
    }
  },
  mounted() {
    if (this.$page && this.$page.traceLifecycle) this.$page.traceLifecycle('root_mounted')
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
    this.browserLifecycle.start()
  },
  beforeDestroy() {
    this.teardownControllers()
  },
  methods: {
    hostWindowManager() { return am },
    observeHole(operation) {
      // Observation only: never synthesise a Wayland event or claim ownership.
      const owner = this.$page && this.$page.options && this.$page.options.observeLaunch
      if ((this.pageVisible || operation === 'end') && owner && browserPlayer.launchDiagnostics)
        browserPlayer.launchDiagnostics({ operation, owner })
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
        updateConnections: props.browser_update_connections,
        diagnosticTimeoutSeconds: props.browser_diagnostic_timeout_seconds,
        inputEnabled: props.browser_input_enabled === true,
        url: options.url || props.browser_test_url || '',
        gpuMode: options.gpuMode || props.browser_gpu_mode || 'auto',
        gpuStartupOverride: props.browser_gpu_startup_override || '',
        workdir: options.workdir || browserSessionDataPath(props),
      })
    },
    browserWorkdir() {
      const options = this.pageOptions()
      return options.workdir || browserSessionDataPath(appConfig.props || {})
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
      this.ensureControllers()
      this.pageVisible = true
      this.browserLifecycle.acceptLaunchIntent()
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
      console.warn('chromium frame onHide')
      this.ensureControllers()
      this.pageVisible = false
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
      if (retain) this.scheduleHiddenReturn()
      else this.browserLifecycle.leaveFrame('浏览器已关闭')
    },
    onUnload() {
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
