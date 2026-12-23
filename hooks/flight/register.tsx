import type { EngineInterface, Register } from 'claude-code'

import { isRun } from './commands'
import { announcement, strip, work } from './strip'
import type { Flight } from './strip'

const FRAME_MS = 300
/** With the window in the background one frame in this many is drawn. */
const BACKGROUND = 4
/** The file is read when the run changes it, and now and then in case a change was missed. */
const REREAD = 20
const APPLAUSE_MS = 7000
/** How long the landing must have stood before the person until their message puts it away. */
const SEEN_MS = 3000
const DAY_MS = 86_400_000
/** While something is being built its own new test fails first, and that is the plan. */
const TEST_FIRST = ['setup', 'triage', 'build', 'change']

/** Where this clone keeps the flights, and the one of the session the person is in. */
let folder: string | undefined
let file: string | undefined
let flight: Flight | undefined
let tick = 0
let now = 0
let seenAt: number | undefined
let isRough = false
/** The request of an autopilot command just given, until its tip is drawn. */
let request: string | undefined
let isStill = false
let isWorking = false
/** The last turn ended by an interruption or an error, or this session was opened on a run nobody works on yet. */
let isCut = false
/** Whether an agent was at work when the agents were last looked at. */
let hadAgents = false
/** Whether that look already found none of them at work any more. */
let isQuiet = false
/** Whether a person sits at a terminal that can draw the strip. */
let canDraw = false
let timer: { cancel: () => void } | undefined

const isOver = () => flight?.view.phase === 'landed' || flight?.view.phase === 'stopped'

const rest = () => {
  timer?.cancel()
  timer = undefined
}

const clear = () => {
  rest()
  flight = undefined
  seenAt = undefined
  isRough = false
}

const load = async ($: EngineInterface) => {
  if (!file) return
  const text = await $.fs.read(file).catch(() => undefined)
  if (text === undefined) return clear()
  try {
    const read = JSON.parse(text) as Flight
    if (read.version !== 1 || !Array.isArray(read.view?.stops)) return clear()
    // A run that was left behind days ago is no news.
    // A landing waits as long as nobody has seen it.
    const hasEnded = read.view.phase === 'landed' || read.view.phase === 'stopped'
    if (!hasEnded && (await $.clock.now()) - read.updated > DAY_MS && !isWorking) return clear()
    if (flight && flight.started !== read.started) clear()
    // A check that failed and was left as it is belongs to its stage; the next one starts calm.
    if (flight?.view.stage !== read.view.stage) isRough = false
    flight = read
    if (!isOver()) seenAt = undefined
  } catch {
    // Caught between two writes: the next look reads it whole.
  }
}

/** `/clear` and `/resume` put another session in this process, and no start event says so. */
const settle = async ($: EngineInterface) => {
  const current = folder && `${folder}/${await $.session.id()}.json`
  if (current === file) return
  clear()
  file = current
  await load($)
  // Until a turn starts, nothing goes on in a session that was just opened or resumed.
  isCut = flight !== undefined && !isOver()
}

/** Finds the clone's flights; false outside a repository. */
const locate = async ($: EngineInterface): Promise<boolean> => {
  const git = await $.process.run(['git', 'rev-parse', '--git-common-dir'])
  if (git.exitCode !== 0) return false
  // Relative to the session's folder, or absolute in a worktree.
  const own = git.stdout.trim()
  folder = `${/^([\\/]|[A-Za-z]:)/.test(own) ? own : `${await $.session.cwd()}/${own}`}/autopilot/flights`
  const motion = (await $.config.list()).find(row => /reduce.*motion/i.test(row.key))
  isStill = motion?.value === true

  return true
}

/** An agent that ends wakes Claude at once. One the person stopped (Ctrl-C) wakes nobody, and no event tells: with no
 * agent at work and no turn since the look before, the run stands still until they write. */
const watch = async ($: EngineInterface) => {
  if (isWorking || isCut || isOver()) return
  const agents = await $.agent.list()
  if (agents.some(agent => agent.taskStatus === 'running' || agent.taskStatus === 'pending')) {
    hadAgents = true
    isQuiet = false
  } else if (hadAgents) {
    isCut = isQuiet
    isQuiet = true
  }
}

const step = async ($: EngineInterface) => {
  if (!flight) return rest()
  tick += 1
  now = await $.clock.now()
  if (tick % REREAD === 0) {
    await settle($)
    await load($)
    await watch($).catch(() => undefined)
  }
  if (!flight) return $.ui.invalidate('ui.render')
  const focus = (await $.state.get({ plugin: 'engine', key: 'focus' } as const)).value
  if (isOver()) {
    // The report comes after the landing: applaud when it is there to read.
    if (focus !== 'blurred' && !isWorking) seenAt ??= now
    // Applauded and still: nothing moves until the person writes.
    if (seenAt !== undefined && now - seenAt > APPLAUSE_MS) rest()
  } else if (focus === 'blurred' && tick % BACKGROUND !== 0) {
    return
  }
  $.ui.invalidate('ui.render')
}

const fly = async ($: EngineInterface) => {
  now = await $.clock.now()
  if (flight && !timer) timer = $.clock.every(FRAME_MS, () => void step($).catch(() => undefined))
  $.ui.invalidate('ui.render')
}

/** The name the captain was given: in the clone's own profile, or else in the one the team shares. */
const captain = async ($: EngineInterface): Promise<string | undefined> => {
  const own = folder!.replace(/flights$/, 'profile.json')
  for (const path of [own, own.replace(/\.git\/autopilot\/profile\.json$/, '.autopilot/profile.json')]) {
    const text = await $.fs.read(path).catch(() => '{}')
    try {
      const name = JSON.parse(text).team?.captain?.name
      if (name) return name
    } catch {
      // Caught between two writes: the job will do.
    }
  }

  return undefined
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    folder = file = undefined
    clear()
    isCut = false
    canDraw = e.isInteractive && e.surface === 'terminal'
    if (!canDraw) return started
    try {
      if (await locate($)) {
        await settle($)
        if (flight) await fly($)
      }
    } catch {
      folder = file = undefined
    }

    return started
  })

  on('tool.call', { tool: 'Bash' }, async ($, e, next) => {
    const ran = await next(e)
    try {
      // The folder may have become a repository since the session started: init offers to make it one.
      if (!folder && !(canDraw && e.command.includes('tickets.py') && (await locate($)))) return ran
      if (e.command.includes('tickets.py')) {
        await settle($)
        await load($)
        await fly($)
      }
      const check = flight?.checks.find(one => isRun(e.command, one))
      if (flight && check !== undefined && ran.deny === undefined && !TEST_FIRST.includes(flight.view.stage)) {
        isRough = ran.isError === true
      }
    } catch {
      // The strip is decoration: the call's result goes back whatever happens here.
    }

    return ran
  })

  on('turn.start', async ($, e, next) => {
    if (e.agentId === undefined) isCut = hadAgents = isQuiet = false

    return next(e)
  })

  // Resting while an agent or CI works in the background is flying; a turn that was interrupted or
  // died on an error is not, and nothing goes on until the person writes.
  on('turn.complete', async ($, e, next) => {
    if (e.agentId === undefined) isCut = e.reason !== 'answer'
    const ended = await next(e)
    // Whoever is at work now is known before the next look, should they be stopped right away.
    if (e.agentId === undefined && flight && !isCut && !isOver()) {
      const agents = await $.agent.list().catch(() => [])
      hadAgents = agents.some(agent => agent.taskStatus === 'running' || agent.taskStatus === 'pending')
    }

    return ended
  })

  on('prompt.submit', async ($, e, next) => {
    if (folder) {
      const before = file
      await settle($).catch(() => undefined)
      if (file !== before) await fly($).catch(() => undefined)
    }
    // Only the person's own Enter in this terminal: not a notification, a schedule or their phone.
    if (file && isOver() && seenAt !== undefined && e.origin?.kind === 'composer') {
      if ((await $.clock.now()) - seenAt >= SEEN_MS) {
        clear()
        await $.fs.remove(file).catch(() => undefined)
        $.ui.invalidate('ui.render')
      }
    }

    request = /^\/autopilot:(quick|full|fix)\b/.test(e.text) ? e.text : undefined

    return next(e)
  })

  on('ui.tip', async ($, e, next) => {
    if (request === undefined || !file) return next(e)

    return { id: 'autopilot-announcement', ...announcement(request, await captain($)) }
  })

  on('ui.render', { component: 'Spinner' }, async ($, e, next) => {
    const word = flight && work(flight)

    // A message of the engine's own, such as compacting, still stands over the word.
    return next(word ? { ...e, props: { ...e.props, word } } : e)
  })

  on('ui.render', { component: 'StatusLine' }, async ($, e, next) => {
    isWorking = e.props.isWorking
    if (!flight) return next(e)
    // The person's own lines come first: with no row to spare the strip gives way.
    const own = e.props.text ? e.props.text.split('\n').length : 0
    if (e.props.maxRows - own < 1) return next(e)

    const { Box, Text } = $.ui.resolve(e)
    const pieces = strip(flight, {
      now,
      tick,
      columns: e.props.columns - 4,
      isStill: isStill || flight.still,
      isRough,
      isUnread: isCut && !isWorking,
      isAlone: !isWorking,
      isPaused: (isCut || flight.resting === true) && !isWorking,
      isApplauded: seenAt !== undefined && now - seenAt <= APPLAUSE_MS,
    })

    return (
      <Box flexDirection="column">
        <Text wrap="truncate-end">
          {pieces.map(one => (
            <Text color={one.color} dimColor={one.dim} bold={one.bold}>
              {one.text}
            </Text>
          ))}
        </Text>
        {await next(e)}
      </Box>
    )
  })
}
