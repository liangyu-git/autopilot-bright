// The words around the strip in each language's demo. The strip, the working line and the captain's
// announcement are the plugin's own: they come from hooks/flight and are not repeated here.
// `captions` follow the scenes of make.mjs: request, stops, turbulence, CI, landing.

export const SCENES = {
  en: {
    request: 'let people export, import and share their notes',
    stops: ['export', 'import', 'share'],
    report: ['Landed. Pull request #12 is open and every check passed.', '1 decision you may want to look at. Nothing else is needed.', 'Merge #12 into main?'],
    captions: ['Give it an idea, then walk away.', 'It plans the work. Each stop is one story.', 'A check failed? It fixes it and flies on.', 'The pull request is open. It waits for CI.', 'You come back to a tested pull request.'],
    alt: 'Demo: a request is typed, a plane flies past three stops above the status line, and a tested pull request is waiting at the end.',
  },
  'zh-Hant': {
    request: '讓使用者可以匯出、匯入和分享筆記',
    stops: ['匯出', '匯入', '分享'],
    report: ['已抵達。PR #12 開好了，所有檢查都通過了。', '有 1 個決定可以看看，其他都不用處理。', '要把 #12 合併到 main 嗎？'],
    captions: ['說出你的想法，就可以離開座位。', '團隊自己規劃，一站就是一個 story。', '檢查沒過？修好再繼續飛。', 'PR 開好了，正在等 CI。', '回來時，測試過的 PR 已經在等你。'],
    alt: '示範動畫：輸入一個想法，狀態列上方的飛機飛過三站，最後留下一個測試過的 pull request。',
  },
  'zh-Hans': {
    request: '让用户可以导出、导入和分享笔记',
    stops: ['导出', '导入', '分享'],
    report: ['已抵达。PR #12 已创建，所有检查都通过了。', '有 1 个决定可以看看，其他都不用处理。', '要把 #12 合并到 main 吗？'],
    captions: ['说出你的想法，就可以离开座位。', '团队自己规划，一站就是一个 story。', '检查没过？修好再继续飞。', 'PR 已创建，正在等 CI。', '回来时，测试过的 PR 已经在等你。'],
    alt: '演示动画：输入一个想法，状态栏上方的飞机飞过三站，最后留下一个测试过的 pull request。',
  },
  ja: {
    request: 'メモの書き出し、読み込み、共有をできるようにして',
    stops: ['書き出し', '読み込み', '共有'],
    report: ['到着しました。PR #12 を作成し、すべてのチェックに通りました。', '見ておくとよい決定が 1 件あります。ほかの作業は不要です。', '#12 を main にマージしますか？'],
    captions: ['アイデアを伝えたら、席を離れて大丈夫。', '計画はおまかせ。経由地 1 つが 1 つのストーリーです。', 'チェックが失敗したら、直して飛び続けます。', 'PR を作成しました。CI の完了を待っています。', '戻るころには、テスト済みの PR が待っています。'],
    alt: 'デモ：アイデアを入力すると、ステータスラインの上を飛行機が 3 つの経由地を通って飛び、最後にテスト済みのプルリクエストが残ります。',
  },
  ko: {
    request: '메모를 내보내고 가져오고 공유할 수 있게 해 줘',
    stops: ['내보내기', '가져오기', '공유'],
    report: ['도착했습니다. PR #12가 열렸고 모든 검사를 통과했습니다.', '살펴볼 만한 결정이 1건 있습니다. 그 밖에 할 일은 없습니다.', '#12를 main에 병합할까요?'],
    captions: ['아이디어를 입력하고 자리를 비우세요.', '계획은 알아서 세웁니다. 경유지 하나가 스토리 하나입니다.', '검사에 실패하면 고치고 계속 날아갑니다.', 'PR을 열었습니다. CI를 기다립니다.', '돌아오면 테스트를 마친 PR이 기다립니다.'],
    alt: '데모: 아이디어를 입력하면 상태 줄 위의 비행기가 세 경유지를 지나고, 마지막에 테스트를 마친 풀 리퀘스트가 남습니다.',
  },
  es: {
    request: 'que se puedan exportar, importar y compartir las notas',
    stops: ['exportar', 'importar', 'compartir'],
    report: ['Aterrizamos. El PR #12 está abierto y superó todas las comprobaciones.', 'Hay 1 decisión que quizá quieras ver. No hace falta nada más.', '¿Fusionar #12 en main?'],
    captions: ['Dale una idea y aléjate del teclado.', 'El equipo planifica el trabajo. Cada escala es una historia.', '¿Falla una comprobación? El equipo lo arregla y sigue volando.', 'El PR está abierto y espera a la CI.', 'Al volver te espera un PR ya probado.'],
    alt: 'Demostración: se escribe una idea, un avión pasa por tres escalas encima de la línea de estado y al final espera un pull request ya probado.',
  },
  fr: {
    request: 'pouvoir exporter, importer et partager ses notes',
    stops: ['exporter', 'importer', 'partager'],
    report: ['Atterri. La PR #12 est ouverte, toutes les vérifications sont passées.', '1 décision mérite peut-être un coup d’œil. Rien d’autre à faire.', 'Fusionner #12 dans main ?'],
    captions: ['Donnez-lui une idée, puis éloignez-vous du clavier.', 'Il planifie le travail. Chaque escale est une story.', 'Une vérification échoue ? Il corrige et reprend son vol.', 'La PR est ouverte et attend la CI.', 'À votre retour, une PR testée vous attend.'],
    alt: 'Démo : on saisit une idée, un avion passe par trois escales au-dessus de la barre d’état, et une pull request testée attend à la fin.',
  },
  de: {
    request: 'Notizen exportieren, importieren und teilen',
    stops: ['Export', 'Import', 'Teilen'],
    report: ['Gelandet. PR #12 ist offen, alle Prüfungen sind bestanden.', '1 Entscheidung zum Ansehen, wenn du magst. Sonst ist nichts zu tun.', '#12 in main mergen?'],
    captions: ['Gib eine Idee ein und mach solange etwas anderes.', 'Es plant die Arbeit. Jeder Stopp ist eine Story.', 'Prüfung fehlgeschlagen? Es behebt den Fehler und fliegt weiter.', 'Der PR ist offen und wartet auf die CI.', 'Wenn du zurückkommst, wartet ein getesteter PR.'],
    alt: 'Demo: Eine Idee wird eingegeben, ein Flugzeug fliegt über der Statuszeile an drei Stopps vorbei, am Ende wartet ein getesteter Pull Request.',
  },
}
