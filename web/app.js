const BUCKETS = {
  '0-6': '0-6 hours',
  '6-12': '6-12 hours',
  '12-24': '12-24 hours',
  '24-48': '1-2 days',
  '48+': '2+ days',
}
const ZONE = 'America/Chicago'
const fmt = options => new Intl.DateTimeFormat('en-US', { timeZone: ZONE, ...options })
const hourOnly = fmt({ hour: 'numeric' })
const dayHour = fmt({ weekday: 'short', hour: 'numeric' })
const day = fmt({ weekday: 'short' })

const $ = id => document.getElementById(id)

function el(tag, attrs = {}, ...children) {
  const svg = ['svg', 'path', 'line', 'circle', 'text', 'g'].includes(tag)
  const node = svg ? document.createElementNS('http://www.w3.org/2000/svg', tag) : document.createElement(tag)
  for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value)
  node.append(...children)
  return node
}

const note = text => el('p', { class: 'note' }, text)

async function get(path) {
  const response = await fetch(path)
  if (!response.ok) throw new Error(`${path}: ${response.status}`)
  return response.json()
}

function lean(degrees) {
  if (Math.abs(degrees) < 0.05) return 'even'
  return `${Math.abs(degrees).toFixed(1)}° ${degrees > 0 ? 'warm' : 'cold'}`
}

function showAccuracy(rows) {
  if (!rows.length) return $('accuracy').replaceChildren(note('No forecasts have been scored yet.'))

  const max = Math.max(...rows.map(row => row.avg_error_magnitude), 0.1)
  const body = rows.map(row => {
    const bar = el('span')
    bar.style.width = `calc((100% - 3.5rem) * ${row.avg_error_magnitude / max})`
    return el('tr', {},
      el('th', { scope: 'row' }, BUCKETS[row.bucket] ?? row.bucket),
      el('td', {}, el('div', { class: 'bar' }, bar, `${row.avg_error_magnitude.toFixed(1)}°`)),
      el('td', { class: 'num' }, lean(row.avg_error)),
      el('td', { class: 'num count' }, row.num_forecasts.toLocaleString('en-US')))
  })
  $('accuracy').replaceChildren(el('table', { class: 'bars' },
    el('thead', {}, el('tr', {},
      el('th', { scope: 'col' }, 'Made ahead by'),
      el('th', { scope: 'col' }, 'Average miss'),
      el('th', { scope: 'col', class: 'num' }, 'Leans'),
      el('th', { scope: 'col', class: 'num count' }, 'Checked'))),
    el('tbody', {}, ...body)))

  const near = rows.find(row => row.bucket === '0-6')
  const far = rows.find(row => row.bucket === '48+')
  if (near && far) {
    $('answer').textContent = `So far in Milwaukee, forecasts made less than 6 hours ahead miss by ${near.avg_error_magnitude.toFixed(1)}°F on average. Made two or more days ahead, they miss by ${far.avg_error_magnitude.toFixed(1)}°F.`
  }
}

function showForecast(rows) {
  if (rows.length < 2) return $('forecast').replaceChildren(note('No current forecast is available.'))

  const points = rows.map(row => ({ time: new Date(row.valid_at), temp: row.temperature_f }))
  const box = $('forecast')
  const width = box.clientWidth, height = 240
  const left = 36, right = 12, top = 16, bottom = 28

  const temps = points.map(p => p.temp)
  const step = Math.max(...temps) - Math.min(...temps) > 25 ? 10 : 5
  const low = Math.floor((Math.min(...temps) - 1) / step) * step
  const high = Math.ceil((Math.max(...temps) + 1) / step) * step
  const start = +points[0].time, span = +points.at(-1).time - start
  const x = time => left + (time - start) / span * (width - left - right)
  const y = temp => top + (high - temp) / (high - low) * (height - top - bottom)

  const svg = el('svg', { viewBox: `0 0 ${width} ${height}`, role: 'img', tabindex: 0,
    'aria-label': `Temperature forecast, from ${Math.min(...temps)} to ${Math.max(...temps)} degrees. Use the arrow keys to read each hour.` })
  for (let t = low; t <= high; t += step) {
    svg.append(el('line', { class: 'grid', x1: left, x2: width - right, y1: y(t), y2: y(t) }),
      el('text', { x: left - 8, y: y(t) + 4, 'text-anchor': 'end' }, `${t}°`))
  }
  for (const p of points) {
    const hour = hourOnly.format(p.time)
    if (hour !== '12 AM' && hour !== '12 PM') continue
    if (x(p.time) < left + 16 || x(p.time) > width - right - 16) continue
    svg.append(el('text', { x: x(p.time), y: height - 8, 'text-anchor': 'middle' }, hour === '12 AM' ? day.format(p.time) : 'Noon'))
  }
  svg.append(el('path', { class: 'line', d: 'M' + points.map(p => `${x(p.time)},${y(p.temp)}`).join('L') }))

  const cursor = el('g', { visibility: 'hidden' })
  const rule = el('line', { class: 'grid', y1: top, y2: height - bottom })
  const dot = el('circle', { class: 'dot', r: 5 })
  cursor.append(rule, dot)
  svg.append(cursor)
  const tip = el('div', { class: 'tip', hidden: '' })

  let current = 0
  function pick(i) {
    current = Math.min(Math.max(i, 0), points.length - 1)
    const p = points[current], px = x(p.time)
    rule.setAttribute('x1', px); rule.setAttribute('x2', px)
    dot.setAttribute('cx', px); dot.setAttribute('cy', y(p.temp))
    cursor.setAttribute('visibility', 'visible')
    tip.replaceChildren(el('b', {}, `${Math.round(p.temp)}°F`), dayHour.format(p.time))
    tip.hidden = false
    tip.style.left = `${px > width / 2 ? px - tip.offsetWidth - 12 : px + 12}px`
  }
  function clear() { cursor.setAttribute('visibility', 'hidden'); tip.hidden = true }
  function follow(event) {
    const time = start + (event.clientX - svg.getBoundingClientRect().left - left) / (width - left - right) * span
    let best = 0
    points.forEach((p, i) => { if (Math.abs(p.time - time) < Math.abs(points[best].time - time)) best = i })
    pick(best)
  }
  svg.addEventListener('pointermove', follow)
  svg.addEventListener('pointerdown', follow)
  svg.addEventListener('pointerleave', clear)
  svg.addEventListener('focus', () => pick(current))
  svg.addEventListener('blur', clear)
  svg.addEventListener('keydown', event => {
    const move = { ArrowLeft: -1, ArrowRight: 1 }[event.key]
    if (!move) return
    event.preventDefault()
    pick(current + move)
  })

  const open = box.querySelector('details')?.open
  const table = el('details', open ? { open: '' } : {}, el('summary', {}, 'Show as a table'),
    el('table', {},
      el('thead', {}, el('tr', {}, el('th', { scope: 'col' }, 'Hour'), el('th', { scope: 'col', class: 'num' }, 'Temperature'))),
      el('tbody', {}, ...points.map(p => el('tr', {}, el('th', { scope: 'row' }, dayHour.format(p.time)), el('td', { class: 'num' }, `${Math.round(p.temp)}°F`))))))
  box.replaceChildren(el('div', { class: 'chart' }, svg, tip), table)
}

get('/api/accuracy').then(showAccuracy)
  .catch(() => $('accuracy').replaceChildren(note("Couldn't load the accuracy numbers. Try again in a few minutes.")))

get('/api/forecast?hours=48').then(rows => {
  showForecast(rows)
  let width = $('forecast').clientWidth
  addEventListener('resize', () => {
    if ($('forecast').clientWidth === width) return
    width = $('forecast').clientWidth
    showForecast(rows)
  })
}).catch(() => $('forecast').replaceChildren(note("Couldn't load the forecast. Try again in a few minutes.")))

get('/api/health').then(({ latest }) => {
  $('status').textContent = `Last station reading: ${fmt({ weekday: 'short', hour: 'numeric', minute: '2-digit' }).format(new Date(latest))}`
}).catch(() => { $('status').textContent = 'The station data may be out of date.' })
