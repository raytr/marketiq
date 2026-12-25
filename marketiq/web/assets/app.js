import { landscape } from './landscape.js'
import { renderIdeas } from './ideas.js'
import { renderReport, showSaved } from './reports.js'

const $ = selector => document.querySelector(selector)
const form = $('#composer')
const question = $('#question')
let busy = false
let result = null
let batch = 0
let openMenu = null
const repaint = landscape($('#landscape'))

function syncTheme() {
  const light = document.documentElement.dataset.theme === 'light'
  $('#theme use').setAttribute('href', light ? '#i-moon' : '#i-sun')
  $('#theme').setAttribute('aria-label', 'Switch to ' + (light ? 'dark' : 'light') + ' mode')
  repaint()
}
$('#theme').onclick = () => {
  const page = document.documentElement
  page.dataset.theme = page.dataset.theme === 'light' ? 'dark' : 'light'
  try { localStorage.setItem('marketiq.theme', page.dataset.theme) } catch {}
  syncTheme()
}
syncTheme()
$('#help').onclick = () => $('#guide').showModal()
$('#guide .close').onclick = () => $('#guide').close()
$('#guide').onclick = event => {
  const bounds = $('#guide').getBoundingClientRect()
  if (event.clientX < bounds.left || event.clientX > bounds.right ||
      event.clientY < bounds.top || event.clientY > bounds.bottom) $('#guide').close()
}

function closeMenu() {
  if (!openMenu) return
  openMenu.hidden = true
  openMenu.previousElementSibling.setAttribute('aria-expanded', 'false')
  openMenu = null
}
document.addEventListener('click', event => {
  if (!event.target.closest('.picker')) closeMenu()
})
document.addEventListener('focusin', event => {
  if (!event.target.closest('.picker')?.contains(openMenu)) closeMenu()
})
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && openMenu) {
    openMenu.previousElementSibling.focus()
    closeMenu()
  }
})

function picker(id, choices) {
  const root = $(id)
  const button = root.firstElementChild
  const menu = root.lastElementChild
  const label = button.querySelector('span')
  const initial = label.textContent
  const select = value => {
    root.dataset.value = value
    label.textContent = value || initial
    button.classList.toggle('selected', !!value)
    button.setAttribute('aria-label', value ? initial + ', ' + value : initial)
    for (const option of menu.children) {
      const isSelected = option.value === value
      option.setAttribute('aria-pressed', isSelected)
      option.querySelector('svg').style.visibility = isSelected ? 'visible' : 'hidden'
    }
    closeMenu()
  }
  for (const choice of choices) {
    const option = document.createElement('button')
    option.type = 'button'
    option.value = choice === choices[0] ? '' : choice
    option.textContent = choice
    option.insertAdjacentHTML('beforeend', '<svg><use href="#i-check"/></svg>')
    option.onclick = () => { select(option.value); button.focus() }
    menu.append(option)
  }
  select('')
  button.onclick = () => {
    const show = menu.hidden
    closeMenu()
    if (show) {
      openMenu = menu
      menu.hidden = false
      button.setAttribute('aria-expanded', 'true')
      menu.querySelector('[aria-pressed=true]').focus({ preventScroll: true })
    }
  }
  menu.onkeydown = event => {
    if (!['ArrowDown', 'ArrowUp'].includes(event.key)) return
    event.preventDefault()
    const next = event.key === 'ArrowDown'
      ? (event.target.nextElementSibling || menu.firstElementChild)
      : (event.target.previousElementSibling || menu.lastElementChild)
    next.focus()
  }
  return select
}
const chooseFocus = picker('#focus', ['All areas', 'Valuation', 'Peer comparison', 'Risk analysis', 'Financial health'])
const chooseHorizon = picker('#horizon', ['Any horizon', '3 months', '6 months', '1 year', '3 years', '5 years'])

function edit() {
  $('#clear').hidden = !question.value
  $('#error').hidden = true
  question.style.height = 'auto'
  question.style.height = question.scrollHeight + 'px'
}
function draft(text, focus = '') {
  question.value = text
  chooseFocus(focus)
  chooseHorizon('')
  edit()
  question.focus()
}
question.oninput = edit
question.onkeydown = event => {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault()
    form.requestSubmit()
  }
}
$('#clear').onclick = () => draft('')
$('#shuffle').onclick = () => renderIdeas(++batch, draft)
renderIdeas(batch, draft)

function route() {
  closeMenu()
  const saved = location.hash === '#saved'
  $('#research-tab').toggleAttribute('aria-current', !saved)
  $('#saved-tab').toggleAttribute('aria-current', saved)
  $(saved ? '#saved-tab' : '#research-tab').setAttribute('aria-current', 'page')
  $('#research-view').hidden = saved
  $('#library').hidden = !saved
  $('#reader').hidden = true
  if (saved) showSaved()
  else if (result) renderReport(result)
  else repaint()
}
document.addEventListener('new-research', () => {
  result = null
  route()
  draft('')
  window.scrollTo(0, 0)
})
window.addEventListener('hashchange', route)
$('#saved-tab').onclick = () => { if (location.hash === '#saved') showSaved() }
for (const link of document.querySelectorAll('[href="#research"]')) {
  link.onclick = () => {
    if (location.hash !== '#saved' && result && !busy) {
      document.dispatchEvent(new Event('new-research'))
    }
  }
}
route()

function reportError(message) {
  $('#error').textContent = message
  $('#error').hidden = false
  if (!$('#research-view').hidden) question.focus()
}

function setBusy(value) {
  busy = value
  form.setAttribute('aria-busy', value)
  for (const control of form.elements) control.disabled = value
  $('#progress').hidden = !value
  $('#suggestions').hidden = value
  $('#run span').textContent = value ? 'Researching…' : 'Run research'
  if (!value) $('#return').disabled = false
}

function update(status, text, finished) {
  $('#progress-detail').textContent = status
  if (text) {
    const fresh = !result
    result = { text, status }
    if (location.hash !== '#saved') {
      if (fresh) renderReport(result)
      else $('#report-status').textContent = status
    }
  } else if (finished) reportError(status)
}

// Gradio's simple call endpoint returns a queue ticket, followed by a stream of updates.
async function research(prompt) {
  const endpoint = form.dataset.endpoint
  const response = await fetch(endpoint, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ data: [prompt] }),
  })
  if (!response.ok) throw new Error('Queue unavailable')
  const { event_id: ticket } = await response.json()
  if (!ticket) throw new Error('Missing event')
  return new Promise((resolve, reject) => {
    const stream = new EventSource(endpoint + '/' + encodeURIComponent(ticket))
    function failed() {
      stream.close()
      reject(new Error('Research interrupted'))
    }
    stream.onerror = failed
    function receive(event) {
      try {
        const [status, text] = JSON.parse(event.data)
        const finished = event.type === 'complete'
        update(status, text, finished)
        if (finished) {
          stream.close()
          resolve()
        }
      } catch { failed() }
    }
    stream.addEventListener('generating', receive)
    stream.addEventListener('complete', receive)
  })
}

form.onsubmit = async event => {
  event.preventDefault()
  if (busy) return
  const query = question.value.trim()
  if (!query) return reportError('Enter a question or choose a research idea below.')
  const focus = $('#focus').dataset.value
  const period = $('#horizon').dataset.value
  const prompt = [query, focus && 'Focus on ' + focus.toLowerCase() + '.',
    period && 'Use a forward time horizon of ' + period + '.'].filter(Boolean).join('\n')
  if (prompt.length > question.maxLength) {
    return reportError('Shorten your question by ' + (prompt.length - question.maxLength) +
      ' characters to fit the selected options.')
  }
  closeMenu()
  $('#error').hidden = true
  $('#progress-detail').textContent = 'Joining the research queue…'
  setBusy(true)
  try {
    await research(prompt)
  } catch {
    if (result) {
      result.status = 'Your report is ready. Email delivery could not be confirmed.'
      if (location.hash !== '#saved') $('#report-status').textContent = result.status
    } else reportError('The research connection was interrupted. Check your connection and try again.')
  } finally { setBusy(false) }
}
