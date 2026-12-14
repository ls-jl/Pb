// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
import layout from '../data/periodic-layout.json'

export const CELL_WIDTH = layout.cellWidth
export const CELL_HEIGHT = layout.cellHeight
export const TABLE_WIDTH = layout.columns * CELL_WIDTH + layout.left
export const TABLE_HEIGHT = layout.rows * CELL_HEIGHT + layout.top + layout.bottom
export const MIN_ZOOM = layout.minZoom
export const MAX_ZOOM = layout.maxZoom

export function elementBounds(element) {
  return { x: layout.left + (element.column - 1) * CELL_WIDTH,
    y: layout.top + (element.row - 1) * CELL_HEIGHT,
    width: CELL_WIDTH - layout.gap, height: CELL_HEIGHT - layout.gap }
}

export function periodicHitIndex(elements) {
  const cells = new Map(elements.map(element => [(element.row - 1) * layout.columns + element.column - 1, element]))
  return (x, y) => {
    const column = Math.floor((x - layout.left) / CELL_WIDTH), row = Math.floor((y - layout.top) / CELL_HEIGHT)
    if (column < 0 || column >= layout.columns || row < 0 || row >= layout.rows) return null
    if (x - layout.left - column * CELL_WIDTH >= CELL_WIDTH - layout.gap ||
        y - layout.top - row * CELL_HEIGHT >= CELL_HEIGHT - layout.gap) return null
    return cells.get(row * layout.columns + column) || null
  }
}

export class PeriodicPresentation {
  constructor(tiles) { this.catalog = tiles; this.reset() }
  reset() { this.key = ''; this.zoom = -1; this.tiles = Object.freeze([]) }
  present(view, dark = false) {
    const s = view.zoom, size = layout.tileSize
    const left = Math.max(0, Math.floor(-view.x / s / size))
    const top = Math.max(0, Math.floor(-view.y / s / size))
    const right = Math.min(Math.ceil(TABLE_WIDTH / size), Math.ceil((view.width - view.x) / s / size))
    const bottom = Math.min(Math.ceil(TABLE_HEIGHT / size), Math.ceil((view.height - view.y) / s / size))
    let visible = s > layout.detailThreshold ? this.catalog.filter(tile =>
      tile.column >= left && tile.column < right && tile.row >= top && tile.row < bottom) : []
    if (visible.reduce((bytes, tile) => bytes + tile.width * tile.height * 4 * layout.detailScale ** 2, 0) > layout.detailBudgetBytes) visible = []
    const key = (dark ? 'dark:' : 'light:') + visible.map(tile => tile.key).join(',')
    if (key !== this.key || s !== this.zoom) {
      this.tiles = Object.freeze(visible.map(tile => Object.freeze({ key: tile.key, src: dark ? tile.darkSrc : tile.src,
        style: Object.freeze({ left: tile.column * size * s + 'px', top: tile.row * size * s + 'px',
          width: tile.width * s + 'px', height: tile.height * s + 'px' }) })))
      this.key = key; this.zoom = s
    }
    return { tiles: this.tiles, world: { left: view.x + 'px', top: view.y + 'px',
      width: TABLE_WIDTH * s + 'px', height: TABLE_HEIGHT * s + 'px' },
    overview: { width: TABLE_WIDTH * s + 'px', height: TABLE_HEIGHT * s + 'px' } }
  }
}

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
    this.resetView()
  }
  resetView() {
    this.zoom = 1
    this.x = 0
    this.y = 0
    this.resetGesture()
    this.constrain()
  }
  constrain() {
    const bound = (value, viewport, content) => content <= viewport ? (viewport - content) / 2 : clamp(value, viewport - content, 0)
    this.x = bound(this.x, this.width, TABLE_WIDTH * this.zoom)
    this.y = bound(this.y, this.height, TABLE_HEIGHT * this.zoom)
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
    this.zoom = Math.max(MIN_ZOOM, Math.min(1, this.width / TABLE_WIDTH, this.height / TABLE_HEIGHT))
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
    if (points.length > 2) { this.waitForRelease = this.blockTap = true; return false }
    if (this.waitForRelease || !this.first) return false
    const previousX = this.x, previousY = this.y, previousZoom = this.zoom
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
    return this.x !== previousX || this.y !== previousY || this.zoom !== previousZoom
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

export class PeriodicEntry {
  constructor() { this.reset() }
  reset() { this.count = 0; this.last = -1; this.target = null; this.entered = false }
  tap(number, now) {
    if (this.entered) return false
    if (number !== 24 && number !== 82) { this.reset(); return false }
    if (!Number.isFinite(now)) { this.reset(); return false }
    this.count = this.target === number && this.last >= 0 && now >= this.last && now - this.last <= 800 ? this.count + 1 : 1
    this.target = number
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
