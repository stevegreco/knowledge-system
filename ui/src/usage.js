import '@taproot-ds/tokens/css'
import '@taproot-ds/tokens/base'
import '@taproot-ds/web-components'
import './style.css'
import { element } from './element.js'
import { themeSelect } from './theme.js'
import { count, dollars, JOBS, table } from './table.js'

const report = document.getElementById('report')
const notice = document.getElementById('notice')
const monthField = document.getElementById('month')

const CALLERS = { ui: 'Web UI', mcp: 'MCP server', cli: 'Terminal', api: 'API', eval: 'Eval', script: 'Script' }

const date = (day, options) => new Date(`${day}T00:00Z`).toLocaleDateString('en-US', { timeZone: 'UTC', ...options })
const monthName = (month) => date(`${month}-01`, { month: 'long', year: 'numeric' })

let latest = 0 // ignore a slow response if a newer one was requested

async function load(month = '') {
  const request = ++latest
  try {
    const response = await fetch(`/api/usage${month && `?month=${month}`}`)
    if (!response.ok) throw new Error(`The request failed (${response.status}).`)
    const usage = await response.json()
    if (request === latest) show(usage)
  } catch (error) {
    if (request !== latest) return
    report.replaceChildren() // so old numbers don't pass for new ones
    notice.replaceChildren(element('ds-alert', { variant: 'danger', label: 'Usage is unavailable' },
      `${error.message} Check that the API and the database are running.`))
  }
}

function show(usage) {
  notice.replaceChildren()
  showMonths(usage)
  if (!usage.calls) {
    report.replaceChildren(element('p', {}, `No calls to Claude recorded in ${monthName(usage.month)}.`))
    return
  }
  const pair = element('div', { class: 'pair' })
  pair.append(
    tableSection('By who asked', '', ['Caller', 'Calls', 'Tokens in', 'Tokens out', 'Cost'], 1,
      usage.by_caller.map((c) => [(CALLERS[c.caller] ?? c.caller) + (c.run ? `: ${c.run}` : ''), count(c.calls), count(c.input_tokens), count(c.output_tokens), dollars(c.cost, 4)])),
    tableSection('By day and model', '', ['Day', 'Model', 'Calls', 'Tokens in', 'Tokens out', 'Cost'], 2,
      usage.by_day.map((d) => [date(d.day, { month: 'short', day: 'numeric' }), d.model, count(d.calls), count(d.input_tokens), count(d.output_tokens), dollars(d.cost, 4)])),
  )
  report.replaceChildren(
    summary(usage),
    pair,
    tableSection('By job', 'Averages per call. Tokens out include thinking.', ['Job', 'Model', 'Effort', 'Calls', 'Tokens in', 'Tokens out', 'Thinking', 'Median time', 'Cost per call'], 3,
      usage.by_job.map((j) => [JOBS[j.purpose] ?? j.purpose, j.model, j.effort, count(j.calls), count(j.input_tokens), count(j.output_tokens), count(j.thinking_tokens), `${j.seconds.toFixed(1)} s`, dollars(j.cost, 5)])),
  )
}

function showMonths({ month, months }) {
  const select = element('ds-select', { label: 'Month', name: 'month', value: month })
  for (const m of new Set([month, ...months].sort().reverse())) select.append(element('option', { value: m }, monthName(m)))
  select.addEventListener('change', () => load(select.value))
  // Rebuilding it on every load would take the keyboard focus away.
  const same = [...monthField.querySelectorAll('option')].map((o) => o.value).join() === [...select.children].map((o) => o.value).join()
  if (!same) monthField.replaceChildren(select)
}

function summary({ month, cost, budget, calls, incomplete, since }) {
  const section = element('section', { 'aria-labelledby': 'total' })
  // A meter, not a Taproot progress bar: spending is a measurement, not a task that gets done.
  const meter = element('meter', { min: 0, max: budget, value: cost, 'aria-labelledby': 'total' })
  const start = new Date(since).toLocaleString('en-US', { timeZone: 'UTC', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })
  section.append(
    element('h2', { id: 'total' }, `${dollars(cost, 2)} of the $${budget} budget for ${monthName(month)}`),
    meter,
    element('p', { class: 'muted' }, `${count(calls)} calls, ${incomplete} without a complete reply. First call recorded ${start} UTC. Nothing stops when the budget is reached.`),
  )
  if (cost > budget) section.append(element('ds-alert', { variant: 'warning', label: 'Over budget' }, `${dollars(cost - budget, 2)} more than planned.`))
  return section
}

function tableSection(title, note, headers, labels, rows) {
  const id = title.toLowerCase().replaceAll(' ', '-')
  const section = element('section', { 'aria-labelledby': id })
  section.append(element('h2', { id }, title))
  if (note) section.append(element('p', { class: 'muted' }, note))
  section.append(table({ 'aria-labelledby': id }, headers, labels, rows))
  return section
}

document.getElementById('refresh').addEventListener('click', () => load(monthField.querySelector('ds-select')?.value))
load()

document.getElementById('theme').replaceChildren(themeSelect())
