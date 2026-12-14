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
  <div class="launcher-page">
    <div class="launcher-shell">
      <div class="topbar">
        <text class="title">{{ titleText }}</text>
        <text class="status">{{ statusText }}</text>
      </div>

      <scroller class="content">
        <div v-if="diagInfo" class="consent-panel">
          <text class="consent-purpose">是否允许上传匿名诊断数据？</text>
          <text class="section-label">默认关闭。开启有助于开发者定位黑屏、无声、触摸和 GPU 故障；仅自动发送启动诊断及严重异常，不持续上传浏览过程。设置中可随时关闭。</text>
          <text class="section-label">默认在本机保留最近最多 2 MiB 运行日志，可在「隐私与联网」中停写或清空。不含设备唯一标识、输入、触摸轨迹、网址、Cookie 或音视频；摄像头和麦克风只查能力，必要时只读检查 boot 固件摘要，不上传分区内容。服务器可见来源 IP，已发送报告无法撤回。</text>
          <text class="section-label">启动页上传不跟随浏览器代理。代理开启或状态不明时暂停自动上传。更新服务器异常报告不含设备信息，默认开启，可单独关闭。</text>
          <div class="button-row">
            <text v-if="diagConsent !== 'on'" class="consent-button consent-accept" @click="chooseDiagnostics(true)">开启</text>
            <text class="consent-button" @click="chooseDiagnostics(false)">{{ diagConsent === 'on' ? '关闭自动上传' : '暂不开启' }}</text>
          </div>
        </div>
        <div v-if="uploadConfirm" class="consent-panel">
          <text class="consent-purpose">上传本次运行日志？</text>
          <text class="section-label">发送最近最多 2 MiB 经脱敏的运行记录及设备能力摘要，帮助开发者定位故障。不包含网址、输入、Cookie 或音视频。仅授权本次，不开启自动上传。本次上传可能绕过浏览器代理直连，服务器可见来源 IP，已发送内容无法撤回。</text>
          <div class="button-row">
            <text class="consent-button consent-accept" @click="confirmLogUpload()">确认上传</text>
            <text class="consent-button" @click="uploadConfirm = false">取消</text>
          </div>
        </div>
        <text class="message">{{ messageText }}</text>
        <text v-if="detailText" class="detail">{{ detailText }}</text>
        <text v-if="diagUploadConfigured === false" class="detail">此安装包未配置有效的日志上传凭据，无法向开发者上报，请勿将其作为诊断包使用。</text>

        <div v-if="!diagInfo" class="mode-block">
          <text class="section-label">显示模式</text>
          <div class="mode-row">
            <text :class="selectedMode === 'last' ? 'mode-option mode-option-active mode-option-last' : 'mode-option mode-option-last'" @click="setMode('last')">沿用上次</text>
            <text :class="selectedMode === 'native' ? 'mode-option mode-option-active' : 'mode-option'" @click="setMode('native')">原生</text>
            <text :class="selectedMode === 'rotate90' ? 'mode-option mode-option-active' : 'mode-option'" @click="setMode('rotate90')">90°</text>
            <text :class="selectedMode === 'rotate180' ? 'mode-option mode-option-active' : 'mode-option'" @click="setMode('rotate180')">180°</text>
            <text :class="selectedMode === 'rotate270' ? 'mode-option mode-option-active' : 'mode-option'" @click="setMode('rotate270')">270°</text>
          </div>
        </div>

        <div v-if="updatePending" class="button-row">
          <text class="consent-button" @click="reconcileUpdate">核对更新结果</text>
          <text v-if="updateStatus.stage === 'prepared' || updateStatus.stage === 'stopping'" class="consent-button" @click="continueUpdate">继续更新</text>
        </div>
        <div v-if="!updatePending" class="button-row">
          <text class="primary-button" @click="launchBrowser()">{{ busy ? '启动中' : '启动浏览器' }}</text>
          <text class="mode-option diag-button" @click="diagInfo = !diagInfo">启动诊断</text>
        </div>
        <div class="button-row">
          <text class="consent-button" @click="requestLogUpload()">上传运行日志</text>
          <text v-if="manualBusy" class="consent-button" @click="diagnostics('cancelManual')">取消上传</text>
        </div>
        <text class="section-label">本地 {{ logSizeText }} / 2 MiB{{ logEnabled ? '' : ' · 已停止保存' }}</text>
        <text v-if="logStorageError" class="detail">日志保存异常；已有完整记录会保留，请检查存储空间。</text>
        <text v-if="consentStorageError" class="detail">授权未能保存，自动上传保持关闭，请重试。</text>
        <text v-if="manualMessage" class="section-label">{{ manualMessage }}</text>
        <text v-if="feedback" class="section-label">{{ feedback }}</text>
      </scroller>
    </div>
  </div>
</template>

<script>
import { normalizeLaunchUrl } from '../../utils/navigation'
import { normalizeBrowserLaunchMode } from '../../utils/display-resolver'
import { browserPlayer } from 'browser'
import pm from 'pm'
import { UpdateInstallCoordinator } from '../../utils/update-install'
import appMetadata from '../../../package.json'
import { browserLaunchOptions } from '../../utils/browser-entry'

const DEFAULT_BROWSER_MODE = 'last'
const READY_MESSAGE = `准备启动 ${appMetadata.projectName}`

export default {
  name: 'browser',
  data() {
    return {
      busy: false,
      titleText: appMetadata.projectName,
      statusText: 'Ready',
      messageText: READY_MESSAGE,
      detailText: '',
      selectedMode: DEFAULT_BROWSER_MODE,
      diagConsent: 'unset',
      diagUploadConfigured: null,
      diagInfo: false,
      feedback: '',
      diagOwner: '',
      logSizeText: '0 KiB',
      logEnabled: true,
      logEmpty: false,
      logStorageError: false,
      consentStorageError: false,
      uploadConfirm: false,
      manualBusy: false,
      manualMessage: '',
      diagTimer: null,
      diagVisible: true,
      updatePending: false,
      updateStatus: {},
      updateResume: false,
      updateTransition: false,
      updateRefreshing: false,
    }
  },
  mounted() {
    if (this.$page && this.$page.traceLifecycle) this.$page.traceLifecycle('root_mounted')
    this.applyPageOptions(this.pageOptions(), true)
    this.diagnostics('open')
    this.refreshUpdate()
  },
  methods: {
    onShow() {
      this.diagVisible = true
      this.updateTransition = false
      this.updateResume = false
      this.applyPageOptions(this.pageOptions(), true)
      this.diagnostics('open')
      this.refreshUpdate()
    },
    onHide() {
      if (this.updateCoordinator) {
        if (this.updateTransition) this.updateCoordinator.visible = false
        else this.updateCoordinator.hide()
      }
      this.diagVisible = false
      this.stopDiagnosticPoll()
      if (!this.busy) this.diagnostics('end')
    },
    onUnload() {
      if (this.updateCoordinator) this.updateCoordinator.dispose()
      this.diagVisible = false
      this.stopDiagnosticPoll()
      if (!this.busy) this.diagnostics('end')
    },
    diagnostics(operation, confirmed = false) {
      try {
        if (typeof browserPlayer === 'undefined' || !browserPlayer.launchDiagnostics) return
        const raw = browserPlayer.launchDiagnostics({ operation, owner: this.diagOwner, confirmed })
        if (!raw) return
        const result = JSON.parse(raw)
        this.diagConsent = result.consent
        this.diagUploadConfigured = result.uploadConfigured === true
        this.diagOwner = result.owner || ''
        if (operation === 'open' && result.consent === 'unset') this.diagInfo = true
        this.logStorageError = result.logStorageError === true
        this.consentStorageError = result.consentStorageError === true
        const bytes = Number(result.logBytes)
        this.logEnabled = result.logEnabled !== false
        this.logEmpty = bytes === 0
        this.logSizeText = Number.isFinite(bytes) && bytes >= 0 ? Math.ceil(bytes / 1024) + ' KiB' : '未知'
        const manual = /^([0-9a-f]{8}):(waiting|uploading|success|failed|storage|unconfigured|empty|cancelled|busy):([0-9]{1,8}):([0-9]{1,3})$/.exec(result.manualStatus || '')
        this.manualBusy = !!manual && (manual[2] === 'waiting' || manual[2] === 'uploading')
        const labels = { waiting: '等待上传', uploading: '正在上传', success: '上传成功', failed: '上传失败，可重新确认后重试', storage: '报告保存失败', unconfigured: '此包未配置上传凭据', empty: '暂无可上传日志', cancelled: '已取消上传', busy: '上次任务仍在结束，请稍后重试' }
        if (manual) this.manualMessage = labels[manual[2]] + ' · 反馈码 ' + manual[1] + (manual[4] !== '0' ? ' · HTTP ' + manual[4] : '')
        if (this.manualBusy && this.diagVisible && this.diagTimer === null) this.diagTimer = setInterval(() => this.diagnostics('status'), 500)
        if (!this.manualBusy) this.stopDiagnosticPoll()
        const match = /^([0-9a-f]{8}):([0-6]):([0-6]):([0-9]{1,2}):(active|storage|unconfigured)$/.exec(result.status)
        const confirmedSegments = match ? Number(match[4]).toString(2).replace(/0/g, '').length : 0
        this.feedback = result.cleanupPending ? '诊断已关闭，待传报告尚未清理，重新打开后会重试' :
          match ? '反馈码 ' + match[1] + ' · 已生成 ' + match[2] + ' / 已入队 ' + match[3] +
            ' · 已确认 ' + confirmedSegments + ' 段' +
            (match[5] === 'storage' ? ' · 保存失败' : match[5] === 'unconfigured' ? ' · 未配置上传' : '') : ''
        if (operation === 'manualUpload' && result.manualRequestError) this.manualMessage = '无法创建上传任务，请重试；现有日志仍保留'
        return true
      } catch (_) { /* Diagnostics must never prevent navigation. */ }
      return false
    },
    async refreshUpdate() {
      if (typeof browserPlayer === 'undefined' || typeof browserPlayer.updateInstall !== 'function') return
      if (this.updateRefreshing) return
      this.updateRefreshing = true
      try {
        if (!this.updateCoordinator || this.updateCoordinator.disposed) {
          const coordinator = new UpdateInstallCoordinator({
            appid: '8001237796221269', native: request => browserPlayer.updateInstall(request),
            packageInfo: () => pm.getPackageInfo('8001237796221269'),
            setTimeout, clearTimeout, setInterval, clearInterval,
            pause: () => { this.updatePending = true },
            message: text => { this.detailText = text },
            changed: status => {
              this.updateStatus = status
              this.updatePending = coordinator.owns()
              if (coordinator.describe()) this.detailText = coordinator.describe()
            },
          })
          Object.defineProperty(this, 'updateCoordinator', { value: coordinator, configurable: true })
        }
        this.updateCoordinator.show()
        await this.updateCoordinator.initialize()
        if (this.updateStatus.stage === 'installed' && this.updateStatus.target === this.updateStatus.current) {
          this.updatePending = false
          this.updateResume = true
          if (this.updateStatus.reopen === true && this.diagVisible) this.launchBrowser()
        } else if (this.updatePending) this.detailText = this.updateCoordinator.describe() || '更新任务尚未完成，请核对结果后继续。'
      } finally { this.updateRefreshing = false }
    },
    reconcileUpdate() {
      if (this.updateCoordinator) this.updateCoordinator.reconcile(undefined, true, true)
    },
    continueUpdate() {
      if (!this.updatePending) return
      this.updateTransition = true
      $falcon.navTo('frame', { returnPage: 'browser', browserMode: 'last', recoverUpdate: true })
    },
    chooseDiagnostics(enable) {
      if (this.diagnostics(enable ? 'enable' : 'disable') !== true) this.consentStorageError = true
      this.diagInfo = this.consentStorageError
    },
    stopDiagnosticPoll() {
      if (this.diagTimer !== null) clearInterval(this.diagTimer)
      this.diagTimer = null
    },
    requestLogUpload() {
      if (this.manualBusy) return
      if (this.logEmpty) {
        this.manualMessage = '暂无可上传日志'
        return
      }
      if (this.diagUploadConfigured !== true) {
        this.manualMessage = '此安装包未配置上传凭据，无法上传日志'
        return
      }
      this.diagInfo = false
      this.uploadConfirm = true
    },
    confirmLogUpload() {
      if (!this.uploadConfirm || this.manualBusy) return
      this.uploadConfirm = false
      if (this.diagnostics('manualUpload', true) !== true) this.manualMessage = '无法创建上传任务，请重试；现有日志仍保留'
    },
    onNewOptions(options) {
      this.applyPageOptions(options || {}, true)
    },
    pageOptions() {
      return this.$page && this.$page.options ? this.$page.options : {}
    },
    applyPageOptions(options, resetTransient) {
      const pageOptions = options || {}
      const wasLaunching = this.busy || this.messageText === '正在进入浏览器'
      this.selectedMode = normalizeBrowserLaunchMode(pageOptions.browserMode || this.selectedMode)
      if (resetTransient || this.busy) {
        this.busy = false
        this.statusText = 'Ready'
        this.messageText = READY_MESSAGE
      }
      if (pageOptions.browserStatus) {
        this.detailText = `${pageOptions.browserStatus}`
      } else if (resetTransient && wasLaunching) {
        this.detailText = ''
      }
    },
    setMode(mode) {
      this.selectedMode = normalizeBrowserLaunchMode(mode)
      this.detailText = ''
    },
    readInitialUrl() {
      const page = this.$page || {}
      const app = typeof $falcon !== 'undefined' && $falcon.$app
      const candidates = [
        page.loadOptions,
        page.newOptions,
        page.options,
        app && app.launchOptions,
      ]
      for (let i = 0; i < candidates.length; i += 1) {
        const options = candidates[i] || {}
        const raw = options.url || options.href || options.u
        if (raw) {
          return normalizeLaunchUrl(raw)
        }
      }
      return 'about:blank'
    },
    launchBrowser() {
      if (this.$page && this.$page.traceLifecycle) this.$page.traceLifecycle('user_launch')
      if (this.busy || this.updatePending) return
      this.busy = true
      this.updateTransition = this.updateResume
      this.statusText = 'Starting'
      this.messageText = '正在进入浏览器'
      this.detailText = ''

      try {
        $falcon.navTo('frame', browserLaunchOptions(browserPlayer, {
          engine: this.pageOptions().engine === undefined ? 'chromium' : this.pageOptions().engine,
          url: this.readInitialUrl(),
          browserMode: this.selectedMode,
          resumeSession: this.updateResume,
        }, this.diagOwner))
      } catch (err) {
        this.diagnostics('end')
        const message = err && err.message ? err.message : `${err}`
        this.statusText = 'Error'
        this.messageText = '浏览器启动失败'
        this.detailText = message
        console.warn(`launch browser nav failed ${message}`)
        this.busy = false
      }
    },
  },
}
</script>

<style lang="less" scoped>
.launcher-page {
  width: 100vw;
  height: 100vh;
  background-color: #0c1014;
  color: #f5f7fa;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.launcher-shell {
  background-color: #0c1014;
  color: #f5f7fa;
  width: 100vw;
  height: 100vh;
}

.topbar {
  height: 38px;
  padding-left: 12px;
  padding-right: 12px;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  background-color: #151b22;
}

.title {
  font-size: 18px;
  color: #ffffff;
}

.status {
  font-size: 14px;
  color: #8fd0ff;
}

.content {
  flex: 1;
  padding-left: 10px;
  padding-right: 10px;
  padding-top: 8px;
}

.message {
  font-size: 18px;
  color: #ffffff;
}

.detail {
  margin-top: 8px;
  font-size: 15px;
  color: #ffb4a8;
}

.mode-block {
  margin-top: 8px;
}

.section-label {
  font-size: 13px;
  color: #9fb1c0;
}

.mode-row,
.button-row {
  flex-direction: row;
  align-items: center;
}

.mode-row {
  margin-top: 5px;
}

.mode-option {
  margin-right: 6px;
  width: 60px;
  height: 30px;
  line-height: 30px;
  text-align: center;
  border-radius: 6px;
  font-size: 14px;
  color: #d9e6f2;
  background-color: #26323d;
}

.mode-option-last {
  width: 88px;
}

.mode-option-active {
  color: #081018;
  background-color: #8fd0ff;
}

.primary-button {
  margin-top: 10px;
  margin-right: 8px;
  width: 112px;
  height: 36px;
  line-height: 36px;
  text-align: center;
  border-radius: 6px;
  font-size: 15px;
  color: #081018;
  background-color: #79d66b;
}
.diag-button { width: 88px; margin-top: 10px; }
.consent-panel {
  margin-top: 6px;
  margin-right: 8px;
  background-color: #151b22;
  padding: 10px;
}
.consent-purpose {
  color: #f5f7fa;
  font-size: 16px;
  margin-bottom: 3px;
}
.consent-button {
  width: 106px;
  height: 44px;
  line-height: 44px;
  margin-top: 5px;
  margin-right: 8px;
  border-radius: 6px;
  text-align: center;
  font-size: 16px;
  color: #f5f7fa;
  background-color: #26323d;
}
.consent-accept {
  color: #081018;
  background-color: #8fd0ff;
}
</style>
