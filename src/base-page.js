// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import appConfig from './app.json'

let pageTraceSequence = 0

export class BasePage extends $falcon.Page {
  traceLifecycle(event, forwarded = false) {
    if (typeof appConfig === 'undefined' || !appConfig.props || appConfig.props.browser_diagnostics !== true) return
    if (!this.lifecycleTraceId) this.lifecycleTraceId = ++pageTraceSequence
    const root = this.$root
    console.warn(`Pen page lifecycle page=${this.lifecycleName || 'unknown'} id=${this.lifecycleTraceId} event=${event} root=${root ? 1 : 0} uid=${root && Number.isInteger(root._uid) ? root._uid : -1} forwarded=${forwarded ? 1 : 0}`)
  }
  /**
   * 页面生命周期:首次启动
   * @param Object options 页面启动参数
   */
  onLoad(options) {
    super.onLoad(options)
    this.options = options
    this.traceLifecycle('load')
  }

  /**
   * 页面生命周期:页面重新进入
   * 其他应用或者系统通过$falcon.navTo()方法重新启动页面.可以通过这个回调拿到新启动的参数
   * @param Object options 重新启动参数
   */
  onNewOptions(options) {
    super.onNewOptions(options)
    this.options = options
    this.traceLifecycle('options')
    if (this.$root && this.$root.onNewOptions) {
      this.$root.onNewOptions(options)
      this.traceLifecycle('options_done', true)
    }
  }

  /**
   * 页面生命周期:页面进入前台
   */
  onShow() {
    this.traceLifecycle('show_before_super')
    super.onShow()
    this.traceLifecycle('show_after_super')

    //onshow以后组件才创建,可以调用组件的方法
    if (this.$root && this.$root.onShow) {
      this.$root.onShow()
      this.traceLifecycle('show_done', true)
    }
  }

  /**
   * 页面生命周期:页面进入后台
   */
  onHide() {
    this.traceLifecycle('hide_before_super')
    super.onHide()
    if (this.$root && this.$root.onHide) {
      this.$root.onHide()
      this.traceLifecycle('hide_done', true)
    }
  }

  /**
   * 页面生命周期:页面卸载
   */
  onUnload() {
    this.traceLifecycle('unload_before_super')
    super.onUnload()
    if (this.$root && this.$root.onUnload) {
      this.$root.onUnload()
      this.traceLifecycle('unload_done', true)
    }
  }

  beforeVueInstantiate(Vue) {
    this.traceLifecycle('before_vue')
    try {
      Vue.prototype.$workspace = globalThis.$workspace
      Vue.prototype.$appid = globalThis.$appid
    } catch (err) {
      console.log(err)
    }
  }
}
