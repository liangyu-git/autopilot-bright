import { expect, mock, test } from 'claude-code/testing'

import { isRun } from './commands'
import { announcement, strip, width, work } from './strip'
import type { Flight, Moment, Stop } from './strip'
import { WORDS } from './words'

const START = 1_000_000
const stops: Stop[] = [
  { name: '匯出', state: 'done' },
  { name: '匯入', state: 'now' },
  { name: '分享', state: 'ahead' },
]
const flight = (view: Partial<Flight['view']> = {}, more: Partial<Flight> = {}): Flight => ({
  version: 1, started: START, updated: START, language: 'zh-Hant', words: {}, still: false, captain: 'Captain', team: { dev: '💻 Developer' }, checks: ['npm test'],
  view: { stops, phase: 'fly', stage: 'build', role: 'dev', since: START, leg: [0.05, 0.6], waiting: 0, pr: null, note: '', ...view },
  ...more,
})
const at = (columns: number, more: Partial<Moment> = {}): Moment => ({ now: START + 60_000, tick: 0, columns, ...more })
const words = (one: Flight, moment: Moment) => strip(one, moment).map(piece => piece.text).join('')

/** One of each kind of flight, one test each: a test has five seconds, and a busy CI machine is slow. */
const flown = (language: string): Record<string, Flight> => {
  const many = Array.from({ length: 14 }, (_, i): Stop => ({ name: `A long story title ${i} 很長的名字`, state: i < 5 ? 'done' : i === 5 ? 'skipped' : i === 6 ? 'now' : 'ahead' }))

  return {
    waiting: flight({ waiting: 12 }, { language }), many: flight({ stops: many, waiting: 3 }, { language }), direct: flight({ stops: [] }, { language }),
    holding: flight({ phase: 'hold', pr: 12 }, { language }), landed: flight({ phase: 'landed', pr: 12345, waiting: 2 }, { language }),
    stopped: flight({ phase: 'stopped', note: 'gh is not signed in and nobody is here to sign in\nagain' }, { language }),
    skipping: flight({}, { language, event: { kind: 'skipped', name: '分享'.repeat(20), at: START + 59_000 } }),
  }
}
const moments: Partial<Moment>[] = [{}, { now: START + 10 }, { isRough: true }, { isPaused: true }, { isApplauded: true }]
for (const language of Object.keys(WORDS)) for (const [kind, one] of Object.entries(flown(language))) {
  test(`the row is never wider than the window: ${language}, ${kind}`, async () => {
    for (let columns = 1; columns <= 210; columns += 6) for (const more of moments) for (let tick = 0; tick < 4; tick += 3) {
      const used = width(words(one, at(columns, { ...more, tick })))
      if (used > columns) throw new Error(`${used} cells in ${columns}`)
    }
  })
}

test('every language has every phrase, with the same blanks', async () => {
  const blanks = (text: string) => (text.match(/\{\w+\}/g) ?? []).sort().join()
  for (const [language, phrases] of Object.entries(WORDS)) {
    for (const [key, text] of Object.entries(WORDS.en!)) {
      const mine = (phrases as Record<string, string>)[key]
      if (mine === undefined || blanks(mine) !== blanks(text)) throw new Error(`${language}.${key}`)
    }
  }
})

test('the plane passes a stop only when it is done', async () => {
  const early = words(flight(), at(170))
  const late = words(flight(), at(170, { now: START + 86_400_000 }))
  expect(early).toContain('● 匯出')
  expect(late).toContain('○ 匯入')
  expect(late.indexOf('✈') > early.indexOf('✈')).toBe(true)
  expect(late).toContain('1/3 站')
})

test('a wide window shows the names in full', async () => {
  const named = flight({ stops: [{ name: 'notes export to a CSV file', state: 'now' }, { name: 'notes stats', state: 'ahead' }] })
  expect(words(named, at(190))).toContain('notes export to a CSV file')
  expect(words(named, at(76))).toContain('notes expor…')
})

test('news stands on the route and does not move it', async () => {
  for (const columns of [90, 140, 200]) {
    const calm = words(flight(), at(columns))
    const rough = words(flight(), at(columns, { isRough: true }))
    expect(calm).not.toContain('前往')
    expect(rough).toContain('亂流')
    expect(width(rough)).toBe(width(calm))
  }
  expect(words(flight({ phase: 'landed', pr: 12 }), at(140))).toContain('已抵達，PR #12 開好了')
})

test('a skipped stop says so', async () => {
  const text = words(flight({ stops: [stops[0]!, { name: '分享', state: 'skipped' }, stops[1]!] }), at(170))
  expect(text).toContain('✕ 分享（跳過）')
  expect(text).toContain('1/3 站 · 跳過 1 站')
})

test('no stories is a direct flight, and too many share one line', async () => {
  const direct = words(flight({ stops: [] }), at(120))
  expect(direct).not.toContain('實作中')
  expect(direct).not.toContain('站')
  const crowd = Array.from({ length: 30 }, (_, i): Stop => ({ name: `s${i}`, state: i < 15 ? 'done' : 'ahead' }))
  const text = words(flight({ stops: crowd }), at(120))
  expect(text).toContain('15/30 站')
  expect(text.split('○').length).toBe(1)
})

test('narrower windows drop the names, then the route', async () => {
  expect(words(flight(), at(140))).toContain('分享')
  expect(words(flight(), at(64))).toContain('🏁')
  expect(words(flight(), at(64))).not.toContain('分享')
  expect(words(flight({ waiting: 2 }), at(34))).toContain('✈ 1/3  🔔 2')
  expect(words(flight({ waiting: 2 }), at(44, { isRough: true }))).toBe('✈ 1/3  🔔 2  亂流：檢查沒過，修正中')
})

test('the working line names who does what, and only in flight', async () => {
  expect(work(flight())).toBe('💻 Developer · 實作中 · 匯入')
  expect(work(flight({ phase: 'landed' }))).toBeUndefined()
})

test('the captain speaks the language of the request', async () => {
  expect(announcement('/autopilot:quick 加上匯出').label).toBe('Captain')
  expect(announcement('/autopilot:quick 加上匯出', 'Ava').label).toBe('Captain Ava')
  expect(announcement('/autopilot:quick 这个按钮').label).toBe('Captain')
  expect(announcement('/autopilot:quick Add export', 'Captain').label).toBe('Captain')
  expect(announcement('/autopilot:quick Add export', 'Ava').label).toBe('Captain Ava')
  expect(announcement('/autopilot:quick 这个按钮').text).toContain('请放心')
  expect(announcement('/autopilot:full 让用户可以导出、导入和分享笔记').text).toContain('请放心')
  expect(announcement('/autopilot:full 讓使用者可以匯出、匯入和分享筆記').text).toContain('請放心')
})

test('only reviewed languages are spoken, and English to everyone else', async () => {
  expect(Object.keys(WORDS)).toEqual(['en', 'zh-Hant', 'zh-Hans'])
  for (const language of ['ja', 'ko', 'es', 'fr', 'de', 'pt-BR', '']) expect(words(flight({}, { language }), at(170))).toContain('1/3 stops')
  for (const request of ['メモを共有できるようにして', '메모를 공유할 수 있게 해 줘', 'compartir las notas']) {
    expect(announcement(request).label).toBe('Captain')
  }
  expect(words(flight({}, { language: 'zh-TW' }), at(170))).toContain('站')
  expect(words(flight({ stops: [{ name: 'share', state: 'skipped' }] }, { language: 'en' }), at(170))).toContain('✕ share (skipped)')
})

test('full-width marks take two cells', async () => {
  expect(width('（跳過）')).toBe(8)
  expect(width('：，、。「」')).toBe(12)
})

test('a check ran when it is a command, not when a text speaks of it', async () => {
  const check = 'npm test'
  for (const command of ['npm test', 'cd api && npm test', 'cd api\nCI=1 npm test', '(cd api; npm test)', 'timeout 600 npm test']) {
    if (!isRun(command, check)) throw new Error(command)
  }
  for (const command of [
    'npm test:e2e', 'echo "npm test"', "git commit -m 'fix: run npm test in CI'", 'grep -rn npm test',
    "sh x/run tickets.py decide --by dev --stdin <<'END_OF_TEXT'\ntext: Keep the\nnpm test\nEND_OF_TEXT",
  ]) if (isRun(command, check)) throw new Error(command)
  // The shell reports the last command of a pipe or a list: it says nothing about the check.
  for (const command of ['npm test | tail -40', 'npm test 2>&1 | tail -40', 'npm test || true', 'npm test; echo done', 'npm test\necho done', 'npm test &']) {
    if (isRun(command, check)) throw new Error(command)
  }
  for (const command of ['npm test > tmp/verify.log 2>&1', 'npm test -- -t "a | b"', 'npm test && npm run lint', 'npm test\n']) {
    if (!isRun(command, check)) throw new Error(command)
  }
  expect(isRun("cat <<'EOF' > a\nnpm test\nEOF\nnpm test", check)).toBe(true)
})

const LINE = { text: 'mine 1\nmine 2', isManaged: false, isWorking: true, maxRows: 5, columns: 160 }
const REST = { ...LINE, isWorking: false }

test('from the run to the landing, until the person who saw it writes', async ($, on) => {
  const clock = mock.clock(on, { now: START + 60_000 })
  let focus = 'blurred'
  let held: string | undefined = JSON.stringify(flight())
  let isFailing = false
  // From the top of a checkout git names the folder relative to it.
  on('process.run', () => ({ value: { exitCode: 0, stdout: '.git\n', stderr: '' } }) as never)
  on('session.cwd', () => ({ value: '/repo' }) as never)
  on('session.id', () => ({ value: 'abc' }) as never)
  on('config.list', () => ({ value: [] }) as never)
  on('fs.read', (_, e) => {
    if (held === undefined || !String((e as { path?: string }).path).endsWith('/repo/.git/autopilot/flights/abc.json')) throw new Error('ENOENT')

    return { value: held } as never
  })
  on('fs.remove', () => {
    held = undefined

    return { value: undefined } as never
  })
  on('state.get', () => ({ value: { value: focus, version: 1 } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('tool.call', () => ({ result: {}, isError: isFailing }) as never)
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('prompt.submit', (_, e) => ({ text: e.text }))
  let seen: unknown
  on('ui.render', ($, e) => {
    if (e.component === 'Spinner') seen = e.props
    const { Text } = $.ui.resolve(e)

    return <Text>own lines</Text>
  })
  const shows = async (pattern: RegExp, props = LINE) => {
    const ui = await $.ui.mount({ plugin: 'autopilot', component: 'StatusLine', surface: 'terminal', props })
    const isThere = (await ui.find({ type: 'Text', text: pattern })) !== undefined
    expect((await ui.find({ type: 'Text', text: /own lines/ })) !== undefined).toBe(true)
    await ui.unmount()

    return isThere
  }
  const write = (kind: 'composer' | 'task-notification') => $.prompt.submit({ text: 'hi', wait: false, origin: { kind } } as never)
  const run = (command: string) => $.tool.call({ tool: 'Bash', command } as never)

  held = undefined
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  expect(await shows(/✈/)).toBe(false)

  held = JSON.stringify(flight())
  await run('sh x/run tickets.py mark E01-S02 in-progress')
  expect(await shows(/✈/)).toBe(true)
  expect(await shows(/✈/, { ...LINE, text: '1\n2\n3\n4\n5' })).toBe(false)

  const spinner = await $.ui.mount({ plugin: 'autopilot', component: 'Spinner', surface: 'terminal', props: { word: 'Baking', message: null, suffix: '…', mode: 'thinking' } } as never)
  expect((seen as { word?: string }).word).toContain('Developer')
  await spinner.unmount()

  isFailing = true
  await run('cd x && npm test')
  expect(await shows(/亂流/)).toBe(false) // the new test fails first while something is built
  held = JSON.stringify(flight({ stage: 'verify' }))
  await run('sh x/run tickets.py stage verify')
  await run('cd x && npm test')
  expect(await shows(/亂流/)).toBe(true)
  isFailing = false
  await run('sh x/run tickets.py decide --by dev --text "npm test stays"')
  expect(await shows(/亂流/)).toBe(true)
  await $.turn.complete({ reason: 'answer', turnId: '1', answer: '' } as never)
  expect(await shows(/已暫停/, { ...LINE, isWorking: false })).toBe(false)
  await $.turn.complete({ reason: 'aborted', turnId: '1', answer: '' } as never)
  expect(await shows(/已暫停：輸入「繼續」/, { ...LINE, isWorking: false })).toBe(true)
  await $.turn.start({ text: '', turnId: '2' } as never)
  await run('npm test | tail -40')
  expect(await shows(/亂流/)).toBe(true)
  await run('npm test')
  expect(await shows(/亂流/)).toBe(false)

  // A failure that was there before is noted and left; the next stage starts calm.
  isFailing = true
  await run('npm test')
  isFailing = false
  held = JSON.stringify(flight({ phase: 'hold', stage: 'ci', pr: 12 }))
  await run('sh x/run tickets.py stage ci')
  expect(await shows(/盤旋/)).toBe(true)

  // At rest with nothing in the background: nobody wakes it. scripts/flight.py notes it at each stop.
  held = JSON.stringify(flight({}, { resting: true }))
  await run('sh x/run tickets.py show')
  await $.turn.complete({ reason: 'answer', turnId: '2', answer: '' } as never)
  expect(await shows(/已暫停/, REST)).toBe(true)
  expect(await shows(/已暫停/)).toBe(false)

  held = JSON.stringify(flight({ phase: 'landed', stage: 'done', pr: 12 }))
  await run('sh x/run tickets.py stage done')
  await clock.advance(60_000)
  expect(await shows(/PR #12 開好了/)).toBe(true)
  expect(await shows(/👏/)).toBe(false)
  await write('composer')
  expect(await shows(/PR #12/)).toBe(true)

  focus = 'focused'
  await clock.advance(20_000)
  expect(await shows(/👏/)).toBe(false)
  expect(await shows(/已抵達/, { ...LINE, isWorking: false })).toBe(true)
  await clock.advance(2_000)
  expect(await shows(/👏/, REST)).toBe(true)
  await clock.advance(60_000)
  expect(await shows(/👏/, REST)).toBe(false)
  await write('task-notification')
  expect(await shows(/PR #12/, REST)).toBe(true)
  await write('composer')
  expect(await shows(/PR #12/, REST)).toBe(false)
  expect(held).toBeUndefined()
})

test('a landing nobody has seen waits longer than a day; a run left in flight does not', async ($, on) => {
  mock.clock(on, { now: START + 3 * 86_400_000 })
  let held = ''
  on('process.run', () => ({ value: { exitCode: 0, stdout: '/repo/.git\n', stderr: '' } }) as never)
  on('session.id', () => ({ value: 'abc' }) as never)
  on('config.list', () => ({ value: [] }) as never)
  on('fs.read', () => ({ value: held }) as never)
  on('state.get', () => ({ value: { value: 'focused', version: 1 } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('ui.render', ($, e) => {
    const { Text } = $.ui.resolve(e)

    return <Text>own lines</Text>
  })
  for (const [phase, isThere] of [['landed', true], ['stopped', true], ['fly', false]] as const) {
    held = JSON.stringify(flight({ phase, note: 'gh' }))
    await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
    const ui = await $.ui.mount({ plugin: 'autopilot', component: 'StatusLine', surface: 'terminal', props: REST })
    expect((await ui.find({ type: 'Text', text: /🏁/ })) !== undefined).toBe(isThere)
    await ui.unmount()
  }
})

test('the captain goes by the name the machine gave, or else the team', async ($, on) => {
  mock.clock(on, { now: START })
  const held: Record<string, string> = { '/repo/.autopilot/profile.json': JSON.stringify({ team: { captain: { name: 'Ava' } } }) }
  on('process.run', () => ({ value: { exitCode: 0, stdout: '/repo/.git\n', stderr: '' } }) as never)
  on('session.id', () => ({ value: 'abc' }) as never)
  on('config.list', () => ({ value: [] }) as never)
  on('fs.read', (_, e) => {
    const text = held[String((e as { path?: string }).path)]
    if (text === undefined) throw new Error('ENOENT')

    return { value: text } as never
  })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('prompt.submit', (_, e) => ({ text: e.text }))
  on('ui.tip', () => ({ id: 'own', label: 'Tip', text: '' }) as never)
  const label = async () => ((await $.ui.tip({} as never)) as { label?: string }).label

  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  await $.prompt.submit({ text: '/autopilot:quick Add export', wait: false, origin: { kind: 'composer' } } as never)
  expect(await label()).toBe('Captain Ava')
  held['/repo/.git/autopilot/profile.json'] = JSON.stringify({ user: 'bob' })
  expect(await label()).toBe('Captain Ava')
  held['/repo/.git/autopilot/profile.json'] = JSON.stringify({ team: { captain: { name: 'Kim' } } })
  expect(await label()).toBe('Captain Kim')
})

test('news is said whole or not on the route', async () => {
  const news = ['turbulence: fixing a failed check', 'paused: type “continue” to fly on', 'holding: waiting for CI', 'arrived at import']
  for (let columns = 60; columns <= 220; columns += 2) for (const minutes of [0, 3, 60]) {
    const moment = { now: START + minutes * 60_000 }
    const rows = [
      words(flight({}, { language: 'en' }), at(columns, { ...moment, isRough: true })),
      words(flight({}, { language: 'en' }), at(columns, { ...moment, isPaused: true })),
      words(flight({ phase: 'hold', leg: [0.8, 0.95] }, { language: 'en' }), at(columns, moment)),
      words(flight({}, { language: 'en', event: { kind: 'done', name: 'import', at: moment.now } }), at(columns, moment)),
    ]
    rows.forEach((row, i) => {
      if (!row.includes(news[i]!)) throw new Error(`${columns} columns, ${minutes} minutes: ${row}`)
    })
  }
  expect(words(flight({}, { language: 'en' }), at(160, { isRough: true, now: START + 60 * 60_000 }))).toContain('🏁')
})

test('a folder that becomes a repository during the session gets its plane', async ($, on) => {
  mock.clock(on, { now: START + 60_000 })
  let isRepository = false
  on('process.run', () => ({ value: { exitCode: isRepository ? 0 : 128, stdout: isRepository ? '.git\n' : '', stderr: '' } }) as never)
  on('session.id', () => ({ value: 'abc' }) as never)
  on('session.cwd', () => ({ value: '/repo' }) as never)
  on('config.list', () => ({ value: [] }) as never)
  on('fs.read', () => ({ value: JSON.stringify(flight()) }) as never)
  on('state.get', () => ({ value: { value: 'focused', version: 1 } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('tool.call', () => ({ result: {} }) as never)
  on('ui.render', ($, e) => {
    const { Text } = $.ui.resolve(e)

    return <Text>own lines</Text>
  })
  const isShown = async () => {
    const ui = await $.ui.mount({ plugin: 'autopilot', component: 'StatusLine', surface: 'terminal', props: LINE })
    const found = await ui.find({ type: 'Text', text: /✈/ })
    await ui.unmount()

    return found !== undefined
  }
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  await $.tool.call({ tool: 'Bash', command: 'sh x/run tickets.py new' } as never)
  expect(await isShown()).toBe(false)
  isRepository = true
  await $.tool.call({ tool: 'Bash', command: 'git status' } as never)
  expect(await isShown()).toBe(false)
  await $.tool.call({ tool: 'Bash', command: 'sh x/run tickets.py new' } as never)
  expect(await isShown()).toBe(true)

  // Without a person at a terminal it stays away.
  await $.session.start({ cwd: '/repo', surface: null, isInteractive: false } as never)
  await $.tool.call({ tool: 'Bash', command: 'sh x/run tickets.py new' } as never)
  expect(await isShown()).toBe(false)
})

test('a run found by a Claude that was started again is paused until a turn starts', async ($, on) => {
  mock.clock(on, { now: START + 60_000 })
  let held = JSON.stringify(flight())
  on('process.run', () => ({ value: { exitCode: 0, stdout: '/repo/.git\n', stderr: '' } }) as never)
  on('session.id', () => ({ value: 'abc' }) as never)
  on('config.list', () => ({ value: [] }) as never)
  on('fs.read', () => ({ value: held }) as never)
  on('state.get', () => ({ value: { value: 'focused', version: 1 } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  on('ui.render', ($, e) => {
    const { Text } = $.ui.resolve(e)

    return <Text>own lines</Text>
  })
  const shows = async (pattern: RegExp, props = REST) => {
    const ui = await $.ui.mount({ plugin: 'autopilot', component: 'StatusLine', surface: 'terminal', props })
    const found = await ui.find({ type: 'Text', text: pattern })
    await ui.unmount()

    return found !== undefined
  }
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  expect(await shows(/已暫停：輸入「繼續」/)).toBe(true)
  await $.turn.start({ text: '', turnId: '1' } as never)
  expect(await shows(/已暫停/)).toBe(false)
  held = JSON.stringify(flight({ phase: 'landed', stage: 'done', pr: 12 }))
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  expect(await shows(/已暫停/)).toBe(false)
  expect(await shows(/PR #12 開好了/)).toBe(true)
})

test('it tells waiting for CI from making sure, and a stop the person wanted from one that needs them', async () => {
  const hold = { phase: 'hold', stage: 'pr', pr: 12, leg: [0.8, 0.95] } as const
  expect(words(flight({ ...hold, leg: [0.8, 0.95] }), at(200))).toContain('等 CI')
  const settling = words(flight({ ...hold, leg: [0.8, 0.95] }, { settling: true }), at(200))
  expect(settling).toContain('檢查都通過了')
  expect(settling).not.toContain('等 CI')
  expect(words(flight({ phase: 'stopped', note: 'gh' }), at(200))).toContain('需要你處理：gh')
  const halted = words(flight({ phase: 'stopped', note: '使用者要求停止', asked: true }), at(200))
  expect(halted).toContain('已照你的要求停下')
  expect(halted).not.toContain('需要你處理')
})

test('before the stops are known, and nobody else says it, the row says what is being done', async () => {
  expect(words(flight({ stops: [], stage: 'prd' }), at(120, { isAlone: true }))).toContain('撰寫 PRD 中')
  expect(words(flight({ stops: [], stage: 'prd' }), at(120))).not.toContain('撰寫 PRD 中')
})

test('agents the person stopped leave the run paused', async ($, on) => {
  const clock = mock.clock(on, { now: START + 60_000 })
  let status = 'running'
  on('process.run', () => ({ value: { exitCode: 0, stdout: '/repo/.git\n', stderr: '' } }) as never)
  on('session.id', () => ({ value: 'abc' }) as never)
  on('config.list', () => ({ value: [] }) as never)
  on('fs.read', () => ({ value: JSON.stringify(flight()) }) as never)
  on('state.get', () => ({ value: { value: 'focused', version: 1 } }))
  on('agent.list', () => ({ value: status === 'gone' ? [] : [{ id: 'a', taskStatus: status }] }) as never)
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('ui.render', ($, e) => {
    const { Text } = $.ui.resolve(e)

    return <Text>own lines</Text>
  })
  const isPaused = async () => {
    const ui = await $.ui.mount({ plugin: 'autopilot', component: 'StatusLine', surface: 'terminal', props: REST })
    const found = await ui.find({ type: 'Text', text: /已暫停/ })
    await ui.unmount()

    return found !== undefined
  }
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  await $.turn.start({ text: '', turnId: '1' } as never)
  await $.turn.complete({ reason: 'answer', turnId: '1', answer: '' } as never)
  await clock.advance(20_000)
  expect(await isPaused()).toBe(false)
  status = 'gone'
  await clock.advance(20_000)
  expect(await isPaused()).toBe(true)
})

test('a decision waits until the report is there, and a report that was cut off is asked for', async () => {
  expect(words(flight({ waiting: 1 }), at(200))).toContain('1 個決定可以看看：輸入「看決定」')
  expect(words(flight({ phase: 'landed', waiting: 1 }), at(200))).toContain('1 個決定可以看看，見報告')
  const cutOff = words(flight({ phase: 'landed', pr: 12 }), at(200, { isUnread: true }))
  expect(cutOff).toContain('輸入「繼續」看報告')
  expect(cutOff).not.toContain('開好了')
})

test('four stops keep their names in a window of 130 columns', async () => {
  const names = ['月報指令', '匯出成 CSV', '說明文件更新', '空的月份提示']
  const stops = names.map((name, i) => ({ name, state: (['done', 'now', 'ahead', 'ahead'] as const)[i]! }))
  const row = words(flight({ stops, waiting: 2 }), at(126))
  for (const name of names) expect(row).toContain(name.slice(0, 3))
})

test('after /clear the strip follows the new session', async ($, on) => {
  mock.clock(on, { now: START + 60_000 })
  let id = 'one'
  const held: Record<string, string> = {}
  on('process.run', () => ({ value: { exitCode: 0, stdout: '/repo/.git\n', stderr: '' } }) as never)
  on('session.id', () => ({ value: id }) as never)
  on('config.list', () => ({ value: [] }) as never)
  on('fs.read', (_, e) => {
    const text = held[String((e as { path?: string }).path).replace(/^.*flights\/|\.json$/g, '')]
    if (text === undefined) throw new Error('ENOENT')

    return { value: text } as never
  })
  on('state.get', () => ({ value: { value: 'focused', version: 1 } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('tool.call', () => ({ result: {} }) as never)
  on('prompt.submit', (_, e) => ({ text: e.text }))
  on('ui.render', ($, e) => {
    const { Text } = $.ui.resolve(e)

    return <Text>own lines</Text>
  })
  const isShown = async () => {
    const ui = await $.ui.mount({ plugin: 'autopilot', component: 'StatusLine', surface: 'terminal', props: LINE })
    const found = await ui.find({ type: 'Text', text: /✈/ })
    await ui.unmount()

    return found !== undefined
  }
  const write = () => $.prompt.submit({ text: 'hi', wait: false, origin: { kind: 'composer' } } as never)

  held.one = JSON.stringify(flight())
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  expect(await isShown()).toBe(true)

  id = 'two'
  await write()
  expect(await isShown()).toBe(false)
  held.two = JSON.stringify(flight())
  await $.tool.call({ tool: 'Bash', command: 'sh x/run tickets.py new' } as never)
  expect(await isShown()).toBe(true)

  id = 'one'
  await write()
  expect(await isShown()).toBe(true)
})
