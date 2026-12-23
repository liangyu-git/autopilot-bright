// Every phrase of the strip. `{stop}`, `{captain}`, `{pr}`, `{n}`, `{all}` and `{note}` are filled in.
// Only languages whose phrases were reviewed one by one, by someone who reads them well; any other gets
// English. A person's own phrases (`flight.words` in the profile) go on top.

export const ENGLISH = {
  welcome: 'Feel free to leave your seat. When we land, the result will be waiting here for you.',
  captain: 'Captain {captain}',
  setup: 'boarding', triage: 'finding the cause',
  prd: 'writing the PRD',
  design: 'designing',
  plan: 'planning the stops',
  build: 'building',
  review: 'reviewing',
  verify: 'verifying',
  pr: 'opening the pull request',
  to: 'to {stop}',
  done: 'arrived at {stop}',
  skipped: 'diverted: {stop} is skipped for now',
  rough: 'turbulence: fixing a failed check',
  hold: 'holding: waiting for CI',
  settling: 'checks passed: making sure no more start',
  paused: 'paused: type “continue” to fly on',
  landed: 'arrived',
  landedPr: 'arrived, PR #{pr} is open',
  unread: 'arrived: type “continue” for the report',
  stopped: 'stopped, needs you: {note}',
  halted: 'stopped, as you asked',
  count: '{n}/{all} stops',
  skips: '{n} skipped',
  skippedMark: ' (skipped)',
  waiting: '{n} to look at: type “decisions”',
  reported: '{n} to look at, in the report',
}

export type Words = typeof ENGLISH

export const WORDS: Record<string, Words> = {
  en: ENGLISH,
  'zh-Hant': {
    welcome: '請放心離開座位。抵達後，結果會留在這裡等你。', captain: 'Captain {captain}',
    setup: '登機中', triage: '追查原因中', prd: '撰寫 PRD 中', design: '設計中', plan: '規劃航線中', build: '實作中', review: '審查中',
    verify: '驗證中', pr: '開 PR 中', to: '前往 {stop}', done: '抵達 {stop}', skipped: '改降：先跳過 {stop}',
    rough: '亂流：檢查沒過，修正中', hold: '盤旋：等 CI', settling: '檢查都通過了，確認沒有其他檢查', paused: '已暫停：輸入「繼續」就接著飛', landed: '已抵達', landedPr: '已抵達，PR #{pr} 開好了', unread: '已抵達：輸入「繼續」看報告',
    stopped: '已停下，需要你處理：{note}', halted: '已照你的要求停下', count: '{n}/{all} 站', skips: '跳過 {n} 站', skippedMark: '（跳過）', waiting: '{n} 個決定可以看看：輸入「看決定」', reported: '{n} 個決定可以看看，見報告',
  },
  'zh-Hans': {
    welcome: '请放心离开座位。抵达后，结果会留在这里等你。', captain: 'Captain {captain}',
    setup: '登机中', triage: '排查原因中', prd: '撰写 PRD 中', design: '设计中', plan: '规划航线中', build: '开发中', review: '审查中',
    verify: '验证中', pr: '创建 PR 中', to: '前往 {stop}', done: '抵达 {stop}', skipped: '改降：先跳过 {stop}',
    rough: '颠簸：检查没过，修复中', hold: '盘旋：等 CI', settling: '检查都通过了，确认没有其他检查', paused: '已暂停：输入“继续”即可接着飞', landed: '已抵达', landedPr: '已抵达，PR #{pr} 已创建', unread: '已抵达：输入“继续”看报告',
    stopped: '已停下，需要你处理：{note}', halted: '已按你的要求停下', count: '{n}/{all} 站', skips: '跳过 {n} 站', skippedMark: '（跳过）', waiting: '{n} 个决定可以看看：输入“看决定”', reported: '{n} 个决定可以看看，见报告',
  },
}

/** The phrases for a language tag: exact, then the same language, then English; the profile's own on top. */
export const wordsFor = (language: string, own: Partial<Words> = {}): Words => {
  const tag = language.toLowerCase().replace('_', '-')
  const chinese = /^zh-(cn|sg|hans)/.test(tag) ? 'zh-Hans' : 'zh-Hant'
  const key = tag.startsWith('zh') ? chinese : tag.split('-')[0]!

  return { ...(WORDS[key] ?? ENGLISH), ...own }
}

export const fill = (text: string, values: Record<string, string | number>): string =>
  text.replace(/\{(\w+)\}/g, (whole, key: string) => String(values[key] ?? whole))
