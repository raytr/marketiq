import MarkdownIt from './vendor/markdown-it.min.mjs'

const markdown = new MarkdownIt({ html: false, linkify: false }).disable('image')
const $ = (selector) => document.querySelector(selector)
const storageKey = 'marketiq.reports.v1'
let active = null
let noticeTimer

function notify(text) {
  clearTimeout(noticeTimer)
  $('#notice').textContent = text
  $('#notice').hidden = false
  noticeTimer = setTimeout(() => { $('#notice').hidden = true }, 3200)
}

function savedReports() {
  const reports = JSON.parse(localStorage.getItem(storageKey) || '[]')
  if (!Array.isArray(reports) || reports.some(item =>
    typeof item?.text !== 'string' || !Number.isFinite(item.date))) {
    throw new Error('Invalid report library')
  }
  return reports
}

function title(text) {
  return text.split('\n')[0].replace(/^#\s*/, '').replace(/\\([\[\]()*_#])/g, '$1') || 'Equity report'
}

function updateSaveButton(saved) {
  const label = saved ? 'Saved' : 'Save report'
  $('#save').classList.toggle('selected', saved)
  $('#save').querySelector('span').textContent = label
  $('#save').setAttribute('aria-label', saved ? 'Remove saved report' : label)
  $('#save use').setAttribute('href', saved ? '#i-check' : '#i-bookmark')
}

function removeReport(report) {
  const dialog = $('#remove')
  dialog.returnValue = 'cancel'
  dialog.onclose = () => {
    if (dialog.returnValue !== 'delete') return
    try {
      const updated = savedReports().filter(item => item.text !== report.text)
      localStorage.setItem(storageKey, JSON.stringify(updated))
      if (active?.text === report.text) updateSaveButton(false)
      if (!$('#library').hidden) showSaved()
      notify('Removed from saved reports.')
    } catch {
      notify('Browser storage is unavailable. The report could not be removed.')
    }
  }
  dialog.showModal()
}

// Link only reference IDs that resolve to an actual HTTP source in this report.
function linkCitations(article) {
  const sources = new Map()
  for (const link of article.querySelectorAll('p > a[href]')) {
    const match = link.previousSibling?.textContent.match(/^\[(\d+)\]\s*$/)
    if (match) sources.set(match[1], link)
  }
  for (const block of article.querySelectorAll('p, td')) {
    if (block.querySelector('a')) continue
    const node = block.lastChild
    if (node?.nodeType !== Node.TEXT_NODE) continue
    const text = node.textContent
    const replacements = []
    let start = 0
    for (const match of text.matchAll(/\[(\d+)\]/g)) {
      const source = sources.get(match[1])
      if (!source) continue
      const link = source.cloneNode(false)
      link.className = 'citation'
      link.textContent = match[1]
      link.title = source.textContent
      link.setAttribute('aria-label', 'Source ' + match[1] + ', ' + source.textContent)
      replacements.push(text.slice(start, match.index), link)
      start = match.index + match[0].length
    }
    if (start) node.replaceWith(...replacements, text.slice(start))
  }
}

const jump = $('#jump')
jump.onclick = () => jump.setAttribute('aria-expanded', jump.getAttribute('aria-expanded') !== 'true')

export function renderReport(report, fromLibrary = false) {
  active = report
  const article = $('#report')
  article.innerHTML = markdown.render(report.text)
  for (const link of article.querySelectorAll('a')) {
    if (!/^https?:\/\//i.test(link.getAttribute('href'))) {
      link.removeAttribute('href')
      continue
    }
    link.target = '_blank'
    link.rel = 'noopener noreferrer'
  }
  linkCitations(article)
  jump.setAttribute('aria-expanded', 'false')
  $('#contents').replaceChildren()
  for (const heading of article.querySelectorAll('h2')) {
    const link = document.createElement('a')
    heading.id = 'part-' + $('#contents').childElementCount
    link.href = '#' + heading.id
    link.textContent = heading.textContent
    link.addEventListener('click', event => {
      event.preventDefault()
      jump.setAttribute('aria-expanded', 'false')
      heading.tabIndex = -1
      heading.focus({ preventScroll: true })
      heading.scrollIntoView({ block: 'start' })
    })
    $('#contents').append(link)
  }
  $('#report-status').textContent = report.status || ''
  $('#report-status').hidden = !report.status
  $('#return').disabled = !fromLibrary && $('#composer').getAttribute('aria-busy') === 'true'
  $('#return span').textContent = fromLibrary ? 'Saved reports' : 'New research'
  $('#return').onclick = () => {
    if (fromLibrary) showSaved()
    else document.dispatchEvent(new Event('new-research'))
  }
  $('#reader').hidden = false
  $('#library').hidden = true
  $('#research-view').hidden = true
  try { updateSaveButton(savedReports().some(item => item.text === report.text)) }
  catch { updateSaveButton(false) }
  window.scrollTo(0, 0)
  article.focus({ preventScroll: true })
}

export function showSaved() {
  $('#reader').hidden = true
  $('#library').hidden = false
  const items = $('#saved-items')
  items.replaceChildren()
  try {
    const reports = savedReports()
    $('.empty-state').hidden = reports.length !== 0
    for (const report of reports) {
      const row = document.createElement('div')
      row.className = 'saved-row'
      row.innerHTML = '<button></button><time></time><button class="icon-button"><svg><use href="#i-bin"/></svg></button>'
      const open = row.querySelector('button')
      open.textContent = title(report.text)
      open.onclick = () => renderReport(report, true)
      row.querySelector('time').textContent = new Date(report.date)
        .toLocaleDateString('en-US', { dateStyle: 'medium' })
      const remove = row.querySelector('.icon-button')
      remove.setAttribute('aria-label', 'Remove ' + open.textContent)
      remove.onclick = () => removeReport(report)
      items.append(row)
    }
  } catch {
    $('.empty-state').hidden = true
    items.textContent = 'Unable to read saved reports. Check browser storage permissions.'
  }
  window.scrollTo(0, 0)
}

$('#save').onclick = () => {
  try {
    const existing = savedReports()
    if (existing.some(item => item.text === active.text)) return removeReport(active)
    localStorage.setItem(storageKey, JSON.stringify([{ text: active.text, date: Date.now() }, ...existing]))
    updateSaveButton(true)
    notify('Report saved in this browser.')
  } catch {
    notify('Unable to save locally. Download the report to keep a copy.')
  }
}

$('#download').onclick = () => {
  const blob = new Blob([active.text], { type: 'text/markdown;charset=utf-8' })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = 'MarketIQ-' + title(active.text).replace(/[^a-z0-9]+/gi, '-').slice(0, 65).replace(/-+$/, '') + '.md'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}
