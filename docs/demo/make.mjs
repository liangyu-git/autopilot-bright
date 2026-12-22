// Draws the README demos: one animated SVG per language, its strip made by the plugin's own code.
//
//   node docs/demo/make.mjs           write docs/demo/<language>.svg
//   node docs/demo/make.mjs --check   exit 1 when a file is not what this would write
//
// Needs Node 22.18 or later (it runs TypeScript by itself) and no packages. GitHub shows an SVG as a
// picture: no script and no font of its own, so the movement is CSS and every run of text is held
// to its cells whatever font draws it.

import { readFileSync, writeFileSync } from 'node:fs'
import { registerHooks } from 'node:module'

import { SCENES } from './scenes.mjs'

registerHooks({ resolve: (name, context, next) => next(/^\.\/\w+$/.test(name) ? `${name}.ts` : name, context) })
const { announcement, strip, width, work } = await import('../../hooks/flight/strip.ts')

const COLUMNS = 74
const CELL = 9
const ROW = 24
const PAD = 18
const BAR = 34
const W = COLUMNS * CELL + PAD * 2
const FRAME_MS = 400
const COLORS = { success: '#4eba65', warning: '#ffc107', claude: '#e08a6a', text: '#e6e6e6' }

// Scenes in frames. `minutes` is how long each frame lasts for the plane, which creeps in real time;
// where a scene has news, `leg` keeps the plane back so that the longest words fit beside it.
const START = 1_000_000
const TYPING = 8
const at = (from, frames) => Array.from({ length: frames }, (_, i) => from + i)

const flightOf = (language, view, more = {}) => ({
  version: 1, started: START, updated: START, language, words: {}, still: false, captain: 'Captain', checks: [],
  team: { pm: '🧭 PM', po: '📋 PO', dev: '💻 Developer', reviewer: '🔍 Reviewer', captain: '🛫 Captain' },
  ...more,
  view: { stops: [], phase: 'fly', stage: 'build', role: 'dev', since: START, leg: [0.05, 0.6], waiting: 0, pr: null, note: '', ...view },
})

/** What the flight and the session look like, frame by frame; undefined before the run exists. */
const story = (language, { stops: names }) => {
  const stops = (...states) => names.map((name, i) => ({ name, state: states[i] }))
  const scene = (frames, view, { moment = {}, event, caption, minutes = 0.6 } = {}) => at(0, frames).map(i => {
    const now = START + i * minutes * 60_000
    const flight = flightOf(language, view, event ? { event: { ...event, at: event.kind && i < 5 ? now : 0 } } : {})

    return { flight, caption, moment: { now, tick: i, columns: COLUMNS - 4, ...moment } }
  })
  const first = stops('now', 'ahead', 'ahead')
  const second = stops('done', 'now', 'ahead')
  const third = stops('done', 'done', 'now')
  const all = stops('done', 'done', 'done')
  const building = { stage: 'build', role: 'dev', leg: [0.05, 0.6] }
  const reviewing = { stage: 'review', role: 'reviewer', leg: [0.6, 0.9] }

  return [
    ...scene(TYPING + 1, undefined, { caption: 0 }).map(({ caption }) => ({ caption })),
    ...scene(5, { phase: 'gate', stage: 'prd', role: 'pm', leg: [0.05, 0.15] }, { caption: 0, minutes: 3 }),
    ...scene(7, { stops: first, ...building }, { caption: 1 }),
    ...scene(5, { stops: first, ...reviewing }, { caption: 1 }),
    ...scene(6, { stops: second, ...building, leg: [0.02, 0.1] }, { caption: 1, event: { kind: 'done', name: names[0] } }),
    ...scene(8, { stops: second, ...building, leg: [0, 0.03] }, { caption: 2, moment: { isRough: true }, minutes: 0.2 }),
    ...scene(6, { stops: third, ...building, leg: [0.02, 0.1], waiting: 1 }, { caption: 2, event: { kind: 'done', name: names[1] } }),
    ...scene(8, { stops: all, phase: 'hold', stage: 'ci', role: 'captain', leg: [0.8, 0.95], waiting: 1, pr: 12 }, { caption: 3, minutes: 0.25 }),
    ...scene(10, { stops: all, phase: 'landed', stage: 'done', role: 'captain', waiting: 1, pr: 12 }, { caption: 4, moment: { isApplauded: true } }),
    ...scene(10, { stops: all, phase: 'landed', stage: 'done', role: 'captain', waiting: 1, pr: 12 }, { caption: 4 }),
  ]
}

const escape = text => text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
const look = ({ color, dim, bold }) =>
  `fill="${COLORS[color] ?? COLORS.text}"${dim ? ' opacity=".55"' : ''}${bold ? ' font-weight="700"' : ''}`

/** One run of text held to its cells. Lines are drawn, not typed: fonts leave gaps between them. */
const run = (text, column, y, style) => {
  const x = PAD + column * CELL
  if (/^[━─]+$/.test(text)) {
    const thick = text[0] === '━' ? 2.6 : 1.2

    return `<path d="M${x} ${y - 5}h${text.length * CELL}" stroke="${COLORS[style.color] ?? COLORS.text}" stroke-width="${thick}"${style.dim ? ' opacity=".55"' : ''}/>`
  }
  // The plane is the point of the picture: larger than its cell, and never drawn as an emoji.
  if (text === '✈') return `<text x="${x + CELL / 2}" y="${y + 2}" text-anchor="middle" class="plane" ${look(style)}>✈\uFE0E</text>`
  const cells = width(text)

  return `<text x="${x}" y="${y}"${cells > 1 ? ` textLength="${cells * CELL}"` : ''} ${look(style)}>${escape(text)}</text>`
}

/** A row of pieces: split where the drawing changes, spaces left out. */
const row = (pieces, y) => {
  let column = 0
  let out = ''
  for (const { text, ...style } of pieces) {
    for (const part of text.match(/━+|─+|╌+| +|✈|[^━─╌✈ ]+(?: [^━─╌✈ ]+)*/gu) ?? []) {
      if (part.startsWith('╌')) out += `<path d="M${PAD + column * CELL + 1} ${y - 5}h${part.length * CELL}" stroke="${COLORS[style.color] ?? COLORS.text}" stroke-width="1.6" stroke-dasharray="3 1.5"${style.dim ? ' opacity=".55"' : ''}/>`
      else if (part.trim()) out += run(part, column, y, style)
      column += width(part)
    }
  }
  if (column > COLUMNS) throw new Error(`${column} cells in a row of ${COLUMNS}: ${pieces.map(p => p.text).join('')}`)

  return out
}

/** A strip of pictures behind a window `height` high: one step per change, held on the last one without motion. */
const film = (name, frames, y, height, draw) => {
  const shots = []
  const steps = []
  frames.forEach((frame, i) => {
    const drawn = draw(frame, i)
    let shot = shots.indexOf(drawn)
    if (shot < 0) shot = shots.push(drawn) - 1
    if (steps.at(-1)?.shot !== shot) steps.push({ shot, at: i })
  })
  const move = shot => `transform:translateY(${-shot * height}px)`
  const keys = steps.map(step => `${+((step.at / frames.length) * 100).toFixed(3)}%{${move(step.shot)}}`).join('')
  const last = steps.at(-1).shot

  return {
    css: `@keyframes ${name}{${keys}}#${name}{animation:${name} ${(frames.length * FRAME_MS) / 1000}s step-end infinite;${move(steps[0].shot)}}@media(prefers-reduced-motion:reduce){#${name}{animation:none;${move(last)}}}`,
    svg: `<svg y="${y}" width="${W}" height="${height}"><g id="${name}">${shots.map((shot, i) => (shot ? `<g transform="translate(0 ${i * height})">${shot}</g>` : '')).join('')}</g></svg>`,
  }
}

const picture = (language, words) => {
  const command = '/autopilot:full '
  const typed = [...words.request]
  const frames = story(language, words)
  const landed = frames.findIndex(frame => frame.flight?.view.phase === 'landed')
  const top = n => BAR + 8 + n * ROW
  const line = 17
  const tip = announcement(words.request)
  const films = [
    film('ask', frames, top(0), ROW, (_, i) => {
      const shown = typed.slice(0, Math.ceil((typed.length * Math.min(i, TYPING)) / TYPING)).join('')

      return row([{ text: '> ', dim: true }, { text: command, color: 'claude' }, { text: shown }], line)
    }),
    film('say', frames, top(2), ROW * 3, ({ flight }, i) => {
      if (i >= landed) return words.report.map((text, n) => row(n ? [{ text: '   ' + text, bold: n === 2 }] : [{ text: '🛫 ' + text }], line + n * ROW)).join('')
      if (!flight) return ''
      const doing = work(flight)

      return row([{ text: '✶ ', color: 'claude' }, { text: `${doing}…`, color: 'claude' }], line) +
        wrap(`${tip.label}: ${tip.text}`, COLUMNS - 5).map((text, n) => row([{ text: (n ? '     ' : '  ⎿  ') + text, dim: true }], line + (n + 1) * ROW)).join('')
    }),
    film('fly', frames, top(8), ROW, ({ flight, moment }) => (flight ? row(strip(flight, moment), line) : '')),
    film('cap', frames, top(10) + 12, 40, ({ caption }) =>
      `<text x="${W / 2}" y="26" text-anchor="middle" class="cap">${escape(words.captions[caption])}</text>`),
  ]
  const H = top(10) + 60
  const rule = n => row([{ text: '─'.repeat(COLUMNS), dim: true }], top(n) + line)

  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" lang="${language}" aria-label="${escape(words.alt)}">
<!-- Made by docs/demo/make.mjs: change that, not this. -->
<title>${escape(words.alt)}</title>
<style>text{font:15px ui-monospace,SFMono-Regular,Menlo,Consolas,"Liberation Mono",monospace;white-space:pre}.plane{font-size:22px}.cap{font:600 19px system-ui,-apple-system,"Segoe UI",sans-serif;fill:#fff}${films.map(one => one.css).join('')}</style>
<rect x=".5" y=".5" width="${W - 1}" height="${H - 1}" rx="12" fill="#1b1d23" stroke="#5a5f6b"/>
<path d="M1 ${BAR}h${W - 2}" stroke="#343842"/><circle cx="20" cy="17" r="5.5" fill="#ff5f57"/><circle cx="38" cy="17" r="5.5" fill="#febc2e"/><circle cx="56" cy="17" r="5.5" fill="#28c840"/>
${rule(5)}${row([{ text: '> ', dim: true }], top(6) + line)}${rule(7)}${row([{ text: '~/notes  main', dim: true }], top(9) + line)}
<path d="M1 ${top(10) + 8}h${W - 2}" stroke="#343842"/>
${films.map(one => one.svg).join('\n')}
</svg>
`
}

/** Lines of at most `room` cells, broken at spaces, or between characters where a text has none. */
const wrap = (text, room) => {
  const lines = ['']
  for (const part of text.match(/[\u2e80-\uffef][，。、？！：]?|[^\s\u2e80-\uffef]+|\s+/gu)) {
    if (width(lines.at(-1) + part) > room) lines.push('')
    if (lines.at(-1) || part.trim()) lines[lines.length - 1] += part
  }

  return lines
}

const isCheck = process.argv.includes('--check')
let isOld = false
for (const [language, words] of Object.entries(SCENES)) {
  const file = new URL(`./${language}.svg`, import.meta.url)
  const svg = picture(language, words)
  if (!isCheck) writeFileSync(file, svg)
  else if (svg !== (() => { try { return readFileSync(file, 'utf8') } catch { return '' } })()) {
    isOld = true
    console.error(`docs/demo/${language}.svg is out of date: run node docs/demo/make.mjs`)
  }
}
process.exitCode = isOld ? 1 : 0
