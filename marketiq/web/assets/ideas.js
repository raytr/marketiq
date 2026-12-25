const brands = {
  nvidia: ['#76b900', '#142b1b'],
  apple: ['#fff', '#262d3a'],
  microsoft: ['#4fa1fa', '#ffffff'],
  tesla: ['#fff', '#df263c'],
  meta: ['#1576ed', '#ffffff'],
  netflix: ['#ec0620', '#19151d'],
  amd: ['#fff', '#2c3541'],
  intel: ['#0879d0', '#ffffff'],
  visa: ['#fff', '#2248bf'],
  spotify: ['#19d961', '#15251d'],
  fpt: ['#ffaf74', '#3e251c', 'FPT'],
  spx: ['#82b8ff', '#182b47', 'SPX'],
  banks: ['#66e1ca', '#123432', 'VN'],
}

const batches = [
  [
    ['Valuation', ['nvidia'], 'Can NVIDIA’s earnings growth justify its current valuation?'],
    ['Peer comparison', ['apple', 'microsoft'], 'How do Apple and Microsoft compare on margins and cash flow?'],
    ['Risk analysis', ['tesla'], 'What are the biggest risks to Tesla’s automotive profit margins?'],
  ],
  [
    ['Financial health', ['meta'], 'How much of Meta’s cash flow goes toward AI infrastructure?'],
    ['Risk analysis', ['netflix'], 'What could put pressure on Netflix’s operating margins?'],
    ['Peer comparison', ['amd', 'intel'], 'How do AMD and Intel compare on data center revenue growth?'],
  ],
  [
    ['Risk analysis', ['visa'], 'How exposed is Visa to a slowdown in cross-border spending?'],
    ['Valuation', ['spotify'], 'What subscriber growth does Spotify’s valuation imply?'],
    ['Financial health', ['apple'], 'How do Apple’s share buybacks affect its earnings per share?'],
  ],
  [
    ['Peer comparison', ['fpt'], 'How does FPT (HOSE) compare with the VN-Index on valuation and growth?'],
    ['Valuation', ['spx'], 'What could move the S&P 500 over the next year under three earnings scenarios?'],
    ['Risk analysis', ['banks'], 'How sensitive are Vietnamese bank stocks to credit growth and loan losses?'],
  ],
]

function logo(name) {
  const [ink, bg, ticker] = brands[name]
  const src = new URL('./brands/' + name + '.svg', import.meta.url).href
  const wrap = document.createElement('span')
  wrap.className = 'logo'
  wrap.style.setProperty('--logo-bg', bg)
  if (ticker) {
    wrap.textContent = ticker
    wrap.style.color = ink
  } else if (name === 'microsoft') {
    const image = new Image()
    image.src = src
    image.alt = ''
    wrap.append(image)
  } else {
    wrap.style.setProperty('--src', 'url("' + src + '")')
    wrap.style.setProperty('--ink', ink)
    wrap.append(document.createElement('i'))
  }
  return wrap
}

export function renderIdeas(index, pick) {
  const ideas = document.querySelector('#ideas')
  ideas.replaceChildren()
  for (const [type, names, question] of batches[index % batches.length]) {
    const button = document.createElement('button')
    button.className = 'idea'
    button.style.setProperty('--tint', brands[names.at(-1)][0])
    button.innerHTML = '<span class="idea-top"><span class="logos" aria-hidden="true"></span>' +
      '<span class="idea-title"></span><svg aria-hidden="true"><use href="#i-diagonal"/></svg></span>' +
      '<span class="idea-question"></span>'
    button.querySelector('.logos').append(...names.map(logo))
    button.querySelector('.idea-title').textContent = type
    button.querySelector('.idea-question').textContent = question
    button.addEventListener('click', () => pick(question, type))
    ideas.append(button)
  }
}
