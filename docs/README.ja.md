<div align="center">

<img src="../.claude-plugin/icon.png" width="96" alt="">

# autopilot

**アイデアや変更内容、またはバグの一覧を Claude Code に渡して、席を離れましょう。**<br>
小さなチームが計画、実装、レビュー、テストまで進めます。戻るころにはプルリクエストができています。マージするかどうかを決めるのはあなたです。

[English](../README.md) · [繁體中文](README.zh-Hant.md) · [简体中文](README.zh-Hans.md) · **日本語** · [한국어](README.ko.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md)

<img src="demo/ja.svg" width="702" alt="デモ：アイデアを入力すると、ステータスラインの上を飛行機が 3 つの経由地を通って飛び、最後にテスト済みのプルリクエストが残ります。">

</div>

<sub>英語版からの翻訳です。不自然な表現があれば、[お知らせください](https://github.com/liangyu-git/autopilot-bright/issues)。</sub>

## できること

| 入力するもの | 戻ったときにあるもの |
|---|---|
| `/autopilot:quick <変更>` | 1 つの変更を 1 つのプルリクエストに。レビューもテストも済んでいます。 |
| `/autopilot:full <アイデア>` | アイデアを計画し、ストーリーごとに実装して、1 つのプルリクエストに。 |
| `/autopilot:fix <バグ>` | バグごとに 1 つのプルリクエスト。原因と、修正前は失敗していたテストが付きます。 |

- **リポジトリのやり方に合わせます**：コミットの形式、ブランチ名、テスト、CI をそのまま使います。
- **途中で質問しません。** チームが判断し、すべての決定をプルリクエストに記載します。確認してほしいものが先頭です。
- **マージするのは、あなたが指示したときだけです。デプロイはせず、お金も使いません。** 開いているファイルに触れることもありません。

## インストール

[Claude Code](https://code.claude.com/docs)、git、そして `gh auth login` でサインイン済みの [GitHub CLI](https://cli.github.com) が必要です。Claude Code で次を入力します。

```
/plugin marketplace add liangyu-git/autopilot-bright
/plugin install autopilot@autopilot-bright
```

再起動しなくても、すぐに使えます。別のウィンドウで Claude Code をすでに開いていた場合は、そこで `/reload-plugins` と入力します。

続いて、プロジェクトごとに一度だけ設定します。ターミナルで：

```
cd <プロジェクト>
claude
```

Claude Code で：

```
/autopilot:init
```

最初に、使う言語を尋ねます。続いてプロジェクトの進め方を読み取り、1 画面分の質問をし（すべておすすめの回答で構いません）、パソコンの環境を確認して、最後に短いガイドと、そのまま貼り付けられる最初のコマンドを示します。スクリプトの実行に使う [uv](https://docs.astral.sh/uv) がない場合は、インストールするかどうかを尋ねます。

## はじめてのフライト

小さくても実際に必要な作業を 1 つ選びます。

```
/autopilot:quick 検索結果がないときにメッセージを表示して
```

30 秒ほどで、ステータスラインの上に飛行機が現れます。もう席を離れて大丈夫です。ただし、パソコンはスリープさせないでください（Mac では別のターミナルで `caffeinate -i`）。

## 使い方

**1 つの変更。** 画面の調整、項目の追加、小さな機能など：

```
/autopilot:quick 共有ダイアログに「リンクをコピー」ボタンを追加して
```

**アイデア。** 短い計画を書き、ストーリー（個別に実装してテストできる小さな単位）に分けて、1 つずつ実装、レビュー、テストします。

```
/autopilot:full メモの書き出し、読み込み、共有をできるようにして
```

**バグ。** issue の番号やリンク、ラベル、一覧を書いたファイル、または普通の文章で渡せます。あとでもう一度実行すると、新しいバグを見つけて処理し、レビューコメントにも対応します。

```
/autopilot:fix #12 #15
/autopilot:fix label:bug
```

**考えが変わったら。** `full` が作成したプルリクエストにフィードバックを伝えると、同じプルリクエストで作業を続けます。

```
/autopilot:full PR #12: CSV にも書き出せるようにして
```

**確認とメンテナンス。**

| コマンド | 内容 |
|---|---|
| `/autopilot:status` | 各作業の進み具合と、開いているプルリクエストを表示します。 |
| `/autopilot:doctor` | あなたがいなくても作業を進められるかを確認し、妨げになるものの直し方を示します。 |
| `/autopilot:init` | 設定時の回答を変更します。 |

## 飛行機

作業中だけ、いつものステータスラインの上に 1 行表示されます。

```
🛫 ━━━━● 書き出し ━━━━━━━━━━━━━━✈╌╌ ╌╌╌ ╌╌╌ ╌╌╌ ○ 読み込み ────○ 共有 ────🏁  1/3 stops  🔔 2 for you to confirm
```

| 表示 | 意味 |
|---|---|
| `●` `○` | 経由地 1 つが 1 つのストーリー（`fix` では 1 つのバグ）です。● は完了、○ はこれから。 |
| turbulence | チェックが失敗し、修正中です。 |
| holding | プルリクエストを作成し、CI を待っています。 |
| `✕` (skipped) | この部分にはあなたの対応が必要です。ほかの部分は先に進み、何が必要かは報告に書かれます。 |
| `🔔` | チームが下した決定のうち、確認しておくとよいものです。作業は止まりません。 |
| paused | あなたが中断したか、エラーが起きました。`続けて` と入力してください。 |
| stopped, needs you | あなたの対応がないと先に進めません。理由はその後ろに、入力するコマンドは報告に書かれます。 |

飛行機の行は英語と中国語に対応しています。報告やメッセージは、あなたが入力した言語で届きます。表示しないようにするには：`/autopilot:init 飛行機を表示しないで`

## 戻る、止める、続ける

- **戻ったときは**、報告の最初にあなたがすべきことが書かれています。多くの場合、マージするかどうかを決めるだけです。
- **止めるには**、Esc を押して `この作業を止めて` と入力します。同じ依頼をもう一度出すと、続きから始めます。
- **中断したあとは**、`続けて` と入力します。新しいターミナルでは、同じフォルダーで `claude --continue` を実行して始めます。

## うまくいかないとき

| 状況 | 対処 |
|---|---|
| このプロジェクトは未設定だと表示される | `/autopilot:init` のあと、もう一度依頼する |
| 許可を求めて止まる | `/autopilot:doctor` |
| プルリクエストを作成できない | リポジトリに書き込めるアカウントで `gh auth login` |
| 作業は進んでいるのに飛行機が出ない | いったん終了し、ターミナルでプロジェクトのフォルダーから `claude update`、`claude --continue` の順に実行する。飛行機が戻ります。作業が止まっていたら `続けて` と入力する |
| そのほか | `/autopilot:doctor`。解決しなければ [issue を作成](https://github.com/liangyu-git/autopilot-bright/issues) |

## 更新と削除

自動で更新するには、`/plugin` と入力し、**Marketplaces** で `autopilot-bright` を選んで **Turn on auto-update** を選択します。オンにしない場合は、新しいバージョンが出ると作業の開始時にお知らせするので、手動で更新してください。

ターミナルで：

```
claude plugin marketplace update autopilot-bright
claude plugin update autopilot@autopilot-bright
```

Claude Code を起動し直し、プロジェクトごとに `/autopilot:update` を入力します。削除するには：

```
claude plugin uninstall autopilot@autopilot-bright
```

`init` が各プロジェクトの `.claude/settings.local.json` に追加した設定（許可ルールと `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`）は残ります。不要であれば、その行を削除してください。

## さらに詳しく

- [仕組み](reference.md)（英語）：チーム、ファイルの保存場所、すべての設定、無人で作業を続ける仕組みとトークンの節約方法。
- [autopilot の開発に参加する](reference.md#develop)（英語）。

MIT ライセンス。計画を文書とストーリーに分ける進め方は [BMad Method](https://github.com/bmad-code-org/BMAD-METHOD) から着想を得ています。autopilot は独立したプロジェクトで、同プロジェクトとの提携関係はありません。
