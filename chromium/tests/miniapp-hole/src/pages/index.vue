<template>
  <div class="probe">
    <hole class="output"></hole>
    <div v-if="markers" class="native-start"></div>
    <div v-if="markers" class="native-end"></div>
    <textarea v-if="keyboard.textareaVisible" ref="keyboardTextarea" class="keyboard-bridge"
      :value="keyboard.textareaValue" :focus="keyboard.textareaFocused" :maxlength="keyboard.textareaMaxlength"
      :inputType="keyboard.textareaInputType" :showCursor="true" :softInputEnable="true"
      @input="onInput" @textChanged="onInput" @confirm="onConfirm" @textEditFinished="onFinished"
      @focus="onFocus" @blur="onBlur"></textarea>
  </div>
</template>

<script>
import { begin, poll, end, setVisible, workdir } from 'pen_platform'
import { browserPlayer } from 'browser'
import { KeyboardBridge, createKeyboardBridgeState } from '../utils/keyboard-bridge'
import probeConfig from '../app.json'
export default {
  name: 'cooperative-hole-probe',
  data() {
    const keyboard = createKeyboardBridgeState()
    // Native objects and controller back-references are not template state.
    Object.defineProperty(keyboard, 'session', { value: null, writable: true, configurable: true, enumerable: false })
    return { auditTimer: null, markers: false, keyboard, browser: { leaving: false } }
  },
  mounted() {
    console.warn('pen hole probe mounted')
    this.markers = !!(this.$page && this.$page.options && this.$page.options.markers === '1')
    begin()
    setVisible(true)
    if (workdir()) {
      this._keyboardBridge = new KeyboardBridge(this, browserPlayer, () => workdir(), () => true)
      this._keyboardBridge.setup()
      const override = probeConfig.props && probeConfig.props.keyboard_backend
      if (override === 'textarea' || override === 'global') {
        this.keyboard.profileOverride = override
        this.keyboard.profileMode = override
        this.keyboard.profileSource = 'diagnostic_override'
        console.warn('pen diagnostic keyboard override=' + override)
      }
      this._keyboardBridge.startPolling()
    }
    this.auditTimer = setInterval(() => {
      const events = poll()
      if (events.length) console.warn('pen platform lifecycle ' + JSON.stringify(events))
    }, 200)
  },
  beforeDestroy() {
    if (this._keyboardBridge) this._keyboardBridge.teardown()
    this._keyboardBridge = null
    if (this.auditTimer) clearInterval(this.auditTimer)
    this.auditTimer = null
    end()
  },
  methods: {
    onShow() {
      setVisible(true)
      if (this._keyboardBridge) {
        this._keyboardBridge.onPageShow()
        this._keyboardBridge.startPolling()
      }
      console.warn('pen hole probe onShow')
    },
    onHide() {
      setVisible(false)
      if (this._keyboardBridge && !this._keyboardBridge.onPageHide()) this._keyboardBridge.stopPolling()
      console.warn('pen hole probe onHide')
    },
    onInput(value) { if (this._keyboardBridge) this._keyboardBridge.onTextareaInput(value) },
    onConfirm(value) { if (this._keyboardBridge) this._keyboardBridge.onTextareaConfirm(value) },
    onFinished(value) { if (this._keyboardBridge) this._keyboardBridge.onTextareaFinished(value) },
    onFocus() { if (this._keyboardBridge) this._keyboardBridge.onTextareaFocus() },
    onBlur() { if (this._keyboardBridge) this._keyboardBridge.onTextareaBlur() },
  },
}
</script>

<style scoped>
.probe { width: 100vw; height: 100vh; background-color: #000000; }
.output { width: 100vw; height: 100vh; }
.keyboard-bridge { position: absolute; left: 0; top: 0; width: 2px; height: 2px; opacity: 0.01; }
.native-start { position: absolute; left: 0; top: 0; width: 12px; height: 12px; background-color: #ff0000; }
.native-end { position: absolute; right: 0; bottom: 0; width: 12px; height: 12px; background-color: #0000ff; }
</style>
