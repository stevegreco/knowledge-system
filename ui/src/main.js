import '@taproot-ds/tokens/css'
import '@taproot-ds/tokens/base'
import '@taproot-ds/web-components'
import './style.css'
import { loadCorpus, TYPES } from './corpus.js'
import { element } from './element.js'
import { count, dollars, JOBS, table } from './table.js'
import { focusOnMap, loadMap, showOnMap } from './map.js'

const form = document.getElementById('search')
const status = document.getElementById('status')
const notice = document.getElementById('notice')
const results = document.getElementById('results')
const answerSection = document.getElementById('answer')
const answerBody = document.getElementById('answer-body')
const costCard = document.getElementById('cost')
const field = (name) => form.querySelector(`[name="${name}"]`)

const TITLE_LENGTH = 36 // characters of a document title that fit in a badge on a phone

let latest = 0 // ignore a slow response if a newer search has started

const settings = () => ({
  question: field('question').value,
  k: Number(field('k').value),
  mode: field('mode').value,
  metric: field('metric').value,
  method: field('method').value,
  ef_search: Number(field('ef_search').value),
})

const user = () => field('user').value

async function post(path, body) {
  const response = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-User': user(), 'X-Caller': 'ui' },
    body: JSON.stringify(body),
  })
  if (response.ok) return response.json()
  const { detail } = await response.json().catch(() => ({}))
  throw new Error(typeof detail === 'string' ? detail : `The request failed (${response.status}).`)
}

async function runSearch(body = settings()) {
  const request = ++latest
  answerSection.hidden = true // it belonged to the previous results
  costCard.replaceChildren()
  status.textContent = 'Searching…'
  try {
    const result = await post('/api/search', body)
    if (request !== latest) return
    show(result, body)
    showCost(result.calls)
  } catch (error) {
    if (request !== latest) return
    status.textContent = ''
    results.replaceChildren()
    showNotice('danger', 'Search is unavailable', `${error.message} Check that the API and the database are running.`)
  }
}

// One request does both, so the chunks on screen are the ones Claude read: rewording and
// reranking can come out differently if the search runs twice.
async function runAnswer() {
  const body = settings()
  const request = ++latest
  answerSection.hidden = false
  costCard.replaceChildren()
  answerBody.replaceChildren(element('ds-spinner', { label: 'Claude is searching and reading' }))
  status.textContent = 'Searching…'
  try {
    const result = await post('/api/query', body)
    if (request !== latest) return
    show(result.search, body)
    showAnswer(result)
    showCost(result.calls)
  } catch (error) {
    if (request !== latest) return
    status.textContent = ''
    results.replaceChildren()
    notice.replaceChildren()
    answerBody.replaceChildren(element('ds-alert', { variant: 'danger', label: 'No answer from Claude' }, error.message))
  }
}

function showAnswer({ answer, search }) {
  const text = element('p', { class: 'answer-text' })
  // Splitting on a captured group keeps the markers: ["Up to $1,000 ", "[1]", "."]
  for (const part of answer.text.split(/(\[\d+\])/)) {
    const hit = /^\[\d+\]$/.test(part) && search.hits[Number(part.slice(1, -1)) - 1]
    text.append(hit ? citation(part, hit) : part)
  }
  const parts = [text]
  if (!answer.answered) {
    parts.unshift(element('ds-alert', { variant: 'info', label: 'Not in these chunks' }, 'Claude found no answer in the search results.'))
  } else if (answer.invalid_citations.length || !answer.citations.length) {
    parts.unshift(element('ds-alert', { variant: 'warning', label: 'Check this answer' },
      answer.citations.length ? 'It cites a source that does not exist.' : 'It has no valid citations.'))
  }
  answerBody.replaceChildren(...parts)
}

// What this one question used. Searches that don't involve Claude are free and get no card.
function showCost(calls) {
  if (!calls.length) return
  const total = (key) => calls.reduce((sum, call) => sum + call[key], 0)
  const card = element('ds-card', { label: `This question cost ${dollars(total('cost'), 4)}` })
  card.append(
    element('p', { class: 'muted' }, `${count(total('input_tokens'))} tokens in, ${count(total('output_tokens'))} tokens out.`),
    table({ 'aria-label': 'Cost by step' }, ['Step', 'Model', 'Tokens in', 'Tokens out', 'Time', 'Cost'], 2,
      calls.map((c) => [JOBS[c.purpose] ?? c.purpose, c.model, count(c.input_tokens), count(c.output_tokens), `${(c.milliseconds / 1000).toFixed(1)} s`, dollars(c.cost, 5)])),
  )
  costCard.replaceChildren(card)
}

function citation(marker, hit) {
  const link = element('ds-link', { href: `#chunk-${hit.chunk_id}` }, marker)
  link.addEventListener('click', () => {
    const card = document.getElementById(`chunk-${hit.chunk_id}`)
    if (card?.querySelector('.excerpt.short')) card.querySelector('ds-button').click()
  })
  return link
}

function show(result, { mode, method, metric, k }) {
  const how = {
    vector: result.used_index ? 'walked the HNSW graph' : 'compared every chunk',
    keyword: 'matched words',
  }[mode] ?? 'compared every chunk and matched words'
  status.textContent =
    `Postgres ${how} in ${result.search_ms.toFixed(1)} ms. Embedding the question took ${result.embed_ms.toFixed(0)} ms.` +
    (result.rewrites.length ? ` Claude's help took ${(result.claude_ms / 1000).toFixed(1)} s.` : '')

  if (mode !== 'vector') {
    if (result.rewrites.length) showNotice('info', 'Also searched for', result.rewrites.join('; '))
    else if (result.hits.length) notice.replaceChildren()
    else showNotice('info', 'No chunk shares a word with the question', 'Try other words, or search by meaning.')
  } else if (method === 'hnsw' && !result.used_index) {
    showNotice('info', 'Postgres skipped the index',
      metric === 'cosine'
        ? 'It estimated that checking every chunk would cost less than walking the graph with this much effort.'
        : 'The index was built for cosine distance, so it cannot serve another metric.')
  } else if (result.missed.length) {
    const missed = result.missed.map((h) => h.section_path.split(' > ').at(-1)).join('; ')
    showNotice('warning', `HNSW missed ${result.missed.length} of the true top ${k}`, `Exact search also finds: ${missed}`)
  } else if (method === 'hnsw') {
    showNotice('success', `HNSW found all of the true top ${k}`, 'Exact search returns the same chunks.')
  } else {
    notice.replaceChildren()
  }

  results.replaceChildren(...result.hits.map((hit, i) => resultItem(hit, i, result.rewrites.length > 0)))
  focusOnMap(null)
  showOnMap(result)
}

function showNotice(variant, label, message) {
  const alert = element('ds-alert', { variant, label, announce: 'polite' }, message)
  notice.replaceChildren(alert)
}

function resultItem(hit, i, reworded) {
  const path = hit.section_path.split(' > ')
  // A badge can't wrap, so a long title is cut there and the path below keeps it in full.
  const long = hit.title.length > TITLE_LENGTH
  const title = long ? `${hit.title.slice(0, TITLE_LENGTH).trimEnd()}…` : hit.title
  const excerpt = element('p', { class: 'excerpt short' }, hit.text.replace(/\n{2,}/g, '\n').replaceAll('**', ''))
  const toggle = element('ds-button', { slot: 'actions', variant: 'tertiary', size: 'small' }, 'Show full chunk')
  toggle.addEventListener('click', () => {
    const short = excerpt.classList.toggle('short')
    toggle.textContent = short ? 'Show full chunk' : 'Show less'
  })
  const facts = element('div', { class: 'facts' })
  facts.append(element('ds-badge', { variant: 'accent' }, title), element('ds-badge', { variant: 'info' }, TYPES[hit.doc_type] ?? hit.doc_type))
  // After rewording, each distance is to the wording that found the chunk, so they can't be compared.
  if (!reworded) facts.append(element('ds-badge', {}, `Distance ${hit.distance.toFixed(3)}`))
  if (!hit.access_groups.includes('everyone')) facts.append(element('ds-badge', {}, `Restricted: ${hit.access_groups.join(', ')}`))
  if (hit.neighbor) facts.append(element('ds-badge', {}, 'Next to a result'))
  if (hit.legacy) facts.append(element('ds-badge', { variant: 'warning' }, 'Old version'))

  const card = element('ds-card', { label: `${i + 1}. ${path.at(-1)}` })
  card.append(element('p', { class: 'path muted' }, path.slice(long ? 0 : 1, -1).join(' > ') || hit.source_uri), facts, excerpt, toggle)

  const item = element('li', { id: `chunk-${hit.chunk_id}` })
  item.append(card)
  item.addEventListener('pointerenter', () => focusOnMap(hit.chunk_id))
  item.addEventListener('pointerleave', () => focusOnMap(null))
  return item
}

form.addEventListener('submit', (event) => {
  event.preventDefault()
  runSearch()
})
document.getElementById('ask').addEventListener('click', () => {
  if (form.reportValidity()) runAnswer()
})
// Settings re-run the search at once, so their effect is easy to compare. The two Claude options cost a fraction of a cent per search.
form.querySelector('.settings').addEventListener('change', (event) => {
  if (event.target === field('user')) {
    // Nothing the previous user could see may stay on screen.
    results.replaceChildren()
    notice.replaceChildren()
    answerBody.replaceChildren()
    showMap()
    loadCorpus(user())
  }
  const vector = field('mode').value === 'vector'
  field('metric').toggleAttribute('disabled', !vector)
  field('method').toggleAttribute('disabled', !vector)
  field('ef_search').toggleAttribute('disabled', !vector || field('method').value !== 'hnsw')
  if (status.textContent !== 'Run a search to see results.') runSearch()
})

function showMap() {
  loadMap(user()).catch((error) => {
    document.getElementById('map-note').textContent = `${error.message} Check that the API and the database are running.`
  })
}

customElements.whenDefined('ds-select').then(() => {
  showMap()
  loadCorpus(user())
})
