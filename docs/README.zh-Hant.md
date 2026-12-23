<div align="center">

<img src="../.claude-plugin/icon.png" width="96" alt="">

# autopilot

**把一個想法、一項修改或一串 bug 交給 Claude Code，然後離開電腦。**<br>
一個小團隊會規劃、實作、審查、測試。你回來時 pull request 已經開好，要不要合併由你決定。

[English](../README.md) · **繁體中文** · [简体中文](README.zh-Hans.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md)

<img src="demo/zh-Hant.svg" width="702" alt="示範動畫：輸入一個想法，狀態列上方的飛機飛過三站，最後留下一個測試過的 pull request。">

</div>

## 你會得到什麼

| 你輸入 | 回來時看到 |
|---|---|
| `/autopilot:quick <修改>` | 一項修改、一個 pull request，已經審查和測試過。 |
| `/autopilot:full <想法>` | 一個想法，規劃後逐一完成每個 story，全部放在同一個 pull request 裡。 |
| `/autopilot:fix <bug>` | 每個 bug 一個 pull request，寫明原因，並附上一個修復前會失敗的測試。 |

- **照你專案的方式工作**：沿用你的 commit 格式、分支名稱、測試和 CI。
- **途中不會問你問題。** 團隊自己決定，每個決定都列在 pull request 裡，值得你看的排在最前面。
- **合併、部署、花錢，都要你同意才會做。** 也不會動到你開著的檔案。

## 安裝

你需要 [Claude Code](https://code.claude.com/docs)、git，以及已經用 `gh auth login` 登入的 [GitHub CLI](https://cli.github.com)。你的專案要是 GitHub 上的 repository；如果還不是，`init` 可以幫你建立一個私人的，並帶你登入。在 Claude Code 輸入：

```
/plugin marketplace add liangyu-git/autopilot-bright
/plugin install autopilot@autopilot-bright
```

接著 Claude Code 會問要裝在哪裡：選第一行 **Install for you**。裝好就能用，不用重新啟動。如果另一個視窗早已開著 Claude Code，在那裡輸入 `/reload-plugins`。

接著每個專案設定一次。在終端機輸入：

```
cd <你的專案>
claude
```

然後在 Claude Code 輸入：

```
/autopilot:init
```

它會先問你要用哪種語言，再了解專案的工作方式，在一個畫面問你兩三個問題（全選建議的答案也可以），檢查你的電腦，最後給你一份簡短的引導和第一個指令，直接貼上就能用。它的程式靠 [uv](https://docs.astral.sh/uv) 執行，電腦沒有的話會問你要不要安裝。

## 第一次飛行

挑一件真的需要做的小事：

```
/autopilot:quick 搜尋不到結果時顯示提示訊息
```

大約半分鐘內，狀態列上方會出現一架飛機，這時就可以離開了。只是別讓電腦進入睡眠（Mac 可以在另一個終端機執行 `caffeinate -i`）。

## 使用方式

**一項修改。** 調整畫面、加一個欄位、做一個小功能：

```
/autopilot:quick 在分享視窗加一個「複製連結」按鈕
```

**一個想法。** 它會寫一份簡短的規劃，拆成幾個 story（可以各自完成和測試的小部分），再逐一實作、審查、測試：

```
/autopilot:full 讓使用者可以匯出、匯入和分享筆記
```

**Bug。** 可以給 issue 編號或連結、標籤、列了 bug 的檔案，或直接用文字描述。之後再執行一次，它會處理新的 bug，並回覆審查意見：

```
/autopilot:fix #12 #15
/autopilot:fix label:bug
```

**改變主意。** 直接在報告下面寫你想改什麼，它會更新同一個 pull request。之後才想到的話，寫上 pull request 編號，例如 `full` 開的這個：

```
/autopilot:full PR #12: 也要能匯出成 CSV
```

**查看與維護。**

| 指令 | 作用 |
|---|---|
| `/autopilot:status` | 顯示每項工作做到哪裡，以及還開著的 pull request。 |
| `/autopilot:merge #12` | 合併它、刪除它的分支，並把你的資料夾更新到最新。直接說「`合併 #12`」也可以。 |
| `/autopilot:doctor` | 檢查你不在時它能不能在這裡順利工作，並說明怎麼排除問題。 |
| `/autopilot:init` | 更改你設定時的回答。 |

## 飛機

只有在工作進行時，你自己的狀態列上方才會多一行：

```
🛫 ━━━━● 匯出 ━━━━━━━━━━━━━━✈╌╌ ╌╌╌ ╌╌╌ ╌╌╌ ○ 匯入 ────○ 分享 ────🏁  1/3 站  🔔 2 個決定可以看看：輸入「看決定」
```

| 你看到 | 意思 |
|---|---|
| `●` `○` | 一站是一個 story（用 `fix` 時是一個 bug）：● 已完成，○ 還沒到。 |
| 亂流 | 有檢查沒過，正在修。 |
| 盤旋 | Pull request 開好了，正在等 CI，或在確認沒有其他檢查。 |
| `✕`（跳過） | 這部分需要你提供東西。其他部分會照常做完，報告會寫明要提供什麼。 |
| `🔔` | 團隊已經做了、但你可能想看看的決定。工作不會因此停下來等你。輸入「`看決定`」就會逐項說明；說哪些可以，數字就會減少。報告會用同樣的編號列出來。 |
| 已暫停 | 你中斷了它，或發生錯誤。輸入「`繼續`」。 |
| 已停下，需要你處理 | 要你處理才能繼續。原因就寫在後面，報告會寫明要輸入哪一行。 |

飛機那一行支援中文和英文；報告和訊息會用你輸入時使用的語言。想關掉它：`/autopilot:init 關掉飛機`。

## 回來、停止、繼續

- **抵達時**，終端機會響一聲。報告一開始就寫需要你做的事，通常只有一件：決定要不要合併。
- **要停止**，隨時輸入「`停止這次工作`」。之後再輸入一次同樣的要求，就會從停下的地方接著做。
- **中斷之後**，輸入「`繼續`」。換了新的終端機，先進到專案的資料夾（`cd <你的專案>`），再用 `claude --continue` 開始。

## 遇到問題時

| 狀況 | 怎麼做 |
|---|---|
| 它說這個專案還沒設定 | `/autopilot:init`，再給一次你的要求 |
| 它說這裡不是 git repository，或沒有連到 GitHub | 在專案自己的資料夾輸入 `/autopilot:init`：它可以幫你把兩樣都設定好 |
| 它停下來要求權限 | 回答之後就會繼續；沒有人回答時，終端機會發出提示聲。之後用 `/autopilot:doctor`，避免下次再停 |
| 它無法開 pull request | `gh auth login`，用可以寫入這個 repository 的帳號 |
| 沒看到飛機，但工作有在進行 | 先離開，再到終端機、在專案自己的資料夾依序執行 `claude update`、`claude --continue`。飛機會回來；如果工作停著，輸入「`繼續`」 |
| 其他狀況 | `/autopilot:doctor`，還是不行就[回報問題](https://github.com/liangyu-git/autopilot-bright/issues) |

## 更新與移除

想自動更新：輸入 `/plugin`，到 **Marketplaces** 選 `autopilot-bright`，再選 **Turn on auto-update**。沒開的話，有新版本時 autopilot 會在開始工作時提醒你，再自己手動更新。

在終端機輸入：

```
claude plugin marketplace update autopilot-bright
claude plugin update autopilot@autopilot-bright
```

重新啟動 Claude Code，再到每個專案輸入 `/autopilot:update`。要移除的話，先在每個專案輸入 `/autopilot:init 從這個專案移除 autopilot`：它會清掉自己加入的東西，並列出會留下的（分支、pull request、uv）。再到終端機輸入：

```
claude plugin uninstall autopilot@autopilot-bright
claude plugin marketplace remove autopilot-bright
```

如果沒先做這一步就移除 plugin，權限規則和 `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` 會留在專案的 `.claude/settings.local.json`，autopilot 的紀錄會留在 `.git/autopilot`；兩者都可以自己刪掉。

## 更多

- [運作方式](reference.md)（英文）：團隊成員、檔案放在哪裡、所有設定，以及它如何在你不在時持續工作、節省 token。
- [參與開發 autopilot](reference.md#develop)（英文）。

MIT 授權。團隊把規劃拆成文件和 story 的做法，靈感來自 [BMad Method](https://github.com/bmad-code-org/BMAD-METHOD)；autopilot 是獨立專案，與它沒有隸屬關係。
