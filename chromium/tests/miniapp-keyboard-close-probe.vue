<template>
  <div class="page">
    <text class="title">IME close probe</text>
    <text class="open" @click="open">Open owned keyboard</text>
    <textarea v-if="componentCursor" ref="cursorTextarea" class="cursor-field"
      :value="cursorText" :autofocus="false" :showCursor="true" :softInputEnable="false"
      @input="onComponentInput"></textarea>
  </div>
</template>
<script>
import globalModule from 'global'
import config from '../../app.json'
import { normalizeKeyboardEvent } from '../../utils/keyboard-event'

const CURSOR_TEXT = 'A\ud83d\ude00\u4e2dZ'

export default {
  data() { return { visible: true, componentCursor: !!config.props.probe_component_cursor,
    cursorText: CURSOR_TEXT } },
  mounted() {
    this.uuid = ''
    this.timers = []
    this.componentDisposed = false
    this.componentStarted = false
    this.componentInputs = 0
    this.cursorConfirmed = false
    this.manager = new globalModule.Global()
    this.finished = (uuid, payload) => {
      if (!this.uuid || uuid !== this.uuid) return
      if (config.props.probe_cursor_layout && !this.recordCursor(payload)) return
      this.record('natural_terminal')
      this.uuid = ''
      this.maybeComponentCursor()
    }
    this.manager.textEditFinished.on(this.finished)
    this.record('mounted')
  },
  beforeDestroy() {
    this.componentDisposed = true
    this.timers.forEach(timer => clearTimeout(timer))
    this.manager.textEditFinished.off(this.finished)
    if (this.uuid && config.props.probe_close_mode !== 'observe') this.manager.closeTextEdit(this.uuid)
    this.uuid = ''
  },
  methods: {
    onComponentInput() { this.componentInputs += 1 },
    maybeComponentCursor() {
      if (!this.componentCursor || !this.cursorConfirmed || !this.visible ||
          this.componentStarted || this.componentDisposed) return
      this.componentStarted = true
      this.later(() => this.runComponentCursor(), 0)
    },
    runComponentCursor() {
      let done = false
      let index = 0
      const alive = () => !done && !this.componentDisposed && this.visible && !this.uuid
      const record = (phase, ok, extra = {}) => console.warn(`IME_COMPONENT_CURSOR ${JSON.stringify(
        Object.assign({ t: config.props.probe_tag, p: phase, ok }, extra))}`)
      const fail = reason => { if (alive()) { record('failed', false, { s: index, reason }); done = true } }
      if (!alive()) return
      const field = this.$refs && this.$refs.cursorTextarea
      const required = ['getValue', 'getCursorPosition', 'setCursorPosition', 'focus', 'appendText', 'popBack']
      if (!field || required.some(name => typeof field[name] !== 'function')) { fail('method_unavailable'); return }
      const steps = [
        { text: CURSOR_TEXT, cursor: null },
        { action: () => field.setCursorPosition(3), text: CURSOR_TEXT, cursor: 3 },
        { action: () => field.focus(), text: CURSOR_TEXT, cursor: 3 },
        { action: () => field.appendText('q'), text: 'A\ud83d\ude00q\u4e2dZ', cursor: 4 },
        { action: () => field.popBack(), text: CURSOR_TEXT, cursor: 3 },
      ]
      const next = () => {
        if (!alive()) return
        if (index === steps.length) { record('done', true, { steps: index }); done = true; return }
        const step = steps[index]
        const owner = index
        const current = () => alive() && index === owner
        const before = this.componentInputs
        try { if (step.action) step.action() } catch (error) { fail('edit_call_failed'); return }
        this.later(() => {
          if (!current()) return
          try {
            field.getValue(payload => {
              if (!current()) return
              const value = normalizeKeyboardEvent(payload)
              if (!value.found || value.text !== step.text) { fail('value_mismatch'); return }
              try {
                field.getCursorPosition(raw => {
                  if (!current()) return
                  let cursor = raw
                  if (typeof cursor === 'string') { try { cursor = JSON.parse(cursor) } catch (error) {} }
                  if (!Number.isInteger(cursor) || cursor < 0 || cursor > value.text.length ||
                      (step.cursor != null && cursor !== step.cursor)) { fail('cursor_mismatch'); return }
                  record('step', true, { s: index, c: cursor, units: value.text.length,
                    inputs: this.componentInputs, events: this.componentInputs - before })
                  index += 1
                  next()
                })
              } catch (error) { fail('cursor_read_failed') }
            })
          } catch (error) { fail('value_read_failed') }
        }, 50)
      }
      this.later(() => fail('component_timeout'), 3000)
      next()
    },
    recordCursor(payload) {
      let value = null
      try { value = typeof payload === 'string' ? JSON.parse(payload) : payload } catch (error) {}
      const text = value && typeof value.text === 'string' && value.text.length <= 256 ? value.text : null
      const cursor = value && value.cursorIndex
      const result = {
        t: config.props.probe_tag,
        u: this.uuid,
        ok: !!value && value.editConfirmed === true,
        end: !!value && Object.prototype.hasOwnProperty.call(value, 'editConfirmed'),
        c: Number.isInteger(cursor) && cursor >= 0 && cursor <= 4096 ? cursor : null,
        type: typeof cursor,
        match: text === CURSOR_TEXT + 'q',
        units: text == null ? null : text.length,
        points: text == null ? null : Array.from(text).length,
      }
      console.warn(`IME_CURSOR_PROBE ${JSON.stringify(result)}`)
      if (result.ok && result.match) this.cursorConfirmed = true
      return result.end
    },
    record(phase) {
      const state = { t: config.props.probe_tag, p: phase, v: this.visible, u: this.uuid || '' }
      // Firmware truncates long console lines; keep observations independently
      // parseable instead of treating a clipped JSON record as a missing page.
      console.warn(`IME_CLOSE_PROBE ${JSON.stringify(state)}`)
      const meta = { t: config.props.probe_tag, p: phase }
      for (const name of ['currentAppId', 'getLastAppId']) {
        try { meta[name === 'currentAppId' ? 'c' : 'l'] = this.manager[name]() } catch (error) {}
      }
      meta.a = typeof this.manager.closeIMApp === 'function'
      console.warn(`IME_CLOSE_META ${JSON.stringify(meta)}`)
    },
    onShow() { this.visible = true; if (this.manager) this.record('show'); this.maybeComponentCursor() },
    onHide() { this.visible = false; this.record('hide') },
    later(callback, delay) { this.timers.push(setTimeout(callback, delay)) },
    open() {
      if (this.uuid) return
      const numeric = !!config.props.probe_numeric_layout
      const text = config.props.probe_cursor_layout ? CURSOR_TEXT : numeric ? '1234567890' : ''
      this.uuid = this.manager.startTextEdit(JSON.stringify({text, placeholder:'', autofocus:true,
        maxlength:numeric ? 11 : 32, showCursor:true, inputType:numeric ? 'Number' : 'EnUSPreferred', multiLinesEditVisible:false,
        confirmButtonDisabledOnTextEmpty:false, capsLockSwitchOn:false, enterButtonText:'Confirm'}))
      this.record('open')
      if(config.props.probe_close_mode==='observe') return
      const owner = this.uuid
      this.later(() => {
        if (!owner || this.uuid !== owner) return
        this.manager.closeTextEdit(config.props.probe_close_mode === 'quoted' ? JSON.stringify(owner) : owner)
        this.record('uuid_close')
      }, 2000)
      this.later(() => {
        if (!owner || this.uuid !== owner || this.visible) return
        if (config.props.probe_close_mode === 'app' && this.manager.closeIMApp) {
          this.manager.closeIMApp()
          this.record('app_close')
        }
      }, 3000)
      this.later(() => this.record('settled'), 5000)
    },
  },
}
</script>
<style>
.page { width:100%; height:100%; background-color:#eef2f6; }
.title { position:absolute; left:24px; top:16px; font-size:22px; color:#202124; }
.open { position:absolute; left:100px; top:80px; width:240px; height:80px; line-height:80px;
  text-align:center; font-size:18px; color:#ffffff; background-color:#1979e8; border-radius:6px; }
.cursor-field { position:absolute; left:400px; top:80px; width:400px; height:80px;
  color:#202124; background-color:#ffffff; font-size:24px; }
</style>
