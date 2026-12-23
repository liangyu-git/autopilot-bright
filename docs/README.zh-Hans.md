<div align="center">

<img src="../.claude-plugin/icon.png" width="96" alt="">

# autopilot

**把一个想法、一项改动或一串 bug 交给 Claude Code，然后离开电脑。**<br>
一个小团队会规划、开发、审查、测试。你回来时 pull request 已经创建好，要不要合并由你决定。

[English](../README.md) · [繁體中文](README.zh-Hant.md) · **简体中文** · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md)

<img src="demo/zh-Hans.svg" width="702" alt="演示动画：输入一个想法，状态栏上方的飞机飞过三站，最后留下一个测试过的 pull request。">

</div>

## 你会得到什么

| 你输入 | 回来时看到 |
|---|---|
| `/autopilot:quick <改动>` | 一项改动、一个 pull request，已经审查和测试过。 |
| `/autopilot:full <想法>` | 一个想法，规划后逐一完成每个 story，全部放在同一个 pull request 里。 |
| `/autopilot:fix <bug>` | 每个 bug 一个 pull request，写明原因，并附上一个修复前会失败的测试。 |

- **按你项目的方式工作**：沿用你的 commit 格式、分支名称、测试和 CI。
- **途中不会问你问题。** 团队自己决定，每个决定都列在 pull request 里，值得你看的排在最前面。
- **合并、部署、花钱，都要你同意才会做。** 也不会动你打开着的文件。

## 安装

你需要 [Claude Code](https://code.claude.com/docs)、git，以及已经用 `gh auth login` 登录的 [GitHub CLI](https://cli.github.com)。你的项目要是 GitHub 上的仓库；如果还不是，`init` 可以帮你创建一个私有的，并带你登录。在 Claude Code 中输入：

```
/plugin marketplace add liangyu-git/autopilot-bright
/plugin install autopilot@autopilot-bright
```

接着 Claude Code 会问要装在哪里：选第一行 **Install for you**。装好就能用，不用重新启动。如果另一个窗口早已开着 Claude Code，在那里输入 `/reload-plugins`。

然后每个项目设置一次。在终端中输入：

```
cd <你的项目>
claude
```

再在 Claude Code 中输入：

```
/autopilot:init
```

它会先问你要用哪种语言，再了解项目的工作方式，在一屏里问你两三个问题（全选推荐的答案也可以），检查你的电脑，最后给你一份简短的引导和第一条命令，直接粘贴就能用。它的脚本靠 [uv](https://docs.astral.sh/uv) 运行，电脑上没有的话会问你要不要安装。

## 第一次飞行

挑一件真正需要做的小事：

```
/autopilot:quick 搜索不到结果时显示提示信息
```

大约半分钟内，状态栏上方会出现一架飞机，这时就可以离开了。只是别让电脑进入睡眠（Mac 可以在另一个终端运行 `caffeinate -i`）。

## 使用方法

**一项改动。** 调整界面、加一个字段、做一个小功能：

```
/autopilot:quick 在分享窗口加一个“复制链接”按钮
```

**一个想法。** 它会写一份简短的规划，拆成几个 story（可以各自完成和测试的小部分），再逐个开发、审查、测试：

```
/autopilot:full 让用户可以导出、导入和分享笔记
```

**Bug。** 可以给 issue 编号或链接、标签、列了 bug 的文件，或直接用文字描述。之后再运行一次，它会处理新的 bug，并回复审查意见：

```
/autopilot:fix #12 #15
/autopilot:fix label:bug
```

**改变主意。** 直接在报告下面写你想改什么，它会更新同一个 pull request。之后才想到的话，写上 pull request 编号，例如 `full` 创建的这个：

```
/autopilot:full PR #12: 也要能导出成 CSV
```

**查看与维护。**

| 命令 | 作用 |
|---|---|
| `/autopilot:status` | 显示每项工作做到哪里，以及尚未关闭的 pull request。 |
| `/autopilot:merge #12` | 合并它，删除它的分支，并把你的文件夹更新到最新。直接说“`合并 #12`”也可以。 |
| `/autopilot:doctor` | 检查你不在时它能不能在这里顺利工作，并说明怎么排除问题。 |
| `/autopilot:init` | 更改你设置时的回答。 |

## 飞机

只有在工作进行时，你自己的状态栏上方才会多一行：

```
🛫 ━━━━● 导出 ━━━━━━━━━━━━━━✈╌╌ ╌╌╌ ╌╌╌ ╌╌╌ ○ 导入 ────○ 分享 ────🏁  1/3 站  🔔 2 个决定可以看看：输入“看决定”
```

| 你看到 | 意思 |
|---|---|
| `●` `○` | 一站是一个 story（用 `fix` 时是一个 bug）：● 已完成，○ 还没到。 |
| 颠簸 | 有检查没过，正在修复。 |
| 盘旋 | Pull request 已创建，正在等 CI，或在确认没有其他检查。 |
| `✕`（跳过） | 这部分需要你提供东西。其他部分会照常做完，报告会写明要提供什么。 |
| `🔔` | 团队已经做了、但你可能想看看的决定。工作不会因此停下来等你。输入“`看决定`”就会逐项说明；说哪些可以，数字就会减少。报告会用同样的编号列出来。 |
| 已暂停 | 你中断了它，或发生了错误。输入“`继续`”。 |
| 已停下，需要你处理 | 要你处理才能继续。原因就写在后面，报告会写明要输入哪一行。 |

飞机那一行支持中文和英文；报告和消息会用你输入时使用的语言。想关掉它：`/autopilot:init 关掉飞机`。

## 回来、停止、继续

- **抵达时**，终端会响一声。报告一开始就写需要你做的事，通常只有一件：决定要不要合并。
- **要停止**，随时输入“`停止这次工作`”。之后再输入一次同样的要求，就会从停下的地方接着做。
- **中断之后**，输入“`继续`”。换了新的终端，先进到项目的文件夹（`cd <你的项目>`），再用 `claude --continue` 启动。

## 遇到问题时

| 情况 | 怎么做 |
|---|---|
| 它说这个项目还没设置 | `/autopilot:init`，再给一次你的要求 |
| 它说这里不是 git 仓库，或没有连到 GitHub | 在项目自己的文件夹输入 `/autopilot:init`：它可以帮你把两样都设置好 |
| 它停下来要求权限 | 回答之后就会继续；没有人回答时，终端会发出提示音。之后用 `/autopilot:doctor`，避免下次再停 |
| 它无法创建 pull request | `gh auth login`，用可以写入这个仓库的账号 |
| 没看到飞机，但工作在进行 | 先退出，再到终端、在项目自己的文件夹依次运行 `claude update`、`claude --continue`。飞机会回来；如果工作停着，输入“`继续`” |
| 其他情况 | `/autopilot:doctor`，还是不行就[反馈问题](https://github.com/liangyu-git/autopilot-bright/issues) |

## 更新与卸载

想自动更新：输入 `/plugin`，到 **Marketplaces** 选 `autopilot-bright`，再选 **Turn on auto-update**。没开的话，有新版本时 autopilot 会在开始工作时提醒你，再自己手动更新。

在终端中输入：

```
claude plugin marketplace update autopilot-bright
claude plugin update autopilot@autopilot-bright
```

重新启动 Claude Code，再到每个项目输入 `/autopilot:update`。要卸载的话，先在每个项目输入 `/autopilot:init 从这个项目移除 autopilot`：它会清掉自己加入的东西，并列出会留下的（分支、pull request、uv）。再到终端输入：

```
claude plugin uninstall autopilot@autopilot-bright
claude plugin marketplace remove autopilot-bright
```

如果没先做这一步就卸载插件，权限规则和 `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` 会留在项目的 `.claude/settings.local.json`，autopilot 的记录会留在 `.git/autopilot`；两者都可以自己删掉。

## 更多

- [工作原理](reference.md)（英文）：团队成员、文件放在哪里、所有设置，以及它如何在无人值守时工作、节省 token。
- [参与开发 autopilot](reference.md#develop)（英文）。

MIT 许可证。团队把规划拆成文档和 story 的做法，灵感来自 [BMad Method](https://github.com/bmad-code-org/BMAD-METHOD)；autopilot 是独立项目，与它没有隶属关系。
