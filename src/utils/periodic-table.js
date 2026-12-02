export const CELL_WIDTH = 66
export const CELL_HEIGHT = 78
export const TABLE_WIDTH = 18 * CELL_WIDTH + 28
export const TABLE_HEIGHT = 10 * CELL_HEIGHT + 30
export const MIN_ZOOM = 0.35
export const MAX_ZOOM = 3

const clamp = (value, min, max) => Math.max(min, Math.min(max, value))

export function touchPoints(event, ending = false) {
  const root = event || {}
  const detail = root.detail || {}
  const list = ending ? (root.changedTouches || detail.changedTouches || []) :
    (root.touches || detail.touches || root.changedTouches || detail.changedTouches || [])
  return Array.from(list).map((point, index) => ({
    id: point.identifier == null ? index : point.identifier,
    x: Number(point.pageX == null ? (point.clientX == null ? point.x : point.clientX) : point.pageX),
    y: Number(point.pageY == null ? (point.clientY == null ? point.y : point.clientY) : point.pageY),
  })).filter(point => Number.isFinite(point.x) && Number.isFinite(point.y))
    .sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0)
}

export class PeriodicViewport {
  constructor(width, height) {
    this.width = width
    this.height = height
    this.zoom = Math.max(0.7, Math.min(1, width / TABLE_WIDTH))
    this.x = 0
    this.y = 0
    this.resetGesture()
    this.constrain()
  }
  constrain() {
    this.x = clamp(this.x, Math.min(0, this.width - TABLE_WIDTH * this.zoom), 0)
    this.y = clamp(this.y, Math.min(0, this.height - TABLE_HEIGHT * this.zoom), 0)
  }
  resize(width, height) {
    this.width = width
    this.height = height
    this.resetGesture()
    this.constrain()
  }
  setZoom(value, at = { x: this.width / 2, y: this.height / 2 }) {
    if (!Number.isFinite(value)) return
    const next = clamp(value, MIN_ZOOM, MAX_ZOOM)
    this.x = at.x - (at.x - this.x) * next / this.zoom
    this.y = at.y - (at.y - this.y) * next / this.zoom
    this.zoom = next
    this.constrain()
  }
  fit() {
    this.zoom = Math.max(MIN_ZOOM, Math.min(1, this.width / TABLE_WIDTH))
    this.x = this.y = 0
    this.resetGesture()
    this.constrain()
  }
  resetGesture() {
    this.first = null
    this.pinch = null
    this.moved = false
    this.blockTap = false
    this.waitForRelease = false
  }
  begin(points, now) {
    if (this.waitForRelease) return
    if (!this.first && points.length) {
      this.first = { ...points[0], at: now, x0: this.x, y0: this.y }
      this.moved = this.blockTap = false
    }
    this.move(points)
  }
  move(points) {
    if (points.length > 2) { this.waitForRelease = this.blockTap = true; return }
    if (this.waitForRelease) return
    if (!this.first) return
    if (points.length >= 2) {
      this.blockTap = true
      const pair = points.slice(0, 2)
      const mid = { x: (pair[0].x + pair[1].x) / 2, y: (pair[0].y + pair[1].y) / 2 }
      const distance = Math.hypot(pair[0].x - pair[1].x, pair[0].y - pair[1].y)
      if (!this.pinch || this.pinch.ids !== pair.map(point => point.id).join(',')) {
        this.pinch = { ids: pair.map(point => point.id).join(','), distance: Math.max(1, distance),
          zoom: this.zoom, worldX: (mid.x - this.x) / this.zoom, worldY: (mid.y - this.y) / this.zoom }
      }
      this.zoom = clamp(this.pinch.zoom * distance / this.pinch.distance, MIN_ZOOM, MAX_ZOOM)
      this.x = mid.x - this.pinch.worldX * this.zoom
      this.y = mid.y - this.pinch.worldY * this.zoom
      this.constrain()
    } else if (points.length === 1 && !this.pinch && points[0].id === this.first.id) {
      const dx = points[0].x - this.first.x
      const dy = points[0].y - this.first.y
      if (Math.hypot(dx, dy) > 8) this.moved = true
      if (this.moved) {
        this.x = this.first.x0 + dx
        this.y = this.first.y0 + dy
        this.constrain()
      }
    }
  }
  end(points, remaining, now) {
    const first = this.first
    const point = points.find(value => first && value.id === first.id)
    const tap = first && point && !this.moved && !this.blockTap &&
      now >= first.at && now - first.at < 500 && Math.hypot(point.x - first.x, point.y - first.y) <= 8
    if (remaining > 0) { this.waitForRelease = this.blockTap = true; return null }
    const result = tap ? { x: (point.x - this.x) / this.zoom, y: (point.y - this.y) / this.zoom } : null
    this.resetGesture()
    return result
  }
}

export class PbEntry {
  constructor() { this.reset() }
  reset() { this.count = 0; this.last = -1; this.entered = false }
  tap(number, now) {
    if (this.entered) return false
    if (number !== 82) { this.reset(); return false }
    if (!Number.isFinite(now)) { this.reset(); return false }
    this.count = this.last >= 0 && now >= this.last && now - this.last <= 800 ? this.count + 1 : 1
    this.last = now
    if (this.count !== 5) return false
    this.entered = true
    return true
  }
}

export function resumeInstalledUpdate(status) {
  return !!status && typeof status.operation === 'string' &&
    /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(status.operation) &&
    status.reopen === true && typeof status.target === 'string' && status.target === status.current &&
    ['submitted', 'accepted', 'unknown', 'installed'].includes(status.stage)
}
