<template>
  <div ref="periodicRoot" class="periodic-page" :style="pageStyle">
    <div class="table-viewport" :style="viewportStyle" @touchstart="touchStart"
      @touchmove="touchMove" @touchend="touchEnd" @touchcancel="touchCancel">
      <div v-if="shown" class="table-world" :style="worldStyle">
        <image class="chart-image" :style="overviewStyle" :src="dark ? chart.darkOverview : chart.overview" resize="stretch"></image>
        <image v-for="tile in tiles" :key="tile.key" class="chart-image" :style="tile.style" :src="tile.src" resize="stretch"></image>
        <div v-if="selected" class="selected-cell" :style="selectionStyle"></div>
      </div>
    </div>
    <div v-if="shown && !selected" class="table-tools" :style="zoomStyle">
      <div class="zoom-tools" :style="surfaceStyle">
        <text class="zoom-button" :style="accentStyle" @click="changeZoom(-0.15)">−</text>
        <text class="zoom-value" :style="accentStyle" @click="fitTable">{{ zoomLabel }}</text>
        <text class="zoom-button" :style="accentStyle" @click="changeZoom(0.15)">+</text>
      </div>
      <text class="theme-button" :style="themeButtonStyle" @click="toggleTheme">{{ dark ? '浅色' : '深色' }}</text>
    </div>
    <div v-if="shown && selected" class="element-details" :style="detailsSurfaceStyle">
      <div class="selection-symbol" @click="tapSelection">
        <text class="selected-symbol" :style="accentStyle">{{ selected.symbol }}</text>
        <image class="selected-name" :src="dark ? chart.darkNames[selected.symbol] : glyphs[selected.symbol]" resize="contain"></image>
      </div>
      <div class="selection-data">
        <text class="selected-heading" :style="textStyle">{{ selected.name }} · {{ selected.number }}</text>
        <text class="selected-weight" :style="textStyle">{{ selected.standard ? 'Ar = ' + selected.standard : '无标准原子量' }}</text>
        <text class="selected-position" :style="mutedStyle">{{ positionLabel }}</text>
      </div>
      <text class="details-close" :style="accentStyle" @click="closeDetails">×</text>
    </div>
  </div>
</template>

<script>
import { browserPlayer } from 'browser'
import dataset from '../../data/periodic-elements.json'
import glyphs from '../../data/periodic-glyphs'
import chart from '../../data/periodic-chart'
import themes from '../../data/periodic-theme.json'
import { PeriodicViewport, PeriodicEntry, PeriodicPresentation, elementBounds, periodicHitIndex, touchPoints, resumeInstalledUpdate } from '../../utils/periodic-table'

const ELEMENTS = Object.freeze(dataset.elements.map(element => Object.freeze(element)))
const hitElement = periodicHitIndex(ELEMENTS)
let rememberedDark = false

export default {
  name: 'periodic-table',
  data() {
    return { glyphs, chart, dark: rememberedDark, selected: null, width: 936, height: 280, shown: false,
      worldStyle: {}, overviewStyle: {}, tiles: [], zoomLabel: '', selectionStyle: {}, detailsStyle: {} }
  },
  computed: {
    viewportStyle() { return { width: this.width + 'px', height: this.height + 'px' } },
    zoomStyle() { return { left: Math.round((this.width - 178) / 2) + 'px' } },
    theme() { return themes[this.dark ? 'dark' : 'light'] },
    pageStyle() { return { backgroundColor: this.theme.background } },
    surfaceStyle() { return { backgroundColor: this.theme.surface, borderColor: this.theme.border } },
    accentStyle() { return { color: this.theme.accent } },
    textStyle() { return { color: this.theme.text } },
    mutedStyle() { return { color: this.theme.muted } },
    themeButtonStyle() { return { ...this.surfaceStyle, ...this.accentStyle } },
    detailsSurfaceStyle() { return { ...this.detailsStyle, ...this.surfaceStyle } },
    positionLabel() { return !this.selected ? '' : '第 ' + this.selected.period + ' 周期 · ' + (this.selected.group ?
      '第 ' + this.selected.group + ' 族' : this.selected.region === 'lanthanoids' ? '镧系' : '锕系') },
  },
  mounted() {
    for (const [name, value] of Object.entries({ entry: new PeriodicEntry(), model: new PeriodicViewport(this.width, this.height),
      painter: new PeriodicPresentation(chart.tiles), paintTimer: null, measureRequest: null,
      epoch: 0, navigating: false, interacted: false, pendingSize: null, painted: null, selectionY: 0 })) {
      Object.defineProperty(this, name, { value, writable: true })
    }
    this.onShow()
  },
  beforeDestroy() { this.leave() },
  methods: {
    onShow() {
      if (!this.model) return
      this.shown = true; this.navigating = false; this.epoch += 1
      this.model.resetGesture(); this.pendingSize = null
      this.entry.reset()
      try {
        const raw = browserPlayer.getSystemDisplayConfig(), config = typeof raw === 'string' ? JSON.parse(raw) : raw
        if (config) this.resize(config.width, config.height)
      } catch (_) { /* Keep the last verified viewport when native configuration is unavailable. */ }
      this.present()
      if (this.$nextTick) { const epoch = this.epoch; this.$nextTick(() => this.measureViewport(epoch)) }
      this.recoverUpdate(this.epoch)
    },
    resize(width, height) {
      if (!Number.isFinite(width) || !Number.isFinite(height) || width < 64 || width > 4096 || height < 160 || height > 4096) return
      if (width === this.width && height === this.height) { this.pendingSize = null; return }
      if (this.model.first) { this.pendingSize = { width, height }; return }
      this.pendingSize = null
      this.width = width; this.height = height
      this.model.resize(width, height)
      if (!this.interacted) this.model.resetView()
      this.entry.reset()
      this.present()
    },
    async measureViewport(epoch) {
      if (!this.shown || epoch !== this.epoch) return
      const ticket = { timer: null, cancel: null }
      try {
        const dom = this.$page && this.$page.$dom
        if (!dom || !dom.getComponentRect) return
        if (this.measureRequest) this.measureRequest.cancel()
        this.measureRequest = ticket
        const result = await Promise.race([Promise.resolve(dom.getComponentRect(this.$refs.periodicRoot)),
          new Promise(resolve => { ticket.cancel = () => resolve(null); ticket.timer = setTimeout(ticket.cancel, 300) })])
        const size = result && (result.size || result)
        if (this.shown && epoch === this.epoch && this.measureRequest === ticket && size) this.resize(size.width, size.height)
      } catch (_) { /* Native configuration remains the geometry fallback. */ }
      finally { if (ticket.timer !== null) clearTimeout(ticket.timer); if (this.measureRequest === ticket) this.measureRequest = null }
    },
    onHide() { this.leave() },
    onUnload() { this.leave() },
    leave() {
      this.shown = false
      if (!this.model) return
      this.epoch += 1
      this.model.resetGesture()
      if (this.entry) this.entry.reset()
      if (this.paintTimer !== null) clearTimeout(this.paintTimer)
      this.paintTimer = null
      if (this.measureRequest) { this.measureRequest.cancel(); if (this.measureRequest.timer !== null) clearTimeout(this.measureRequest.timer) }
      this.measureRequest = null; this.pendingSize = null; this.tiles = []; this.painted = null
      if (this.painter) this.painter.reset()
    },
    async recoverUpdate(epoch) {
      try {
        if (typeof browserPlayer.updateInstall !== 'function') return
        const raw = await browserPlayer.updateInstall({ action: 'status' }), status = typeof raw === 'string' ? JSON.parse(raw) : raw
        if (this.shown && epoch === this.epoch && resumeInstalledUpdate(status)) this.openBrowser(true)
      } catch (_) { /* Missing updater support does not block the table. */ }
    },
    present() {
      const model = this.model, previous = this.painted
      if (previous && previous.x === model.x && previous.y === model.y && previous.zoom === model.zoom &&
          previous.width === model.width && previous.height === model.height && previous.selected === this.selected && previous.dark === this.dark) return
      const next = this.painter.present(model, this.dark)
      this.worldStyle = next.world
      if (!previous || previous.zoom !== model.zoom) { this.overviewStyle = next.overview; this.zoomLabel = Math.round(model.zoom * 100) + '%' }
      if (this.tiles !== next.tiles) this.tiles = next.tiles
      if (this.selected) {
        const box = elementBounds(this.selected), s = model.zoom, height = Math.min(84, Math.floor((this.height - 24) / 2)), width = Math.min(420, this.width - 16)
        this.selectionStyle = { left: box.x * s + 'px', top: box.y * s + 'px', width: box.width * s + 'px', height: box.height * s + 'px', borderColor: this.theme.accent }
        this.detailsStyle = { left: Math.round((this.width - width) / 2) + 'px', top: (this.selectionY < this.height / 2 ? this.height - height - 8 : 8) + 'px', width: width + 'px', height: height + 'px' }
      }
      this.painted = { x: model.x, y: model.y, zoom: model.zoom, width: model.width, height: model.height, selected: this.selected, dark: this.dark }
    },
    queuePresent() {
      if (this.paintTimer !== null || !this.shown) return
      const epoch = this.epoch
      this.paintTimer = setTimeout(() => { this.paintTimer = null; if (this.shown && epoch === this.epoch) this.present() }, 16)
    },
    flushPresent() {
      if (this.paintTimer !== null) clearTimeout(this.paintTimer)
      this.paintTimer = null
      this.present()
    },
    touchStart(event) {
      if (!this.shown || this.navigating) return
      this.interacted = true
      const points = touchPoints(event)
      if (points.length > 1) this.entry.reset()
      this.model.begin(points, Date.now())
    },
    touchMove(event) {
      if (!this.shown || this.navigating) return
      const changed = this.model.move(touchPoints(event))
      if (this.model.moved || this.model.blockTap) { this.entry.reset(); if (this.selected) this.selected = null }
      if (changed) this.queuePresent()
    },
    touchEnd(event) {
      if (!this.shown || this.navigating) return
      const active = event.touches || (event.detail && event.detail.touches) || []
      const point = this.model.end(touchPoints(event, true), active.length, Date.now())
      if (!active.length && this.pendingSize) { const size = this.pendingSize; this.resize(size.width, size.height); this.flushPresent(); return }
      if (point) { const element = hitElement(point.x, point.y); if (element) this.select(element); else this.closeDetails() }
      this.flushPresent()
    },
    touchCancel() {
      if (!this.shown || this.navigating) return
      this.model.resetGesture(); this.entry.reset()
      if (this.pendingSize) { const size = this.pendingSize; this.resize(size.width, size.height) }
      this.flushPresent()
    },
    select(element) {
      this.selected = element
      const box = elementBounds(element)
      this.selectionY = (box.y + box.height / 2) * this.model.zoom + this.model.y
      if (this.entry.tap(element.number, Date.now())) this.openBrowser(false)
      else this.present()
    },
    tapSelection() { if (this.selected) this.select(this.selected) },
    closeDetails() { this.selected = null; this.entry.reset(); this.present() },
    openBrowser(recoverUpdate) {
      if (!this.shown || this.navigating) return
      this.navigating = true
      const source = this.$page && this.$page.options ? this.$page.options : {}
      const options = { recoverUpdate: recoverUpdate === true }
      for (const key of ['url', 'href', 'u', 'browserMode', 'engine']) if (source[key] !== undefined) options[key] = source[key]
      try { $falcon.navTo('browser', options) }
      catch (_) { this.navigating = false; this.entry.reset() }
    },
    changeZoom(delta) { this.interacted = true; this.entry.reset(); this.selected = null; this.model.setZoom(this.model.zoom + delta); this.flushPresent() },
    toggleTheme() { if (!this.shown || this.selected || this.navigating) return; this.dark = rememberedDark = !this.dark; this.entry.reset(); this.flushPresent() },
    fitTable() { this.interacted = true; this.entry.reset(); this.selected = null; this.model.fit(); this.flushPresent() },
  },
}
</script>

<style lang="less" scoped>
.periodic-page { width: 100vw; height: 100vh; background-color: #f7f9fb; overflow: hidden; }
.table-viewport { position: absolute; left: 0; top: 0; overflow: hidden; }
.table-world { position: absolute; }
.chart-image { position: absolute; left: 0; top: 0; }
.selected-cell { position: absolute; border-width: 2px; border-color: #186447; border-style: solid; border-radius: 3px; }
.table-tools { position: absolute; top: 8px; width: 178px; height: 34px; flex-direction: row; align-items: center; }
.zoom-tools { width: 112px; height: 34px; flex-direction: row; align-items: center; background-color: #ffffff; border-width: 1px; border-color: #c5d0d5; border-radius: 6px; }
.theme-button { margin-left: 12px; width: 54px; height: 34px; border-width: 1px; border-radius: 6px; font-size: 12px; text-align: center; padding-top: 8px; }
.zoom-button { width: 34px; height: 32px; color: #234d42; font-size: 22px; text-align: center; padding-top: 2px; }
.zoom-value { width: 42px; height: 32px; font-size: 11px; color: #234d42; text-align: center; padding-top: 8px; }
.element-details { position: absolute; flex-direction: row; align-items: center; background-color: #ffffff; border-width: 1px; border-color: #b9c9cf; border-radius: 6px; }
.selection-symbol { width: 52px; height: 58px; align-items: center; justify-content: center; }
.selected-symbol { height: 32px; font-size: 27px; color: #186447; }
.selected-name { width: 19px; height: 19px; }
.selection-data { flex: 1; padding-left: 4px; }
.selected-heading { color: #263b45; font-size: 14px; height: 18px; }
.selected-weight { color: #16232a; font-size: 12px; height: 18px; }
.selected-position { color: #455d68; font-size: 11px; height: 16px; }
.details-close { width: 32px; height: 40px; color: #234d42; font-size: 24px; text-align: center; padding-top: 4px; }
</style>
