<template>
  <div class="launcher-page">
    <div class="launcher-shell">
      <div class="topbar">
        <text class="title">{{ titleText }}</text>
        <text class="status">{{ statusText }}</text>
      </div>

      <div class="content">
        <text class="message">{{ messageText }}</text>
        <text v-if="detailText" class="detail">{{ detailText }}</text>
        <text v-if="diagAuto" class="detail">内测诊断：点击启动后上报 GPU、音频接口和少量触摸计数，帮助开发者定位问题。可在“启动诊断”中关闭。</text>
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

        <div class="button-row">
          <text class="primary-button" @click="launchBrowser()">{{ busy ? '启动中' : '启动浏览器' }}</text>
          <text class="mode-option diag-button" @click="diagInfo = !diagInfo">启动诊断</text>
          <text v-if="feedback" class="section-label">{{ feedback }}</text>
        </div>
        <div v-if="diagInfo" class="consent-panel">
          <text class="consent-purpose">启动诊断有助于开发者定位黑屏、无声或触摸无响应等故障。</text>
          <text class="section-label">{{ diagAuto ? '启动后采集 GPU、音频接口和触摸汇总。自动 GPU 因固件不匹配退到 CPU 时，出屏后还会只读检查 boot 分区并上报固件摘要，不上传分区内容。麦克风只查接口，不录音。' : '同意后，打开应用即发送设备配置，点击启动后 60 秒内分段发送启动阶段和触摸计数。' }}可在启动前关闭。不含设备唯一标识、输入内容、坐标、网址或音视频内容。服务器可见来源 IP，已发送的报告无法撤回。</text>
          <div class="button-row">
            <text v-if="diagConsent !== 'on' && diagUploadConfigured !== false" class="consent-button consent-accept" @click="chooseDiagnostics(true)">{{ diagAuto ? '开启诊断' : '同意上报' }}</text>
            <text class="consent-button" @click="chooseDiagnostics(false)">{{ diagAuto || diagConsent === 'on' ? '关闭并清空' : '不同意' }}</text>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { normalizeLaunchUrl } from '../../utils/navigation'
import { normalizeBrowserLaunchMode } from '../../utils/display-resolver'
import { browserPlayer } from 'browser'

const DEFAULT_BROWSER_MODE = 'last'
const READY_MESSAGE = '准备启动 Chromium'
let launchSequence = 0

export default {
  name: 'index',
  data() {
    return {
      busy: false,
      titleText: 'Chromium',
      statusText: 'Ready',
      messageText: READY_MESSAGE,
      detailText: '',
      selectedMode: DEFAULT_BROWSER_MODE,
      diagConsent: 'unset',
      diagAuto: false,
      diagUploadConfigured: null,
      diagInfo: false,
      feedback: '',
      diagOwner: '',
    }
  },
  mounted() {
    if (this.$page && this.$page.traceLifecycle) this.$page.traceLifecycle('root_mounted')
    this.applyPageOptions(this.pageOptions(), true)
    this.diagnostics('open')
  },
  methods: {
    onShow() {
      this.applyPageOptions(this.pageOptions(), true)
      this.diagnostics('open')
    },
    onHide() {
      if (!this.busy) this.diagnostics('end')
    },
    onUnload() {
      if (!this.busy) this.diagnostics('end')
    },
    diagnostics(operation) {
      try {
        if (typeof browserPlayer === 'undefined' || !browserPlayer.launchDiagnostics) return
        const raw = browserPlayer.launchDiagnostics({ operation, owner: this.diagOwner })
        if (!raw) return
        const result = JSON.parse(raw)
        this.diagConsent = result.consent
        this.diagAuto = result.startupPolicy === 'beta-auto'
        this.diagUploadConfigured = result.uploadConfigured === true
        this.diagOwner = result.owner || ''
        if (operation === 'open' && result.consent === 'unset' && !this.diagAuto) this.diagInfo = true
        const match = /^([0-9a-f]{8}):([0-6]):([0-6]):([0-9]{1,2}):(active|storage|unconfigured)$/.exec(result.status)
        const confirmed = match ? Number(match[4]).toString(2).replace(/0/g, '').length : 0
        this.feedback = result.cleanupPending ? '诊断已关闭，待传报告尚未清理，重新打开后会重试' :
          match ? '反馈码 ' + match[1] + ' · 已生成 ' + match[2] + ' / 已入队 ' + match[3] +
            ' · 已确认 ' + confirmed + ' 段' +
            (match[5] === 'storage' ? ' · 保存失败' : match[5] === 'unconfigured' ? ' · 未配置上传' : '') : ''
      } catch (_) { /* Diagnostics must never prevent navigation. */ }
    },
    chooseDiagnostics(enable) {
      this.diagnostics(enable ? 'enable' : 'disable')
      this.diagInfo = false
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
      if (this.busy) return
      this.busy = true
      this.diagnostics('start')
      this.statusText = 'Starting'
      this.messageText = '正在进入浏览器'
      this.detailText = ''

      try {
        $falcon.navTo('frame', {
          engine: this.pageOptions().engine === undefined ? 'chromium' : this.pageOptions().engine,
          url: this.readInitialUrl(),
          browserMode: this.selectedMode,
          observeLaunch: this.diagOwner,
          returnPage: 'index',
          launchIntent: `launch-${Date.now()}-${++launchSequence}`,
        })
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
