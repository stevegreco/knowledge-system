import { element } from './element.js'

export const JOBS = { answer: 'Answer', embed: 'Embed', rerank: 'Rerank', rewrite: 'Rewrite' }
export const count = (n) => n.toLocaleString('en-US')
export const dollars = (n, digits) => `$${n.toFixed(digits)}`

// Taproot's Table has no web version yet, so this is a plain one. The first `labels` columns hold text, the rest numbers.
// `name` is the aria attribute that names it.
export function table(name, headers, labels, rows) {
  const node = element('table', name)
  const kind = (i) => (i < labels ? {} : { class: 'number' })
  const head = node.createTHead().insertRow()
  headers.forEach((text, i) => head.append(element('th', { scope: 'col', ...kind(i) }, text)))
  const body = node.createTBody()
  for (const cells of rows) {
    const row = body.insertRow()
    cells.forEach((content, i) => {
      const cell = element(i ? 'td' : 'th', { ...(i ? {} : { scope: 'row' }), ...kind(i) })
      cell.append(content)
      row.append(cell)
    })
  }
  // Focusable, so that a keyboard can scroll it sideways on a narrow screen.
  const scroller = element('div', { class: 'table-scroll', tabindex: 0, role: 'region', ...name })
  scroller.append(node)
  return scroller
}

// A cell with a name and a smaller line under it
export function twoLines(name, detail) {
  const node = element('div', { class: 'two-lines' })
  node.append(element('span', {}, name), element('span', { class: 'muted' }, detail))
  return node
}
