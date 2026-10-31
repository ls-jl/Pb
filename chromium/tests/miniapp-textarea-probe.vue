<template>
  <div class="page">
    <text class="title">Textarea keyboard probe</text>
    <textarea ref="field" class="field" :value="text" :autofocus="false"
      :showCursor="true" :softInputEnable="true" @input="input"
      @textChanged="input" @confirm="confirm" @textEditFinished="finished"
      @focus="focused" @blur="blurred"></textarea>
    <text class="button" @click="focusField">Focus component</text>
    <text class="control-button" @click="commitControl">Component confirm control</text>
  </div>
</template>
<script>
import config from '../../app.json'
import { normalizeKeyboardEvent, parseTextEditResult } from '../../utils/keyboard-event'

export default {
  data() { return { text: 'A\ud83d\ude00\u4e2dZ', visible: true, sequence: 0 } },
  mounted() { this.record('mounted') },
  methods: {
    record(phase, extra = {}) {
      const fixtures = {
        'A\ud83d\ude00\u4e2dZ': 'base',
        'A\ud83d\ude00q\u4e2dZ': 'middle_q',
        'A\ud83d\ude00quiet\u4e2dZ': 'middle_quiet',
        'A\ud83d\ude00quie\u4e2dZ': 'middle_quie',
        '': 'empty',
      }
      console.warn(`TEXTAREA_COMPONENT_PROBE ${JSON.stringify(Object.assign({
        tag: config.props.probe_tag, phase, visible: this.visible,
        sequence: this.sequence, fixture: Object.prototype.hasOwnProperty.call(fixtures, this.text)
          ? fixtures[this.text] : 'other',
      }, extra))}`)
    },
    focusField() {
      try {
        this.$refs.field.setCursorPosition(3)
        this.$refs.field.focus()
        this.record('focus_called')
      } catch (error) { this.record('focus_error') }
    },
    commitControl() {
      this.record('control_invoked')
      try { this.$refs.field.commitComplete() }
      catch (error) { this.record('control_error') }
    },
    input(value) {
      const result = normalizeKeyboardEvent(value)
      const changed = result.found && result.text !== this.text
      if (changed) {
        this.text = result.text
        this.sequence += 1
      }
      this.record('input', { found: result.found, changed, units: result.text.length })
    },
    confirm(value) {
      const result = normalizeKeyboardEvent(value)
      if (result.found) this.text = result.text
      this.record('confirm', { found: result.found, units: result.text.length })
    },
    finished(value) {
      const result = parseTextEditResult(value)
      this.record('finished', { terminal: result.terminal, confirmed: result.confirmed,
        found: result.found, units: result.text.length })
    },
    focused() { this.record('focus') },
    blurred() { this.record('blur') },
    onHide() { this.visible = false; this.record('hide') },
    onShow() { this.visible = true; this.record('show') },
  },
}
</script>
<style>
.page { width:100%; height:100%; background-color:#eef2f6; }
.title { position:absolute; left:24px; top:16px; font-size:22px; color:#202124; }
.field { position:absolute; left:24px; right:24px; top:72px; height:80px;
  color:#202124; background-color:#fff; font-size:24px; }
.button { position:absolute; left:24px; top:176px; width:240px; height:64px;
  line-height:64px; text-align:center; font-size:18px; color:#fff; background-color:#1979e8; }
.control-button { position:absolute; left:24px; top:264px; width:320px; height:64px;
  line-height:64px; text-align:center; font-size:18px; color:#fff; background-color:#1979e8; }
</style>
