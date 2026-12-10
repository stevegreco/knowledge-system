// What the search can draw from: totals on top, with the sections behind a toggle.
import { element } from './element.js'
import { count, table } from './table.js'

export const TYPES = { markdown: 'Markdown', html: 'HTML', pdf: 'PDF' }

const body = document.getElementById('corpus-body')
let latest = 0 // ignore a slow response if the user has changed since

const sum = (parts, key) => parts.reduce((total, part) => total + part[key], 0)
const plural = (n, word) => `${count(n)} ${word}${n === 1 ? '' : 's'}`
// people-group -> People group
const sectionName = (section) => (section ? section[0].toUpperCase() + section.slice(1).replaceAll('-', ' ') : 'No section')

export async function loadCorpus(user) {
  const request = ++latest
  try {
    const response = await fetch('/api/corpus', { headers: { 'X-User': user, 'X-Caller': 'ui' } })
    if (!response.ok) throw new Error(`The corpus request failed (${response.status}).`)
    const corpus = await response.json()
    if (request === latest) show(corpus)
  } catch (error) {
    if (request !== latest) return
    body.replaceChildren(element('p', { class: 'muted' }, `${error.message} Check that the API and the database are running.`))
  }
}

function show({ total_documents, parts }) {
  const visible = sum(parts, 'documents')
  const hidden = total_documents - visible
  const stats = element('dl', { class: 'stats' })
  const stat = (label, value) => {
    const pair = element('div')
    pair.append(element('dt', { class: 'muted' }, label), element('dd', {}, value))
    stats.append(pair)
  }
  stat('Documents', count(visible))
  stat('Chunks', count(sum(parts, 'chunks')))
  for (const [type, name] of Object.entries(TYPES)) stat(`${name} documents`, count(sum(parts.filter((p) => p.doc_type === type), 'documents')))

  const note = hidden
    ? `This user can see ${count(visible)} of ${plural(total_documents, 'document')}. The other ${count(hidden)} are restricted.`
    : `This user can see all ${plural(total_documents, 'document')}.`

  const section = element('ds-accordion-section', { label: 'Documents by section' })
  section.toggleAttribute('expanded', Boolean(body.querySelector('ds-accordion-section[expanded]'))) // keep it open when the user changes
  section.append(table({ 'aria-label': 'Documents by section' }, ['Section', 'Type', 'Documents', 'Chunks'], 2,
    parts.map((p) => [sectionName(p.section), TYPES[p.doc_type] ?? p.doc_type, count(p.documents), count(p.chunks)])))
  const accordion = element('ds-accordion', { 'heading-level': 3 })
  accordion.append(section)
  body.replaceChildren(stats, element('p', { class: 'muted' }, note), accordion)
}
