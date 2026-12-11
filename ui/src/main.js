import '@taproot-ds/tokens/css'
import '@taproot-ds/tokens/base'
import '@taproot-ds/web-components'
import './style.css'
import { CATALOGS, loadCatalogs, loadCorpus, TYPES } from './corpus.js'
import { element } from './element.js'
import { themeSelect } from './theme.js'
import { count, dollars, JOBS, table, twoLines } from './table.js'
import { focusOnMap, loadMap, showOnMap } from './map.js'
import { SAMPLES } from './samples.js'

const form = document.getElementById('search')
const status = document.getElementById('status')
const notice = document.getElementById('notice')
const results = document.getElementById('results')
const answerSection = document.getElementById('answer')
const answerBody = document.getElementById('answer-body')
const outcome = document.getElementById('outcome')
const costSection = document.getElementById('cost')
const step = (name) => document.getElementById(`step-${name}`)
// The vector tuning section is out of the page unless the search is by meaning, so its fields are looked up there too.
const tuning = document.getElementById('tuning')
const field = (name) => document.querySelector(`[name="${name}"]`) ?? tuning.querySelector(`[name="${name}"]`)
// The text of a select's chosen option, for the folded sections' labels
const chosen = (name) => field(name).querySelector(`option[value="${CSS.escape(field(name).value)}"]`)?.textContent ?? field(name).value

// What the search step is called, by mode
const SEARCHES = { vector: 'Search by meaning', keyword: 'Search by keyword' }

let searched = false // has anything been searched yet?
let latest = 0 // ignore a slow response if a newer search has started

const settings = () => ({
  question: field('question').value,
  catalogs: field('catalog').value === 'all' ? undefined : [field('catalog').value], // left out means all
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

// Clears the previous question, so its answer, cost, and steps never sit next to new results.
function startOver(message) {
  outcome.hidden = answerSection.hidden = costSection.hidden = true
  for (const name of ['rewrite', 'rerank', 'answer']) step(name).hidden = true
  step('search').querySelector('.step-facts').textContent = ''
  notice.replaceChildren()
  results.replaceChildren()
  status.textContent = message
}

async function runSearch(body = settings()) {
  const request = ++latest
  searched = true
  startOver('Searching…')
  try {
    const result = await post('/api/search', body)
    if (request !== latest) return
    show(result, body, result.calls)
  } catch (error) {
    if (request !== latest) return
    startOver('')
    showNotice('danger', 'Search is unavailable', `${error.message} Check that the API and the database are running.`)
  }
}

// One request does both, so the chunks on screen are the ones Claude read: rewording and
// reranking can come out differently if the search runs twice.
async function runAnswer() {
  const body = settings()
  const request = ++latest
  searched = true
  startOver('Searching…')
  outcome.hidden = answerSection.hidden = false
  answerBody.replaceChildren(element('ds-spinner', { label: 'Claude is searching and reading' }))
  try {
    const result = await post('/api/query', body)
    if (request !== latest) return
    show(result.search, body, result.calls, result.answer)
    showAnswer(result)
  } catch (error) {
    if (request !== latest) return
    status.textContent = ''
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

// What this one question used, by step
function showCost(calls) {
  const total = (key) => calls.reduce((sum, call) => sum + call[key], 0)
  const note = (text) => element('p', { class: 'muted' }, text)
  outcome.hidden = costSection.hidden = false
  document.getElementById('cost-title').textContent = calls.length ? `This question cost ${dollars(total('cost'), 4)}` : 'This search was free'
  document.getElementById('cost-body').replaceChildren(...(calls.length
    ? [
        table({ 'aria-label': 'Cost by step' }, ['Step', 'Tokens in', 'Tokens out', 'Time', 'Cost'], 1,
          calls.map((c) => [twoLines(JOBS[c.purpose] ?? c.purpose, c.model), count(c.input_tokens), count(c.output_tokens), seconds(c.milliseconds), dollars(c.cost, 5)])),
        note(`${count(total('input_tokens'))} tokens in, ${count(total('output_tokens'))} tokens out. Searching Postgres is free.`),
      ]
    : [note('It made no calls to Claude. Rewording, reranking, and answering do.')]))
}

const seconds = (milliseconds) => `${(milliseconds / 1000).toFixed(1)} s`

// Shows a step that Claude did. Returns false if it wasn't part of this question.
function showStep(name, calls, note) {
  const call = calls.find((c) => c.purpose === name)
  step(name).hidden = !call
  if (!call) return false
  step(name).querySelector('.step-facts').textContent = `${call.model}, ${seconds(call.milliseconds)}, ${dollars(call.cost, 5)}`
  step(name).querySelector('.step-note').textContent = `${note} ${count(call.input_tokens)} tokens in, ${count(call.output_tokens)} out.`
  return true
}

function citation(marker, hit) {
  const link = element('ds-link', { href: `#chunk-${hit.chunk_id}` }, marker)
  link.addEventListener('click', () => {
    const card = document.getElementById(`chunk-${hit.chunk_id}`)
    if (card?.querySelector('.excerpt.short')) card.querySelector('ds-button').click()
  })
  return link
}

function show(result, { mode, method, metric, k }, calls, answer) {
  const how = {
    vector: result.used_index ? 'walked the HNSW graph' : 'compared every chunk',
    keyword: 'matched words',
  }[mode] ?? 'compared every chunk and matched words'
  status.textContent = `Postgres ${how} in ${result.search_ms.toFixed(1)} ms. Embedding the question took ${result.embed_ms.toFixed(0)} ms.`
  step('search').querySelector('h3').textContent = SEARCHES[mode] ?? 'Search by meaning and keyword'
  step('search').querySelector('.step-facts').textContent = `Postgres, ${seconds(result.embed_ms + result.search_ms)}${calls.some((c) => c.purpose === 'embed') ? '' : ', free'}`

  showStep('rewrite', calls, 'Claude wrote other wordings to search alongside yours.')
  document.getElementById('rewrites').replaceChildren(...result.rewrites.map((text) => element('li', {}, text)))
  const added = result.hits.filter((hit) => hit.neighbor).length
  const context = added ? ` Chunks marked "Next to a result" were added for context.` : ''
  const reranked = showStep('rerank', calls, `Claude put the most useful chunks first.${context}`)
  showStep('answer', calls, `Claude read the chunks and cited ${answer?.citations.length || 'none'} of them.`)
  showCost(calls)

  if (mode !== 'vector') {
    if (!result.hits.length) showNotice('info', 'No chunk shares a word with the question', 'Try other words, or search by meaning.')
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
  }

  // The list shows the final order, so it belongs to the last step that changed it.
  step(reranked ? 'rerank' : 'search').append(results)
  results.replaceChildren(...result.hits.map((hit, i) => resultItem(hit, i, result.rewrites.length > 0, answer?.citations.includes(i + 1))))
  focusOnMap(null)
  showOnMap(result)
}

function showNotice(variant, label, message) {
  const alert = element('ds-alert', { variant, label, announce: 'polite' }, message)
  notice.replaceChildren(alert)
}

// Where an OKF concept's knowledge came from. Only web addresses become links: a source can also be a path or a description.
function sourcesLine(sources) {
  const line = element('p', { class: 'path muted' }, sources.length > 1 ? 'Sources: ' : 'Source: ')
  sources.forEach(({ title, resource }, i) => {
    if (i) line.append('; ')
    line.append(/^https?:\/\//.test(resource) ? element('a', { href: resource, target: '_blank', rel: 'noopener' }, title) : title)
  })
  return line
}

function resultItem(hit, i, reworded, cited) {
  const path = hit.section_path.split(' > ')
  const parents = path.slice(0, -1).join(' > ')
  const excerpt = element('p', { class: 'excerpt short' }, hit.text.replace(/\n{2,}/g, '\n').replaceAll('**', ''))
  const toggle = element('ds-button', { variant: 'tertiary', size: 'small' }, 'Show full chunk')
  toggle.addEventListener('click', () => {
    const short = excerpt.classList.toggle('short')
    toggle.textContent = short ? 'Show full chunk' : 'Show less'
  })
  const head = element('div', { class: 'chunk-head' })
  head.append(element('h4', {}, path.at(-1)))
  if (cited) head.append(element('ds-badge', { variant: 'accent' }, 'Cited'))
  head.append(
    element('ds-badge', {}, CATALOGS[hit.catalog] ?? hit.catalog),
    // An OKF concept is a Markdown file, but its format is the point: say so, with the kind of concept it is.
    element('ds-badge', { variant: 'info' }, hit.concept ? `OKF ${hit.concept.type}` : TYPES[hit.doc_type] ?? hit.doc_type),
  )
  // After rewording, each distance is to the wording that found the chunk, so they can't be compared.
  if (!reworded) head.append(element('ds-badge', {}, `Distance ${hit.distance.toFixed(3)}`))
  if (!hit.access_groups.includes('everyone')) head.append(element('ds-badge', {}, `Restricted: ${hit.access_groups.join(', ')}`))
  if (hit.neighbor) head.append(element('ds-badge', {}, 'Next to a result'))
  if (hit.legacy) head.append(element('ds-badge', { variant: 'warning' }, 'Old version'))
  const replacement = hit.concept?.superseded_by
  if (replacement) head.append(element('ds-badge', { variant: 'warning' }, `Replaced by ${replacement.title ?? replacement.path}`))

  const chunk = element('div', { class: 'chunk' })
  // A chunk directly under the document's title has no section in between, so its file helps to place it.
  chunk.append(head, element('p', { class: 'path muted' }, path.length > 2 ? parents : [parents, `(${hit.source_uri})`].join(' ').trim()))
  if (hit.concept?.sources.length) chunk.append(sourcesLine(hit.concept.sources))
  chunk.append(excerpt)
  const item = element('li', { id: `chunk-${hit.chunk_id}` })
  item.append(element('span', { class: 'rank' }, i + 1), chunk, toggle)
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
// A folded section says its values in its label, so nothing changed stays out of sight.
function updateSettings() {
  const vector = field('mode').value === 'vector'
  const accordion = document.querySelector('ds-accordion')
  if (vector && !tuning.isConnected) accordion.insertBefore(tuning, document.getElementById('corpus'))
  if (!vector && tuning.isConnected) tuning.remove()
  document.getElementById('tuning-note').hidden = vector
  field('ef_search').toggleAttribute('disabled', field('method').value !== 'hnsw')
  document.getElementById('scope').label = `Scope: ${chosen('catalog')}, ${field('k').value} results`
  tuning.label = `Vector tuning: ${chosen('metric')}, ${field('method').value === 'hnsw' ? `HNSW ${field('ef_search').value}` : 'exact'}`
}

// Nothing the previous user could see may stay on screen.
function changeUser() {
  startOver('Run a search to see results.')
  answerBody.replaceChildren()
  showMap()
  loadCorpus(user())
}

// Settings re-run the search at once, so their effect is easy to compare. The two Claude options cost a fraction of a cent per search.
document.getElementById('settings').addEventListener('change', (event) => {
  if (event.target === field('user')) changeUser()
  updateSettings()
  if (searched) runSearch()
})

// A sample fills in the question, and the catalog and user it needs, then searches. Searching is free; answering is not.
const sampleSelect = field('sample')
SAMPLES.forEach(({ group, questions }, g) => {
  const optgroup = element('optgroup', { label: group })
  questions.forEach(({ question }, q) => optgroup.append(element('option', { value: `${g}.${q}` }, question)))
  sampleSelect.append(optgroup)
})
sampleSelect.addEventListener('change', () => {
  if (!sampleSelect.value) return
  const [g, q] = sampleSelect.value.split('.').map(Number)
  const sample = SAMPLES[g].questions[q]
  const changed = []
  const set = (name, value, label) => {
    if (field(name).value === value) return
    field(name).value = value
    changed.push(`${label} to ${chosen(name)}`)
  }
  const catalog = sample.catalog && field('catalog').querySelector(`option[value="${sample.catalog}"]`) ? sample.catalog : 'all'
  set('catalog', catalog, 'Search in')
  if (sample.user && sample.user !== user()) {
    set('user', sample.user, 'Ask as')
    changeUser()
  }
  document.getElementById('sample-note').textContent = changed.length ? `Set ${changed.join(' and ')}.` : ''
  field('question').value = sample.question
  updateSettings()
  runSearch()
})

function showMap() {
  loadMap(user()).catch((error) => {
    document.getElementById('map-note').textContent = `${error.message} Check that the API and the database are running.`
  })
}

customElements.whenDefined('ds-select').then(async () => {
  updateSettings()
  showMap()
  // Before the corpus, so its table can show catalog titles. If this fails, the corpus explains why.
  await loadCatalogs(field('catalog')).catch(() => {})
  updateSettings()
  loadCorpus(user())
})

document.getElementById('theme').replaceChildren(themeSelect())
