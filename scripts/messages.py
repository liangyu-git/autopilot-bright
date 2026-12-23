"""What a run tells its user before it starts, in the language they write in.

A sentence is written in English where it is needed, as Text("... %s", value); the other languages are
here, by the English one. Commands, names and paths inside a sentence stay as they are. A language is
added once someone who reads it well has reviewed every sentence; until then its readers get English.
"""

import re

# English: (Traditional Chinese, Simplified Chinese)
CHINESE = {
    # around the sentences
    "%s. Fix: %s": ("%s。解決方法：%s", "%s。解决方法：%s"),
    "autopilot carries on, but look at this:": (
        "autopilot 會繼續執行，不過請留意以下事項：", "autopilot 会继续执行，不过请留意以下事项："),
    "autopilot has work here that is not finished. Type \u201ccontinue\u201d to go on with it, unless another window is "
    "at it, or \u201cstop the run\u201d to end it:": (
        "autopilot 在這裡還有沒做完的工作。輸入「繼續」就接著做（別的視窗正在做的話就不用），輸入「停止這次工作」就結束它：",
        "autopilot 在这里还有没做完的工作。输入“继续”即可接着做（别的窗口正在做的话就不用），输入“停止这次工作”即可结束它："),
    "autopilot has arrived: %s": ("autopilot 已抵達：%s", "autopilot 已抵达：%s"),
    "autopilot needs you: %s": ("autopilot 在等你：%s", "autopilot 在等你：%s"),
    # the plugin
    "autopilot %s is out": ("autopilot 有新版本 %s", "autopilot 有新版本 %s"),
    "when this run is over, in a terminal: claude plugin marketplace update autopilot-bright, then claude plugin "
    "update autopilot@autopilot-bright; start Claude Code again and type /autopilot:update. To get new versions "
    "by themselves: /plugin, Marketplaces, autopilot-bright, Turn on auto-update": (
        "等這次執行結束，在終端機依序執行 claude plugin marketplace update autopilot-bright 和 claude plugin "
        "update autopilot@autopilot-bright，再重新啟動 Claude Code，輸入 /autopilot:update。想自動更新的話：輸入 /plugin，"
        "到 Marketplaces 選 autopilot-bright，再選 Turn on auto-update",
        "等这次运行结束，在终端依次运行 claude plugin marketplace update autopilot-bright 和 claude plugin "
        "update autopilot@autopilot-bright，再重新启动 Claude Code，输入 /autopilot:update。想自动更新的话：输入 /plugin，"
        "到 Marketplaces 选 autopilot-bright，再选 Turn on auto-update"),
    # GitHub
    "can push and open pull requests": ("可以 push，也可以開 pull request", "可以 push，也可以创建 pull request"),
    "gh is not installed, so no run can open a pull request": (
        "還沒安裝 gh，所以無法開 pull request", "还没有安装 gh，所以无法创建 pull request"),
    "install the GitHub CLI (https://cli.github.com), then gh auth login": (
        "安裝 GitHub CLI（https://cli.github.com），再執行 gh auth login",
        "安装 GitHub CLI（https://cli.github.com），再运行 gh auth login"),
    "gh is not signed in, so no run can open a pull request": (
        "gh 還沒登入，所以無法開 pull request", "gh 还没有登录，所以无法创建 pull request"),
    "gh auth login": ("執行 gh auth login", "运行 gh auth login"),
    "the active gh account cannot write to this repository, but %s can": (
        "gh 目前使用的帳號不能寫入這個 repository，但 %s 可以", "gh 当前使用的账号不能写入这个仓库，但 %s 可以"),
    "for this project only, start Claude here with: GH_TOKEN=$(gh auth token --user %s) claude; "
    "or for the whole machine: gh auth switch --user %s": (
        "只想在這個專案使用該帳號，就在這裡用這行啟動 Claude：GH_TOKEN=$(gh auth token --user %s) claude；"
        "想讓整台電腦都切換過去，就執行：gh auth switch --user %s",
        "只想在这个项目使用该账号，就在这里用这行启动 Claude：GH_TOKEN=$(gh auth token --user %s) claude；"
        "想让整台电脑都切换过去，就运行：gh auth switch --user %s"),
    "no signed-in gh account can write to this repository": (
        "gh 登入的帳號都不能寫入這個 repository", "gh 登录的账号都不能写入这个仓库"),
    "gh auth login with an account that can": (
        "執行 gh auth login，登入有寫入權限的帳號", "运行 gh auth login，登录有写入权限的账号"),
    "gh cannot open this repository: runs build and push, but open no pull request": (
        "gh 打不開這個 repository：程式碼會寫好並 push，但不會開 pull request",
        "gh 打不开这个仓库：代码会写好并 push，但不会创建 pull request"),
    "point origin at GitHub, or gh auth login with an account that has access": (
        "把 origin 指向 GitHub，或執行 gh auth login 登入有權限的帳號",
        "把 origin 指向 GitHub，或运行 gh auth login 登录有权限的账号"),
    # the clone
    "git does not know who you are, so every commit fails": (
        "git 不知道你是誰，所以無法 commit", "git 不知道你是谁，所以无法 commit"),
    "git config --global user.name \"...\" and git config --global user.email \"...\"": (
        "執行 git config --global user.name \"...\" 和 git config --global user.email \"...\"",
        "运行 git config --global user.name \"...\" 和 git config --global user.email \"...\""),
    "the repository has no commit yet": ("這個 repository 還沒有任何 commit", "这个仓库还没有任何 commit"),
    "make and push a first commit": ("建立第一個 commit 並 push", "创建第一个 commit 并 push"),
    "there is no remote named origin": ("沒有名為 origin 的 remote", "没有名为 origin 的 remote"),
    "git remote add origin <url>, then push": (
        "執行 git remote add origin <url>，再 push", "运行 git remote add origin <url>，再 push"),
    # the profile
    "the settings are not valid: %s": ("設定有誤：%s", "设置有误：%s"),
    "run /autopilot:init again": ("重新執行 /autopilot:init", "重新运行 /autopilot:init"),
    "origin has no branch %s any more": ("origin 上已經沒有 %s 這個分支", "origin 上已经没有 %s 这个分支"),
    "cannot reach origin": ("連不上 origin", "连不上 origin"),
    "/autopilot:init to choose the base branch again": (
        "執行 /autopilot:init，重新選擇基準分支", "运行 /autopilot:init，重新选择基准分支"),
    "check the network and your git sign-in": (
        "檢查網路連線，以及 git 的登入狀態", "检查网络连接，以及 git 的登录状态"),
    "the task folder %s cannot be written": ("無法寫入工作資料夾 %s", "无法写入工作文件夹 %s"),
    "/autopilot:init to choose another folder": (
        "執行 /autopilot:init，改用別的資料夾", "运行 /autopilot:init，换一个文件夹"),
    "no check is set, so only the CI of the pull request tests what a run builds": (
        "這個專案沒有設定任何檢查，做出來的東西只能靠 pull request 的 CI 測試",
        "这个项目没有设置任何检查，做出来的东西只能靠 pull request 的 CI 测试"),
    "no check is set, so nothing proves that what a run builds works": (
        "這個專案沒有設定任何檢查，無法確認做出來的東西能不能用",
        "这个项目没有设置任何检查，无法确认做出来的东西能不能用"),
    "/autopilot:init to name the command that tests this project": (
        "執行 /autopilot:init，告訴它測試這個專案要用什麼指令",
        "运行 /autopilot:init，告诉它测试这个项目要用什么命令"),
    "%s is not installed here, and the check \"%s\" uses it": (
        "這台電腦沒有安裝 %s，但檢查「%s」會用到", "这台电脑没有安装 %s，但检查“%s”会用到"),
    "install %s, or /autopilot:init to change the check": (
        "安裝 %s，或執行 /autopilot:init 更改檢查", "安装 %s，或运行 /autopilot:init 更改检查"),
    # what changed since init
    "the git email changed since init, from %s to %s": (
        "git 的 email 和初次設定時不同，從 %s 變成了 %s", "git 的邮箱和初次设置时不同，从 %s 变成了 %s"),
    "when that was not meant: git config user.email %s": (
        "如果不是你改的，執行 git config user.email %s", "如果不是你改的，运行 git config user.email %s"),
    "the repository's Claude hooks stop a run at: %s": (
        "這個 repository 的 Claude hooks 會讓工作停在：%s", "这个仓库的 Claude hooks 会让工作停在：%s"),
    "the repository's Claude hooks changed since init and now stop: %s": (
        "初次設定後，這個 repository 的 Claude hooks 有變動，現在會擋下：%s",
        "初次设置后，这个仓库的 Claude hooks 有变动，现在会拦下：%s"),
    "/autopilot:doctor": ("執行 /autopilot:doctor", "运行 /autopilot:doctor"),
    "the project's test commands or CI changed since init; this run still uses the checks saved then": (
        "初次設定後，專案的測試指令或 CI 有變動；這次仍會使用當時存下的檢查",
        "初次设置后，项目的测试命令或 CI 有变动；这次仍会使用当时保存的检查"),
    "/autopilot:update": ("執行 /autopilot:update", "运行 /autopilot:update"),
    # the user's own folder
    "your folder %s was on this branch; its files are as they were, but it is on no branch now, because the work goes on there": (
        "你的資料夾 %s 原本在這個分支上；檔案都沒有變，只是現在不在任何分支上，因為工作要在這個分支繼續",
        "你的文件夹 %s 原本在这个分支上；文件都没有变，只是现在不在任何分支上，因为工作要在这个分支继续"),
    "git switch %s": ("要回到原本的分支，執行 git switch %s", "要回到原来的分支，运行 git switch %s"),
    # the steps a hook may stop (rehearse.py)
    "start a task": ("開始工作", "开始工作"),
    "commit": ("commit", "commit"),
    "push the task branch": ("push 工作分支", "push 工作分支"),
    "push after a rebase": ("rebase 後的 push", "rebase 后的 push"),
    "fetch the base": ("抓取基準分支", "获取基准分支"),
    "rebase onto the base": ("rebase 到基準分支", "rebase 到基准分支"),
    "see whether two fixes merge together": ("檢查兩個修正能不能一起合併", "检查两个修复能不能一起合并"),
    "open a draft pull request": ("開 pull request 草稿", "创建 pull request 草稿"),
    "read a pull request": ("讀取 pull request", "读取 pull request"),
    "wait for the checks": ("等待 CI 檢查", "等待 CI 检查"),
    "mark ready": ("把 pull request 標為可審查", "把 pull request 标为可审查"),
    "comment on a pull request": ("在 pull request 留言", "在 pull request 留言"),
    "record a decision": ("記錄決定", "记录决定"),
    "finish the task": ("結束工作", "结束工作"),
    "write the diff for the reviewer": ("寫出要審查的差異", "写出要审查的差异"),
    "list the files": ("列出檔案", "列出文件"),
    "add files to a commit": ("把檔案加入 commit", "把文件加入 commit"),
    "delete a file": ("刪除檔案", "删除文件"),
    "find a browser": ("尋找瀏覽器", "查找浏览器"),
    "upload the screenshots": ("上傳擷取的畫面", "上传截图"),
    "take a screenshot": ("擷取畫面", "截取屏幕"),
    "start the project's own server": ("啟動專案的伺服器", "启动项目的服务器"),
}


class Text(str):
    """An English sentence that remembers what it was made of, so that it can be said in another language."""

    def __new__(cls, english, *values):
        told = tuple("; ".join(v) if isinstance(v, list) else v for v in values)
        text = super().__new__(cls, english % told if told else english)
        text.english, text.values = english, values
        return text


def plain(tag):
    """A language tag without its region: zh-Hant, zh-Hans, or the bare language."""
    tag = (tag or "").lower().replace("_", "-")
    if tag.startswith("zh"):
        return "zh-Hans" if re.match("zh-(cn|sg|hans)", tag) else "zh-Hant"
    return tag.split("-")[0] or "en"


def say(text, language):
    """A sentence, and the sentences and lists in it, in a language; English where there is no other."""
    english, values = getattr(text, "english", text), getattr(text, "values", ())
    language = plain(language)
    if is_chinese(language) and english in CHINESE:
        english = CHINESE[english][language == "zh-Hans"]

    def fill(value):
        if isinstance(value, list):
            return ("、" if is_chinese(language) else "; ").join(say(v, language) for v in value)
        return say(value, language) if isinstance(value, str) else value

    return english % tuple(fill(v) for v in values) if values else english


def is_chinese(language):
    return plain(language).startswith("zh")


def with_fix(detail, fix, language):
    """What is wrong and what to do about it."""
    told = say(Text("%s. Fix: %s", detail, fix), language)
    # A name keeps its spelling at the start of a sentence, and Chinese has no capitals to give.
    begins = getattr(detail, "english", detail)
    is_name = begins.startswith("%") or begins.split(" ")[0] in ("gh", "git", "origin", "autopilot")
    return told if is_name or is_chinese(language) else told[:1].upper() + told[1:]
