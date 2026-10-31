<template>
  <div class="page"><textarea-probe ref="probe"></textarea-probe></div>
</template>
<script>
import * as framework from 'frameworkProbe'
import config from '../../app.json'
import textareaProbe from './textarea-probe.vue'

const roles = {
  '_ZTVN6falcon13FalconVWindowE': 'page',
  '_ZTVN6JQuick14FloatingWindowE': 'floating',
  '_ZTVN6falcon12SettingPanelE': 'control-center',
  '_ZTVN2im13FalconIMPanelE': 'keyboard',
}

export default {
  components: { textareaProbe },
  mounted() {
    this.fingerprint = ''
    this.probeTimer = setInterval(() => {
      try {
        const value = JSON.parse(framework.poll())
        const normalized = Object.assign({}, value)
        delete normalized.sequence
        delete normalized.observed_us
        const fingerprint = JSON.stringify(normalized)
        if (fingerprint === this.fingerprint) return
        this.fingerprint = fingerprint
        const header = { r: value.ready, u: value.ui_tid, us: value.observed_us,
          h: value.ime_height, f: value.focus ? roles[value.focus] || 'unknown' : undefined,
          s: value.sequence, n: (value.windows || []).length }
        console.warn(`FRAMEWORK_UI_PROBE ${JSON.stringify({ v: 1, t: config.props.probe_tag, h: header })}`)
        ;(value.windows || []).forEach((window, index) => {
          const row = { k: roles[window.type] || 'unknown', x: window.left, y: window.top,
            l: window.layer, f: window.flags, w: window.width, h: window.height }
          console.warn(`FRAMEWORK_UI_PROBE ${JSON.stringify({ v: 1, t: config.props.probe_tag,
            s: value.sequence, i: index, w: row })}`)
        })
        if (value.views) {
          const base = { v: 1, t: config.props.probe_tag, s: value.sequence }
          console.warn(`FRAMEWORK_VIEW_PROBE ${JSON.stringify(Object.assign({}, base,
            { ok: value.tree_supported, done: value.tree_complete, n: value.views.length }))}`)
          value.views.forEach(node => {
            const row = Object.assign({}, base, { i: node.index })
            console.warn(`FRAMEWORK_VIEW_PROBE ${JSON.stringify(Object.assign({}, row,
              { g: [node.window, node.parent, node.depth, node.left, node.top, node.width, node.height] }))}`)
            console.warn(`FRAMEWORK_VIEW_PROBE ${JSON.stringify(Object.assign({}, row,
              { a: [node.color, node.alpha, node.visible, node.clickable, node.longClickable, node.background] }))}`)
            console.warn(`FRAMEWORK_VIEW_PROBE ${JSON.stringify(Object.assign({}, row,
              { k: node.type.length > 80 ? 'type_too_long' : node.type }))}`)
          })
        }
      } catch (error) {
        console.warn('FRAMEWORK_UI_PROBE read_failed')
      }
    }, 250)
  },
  beforeDestroy() {
    clearInterval(this.probeTimer)
    framework.stop()
  },
  methods: {
    onShow() {
      const probe = this.$refs && this.$refs.probe
      if (probe && probe.onShow) probe.onShow()
    },
    onHide() {
      const probe = this.$refs && this.$refs.probe
      if (probe && probe.onHide) probe.onHide()
    },
  },
}
</script>
<style>
.page { width:100%; height:100%; }
</style>
