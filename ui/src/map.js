// The 2D map: every chunk as a faint dot, with the question and its results on top.

const canvas = document.getElementById('map')
const tooltip = document.getElementById('tooltip')
const note = document.getElementById('map-note')

let chunks = null // { chunk_ids, labels, points }
let indexOf = new Map() // chunk id -> position in those arrays
let reach = 1 // the furthest any chunk is from the center, plus a margin
let current = { position: null, hits: [], missed: [] }
let latest = 0
let focused = null // chunk id of the card being pointed at

const token = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim()

export async function loadMap(user) {
  const request = ++latest
  chunks = null
  current = { position: null, hits: [], missed: [] }
  tooltip.hidden = true
  canvas.width = canvas.width // clears it
  const response = await fetch('/api/map', { headers: { 'X-User': user, 'X-Caller': 'ui' } })
  if (!response.ok) throw new Error(`The map request failed (${response.status}).`)
  const loaded = await response.json()
  if (request !== latest) return // the user changed again while this was loading
  chunks = loaded
  indexOf = new Map(chunks.chunk_ids.map((id, i) => [id, i]))
  reach = 1.05 * Math.max(...chunks.points.map(([x, y]) => Math.max(Math.abs(x), Math.abs(y))))
  const kept = Math.round(chunks.variance_kept * 100)
  note.textContent =
    `${chunks.points.length.toLocaleString()} chunks, flattened to 2 dimensions. ` +
    `The map keeps only ${kept}% of the variation, so results can look far apart here and still be true neighbors.`
  draw()
}

export function showOnMap(result) {
  current = result
  draw()
}

export function focusOnMap(chunkId) {
  focused = chunkId
  draw()
}

// Data coordinates to canvas pixels, with the same scale on both axes.
function toPixels([x, y]) {
  const half = canvas.clientWidth / 2
  return [(x / reach + 1) * half, (1 - y / reach) * half]
}

function draw() {
  if (!chunks) return
  const size = canvas.clientWidth
  const ratio = window.devicePixelRatio || 1
  canvas.width = canvas.height = size * ratio
  const ctx = canvas.getContext('2d')
  ctx.scale(ratio, ratio)

  const surface = token('--ds-semantic-color-background-surface')
  ctx.fillStyle = token('--ds-semantic-color-border-strong')
  ctx.globalAlpha = 0.35
  for (const point of chunks.points) {
    const [x, y] = toPixels(point)
    ctx.fillRect(x - 1, y - 1, 2, 2)
  }
  ctx.globalAlpha = 1

  const dot = (id, radius, fill, stroke) => {
    if (!indexOf.has(id)) return
    const [x, y] = toPixels(chunks.points[indexOf.get(id)])
    ctx.beginPath()
    ctx.arc(x, y, radius, 0, 2 * Math.PI)
    ctx.fillStyle = fill
    ctx.fill()
    ctx.lineWidth = 2
    ctx.strokeStyle = stroke
    ctx.stroke()
  }
  for (const hit of current.missed) dot(hit.chunk_id, 5, surface, token('--ds-semantic-color-foreground-status-danger-default'))
  for (const hit of current.hits) dot(hit.chunk_id, 6, token('--ds-semantic-color-background-action-primary-default'), surface)
  if (focused) dot(focused, 9, token('--ds-semantic-color-background-action-primary-default'), token('--ds-semantic-color-foreground-default'))

  if (current.position) {
    const [x, y] = toPixels(current.position)
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(Math.PI / 4)
    ctx.fillStyle = token('--ds-semantic-color-foreground-default')
    ctx.strokeStyle = surface
    ctx.lineWidth = 2
    ctx.fillRect(-6, -6, 12, 12)
    ctx.strokeRect(-7, -7, 14, 14)
    ctx.restore()
  }
}

// What is under the pointer? Marked points win over the faint ones behind them.
function labelAt(x, y) {
  const near = (point, reach) => {
    const [px, py] = toPixels(point)
    return Math.hypot(px - x, py - y) <= reach
  }
  if (current.position && near(current.position, 12)) return 'Your question'
  const marked = (hits, name) => {
    const i = hits.findIndex((h) => indexOf.has(h.chunk_id) && near(chunks.points[indexOf.get(h.chunk_id)], 12))
    return i < 0 ? null : `${name(i)}: ${hits[i].section_path}`
  }
  const label = marked(current.hits, (i) => `Result ${i + 1}`) ?? marked(current.missed, () => 'Missed by HNSW')
  if (label) return label
  const i = chunks.points.findIndex((point) => near(point, 4))
  return i < 0 ? null : chunks.labels[i]
}

canvas.addEventListener('pointermove', (event) => {
  if (!chunks) return
  const label = labelAt(event.offsetX, event.offsetY)
  tooltip.hidden = !label
  if (!label) return
  tooltip.textContent = label
  const left = Math.min(event.offsetX + 14, canvas.clientWidth - tooltip.offsetWidth - 4)
  tooltip.style.left = `${Math.max(4, left)}px`
  tooltip.style.top = `${event.offsetY + 14}px`
})
window.addEventListener('themechange', draw)

canvas.addEventListener('pointerleave', () => (tooltip.hidden = true))

new ResizeObserver(draw).observe(canvas)
