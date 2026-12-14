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
  <div ref="periodicRoot" class="periodic-page" :style="pageStyle">
    <div class="table-viewport" :style="viewportStyle" @touchstart="touchStart"
      @touchmove="touchMove" @touchend="touchEnd" @touchcancel="touchCancel">
      <div v-if="shown" class="table-world" :style="worldStyle">
        <image class="chart-image" :style="overviewStyle" :src="dark ? chart.darkOverview : chart.overview" resize="stretch"></image>
        <image v-for="tile in tiles" :key="tile.key" class="chart-image" :style="tile.style" :src="tile.src" resize="stretch"></image>
        <div v-if="selected" class="selected-cell" :style="selectionStyle"></div>
      </div>
    </div>
    <div v-if="shown && !selected && !legal" class="table-tools" :style="zoomStyle">
      <div class="zoom-tools" :style="surfaceStyle">
        <text class="zoom-button" :style="accentStyle" @click="changeZoom(-0.15)">−</text>
        <text class="zoom-value" :style="accentStyle" @click="fitTable">{{ zoomLabel }}</text>
        <text class="zoom-button" :style="accentStyle" @click="changeZoom(0.15)">+</text>
      </div>
      <text class="theme-button" :style="themeButtonStyle" @click="toggleTheme">{{ dark ? '浅色' : '深色' }}</text>
      <text class="theme-button" :style="themeButtonStyle" @click="openLegal">许可证</text>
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
    <div v-if="shown && legal" key="legal-reader" class="legal-reader" :style="legalStyle">
      <div class="legal-bar" :style="surfaceStyle">
        <text v-if="legal.count" class="legal-action" :style="accentStyle" @click="legalIndex">目录</text>
        <div v-if="legal.count > 1" class="legal-pager">
          <text class="legal-turn" :style="legal.page === 1 ? disabledStyle : accentStyle" @click="turnLegal(-1)">上一页</text>
          <text class="legal-progress" :style="mutedStyle">{{ legal.page }} / {{ legal.count }}</text>
          <text class="legal-turn" :style="legal.page === legal.count ? disabledStyle : accentStyle" @click="turnLegal(1)">下一页</text>
        </div>
        <text v-else class="legal-heading" :style="textStyle">版权与许可</text>
        <text class="legal-action" :style="accentStyle" @click="closeLegal">关闭</text>
      </div>
      <text v-if="legal.status" class="legal-title" :style="mutedStyle">{{ legal.status }}</text>
      <scroller v-else-if="legal.titles" key="directory" class="legal-scroll">
        <div v-for="(title, index) in legal.titles" :key="index" class="legal-row" :style="surfaceStyle" @click="readLegal(index, 1)">
          <text class="legal-name" :style="textStyle">{{ title }}</text>
          <text class="legal-arrow" :style="accentStyle">›</text>
        </div>
      </scroller>
      <scroller v-else :key="legal.index + ':' + legal.page" class="legal-scroll">
        <text class="legal-title" :style="accentStyle">{{ legal.title }}</text>
        <text class="legal-body" :style="textStyle">{{ legal.text }}</text>
      </scroller>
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
  props: { skipRecovery: Boolean },
  data() {
    return { glyphs, chart, dark: rememberedDark, selected: null, legal: null, width: 936, height: 280, shown: false,
      worldStyle: {}, overviewStyle: {}, tiles: [], zoomLabel: '', selectionStyle: {}, detailsStyle: {} }
  },
  computed: {
    viewportStyle() { return { width: this.width + 'px', height: this.height + 'px' } },
    zoomStyle() { return { left: Math.round((this.width - 244) / 2) + 'px' } },
    theme() { return themes[this.dark ? 'dark' : 'light'] },
    pageStyle() { return { backgroundColor: this.theme.background } },
    surfaceStyle() { return { backgroundColor: this.theme.surface, borderColor: this.theme.border } },
    accentStyle() { return { color: this.theme.accent } },
    textStyle() { return { color: this.theme.text } },
    mutedStyle() { return { color: this.theme.muted } },
    disabledStyle() { return { color: this.theme.muted, opacity: 0.5 } },
    legalStyle() { return { ...this.viewportStyle, ...this.pageStyle } },
    themeButtonStyle() { return { ...this.surfaceStyle, ...this.accentStyle } },
    detailsSurfaceStyle() { return { ...this.detailsStyle, ...this.surfaceStyle } },
    positionLabel() { return !this.selected ? '' : '第 ' + this.selected.period + ' 周期 · ' + (this.selected.group ?
      '第 ' + this.selected.group + ' 族' : this.selected.region === 'lanthanoids' ? '镧系' : '锕系') },
  },
  mounted() {
    for (const [name, value] of Object.entries({ entry: new PeriodicEntry(), model: new PeriodicViewport(this.width, this.height),
      painter: new PeriodicPresentation(chart.tiles), paintTimer: null, measureRequest: null, legalReader: null,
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
      if (!this.skipRecovery) this.recoverUpdate(this.epoch)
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
      this.closeLegal()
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
    tableActive() { return this.shown && !this.navigating && !this.legal },
    touchStart(event) {
      if (!this.tableActive()) return
      this.interacted = true
      const points = touchPoints(event)
      if (points.length > 1) this.entry.reset()
      this.model.begin(points, Date.now())
    },
    touchMove(event) {
      if (!this.tableActive()) return
      const changed = this.model.move(touchPoints(event))
      if (this.model.moved || this.model.blockTap) { this.entry.reset(); if (this.selected) this.selected = null }
      if (changed) this.queuePresent()
    },
    touchEnd(event) {
      if (!this.tableActive()) return
      const active = event.touches || (event.detail && event.detail.touches) || []
      const point = this.model.end(touchPoints(event, true), active.length, Date.now())
      if (!active.length && this.pendingSize) { const size = this.pendingSize; this.resize(size.width, size.height); this.flushPresent(); return }
      if (point) { const element = hitElement(point.x, point.y); if (element) this.select(element); else this.closeDetails() }
      this.flushPresent()
    },
    touchCancel() {
      if (!this.tableActive()) return
      this.model.resetGesture(); this.entry.reset()
      if (this.pendingSize) { const size = this.pendingSize; this.resize(size.width, size.height) }
      this.flushPresent()
    },
    select(element) {
      if (!this.tableActive()) return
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
    async openLegal() {
      if (!this.tableActive() || this.selected) return
      this.touchCancel()
      // Only this opening may finish loading, even after a close and immediate reopen.
      const pending = Object.freeze({ status: '正在读取许可信息' })
      this.legal = pending
      try {
        const reader = await import('../../utils/falcon-legal.js')
        if (this.legal !== pending) return
        this.legalReader = reader
        this.legalIndex()
      } catch (_) {
        if (this.legal === pending) this.legal = { status: '无法读取本地许可信息' }
      }
    },
    legalIndex() {
      if (this.legalReader) this.legal = { titles: this.legalReader.legalTitles }
    },
    readLegal(index, page) {
      if (!this.legalReader) return
      const detail = this.legalReader.legalPage(index, page)
      if (detail) this.legal = detail
    },
    turnLegal(delta) {
      if (this.legal && this.legal.count) this.readLegal(this.legal.index, this.legal.page + delta)
    },
    closeLegal() { this.legal = null; this.legalReader = null },
    changeZoom(delta) {
      if (!this.tableActive()) return
      this.interacted = true; this.entry.reset(); this.selected = null; this.model.setZoom(this.model.zoom + delta); this.flushPresent()
    },
    toggleTheme() {
      if (!this.tableActive() || this.selected) return
      this.dark = rememberedDark = !this.dark; this.entry.reset(); this.flushPresent()
    },
    fitTable() {
      if (!this.tableActive()) return
      this.interacted = true; this.entry.reset(); this.selected = null; this.model.fit(); this.flushPresent()
    },
  },
}
</script>

<style lang="less" scoped>
.periodic-page { width: 100vw; height: 100vh; background-color: #f7f9fb; overflow: hidden; }
.table-viewport { position: absolute; left: 0; top: 0; overflow: hidden; }
.table-world { position: absolute; }
.chart-image { position: absolute; left: 0; top: 0; }
.selected-cell { position: absolute; border-width: 2px; border-color: #186447; border-style: solid; border-radius: 3px; }
.table-tools { position: absolute; top: 8px; width: 244px; height: 34px; flex-direction: row; align-items: center; }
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
.legal-reader { position: absolute; left: 0; top: 0; }
.legal-bar { height: 42px; flex-direction: row; align-items: center; justify-content: space-between; border-bottom-width: 1px; }
.legal-heading { padding-left: 12px; font-size: 16px; font-weight: bold; }
.legal-action { width: 46px; height: 40px; line-height: 40px; font-size: 14px; text-align: center; }
.legal-pager { width: 156px; flex-direction: row; align-items: center; }
.legal-turn { width: 50px; height: 40px; line-height: 40px; font-size: 13px; text-align: center; }
.legal-progress { width: 56px; text-align: center; font-size: 12px; }
.legal-scroll { flex: 1; }
.legal-row { flex-direction: row; align-items: center; padding: 8px 12px; border-bottom-width: 1px; }
.legal-name { flex: 1; font-size: 15px; line-height: 24px; }
.legal-arrow { font-size: 20px; width: 20px; text-align: right; }
.legal-title { margin: 10px 12px 6px; font-size: 16px; line-height: 22px; font-weight: bold; }
.legal-body { margin: 0 12px 16px; font-size: 15px; line-height: 22px; }
</style>
