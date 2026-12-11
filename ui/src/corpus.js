// What the search can draw from: totals, then the sections.
import { element } from './element.js'
import { count, table, twoLines } from './table.js'

export const CATALOGS = {} // titles by name, from the API, so a new catalog needs no change here
export const TYPES = { markdown: 'Markdown', html: 'HTML', pdf: 'PDF' }

const body = document.getElementById('corpus-body')
let latest = 0 // ignore a slow response if the user has changed since

const sum = (parts, key) => parts.reduce((total, part) => total + part[key], 0)
const plural = (n, word) => `${count(n)} ${word}${n === 1 ? '' : 's'}`
// people-group -> People group
const sectionName = (section) => (section ? section[0].toUpperCase() + section.slice(1).replaceAll('-', ' ') : 'No section')

// Adds an option to the menu for each catalog. Catalogs aren't secret, so this needs no user.
export async function loadCatalogs(select) {
  const response = await fetch('/api/catalogs')
  if (!response.ok) throw new Error(`The catalog request failed (${response.status}).`)
  for (const { name, title } of await response.json()) {
    CATALOGS[name] = title
    select.append(element('option', { value: name }, title))
  }
}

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

  // One section can appear once per catalog and type, so each row names both.
  const sections = table({ 'aria-label': 'Documents by section' }, ['Section', 'Docs', 'Chunks'], 1,
    parts.map((p) => [twoLines(sectionName(p.section), `${CATALOGS[p.catalog] ?? p.catalog}, ${TYPES[p.doc_type] ?? p.doc_type}`), count(p.documents), count(p.chunks)]))
  body.replaceChildren(stats, element('p', { class: 'muted' }, note), element('h3', {}, 'By section'), sections)
}
