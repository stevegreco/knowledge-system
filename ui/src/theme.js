// Light, dark, or the system's choice. Taproot's tokens switch on <html data-theme>;
// with no attribute they follow prefers-color-scheme. The inline script in each page's
// <head> applies the saved choice before the first paint, so the page doesn't flash.

import { element } from './element.js'

const KEY = 'theme'
const system = window.matchMedia('(prefers-color-scheme: dark)')

function apply(theme) {
  if (theme === 'system') document.documentElement.removeAttribute('data-theme')
  else document.documentElement.setAttribute('data-theme', theme)
  // Canvas drawings read token values once, so tell them to redraw.
  window.dispatchEvent(new Event('themechange'))
}

system.addEventListener('change', () => {
  if (!document.documentElement.hasAttribute('data-theme')) apply('system')
})

export function themeSelect() {
  const select = element('ds-select', { label: 'Theme', name: 'theme', value: localStorage.getItem(KEY) ?? 'system' })
  select.append(
    element('option', { value: 'system' }, 'System'),
    element('option', { value: 'light' }, 'Light'),
    element('option', { value: 'dark' }, 'Dark'),
  )
  select.addEventListener('change', () => {
    localStorage.setItem(KEY, select.value)
    apply(select.value)
  })
  return select
}
