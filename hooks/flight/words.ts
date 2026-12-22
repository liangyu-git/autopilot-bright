// Every phrase of the strip. `{stop}`, `{captain}`, `{pr}`, `{n}`, `{all}` and `{note}` are filled in.
// A language that is not here is written into the profile (`flight.words`) by init.

export const ENGLISH = {
  welcome: 'feel free to leave your seat. When we land, the result waits here for you.',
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
  skippedMark: '(skipped)',
  waiting: '{n} for you to decide',
}

export type Words = typeof ENGLISH

export const WORDS: Record<string, Words> = {
  en: ENGLISH,
  'zh-Hant': {
    welcome: '請放心離開座位。抵達後，結果會留在這裡等你。', captain: '機長 {captain}',
    setup: '登機中', triage: '找原因中', prd: '寫 PRD', design: '設計中', plan: '規劃航線', build: '寫程式中', review: '審查中',
    verify: '驗證中', pr: '開 PR 中', to: '前往 {stop}', done: '抵達 {stop}', skipped: '改降：{stop} 先跳過',
    rough: '亂流：檢查沒過，修正中', hold: '盤旋：等 CI', paused: '已暫停：輸入「繼續」就接著飛', landed: '已抵達', landedPr: '已抵達，PR #{pr} 開好了',
    stopped: '已停下，需要你：{note}', count: '{n}/{all} 站', skips: '跳過 {n}', skippedMark: '(跳過)', waiting: '{n} 項等你決定',
  },
  'zh-Hans': {
    welcome: '请放心离开座位。抵达后，结果会留在这里等你。', captain: '机长 {captain}',
    setup: '登机中', triage: '查找原因中', prd: '写 PRD', design: '设计中', plan: '规划航线', build: '写代码中', review: '审查中',
    verify: '验证中', pr: '开 PR 中', to: '前往 {stop}', done: '抵达 {stop}', skipped: '改降：{stop} 先跳过',
    rough: '颠簸：检查没过，修复中', hold: '盘旋：等 CI', paused: '已暂停：输入“继续”就接着飞', landed: '已抵达', landedPr: '已抵达，PR #{pr} 开好了',
    stopped: '已停下，需要你：{note}', count: '{n}/{all} 站', skips: '跳过 {n}', skippedMark: '(跳过)', waiting: '{n} 项等你决定',
  },
  ja: {
    welcome: 'どうぞ席を離れてお過ごしください。到着後、結果はここに表示されたままになります。', captain: '機長 {captain}',
    setup: '搭乗中', triage: '原因を調査中', prd: 'PRD を作成中', design: '設計中', plan: '航路を計画中', build: '実装中', review: 'レビュー中',
    verify: '検証中', pr: 'PR を作成中', to: '{stop} へ', done: '{stop} に到着', skipped: '行き先変更：{stop} は後回し',
    rough: '乱気流：失敗したチェックを修正中', hold: '上空待機：CI 待ち', paused: '一時停止：「続けて」と入力で再開', landed: '到着', landedPr: '到着、PR #{pr} を作成済み',
    stopped: '停止中、対応が必要：{note}', count: '{n}/{all} 駅', skips: 'スキップ {n}', skippedMark: '(スキップ)', waiting: '確認待ち {n} 件',
  },
  ko: {
    welcome: '편하게 자리를 비우셔도 됩니다. 도착하면 결과가 여기에 남아 있습니다.', captain: '기장 {captain}',
    setup: '탑승 중', triage: '원인 찾는 중', prd: 'PRD 작성 중', design: '설계 중', plan: '항로 계획 중', build: '구현 중', review: '리뷰 중',
    verify: '검증 중', pr: 'PR 여는 중', to: '{stop}(으)로 이동', done: '{stop} 도착', skipped: '회항: {stop} 건너뜀',
    rough: '난기류: 실패한 검사 수정 중', hold: '선회 중: CI 대기', paused: '일시 정지: “계속”을 입력하면 이어서 진행', landed: '도착', landedPr: '도착, PR #{pr} 열림',
    stopped: '멈춤, 확인 필요: {note}', count: '{n}/{all} 구간', skips: '{n}개 건너뜀', skippedMark: '(건너뜀)', waiting: '결정 대기 {n}건',
  },
  es: {
    welcome: 'pueden levantarse con tranquilidad. Al aterrizar, el resultado les espera aquí.', captain: 'Capitán {captain}',
    setup: 'embarcando', triage: 'buscando la causa', prd: 'escribiendo el PRD', design: 'diseñando', plan: 'planificando la ruta', build: 'programando', review: 'revisando',
    verify: 'verificando', pr: 'abriendo el PR', to: 'hacia {stop}', done: 'llegada a {stop}', skipped: 'desvío: {stop} se omite por ahora',
    rough: 'turbulencia: corrigiendo una prueba', hold: 'en espera: CI', paused: 'en pausa: escribe «continúa»', landed: 'llegamos', landedPr: 'llegamos, PR #{pr} abierto',
    stopped: 'detenido, te necesita: {note}', count: '{n}/{all} escalas', skips: '{n} omitidas', skippedMark: '(omitida)', waiting: '{n} por decidir',
  },
  fr: {
    welcome: 'vous pouvez quitter votre siège. À l’arrivée, le résultat vous attend ici.', captain: 'Commandant {captain}',
    setup: 'embarquement', triage: 'recherche de la cause', prd: 'rédaction du PRD', design: 'conception', plan: 'plan de vol', build: 'développement', review: 'relecture',
    verify: 'vérification', pr: 'ouverture de la PR', to: 'vers {stop}', done: 'arrivée à {stop}', skipped: 'déroutement : {stop} est ignoré',
    rough: 'turbulences : correction en cours', hold: 'en attente de la CI', paused: 'en pause : écrivez « continue »', landed: 'arrivé', landedPr: 'arrivé, PR #{pr} ouverte',
    stopped: 'arrêté, à vous : {note}', count: '{n}/{all} escales', skips: '{n} ignorées', skippedMark: '(ignorée)', waiting: '{n} à décider',
  },
  de: {
    welcome: 'Sie können Ihren Platz verlassen. Nach der Landung wartet das Ergebnis hier.', captain: 'Kapitän {captain}',
    setup: 'Boarding', triage: 'Ursache wird gesucht', prd: 'PRD wird geschrieben', design: 'Entwurf', plan: 'Route wird geplant', build: 'Umsetzung', review: 'Review',
    verify: 'Prüfung', pr: 'PR wird geöffnet', to: 'nach {stop}', done: 'Ankunft: {stop}', skipped: 'umgeleitet: {stop} ausgelassen',
    rough: 'Turbulenzen: Prüfung wird repariert', hold: 'Warteschleife: CI', paused: 'pausiert: „weiter“ eingeben', landed: 'angekommen', landedPr: 'angekommen, PR #{pr} ist offen',
    stopped: 'gestoppt, braucht dich: {note}', count: '{n}/{all} Stopps', skips: '{n} ausgelassen', skippedMark: '(ausgelassen)', waiting: '{n} zu entscheiden',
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
