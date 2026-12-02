<template>
  <div ref="periodicRoot" class="periodic-page">
    <div class="table-toolbar">
      <text class="table-title">{{ title }}</text>
      <div class="zoom-tools">
        <text class="zoom-button" @click="changeZoom(-0.15)">−</text>
        <text class="zoom-value" @click="fitTable">{{ zoomLabel }}</text>
        <text class="zoom-button" @click="changeZoom(0.15)">+</text>
      </div>
    </div>
    <div class="selection-band">
      <div class="selection-symbol" @click="tapSelection">
        <text class="selected-symbol">{{ selected.symbol }}</text>
        <image class="selected-name" :src="glyphs[selected.symbol]" resize="contain"></image>
      </div>
      <div class="selection-data">
        <text class="selected-heading">{{ selected.name }} · {{ selected.number }}</text>
        <text class="selected-weight">{{ selected.standard ? 'Ar = ' + selected.standard : '无标准原子量' }}</text>
        <text class="selected-position">{{ positionLabel }}</text>
      </div>
      <text v-if="width >= 500" class="data-edition">CIAAW
2024</text>
    </div>
    <div class="table-legend">
      <text class="legend legend-main">主族</text><text class="legend legend-transition">过渡区</text>
      <text class="legend legend-lanthanoids">镧系</text><text class="legend legend-actinoids">锕系</text>
    </div>
    <div class="table-viewport" :style="viewportStyle" @touchstart="touchStart"
      @touchmove="touchMove" @touchend="touchEnd" @touchcancel="touchCancel">
      <text v-for="label in labels" :key="label.key" class="table-axis" :style="label.style">{{ label.text }}</text>
      <div v-for="cell in cells" :key="cell.element.number" class="element-cell" :style="cell.style">
        <text class="element-number" :style="cell.numberStyle">{{ cell.element.number }}</text>
        <text class="element-symbol" :style="cell.symbolStyle">{{ cell.element.symbol }}</text>
        <image v-if="view.zoom >= 0.6" :style="cell.nameStyle" :src="glyphs[cell.element.symbol]" resize="contain"></image>
        <text v-if="view.zoom >= 0.85" class="element-weight" :style="cell.weightStyle">{{ cell.element.displayWeight }}</text>
      </div>
      <div v-for="series in seriesCells" :key="series.label" class="series-cell" :style="series.style">
        <text :style="series.textStyle">{{ series.range }}</text><text :style="series.textStyle">{{ series.label }}</text>
      </div>
    </div>
  </div>
</template>

<script>
import { browserPlayer } from 'browser'
import appMetadata from '../../../package.json'
import dataset from '../../data/periodic-elements.json'
import glyphs from '../../data/periodic-glyphs'
import { PeriodicViewport, PbEntry, touchPoints, resumeInstalledUpdate, CELL_WIDTH, CELL_HEIGHT } from '../../utils/periodic-table'

const COLORS = { main: '#e0eee5', 'transition-region': '#dfebf5', halogens: '#f6e1e3',
  noble: '#ece4f4', lanthanoids: '#dcefed', actinoids: '#f7e8d7' }
const ELEMENTS = Object.freeze(dataset.elements.map(element => Object.freeze(element)))
const box = element => ({ x: 28 + (element.column - 1) * CELL_WIDTH, y: 26 + (element.row - 1) * CELL_HEIGHT })

export default {
  name: 'periodic-table',
  data() {
    return { title: appMetadata.appName, glyphs, selected: ELEMENTS[81], width: 936, height: 280,
      view: { zoom: 0.75, x: 0, y: 0 }, shown: false, epoch: 0, navigating: false, paintTimer: null }
  },
  computed: {
    boardTop() { return 118 },
    boardHeight() { return Math.max(64, this.height - this.boardTop) },
    viewportStyle() { return { width: this.width + 'px', height: this.boardHeight + 'px' } },
    zoomLabel() { return Math.round(this.view.zoom * 100) + '%' },
    positionLabel() { return '第 ' + this.selected.period + ' 周期 · ' + (this.selected.group ?
      '第 ' + this.selected.group + ' 族' : this.selected.region === 'lanthanoids' ? '镧系' : '锕系') },
    cells() {
      const s = this.view.zoom
      return ELEMENTS.map(element => {
        const p = box(element), x = p.x * s + this.view.x, y = p.y * s + this.view.y
        return { element, x, y, style: { left: x + 'px', top: y + 'px', width: (CELL_WIDTH - 3) * s + 'px',
          height: (CELL_HEIGHT - 3) * s + 'px', backgroundColor: COLORS[element.region],
          borderColor: element.number === this.selected.number ? '#186447' : '#b9c9cf',
          borderWidth: element.number === this.selected.number ? '2px' : '1px' },
          numberStyle: this.textStyle(3, 2, Math.max(7, 11 * s), 15 * s),
          symbolStyle: this.textStyle(3, 16, Math.max(10, 25 * s), 30 * s),
          nameStyle: { position: 'absolute', left: 3 * s + 'px', top: 46 * s + 'px', width: 16 * s + 'px', height: 16 * s + 'px' },
          weightStyle: this.textStyle(3, 63, 11 * s, 13 * s) }
      }).filter(cell => cell.x + CELL_WIDTH * s >= 0 && cell.x <= this.width && cell.y + CELL_HEIGHT * s >= 0 && cell.y <= this.boardHeight)
    },
    labels() {
      const s = this.view.zoom, result = []
      for (let column = 1; column <= 18; column += 1) result.push({ key: 'g' + column, text: String(column),
        style: { left: (28 + (column - 1) * CELL_WIDTH) * s + this.view.x + 'px', top: this.view.y + 'px',
          width: CELL_WIDTH * s + 'px', height: 24 * s + 'px', fontSize: Math.max(8, 12 * s) + 'px' } })
      for (let row = 1; row <= 10; row += 1) if (row !== 8) result.push({ key: 'p' + row, text: row < 8 ? String(row) : row === 9 ? '镧' : '锕',
        style: { left: this.view.x + 'px', top: (26 + (row - 1) * CELL_HEIGHT + 22) * s + this.view.y + 'px',
          width: 25 * s + 'px', height: 24 * s + 'px', fontSize: Math.max(8, 12 * s) + 'px' } })
      return result
    },
    seriesCells() {
      const s = this.view.zoom
      return [{ row: 6, range: '57–71', label: '镧系' }, { row: 7, range: '89–103', label: '锕系' }].map(value => ({ ...value,
        style: { left: (28 + 2 * CELL_WIDTH) * s + this.view.x + 'px', top: (26 + (value.row - 1) * CELL_HEIGHT) * s + this.view.y + 'px',
          width: (CELL_WIDTH - 3) * s + 'px', height: (CELL_HEIGHT - 3) * s + 'px' },
        textStyle: { fontSize: Math.max(8, 11 * s) + 'px', color: '#344b56' } }))
    },
  },
  mounted() {
    Object.defineProperty(this, 'entry', { value: new PbEntry() })
    Object.defineProperty(this, 'model', { value: new PeriodicViewport(this.width, this.boardHeight), writable: true })
    this.onShow()
  },
  methods: {
    textStyle(left, top, size, height) { return { position: 'absolute', left: left * this.view.zoom + 'px', top: top * this.view.zoom + 'px', fontSize: size + 'px', height: height + 'px' } },
    onShow() {
      this.shown = true; this.navigating = false; this.epoch += 1
      if (!this.model) return
      this.entry.reset()
      try {
        const raw = browserPlayer.getSystemDisplayConfig(), config = typeof raw === 'string' ? JSON.parse(raw) : raw
        if (config && Number.isInteger(config.width) && Number.isInteger(config.height) &&
            config.width >= 64 && config.width <= 4096 && config.height >= 160 && config.height <= 4096) {
          this.width = config.width; this.height = config.height
        }
      } catch (_) { /* The table stays usable without a native display query. */ }
      this.model.resize(this.width, this.boardHeight)
      this.present()
      if (this.$nextTick) this.$nextTick(() => this.measureViewport(this.epoch))
      this.recoverUpdate(this.epoch)
    },
    async measureViewport(epoch) {
      try {
        const dom = this.$page && this.$page.$dom
        if (!dom || !dom.getComponentRect) return
        const result = await Promise.race([Promise.resolve(dom.getComponentRect(this.$refs.periodicRoot)),
          new Promise(resolve => setTimeout(() => resolve(null), 300))])
        const size = result && (result.size || result)
        if (!this.shown || epoch !== this.epoch || !size || !Number.isFinite(size.width) || !Number.isFinite(size.height) ||
            size.width < 64 || size.width > 4096 || size.height < 160 || size.height > 4096) return
        this.width = size.width; this.height = size.height
        this.model.resize(this.width, this.boardHeight)
        this.present()
      } catch (_) { /* Retain the configured Falcon geometry on measurement failure. */ }
    },
    onHide() { this.leave() },
    onUnload() { this.leave() },
    leave() {
      this.shown = false; this.epoch += 1
      if (this.model) this.model.resetGesture()
      if (this.entry) this.entry.reset()
      if (this.paintTimer !== null) clearTimeout(this.paintTimer)
      this.paintTimer = null
    },
    async recoverUpdate(epoch) {
      try {
        if (typeof browserPlayer.updateInstall !== 'function') return
        const raw = await browserPlayer.updateInstall({ action: 'status' }), status = typeof raw === 'string' ? JSON.parse(raw) : raw
        if (this.shown && epoch === this.epoch && resumeInstalledUpdate(status)) this.openBrowser(true)
      } catch (_) { /* Missing updater support does not block the table. */ }
    },
    present() { this.view = { zoom: this.model.zoom, x: this.model.x, y: this.model.y } },
    queuePresent() {
      if (this.paintTimer !== null || !this.shown) return
      const epoch = this.epoch
      this.paintTimer = setTimeout(() => { this.paintTimer = null; if (this.shown && epoch === this.epoch) this.present() }, 24)
    },
    localPoints(event, ending = false) { return touchPoints(event, ending).map(point => ({ ...point, y: point.y - this.boardTop })) },
    touchStart(event) { const points = this.localPoints(event); if (points.length > 1) this.entry.reset(); this.model.begin(points, Date.now()) },
    touchMove(event) {
      this.model.move(this.localPoints(event))
      if (this.model.moved || this.model.blockTap) this.entry.reset()
      this.queuePresent()
    },
    touchEnd(event) {
      const active = event.touches || (event.detail && event.detail.touches) || []
      const point = this.model.end(this.localPoints(event, true), active.length, Date.now())
      this.present()
      if (!point) return
      const element = ELEMENTS.find(value => { const p = box(value); return point.x >= p.x && point.x < p.x + CELL_WIDTH - 3 && point.y >= p.y && point.y < p.y + CELL_HEIGHT - 3 })
      if (element) this.select(element)
      else this.entry.reset()
    },
    touchCancel() { this.model.resetGesture(); this.entry.reset(); this.present() },
    select(element) { this.selected = element; if (this.entry.tap(element.number, Date.now())) this.openBrowser(false) },
    tapSelection() { this.select(this.selected) },
    openBrowser(recoverUpdate) {
      if (!this.shown || this.navigating) return
      this.navigating = true
      const source = this.$page && this.$page.options ? this.$page.options : {}
      const options = { recoverUpdate: recoverUpdate === true }
      for (const key of ['url', 'href', 'u', 'browserMode', 'engine']) if (source[key] !== undefined) options[key] = source[key]
      try { $falcon.navTo('browser', options) }
      catch (_) { this.navigating = false; this.entry.reset() }
    },
    changeZoom(delta) { this.entry.reset(); this.model.setZoom(this.model.zoom + delta); this.present() },
    fitTable() { this.entry.reset(); this.model.fit(); this.present() },
  },
}
</script>

<style lang="less" scoped>
.periodic-page { width: 100vw; height: 100vh; background-color: #f7f9fb; overflow: hidden; flex-direction: column; }
.table-toolbar { height: 36px; padding-left: 10px; padding-right: 8px; flex-direction: row; align-items: center; justify-content: space-between; }
.table-title { color: #16232a; font-size: 19px; }
.zoom-tools { flex-direction: row; align-items: center; height: 30px; }
.zoom-button { width: 28px; height: 28px; color: #234d42; font-size: 22px; text-align: center; }
.zoom-value { width: 43px; height: 26px; font-size: 12px; color: #334e59; text-align: center; padding-top: 5px; }
.selection-band { height: 64px; padding-left: 10px; padding-right: 10px; flex-direction: row; align-items: center; background-color: #ffffff; }
.selection-symbol { width: 52px; height: 58px; align-items: center; justify-content: center; }
.selected-symbol { height: 32px; font-size: 27px; color: #186447; }
.selected-name { width: 19px; height: 19px; }
.selection-data { flex: 1; padding-left: 8px; }
.selected-heading { color: #263b45; font-size: 14px; height: 18px; }
.selected-weight { color: #16232a; font-size: 12px; height: 18px; }
.selected-position { color: #455d68; font-size: 11px; height: 16px; }
.data-edition { font-size: 11px; color: #52636b; width: 50px; text-align: right; }
.table-legend { height: 18px; flex-direction: row; align-items: center; padding-left: 8px; }
.legend { font-size: 10px; padding-left: 5px; padding-right: 7px; color: #263b45; }
.legend-main { background-color: #e0eee5; }.legend-transition { background-color: #dfebf5; }
.legend-lanthanoids { background-color: #dcefed; }.legend-actinoids { background-color: #f7e8d7; }
.table-viewport { position: relative; overflow: hidden; }
.table-axis { position: absolute; color: #536673; text-align: center; }
.element-cell { position: absolute; border-style: solid; border-radius: 3px; overflow: hidden; }
.element-number { color: #3d515b; }.element-symbol { color: #16232a; }.element-weight { color: #344b56; }
.series-cell { position: absolute; background-color: #edf1f3; border-width: 1px; border-color: #c5d0d5; border-radius: 3px; align-items: center; justify-content: center; }
</style>
