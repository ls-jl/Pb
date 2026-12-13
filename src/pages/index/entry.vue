<template>
  <div class="entry-page">
    <scroller v-if="noticePending" class="risk-page">
      <text class="risk-title">首次使用 Pb 浏览器</text>
      <text v-if="noSandbox" class="risk-warning">此版本未启用 Chromium 沙箱。恶意网页可能读取本机数据或影响设备。请勿浏览不可信网站、登录敏感账号或输入支付信息。</text>
      <text v-if="maliOnly" class="risk-body">本安装包包含专有图形驱动，仅适用于采用 Arm 授权 Mali GPU 的设备。切换到 CPU 渲染不改变适用范围。</text>
      <text class="risk-action" @click="acknowledgeNotice">我已了解</text>
    </scroller>
    <periodic-table v-if="showTable"></periodic-table>
  </div>
</template>

<script>
import { browserPlayer } from 'browser'
import PeriodicTable from './index.vue'
import { BrowserEntry } from '../../utils/browser-entry'
import appConfig from '../../app.json'

export default {
  name: 'entry',
  components: { PeriodicTable },
  data() {
    const props = appConfig.props || {}
    return {
      showTable: false, noticePending: false, entryVisible: false,
      noSandbox: props.development_no_sandbox === true,
      maliOnly: props.browser_distribution_target === 'mali-only',
    }
  },
  mounted() { this.onShow() },
  beforeDestroy() { this.closeEntry() },
  methods: {
    onShow() {
      if (this.entryVisible) return
      this.entryVisible = true
      if ((this.noSandbox || this.maliOnly) && !this.noticeAcknowledged(false)) {
        this.noticePending = true
        return
      }
      this.beginEntry()
    },
    noticeAcknowledged(confirmed) {
      try {
        return browserPlayer.launchDiagnostics({
          operation: 'startupNotice', confirmed,
          noSandbox: this.noSandbox, maliOnly: this.maliOnly,
        }) === true
      } catch (_) { return false }
    },
    acknowledgeNotice() {
      if (!this.entryVisible || !this.noticePending) return
      this.noticePending = false
      // If storage is unavailable, show the notice again on the next entry.
      this.noticeAcknowledged(true)
      this.beginEntry()
    },
    beginEntry() {
      if (!Object.prototype.hasOwnProperty.call(this, 'entry')) {
        Object.defineProperty(this, 'entry', { value: null, writable: true, configurable: true })
      }
      this.entry = new BrowserEntry({
        native: browserPlayer,
        table: () => { this.showTable = true },
        navigate: (page, options) => $falcon.navTo(page, options),
        options: () => this.$page && this.$page.options || {},
      })
      this.entry.show()
    },
    closeEntry() {
      this.entryVisible = false
      this.noticePending = false
      if (this.entry) this.entry.hide()
      this.entry = null
      this.showTable = false
    },
    onHide() { this.closeEntry() },
    onUnload() { this.closeEntry() },
  },
}
</script>

<style scoped>
.entry-page { width: 100vw; height: 100vh; background-color: #f7f9fb; overflow: hidden; }
.risk-page { width: 100vw; height: 100vh; padding: 16px; background-color: #0c1014; }
.risk-title { font-size: 18px; color: #ffffff; }
.risk-warning { font-size: 15px; color: #ffc39d; margin-top: 8px; }
.risk-body { font-size: 15px; color: #d8e2ed; margin-top: 8px; }
.risk-action { width: 120px; height: 44px; line-height: 44px; margin-top: 12px; margin-bottom: 20px; border-radius: 6px; text-align: center; color: #081018; background-color: #8fd0ff; font-size: 16px; }
</style>
