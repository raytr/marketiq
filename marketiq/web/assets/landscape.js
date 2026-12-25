// A decorative, deterministic contour study. No market data or simulated prices.
export function landscape(canvas) {
  const ctx = canvas.getContext('2d')
  const bell = (x, center, width) => Math.exp(-(((x - center) / width) ** 2))

  function paint() {
    const width = canvas.clientWidth
    const height = canvas.clientHeight
    if (!ctx || !width || !height) return
    const light = document.documentElement.dataset.theme === 'light'
    const ratio = Math.min(window.devicePixelRatio || 1, 2)
    canvas.width = width * ratio
    canvas.height = height * ratio
    ctx.scale(ratio, ratio)
    const narrow = width < 760
    const span = narrow ? Math.max(width * .92, 450) : Math.min(width * .62, 1020)
    const offset = narrow ? width - span * .81 : width / 2 - span * .15
    const top = narrow ? -10 : 0
    const depth = narrow ? 153 : height * .92
    ctx.translate(offset, top)
    const turquoise = light ? '0,133,140' : '73,241,212'
    const azure = light ? '34,110,206' : '46,132,255'
    const glow = (x, y, radius, rgb, intensity) => {
      const gradient = ctx.createRadialGradient(x, y, 0, x, y, radius)
      gradient.addColorStop(0, 'rgba(' + rgb + ',' + intensity + ')')
      gradient.addColorStop(1, 'rgba(' + rgb + ',0)')
      ctx.fillStyle = gradient
      ctx.fillRect(x - radius, y - radius, 2 * radius, 2 * radius)
    }
    glow(span * .67, depth * .48, depth * .68, turquoise, light ? .08 : .115)
    glow(span * .83, depth * .7, depth * .58, azure, .13)

    // A second, offset ridge gives the profile depth at its leading edge.
    const ridge = (x, z, layer) => {
      if (layer === 1) return .72 + .25*z
        - .42*bell(x, .89 - .14*z, .19) - .19*bell(x, .39 + .13*z, .105)
        - .08*Math.sin(x*13 + z*5)
      return .61 + z*.31
        - (.175 - .04*z)*bell(x, .338 + .18*z, .095 + z*.03)
        - (.415 - .17*z)*bell(x, .674 - .165*z, .113 + z*.06)
        - (.27 + .065*z)*bell(x, .975 - .22*z, .125)
        + .045*Math.sin(x*21 - z*5 + .5) + .027*Math.sin(x*29 + z*5)
    }
    const line = (z, layer) => {
      ctx.beginPath()
      for (let ix = 0; ix <= span; ix += 2) {
        ctx.lineTo(ix, ridge(ix / span, z, layer) * depth)
      }
    }
    ctx.lineWidth = .75
    for (let i = 0; i < span; i += 47) {
      ctx.strokeStyle = light ? '#4875a01c' : '#78cdd91a'
      ctx.beginPath()
      ctx.moveTo(i, 0)
      ctx.lineTo(i, depth)
      ctx.stroke()
      for (let j = 0; j < depth; j += 44) {
        ctx.fillStyle = light ? '#23617d42' : '#b7f9ff4a'
        ctx.fillRect(i - .85, j - .85, 1.7, 1.7)
      }
    }

    // Candlesticks are architectural silhouettes behind the contours, without a price axis.
    const bodies = [.36, .18, -.29, .55, -.22, .39, .42, -.53, .25, .32, .35, -.38, -.36, .12,
      .72, .33, -.16, .47, -.35, .32, .61, -.34, .12, -.57, .24, .37, -.61, .44, .67, .12, -.38,
      .55, .43, -.14, .46, .31, -.22, .18, -.35, .21]
    let level = .48
    const barWidth = span * .008
    bodies.forEach((delta, i) => {
      const x = span * (.195 + .018 * i)
      const start = level * depth
      level -= delta * .066
      const end = level * depth
      const body = delta > 0 ? turquoise : azure
      const alpha = light ? .28 : .32
      ctx.fillStyle = 'rgba(' + body + ',' + alpha + ')'
      ctx.fillRect(x - barWidth / 2, start, barWidth, end - start)
      ctx.fillRect(x - .5, Math.min(start, end) - (6 + 4 * Math.sin(i)),
        1, Math.abs(end - start) + 14 + 4 * Math.sin(i))
    })

    for (const layer of [1, 0]) {
      const count = layer ? 42 : 65
      for (let i = count; i >= 0; i--) {
        const z = i / count
        line(z, layer)
        const g = ctx.createLinearGradient(0, 0, span, depth * .5)
        const a = (layer ? .34 : .62) * (1 - .82*z)
        g.addColorStop(0, 'rgba(' + azure + ',' + a + ')')
        g.addColorStop(.5, 'rgba(' + (layer ? azure : turquoise) + ',' + a + ')')
        g.addColorStop(.75, 'rgba(' + (layer || z > .55 ? azure : turquoise) + ',' + a + ')')
        g.addColorStop(1, 'rgba(' + azure + ',' + a + ')')
        ctx.strokeStyle = g
        ctx.lineWidth = i === 0 ? 1.5 : .8
        ctx.stroke()
      }
    }

    for (let i = 0; i < 2300; i++) {
      const x = Math.abs(Math.sin(i * 12.618) * 9275.957) % 1
      const y = Math.abs(Math.sin(i * 25.2) * 2032.91) % 1
      const altitude = ridge(x, 0, 0)
      if (Math.abs(y - altitude) > .20) continue
      ctx.fillStyle = light ? '#0d879855' : '#78ffe966'
      ctx.fillRect(x * span, y * depth, i % 5 ? 1 : 1.6, i % 5 ? 1 : 1.6)
    }

    for (const x of [.34, .486, .644, .796, .922]) {
      const cx = x * span
      const cy = ridge(x, 0, 0) * depth
      ctx.beginPath()
      ctx.moveTo(cx, cy)
      ctx.lineTo(cx, depth)
      ctx.setLineDash([2, 4])
      ctx.strokeStyle = light ? '#006e7866' : '#69ffdf88'
      ctx.stroke()
      ctx.setLineDash([])
      glow(cx, cy, 22, turquoise, light ? .34 : .55)
      ctx.beginPath()
      ctx.arc(cx, cy, 3, 0, 2 * Math.PI)
      ctx.fillStyle = light ? '#027571' : '#defff6'
      ctx.fill()
    }
    ctx.globalCompositeOperation = 'destination-in'
    const fade = (horiz, stops) => {
      const g = ctx.createLinearGradient(0, 0, horiz ? span : 0, horiz ? 0 : depth)
      stops.forEach(([stop, alpha]) => g.addColorStop(stop, 'rgba(0,0,0,' + alpha + ')'))
      ctx.fillStyle = g
      ctx.fillRect(-offset, -top, width, height)
    }
    fade(true, [[0, 0], [.12, 0], [.36, .45], [.54, 1], [.82, .98], [1, .4]])
    fade(false, [[0, .03], [.12, 1], [.47, 1], [.74, .38], [1, 0]])
  }
  new ResizeObserver(paint).observe(canvas)
  return paint
}
