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
  paused: 'paused: type “continue” to fly on',
  landed: 'arrived',
  landedPr: 'arrived, PR #{pr} is open',
  stopped: 'stopped, needs you: {note}',
  count: '{n}/{all} stops',
  skips: '{n} skipped',
  skippedMark: ' (skipped)',
  waiting: '{n} for you to confirm',
}

export type Words = typeof ENGLISH

export const WORDS: Record<string, Words> = {
  en: ENGLISH,
  'zh-Hant': {
    welcome: '請放心離開座位。抵達後，結果會留在這裡等你。', captain: '機長 {captain}',
    setup: '登機中', triage: '追查原因中', prd: '撰寫 PRD 中', design: '設計中', plan: '規劃航線中', build: '實作中', review: '審查中',
    verify: '驗證中', pr: '開 PR 中', to: '前往 {stop}', done: '抵達 {stop}', skipped: '改降：先跳過 {stop}',
    rough: '亂流：檢查沒過，修正中', hold: '盤旋：等 CI', paused: '已暫停：輸入「繼續」就接著飛', landed: '已抵達', landedPr: '已抵達，PR #{pr} 開好了',
    stopped: '已停下，需要你處理：{note}', count: '{n}/{all} 站', skips: '跳過 {n} 站', skippedMark: '（跳過）', waiting: '{n} 項等你確認',
  },
  'zh-Hans': {
    welcome: '请放心离开座位。抵达后，结果会留在这里等你。', captain: '机长 {captain}',
    setup: '登机中', triage: '排查原因中', prd: '撰写 PRD 中', design: '设计中', plan: '规划航线中', build: '开发中', review: '审查中',
    verify: '验证中', pr: '创建 PR 中', to: '前往 {stop}', done: '抵达 {stop}', skipped: '改降：先跳过 {stop}',
    rough: '颠簸：检查没过，修复中', hold: '盘旋：等 CI', paused: '已暂停：输入“继续”即可接着飞', landed: '已抵达', landedPr: '已抵达，PR #{pr} 已创建',
    stopped: '已停下，需要你处理：{note}', count: '{n}/{all} 站', skips: '跳过 {n} 站', skippedMark: '（跳过）', waiting: '{n} 项等你确认',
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
