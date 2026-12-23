// The strip as plain functions of the flight's data, the time and the width: no engine, no clock.

import { fill, wordsFor } from './words'
import type { Words } from './words'

export type Piece = { text: string; color?: string; dim?: boolean; bold?: boolean }

export type Stop = { name: string; state: 'ahead' | 'now' | 'done' | 'skipped' }

/** What scripts/flight.py writes. Times are milliseconds since the epoch. */
export type Flight = {
  version: number
  started: number
  updated: number
  language: string
  words: Partial<Words>
  still: boolean
  captain: string
  team: Record<string, string>
  checks: string[]
  /** The session stopped with nothing in the background that would wake it. */
  resting?: boolean
  /** Every check there is has passed, and the run only makes sure that no other starts. */
  settling?: boolean
  event?: { kind: 'done' | 'skipped'; name: string; at: number }
  view: {
    stops: Stop[]
    phase: 'gate' | 'fly' | 'hold' | 'landed' | 'stopped'
    stage: string
    role: string
    since: number
    leg: [number, number]
    waiting: number
    pr: number | null
    note: string
    /** It stopped because the person asked for it. */
    asked?: boolean
  }
}

/** What only this session knows. */
export type Moment = {
  now: number
  tick: number
  columns: number
  isStill?: boolean
  /** A check the run made failed and has not passed since. */
  isRough?: boolean
  /** Claude stopped with nothing running in the background. */
  isPaused?: boolean
  /** The person interrupted the turn that was to end with the report. */
  isUnread?: boolean
  /** No line of Claude's own says what is being done: it rests while an agent works. */
  isAlone?: boolean
  /** The applause for a landing the person is there to see. */
  isApplauded?: boolean
}

const EVENT_MS = 8000
/** Names in full as far as they fit, then cut shorter. */
const NAME_CELLS = [28, 18, 12, 8]
/** News up to this long is said whole beside the plane, or the route gives way; longer news is cut. */
const NEWS_CELLS = 40
/** The leg being flown: long enough, in a wide window, for such news on one side of the plane. */
const LONGEST = 2 * (NEWS_CELLS + 2)

/** Cells a text takes: CJK, full-width forms and emoji are two wide. */
export const width = (text: string): number =>
  [...text].reduce((sum, char) => {
    const code = char.codePointAt(0) ?? 0
    const isWide =
      (code >= 0x1100 && code <= 0x115f) || (code >= 0x2e80 && code <= 0xa4cf) ||
      (code >= 0xac00 && code <= 0xd7a3) || (code >= 0xf900 && code <= 0xfaff) ||
      (code >= 0xfe30 && code <= 0xfe6f) || (code >= 0xff00 && code <= 0xff60) || code >= 0x1f300

    return sum + (isWide ? 2 : 1)
  }, 0)

const total = (pieces: readonly Piece[]): number => pieces.reduce((sum, one) => sum + width(one.text), 0)

export const cut = (text: string, room: number): string => {
  if (width(text) <= room) return text
  let kept = ''
  let used = 0
  for (const char of text) {
    used += width(char)
    if (used > room - 1) break
    kept += char
  }

  return room > 0 ? `${kept}…` : ''
}

const clean = (text: string): string => text.replace(/[\u0000-\u001f\u007f-\u009f]+/g, ' ').trim()

/** Where on its leg the plane is: it creeps on while a stage lasts and never claims the end. */
const along = ({ view }: Flight, now: number): number => {
  const [from, to] = view.leg
  const minutes = Math.max(0, now - view.since) / 60_000

  return from + (to - from) * (1 - Math.exp(-minutes / 4))
}

type Leg = { state: 'flown' | 'skipped' | 'now' | 'ahead'; mark: string; name: string; isDone: boolean }

const legsOf = ({ view }: Flight, words: Words, cells = 0): Leg[] => {
  const isOver = view.phase === 'landed'
  const current = view.stops.findIndex(stop => stop.state === 'now')
  const next = current >= 0 ? current : view.stops.findIndex(stop => stop.state === 'ahead')
  const legs = view.stops.map((stop, index): Leg => ({
    state: stop.state === 'done' ? 'flown' : stop.state === 'skipped' ? 'skipped' : index === next && !isOver ? 'now' : 'ahead',
    mark: stop.state === 'done' ? '●' : stop.state === 'skipped' ? '✕' : '○',
    name: cut(clean(stop.name), cells) + (stop.state === 'skipped' ? words.skippedMark : ''),
    isDone: stop.state === 'done',
  }))

  return [...legs, { state: isOver ? 'flown' : next < 0 ? 'now' : 'ahead', mark: '🏁', name: '', isDone: isOver }]
}

/** Lays a label into a stretch of line, at the end that touches the plane. */
const lay = (air: string, label: Piece | undefined, isAhead: boolean, look: Omit<Piece, 'text'>): Piece[] => {
  if (!label) return [{ text: air, ...look }]
  const text = ` ${cut(label.text, air.length - 2)} `
  const rest = air.length - width(text)

  return isAhead ? [{ ...label, text }, { text: air.slice(air.length - rest), ...look }] : [{ text: air.slice(0, rest), ...look }, { ...label, text }]
}

const line = (flight: Flight, leg: Leg, cells: number, at: number, moment: Moment, news: Piece | undefined): Piece[] => {
  if (leg.state === 'flown') return lay('━'.repeat(cells), news, false, { color: 'success' })
  if (leg.state === 'skipped') return [{ text: '╌'.repeat(cells), color: 'warning' }]
  if (leg.state === 'ahead') return [{ text: '─'.repeat(cells), dim: true }]

  const { phase } = flight.view
  const isStopped = phase === 'stopped'
  const isMoving = !moment.isStill && !moment.isPaused && !isStopped
  const beat = isMoving ? moment.tick : 0
  const isRough = Boolean(moment.isRough) && !isStopped
  const isHolding = phase === 'hold' && !moment.isPaused
  const shake = isRough && isMoving ? [0, 1, 0, -1][beat % 4]! : 0
  const steady = Math.round(at * (cells - 1))
  const cell = Math.max(0, Math.min(cells - 1, steady + shake))
  const air = Array.from({ length: cells }, (_, index) =>
    isRough ? '~-'[(index + beat) % 2]! : isMoving && (index + beat) % 4 === 0 ? ' ' : '╌').join('')
  // The label keeps its side while the plane shakes; with room on neither side it is left out.
  const ahead = cells - steady - 2
  const wanted = news ? width(news.text) + 2 : 0
  const isAhead = ahead >= wanted || ahead >= steady - 1
  const label = news && (isAhead ? ahead : steady - 1) >= 8 ? news : undefined
  const isWarned = isRough || isHolding || isStopped

  return [
    ...lay(isRough ? air.slice(0, cell) : '━'.repeat(cell), isAhead ? undefined : label, false, { color: isRough ? 'warning' : 'success' }),
    { text: isHolding ? '◜◝◞◟'[beat % 4]! : '✈', color: isWarned ? 'warning' : 'claude', bold: true },
    ...lay(air.slice(cell + 1), isAhead ? label : undefined, true, isRough ? { color: 'warning' } : { dim: true }),
  ]
}

/**
 * The route in the room there is. The leg being flown is the long one, so the plane has a way to go
 * and news has a place to stand; the row's length does not depend on either.
 */
const track = (
  flight: Flight, legs: readonly Leg[], moment: Moment, room: number, hasNames: boolean, news: Piece | undefined,
): Piece[] | undefined => {
  const names = legs.map(leg => (hasNames && leg.name ? ` ${leg.name} ` : ''))
  const free = room - 3 - legs.length - 1 - names.reduce((sum, name) => sum + width(name), 0)
  const others = legs.length - 1
  const least = hasNames ? 4 : 3
  const short = others ? Math.min(9, Math.max(least, Math.floor((free - 36) / others))) : 0
  const long = Math.min(LONGEST, free - short * others)
  if (long < (others ? 24 : 16)) return undefined

  const at = along(flight, moment.now)
  // News that would be cut short is worth more than the route: a plainer plan says it whole.
  const steady = Math.round(at * (long - 1))
  const space = legs.some(leg => leg.state === 'now') ? Math.max(long - steady - 2, steady - 1) : long
  if (news && space < Math.min(width(news.text), NEWS_CELLS) + 2) return undefined

  const flying = legs.findIndex(leg => leg.state === 'now')
  const wide = flying >= 0 ? flying : legs.length - 1

  return [
    { text: '🛫 ' },
    ...legs.flatMap((leg, index): Piece[] => [
      ...line(flight, leg, index === wide ? long : short, at, moment, index === wide ? news : undefined),
      { text: leg.mark, ...(leg.state === 'skipped' ? { color: 'warning' } : leg.isDone ? { color: 'success' } : { dim: true }) },
      ...(names[index] ? [{ text: names[index]!, dim: !leg.isDone && leg.state !== 'now' }] : []),
    ]),
  ]
}

const lasted = (since: number, now: number): string => {
  const seconds = Math.max(0, Math.floor((now - since) / 1000))
  const minutes = Math.floor(seconds / 60)

  return minutes >= 60
    ? `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`
    : `${minutes}:${String(seconds % 60).padStart(2, '0')}`
}

const STAGES: Record<string, keyof Words> = {
  setup: 'setup', triage: 'triage', prd: 'prd', design: 'design', plan: 'plan', 'api-gate': 'plan', build: 'build',
  fix: 'build', change: 'build', review: 'review', verify: 'verify', pr: 'pr', ci: 'hold',
}

/** What the row says in words; `isNews` when it is more than "on the way", which the route shows by itself. */
const statusOf = (flight: Flight, words: Words, moment: Moment): Piece & { isNews?: boolean } => {
  const { view, event } = flight
  const say = (key: keyof Words, values: Record<string, string | number> = {}) => fill(words[key], values)
  // Interrupted between the landing and the report: the work is there, and nobody has told about it.
  if (view.phase === 'landed' && moment.isUnread) return { text: say('unread'), color: 'warning', bold: true, isNews: true }
  if (view.phase === 'landed') {
    const text = view.pr ? say('landedPr', { pr: view.pr }) : say('landed')
    const claps = moment.isStill ? 3 : 1 + (moment.tick % 4)

    return { text: moment.isApplauded ? `${text} ${'👏'.repeat(claps)}${'  '.repeat(4 - claps)}` : text, color: 'success', bold: true, isNews: true }
  }
  if (view.phase === 'stopped' && view.asked) return { text: say('halted'), dim: true, isNews: true }
  if (view.phase === 'stopped') {
    const text = say('stopped', { note: clean(view.note) }).replace(/[:：]\s*$/, '')

    return { text, color: 'warning', bold: true, isNews: true }
  }
  if (moment.isPaused) return { text: say('paused'), color: 'warning', bold: true, isNews: true }
  if (moment.isRough) return { text: say('rough'), color: 'warning', bold: true, isNews: true }
  if (event && moment.now - event.at < EVENT_MS) {
    return { text: say(event.kind, { stop: cut(clean(event.name), 24) }), color: event.kind === 'done' ? 'success' : 'warning', bold: true, isNews: true }
  }
  if (view.phase === 'hold') return { text: flight.settling ? say('settling') : `${say('hold')} ${lasted(view.since, moment.now)}`, color: 'warning', bold: true, isNews: true }
  const current = view.stops.find(stop => stop.state === 'now')
  const text = current ? say('to', { stop: cut(clean(current.name), 24) }) : say(STAGES[view.stage] ?? 'build')

  // Before the stops are known, and on a direct flight, the row has nothing else to tell.
  return { text, bold: true, isNews: moment.isAlone && view.stops.length === 0 }
}

/**
 * The one row, never wider than `columns`: the whole route with names, then dots alone, then one
 * line for the whole way, then a plane and two numbers.
 */
export const strip = (flight: Flight, moment: Moment): Piece[] => {
  const { view } = flight
  const { columns } = moment
  const words = wordsFor(flight.language, flight.words)
  if (columns < 1) return []

  const legs = legsOf(flight, words)
  const done = view.stops.filter(stop => stop.state === 'done').length
  const skipped = view.stops.filter(stop => stop.state === 'skipped').length
  const all = view.stops.length
  const gap: Piece = { text: '  ' }
  const status = statusOf(flight, words, moment)
  const counted = all ? fill(words.count, { n: done, all }) + (skipped ? ` · ${fill(words.skips, { n: skipped })}` : '') : ''
  const count: Piece[] = counted ? [gap, { text: counted, dim: true }] : []
  const bell = (text: string): Piece[] => (view.waiting ? [gap, { text: `🔔 ${text}`, color: 'warning' }] : [])
  const isReported = view.phase === 'landed' || view.phase === 'stopped'
  const long = bell(fill(isReported ? words.reported : words.waiting, { n: view.waiting }))
  const short = bell(String(view.waiting))

  const legsDone = done + skipped
  const whole: Leg[] = [{ state: view.phase === 'landed' ? 'flown' : 'now', mark: '🏁', name: '', isDone: view.phase === 'landed' }]
  const overall: Flight = { ...flight, view: { ...view, since: moment.now, leg: [0, 0].map(() => (legsDone + along(flight, moment.now)) / legs.length) as [number, number] } }
  const { isNews, ...said } = status
  const news = isNews ? said : undefined

  const plans = [
    ...NAME_CELLS.map(cells => ({ route: legsOf(flight, words, cells), of: flight, hasNames: true, ring: long })),
    // Names tell more than the words beside the bell.
    ...NAME_CELLS.slice(2).map(cells => ({ route: legsOf(flight, words, cells), of: flight, hasNames: true, ring: short })),
    { route: legs, of: flight, hasNames: false, ring: long },
    { route: legs, of: flight, hasNames: false, ring: short },
    { route: whole, of: overall, hasNames: false, ring: short },
  ]
  for (const plan of plans) {
    const route = track(plan.of, plan.route, moment, columns - total(count) - total(plan.ring), plan.hasNames, news)
    if (route) return [...route, ...count, ...plan.ring]
  }

  const tail: Piece[] = [{ text: all ? `✈ ${done}/${all}` : '✈', color: 'claude', bold: true }, ...short]
  const room = columns - total(tail) - 2
  if (room >= 6) return [...tail, gap, { ...said, text: cut(said.text.trimEnd(), room) }]

  return total(tail) <= columns ? tail : [{ ...tail[0]!, text: cut(tail[0]!.text, columns) }]
}

/** Who is doing what, for the line that animates while Claude works; undefined once it is over. */
export const work = (flight: Flight): string | undefined => {
  const { view } = flight
  if (view.phase === 'landed' || view.phase === 'stopped') return undefined
  const words = wordsFor(flight.language, flight.words)
  const current = view.stops.find(stop => stop.state === 'now')
  const doing = view.phase === 'hold' ? (flight.settling ? words.settling : words.hold) : words[STAGES[view.stage] ?? 'build']

  return `${clean(flight.team[view.role] ?? flight.captain)} · ${doing}${current ? ` · ${cut(clean(current.name), 24)}` : ''}`
}

/** The captain's word as a run takes off, in the language of the request; by name when the user gave one. */
export const announcement = (request: string, name = ''): { label: string; text: string } => {
  const captain = name === 'Captain' ? '' : name
  const words = wordsFor(languageOf(request))

  return { label: fill(words.captain, { captain }).trim(), text: fill(words.welcome, { captain }) }
}

/** Characters that only Simplified Chinese has; scripts/flight.py has the same ones. */
const SIMPLIFIED = /[这们个为会来时说对开关过还进远连录设计认语读请图让导笔记结显页项题类选择创单张链钮编辑变换统权络测试动问错误输点击发标签样应该无闭写词数库护户线级删评论调运务丢报给边处办间经济车东门书买卖长业产从传伤两严乐习乡义乌号员响团园围场块坚声壮备头夹夺奖妇妈孙学宝实审层岁岛师带帮废弃归当忆态总恋恶悬惯战执扩扫抢担拥拦拨损摆摄敌断旧术杀杂条栏树档梦检楼毁毕汇汉沟浏灵炉烧热爱状独环现电画监盘码砖积称稳竞简粮纠红约纪纯纳纸纹练组细织终绍绑绕绘绝继绩续维综绿缀缓缘缩缴罗罚职联脑节获营虑虚补装见观规视览觉订讨训议讯讲许证识诉诊译诚话诞询详诸谁谈谢谱贝负财责败货质购贯贴贵费资赏赖赛赞趋跃转轮软轻载较达迁违迟递逻遗邮郑释针钟钢钥钱铁铃银销锁键镜闪闲闻阅队阳阴阵阶际陆陈险随隐难雾静韩顶顺须顾预领频颜风飞饭饰馆驱验骤鱼鸟麦黄齐龙]/

/** As far as the script of a text tells, and as far as the strip speaks it: anything else is English. */
const languageOf = (text: string): string =>
  /[\u3040-\u30ff\uac00-\ud7af]/.test(text) || !/[\u4e00-\u9fff]/.test(text) ? 'en' : SIMPLIFIED.test(text) ? 'zh-Hans' : 'zh-Hant'
