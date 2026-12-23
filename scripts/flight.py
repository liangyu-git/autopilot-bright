"""The flight strip's data: what the row above the status line shows while a run is open.

tickets.py calls touch() after every change, so the strip needs nothing from Claude. The file is
autopilot/flights/<session>.json in the clone's git directory; hooks/flight draws it and removes
it once the person has seen the landing. Nothing here may stop a run: touch() never raises.
"""

import contextlib
import os
import re
import time

from common import TEAM, common_dir, load_profile, member, read_json, write_json
from messages import plain

KEEP_DAYS = 14
ENDED = ("done", "stopped")
# How far along its leg a stage is, start and end. The plane creeps between the two and passes a
# stop only when the work is done.
DIRECT = {"setup": (0, 0.08), "prd": (0.05, 0.15), "design": (0.1, 0.2), "plan": (0.1, 0.2), "triage": (0, 0.1),
          "api-gate": (0.1, 0.2), "fix": (0.15, 0.5), "change": (0.15, 0.5), "build": (0.15, 0.5),
          "verify": (0.5, 0.65), "review": (0.65, 0.8), "pr": (0.8, 0.9), "ci": (0.9, 0.95)}
LAST_LEG = {"verify": (0.1, 0.5), "review": (0.1, 0.5), "pr": (0.5, 0.8), "fix": (0.5, 0.8), "ci": (0.8, 0.95)}
STORY = {"in-progress": (0.05, 0.6), "review": (0.6, 0.9)}
# Who is at work in a stage, for the line that animates while Claude works.
ROLES = {"setup": "captain", "triage": "qa", "prd": "pm", "design": "architect", "plan": "po", "api-gate": "po",
         "build": "dev", "fix": "dev", "change": "dev", "review": "reviewer", "verify": "captain"}
# A full run records a stage when it is over: what is being done is the next one.
DOING = {"full": {"setup": "prd", "prd": "design", "design": "plan", "plan": "build"}, "fix": {"setup": "triage"}}
BEFORE_STORIES = ("setup", "prd", "design", "plan", "api-gate")
# Characters that only Simplified Chinese has: none is in Big5. hooks/flight/strip.ts has the same ones.
SIMPLIFIED = set(
    "这们个为会来时说对开关过还进远连录设计认语读请图让导笔记结显页项题类选择创单张链钮编辑变换统权络测试动问错误输点击发标签样应该无闭写词数库护户线级删评论调运务丢报给边处办间经济车东门书买卖长业产从传伤"
    "两严乐习乡义乌号员响团园围场块坚声壮备头夹夺奖妇妈孙学宝实审层岁岛师带帮废弃归当忆态总恋恶悬惯战执扩扫抢担拥拦拨损摆摄敌断旧术杀杂条栏树档梦检楼毁毕汇汉沟浏灵炉烧热爱状独环现电画监盘码砖积称稳竞简粮纠"
    "红约纪纯纳纸纹练组细织终绍绑绕绘绝继绩续维综绿缀缓缘缩缴罗罚职联脑节获营虑虚补装见观规视览觉订讨训议讯讲许证识诉诊译诚话诞询详诸谁谈谢谱贝负财责败货质购贯贴贵费资赏赖赛赞趋跃转轮软轻载较达迁违迟递逻遗"
    "邮郑释针钟钢钥钱铁铃银销锁键镜闪闲闻阅队阳阴阵阶际陆陈险随隐难雾静韩顶顺须顾预领频颜风飞饭饰馆驱验骤鱼鸟麦黄齐龙")


def language_of(text):
    """The language a request is written in, as far as its script tells; None for Latin letters."""
    if re.search(r"[\u3040-\u30ff]", text):
        return "ja"
    if re.search(r"[\uac00-\ud7af]", text):
        return "ko"
    if re.search(r"[\u4e00-\u9fff]", text):
        return "zh-Hans" if SIMPLIFIED & set(text) else "zh-Hant"
    return None


def folder():
    return common_dir() / "autopilot" / "flights"


def session_file(session):
    return folder() / (session + ".json") if re.fullmatch(r"[\w-]+", session or "") else None


def flight_file():
    return session_file(os.environ.get("CLAUDE_CODE_SESSION_ID"))


def now_ms():
    return int(time.time() * 1000)


@contextlib.contextmanager
def locked(path):
    """Subagents fixing bugs in parallel write one flight."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.parent / ".lock", "w", encoding="utf-8") as f:
        try:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX)
        except ImportError:  # Windows: a lost update is drawn right by the next change
            pass
        yield


def write(path, data):
    data["updated"] = now_ms()
    write_json(path, data)


def fresh(profile, language):
    options = profile.get("flight") or {}
    team = {role: member(profile, role) for role in TEAM}
    captain = dict(TEAM["captain"], **((profile.get("team") or {}).get("captain") or {}))
    ci = profile.get("ci") or {}
    spoken = language or options.get("language") or "en"
    own = (options.get("words") or {}) if plain(spoken) == plain(options.get("language")) else {}
    return {"version": 1, "started": now_ms(), "language": spoken,
            "words": own, "still": options.get("motion") is False,
            "captain": captain["name"], "team": team, "waits_for_ci": bool(ci.get("wait_for_checks") or ci.get("command")),
            "checks": [g["run"] for g in profile.get("verify") or [] if g.get("run")]
            + ([ci["command"]] if ci.get("command") else []),
            "route": [], "runs": {}, "landed": False}


def draw(flight):
    """The strip's own fields, worked out from the runs: stops, phase, the leg's progress."""
    runs = list(flight["runs"].values())
    view = {"stops": [], "phase": "fly", "stage": "setup", "since": flight["started"], "leg": [0, 0.05],
            "waiting": sum(r["waiting"] for r in runs), "pr": None, "note": ""}
    if not runs and not flight["route"]:
        return view
    main = max(runs, key=lambda r: r["since"]) if runs else None
    if main:
        view.update(stage=main["stage"], since=main["since"], pr=main["pr"], note=main["note"],
                    asked=bool(main.get("asked")))

    if len(flight["route"]) > 1 or (main and main["mode"] == "fix" and len(runs) > 1):
        named = [r["id"] for r in flight["route"]]
        stops = flight["route"] + [{"id": s, "name": s} for s in flight["runs"] if s not in named]
        left = [s["id"] for s in stops if (flight["runs"].get(s["id"]) or {}).get("stage") not in ENDED]
        open_runs = [i for i in left if i in flight["runs"]]
        # The plane is where somebody works; a pull request that waits for CI waits beside it.
        working = [i for i in open_runs if not waits_for_ci(flight, flight["runs"][i])]
        current = (working or open_runs or [None])[0]
        for stop in stops:
            run = flight["runs"].get(stop["id"])
            state = "ahead" if not run else {"done": "done", "stopped": "skipped"}.get(run["stage"], "ahead")
            if stop["id"] == current:
                state = "now"
                view.update(stage=run["stage"], since=run["since"], leg=list(DIRECT.get(run["stage"], (0.1, 0.5))))
            elif flight["landed"] and state == "ahead":
                state = "skipped"
            view["stops"].append({"name": stop["name"], "state": state})
        view["pr"] = None
        is_end = flight["landed"] or all(s["state"] in ("done", "skipped") for s in view["stops"])
        is_holding = open_runs and not working and len(open_runs) == len(left)
        view["phase"] = "landed" if is_end else "hold" if is_holding else "fly"
        return view

    stories = main["stories"] if main else []
    view["stops"] = [{"name": s["name"], "state": {
        "done": "done", "skipped": "skipped", "blocked": "skipped", "in-progress": "now", "review": "now",
    }.get(s["status"], "ahead")} for s in stories]
    current = next((s for s in stories if s["status"] in STORY), None)
    stage = view["stage"]
    if current:
        view["leg"], view["since"] = list(STORY[current["status"]]), current.get("since") or view["since"]
        view["stage"] = "review" if current["status"] == "review" else "build"
    elif stories:
        view["leg"] = list(LAST_LEG.get(stage, (0, 0.05)))
    else:
        view["leg"] = list(direct(stage, view["pr"]))
        if main and main["mode"] == "full" and stage in BEFORE_STORIES + ("build",):
            view["phase"] = "gate"
    if main and waits_for_ci(flight, main):
        view["phase"] = "hold"
    if stage in ENDED:
        view["phase"] = "landed" if stage == "done" else "stopped"
        if stage == "stopped" and view["stops"]:
            view["leg"] = [0.5, 0.5]
    return view


def waits_for_ci(flight, run):
    return run["stage"] == "ci" or bool(run["stage"] == "pr" and run["pr"] and flight["waits_for_ci"])


def direct(stage, pr):
    # Mending what CI found is close to the end, not back where the building was.
    return DIRECT["pr"] if stage == "fix" and pr else DIRECT.get(stage, (0, 0.1))


def doing(state):
    return DOING.get(state["mode"], {}).get(state["stage"], state["stage"])


def refresh(flight):
    """Draw again and remember what just happened: a stop reached or skipped, and when."""
    before = {i: s["state"] for i, s in enumerate((flight.get("view") or {}).get("stops") or [])}
    view = draw(flight)
    for i, stop in enumerate(view["stops"]):
        if before.get(i) not in (None, stop["state"]) and stop["state"] in ("done", "skipped"):
            flight["event"] = {"kind": stop["state"], "name": stop["name"], "at": now_ms()}
    view["role"] = ROLES.get(view["stage"], "captain")
    flight["view"] = view


def prune():
    for f in folder().glob("*.json"):
        if time.time() - f.stat().st_mtime > KEEP_DAYS * 86400:
            f.unlink()


def change(edit, language=None, is_new=False):
    path = flight_file()
    profile = load_profile(required=False) or {}
    if not path or (profile.get("flight") or {}).get("enabled") is False:
        return
    with locked(path):
        flight = None if is_new else read_json(path)
        if flight is None:
            prune()
            flight = fresh(profile, language)
        edit(flight)
        refresh(flight)
        write(path, flight)


def quietly(call, *args, **kwargs):
    try:
        call(*args, **kwargs)
    except Exception:  # the strip is decoration: a run goes on without it
        if os.environ.get("AUTOPILOT_DEBUG"):
            raise


def touch(state, stories, waiting, is_new=False):
    """After any change to a run. `stories`: its stories in order, as {"id", "title", "status"}."""
    def edit(flight):
        slug = state["slug"]
        old = flight["runs"].get(slug) or {}
        started = {s["id"]: s for s in old.get("stories") or []}
        kept = []
        for s in stories:
            was = started.get(s["id"]) or {}
            since = was.get("since") if was.get("status") == s["status"] else now_ms()
            kept.append({"id": s["id"], "name": s["title"], "status": s["status"], "since": since or now_ms()})
        last = (state.get("history") or [{}])[-1]
        flight["runs"][slug] = {
            "mode": state["mode"], "stage": doing(state), "pr": state.get("pr"), "waiting": waiting,
            "since": old["since"] if old.get("stage") == doing(state) and old.get("pr") == state.get("pr") else now_ms(),
            "note": last.get("note") or "", "asked": bool(last.get("asked")), "stories": kept}
        flight.update(landed=False, settling=False, rang=False)

    def begin():
        path = flight_file()
        flight = read_json(path) if path else None
        view = (flight or {}).get("view") or {}
        # A list of bugs is one flight; anything else that starts is a new one.
        joins = (flight and view.get("phase") != "landed" and state["mode"] == "fix"
                 and all(r["mode"] == "fix" for r in flight["runs"].values()))
        change(edit, state.get("language") or language_of(state.get("request") or ""), is_new=is_new and not joins)

    quietly(begin)


def counted():
    """The runs whose decisions the strip of this session counts."""
    path = flight_file()
    return list(((read_json(path) if path and path.is_file() else None) or {}).get("runs") or [])


def count(slug, waiting):
    """The user agreed with decisions of a run, in whatever window, maybe after its end: only the number changes."""
    def edit():
        for path in folder().glob("*.json"):
            with locked(path):
                flight = read_json(path)
                if flight and slug in (flight.get("runs") or {}):
                    flight["runs"][slug]["waiting"] = waiting
                    flight["view"]["waiting"] = sum(r["waiting"] for r in flight["runs"].values())
                    write_json(path, flight)
    quietly(edit)


def route(stops, language):
    """A list of bugs, before the first is fixed: [(run slug, name)]."""
    def edit(flight):
        flight["route"] = [{"id": i, "name": n} for i, n in stops]
    quietly(change, edit, language or language_of(" ".join(n for _, n in stops)), is_new=True)


def adopt(session, slug):
    """Another session goes on with a run: its strip comes along. The session it leaves keeps its own flight
    while it still conducts another run."""
    def move():
        path, old = flight_file(), session_file(session)
        with locked(folder() / "any"):
            theirs = read_json(old) if old else None
            if not path or not theirs or slug not in theirs["runs"]:
                return
            mine = read_json(path)
            is_flying = mine and (mine.get("view") or {}).get("phase") not in ("landed", "stopped")
            others = any(r["stage"] not in ENDED for s, r in theirs["runs"].items() if s != slug)
            if not is_flying and not others:
                os.replace(old, path)
                return
            if not is_flying:
                mine = dict(theirs, started=now_ms(), route=[], runs={}, landed=False, event=None)
            mine["runs"][slug] = theirs["runs"][slug]
            refresh(mine)
            write(path, mine)
            drop(old, theirs, slug)
    quietly(move)


def leave(session, slug):
    """A run is over without a landing: its folder was removed."""
    def out():
        path = session_file(session)
        with locked(folder() / "any"):
            flight = read_json(path) if path else None
            if flight and slug in flight["runs"]:
                drop(path, flight, slug)
    quietly(out)


def drop(path, flight, slug):
    del flight["runs"][slug]
    flight["route"] = [r for r in flight["route"] if r["id"] != slug]
    if any(r["stage"] not in ENDED for r in flight["runs"].values()) or flight["route"]:
        refresh(flight)
        write(path, flight)
    else:
        path.unlink()


def rest(session, is_awaited):
    """The session stopped: with nothing in the background that ends, nobody wakes it, and the strip says so.
    `is_awaited` tells whether there is, and is asked only when the session has a flight."""
    def note():
        path = session_file(session)
        if not path or not path.is_file():
            return
        is_resting = not is_awaited()
        with locked(path):
            flight = read_json(path)
            if flight and flight.get("resting", False) != is_resting:
                write(path, dict(flight, resting=is_resting))
    quietly(note)


def unreported(session):
    """What `ring` will say when the turn ends; None when there is nothing, or it was said."""
    path = session_file(session)
    flight = (read_json(path) if path and path.is_file() else None) or {}
    view = flight.get("view") or {}
    if view.get("phase") not in ("landed", "stopped") or flight.get("rang", False):
        return None
    return dict(view, language=flight.get("language"), runs=list(flight["runs"]))


def ring(session):
    """The run that has just ended, once: its view, for whoever is not looking. None when there is nothing to say."""
    path = session_file(session)
    if not path or not path.is_file():
        return None
    with locked(path):
        view = unreported(session)
        if view:
            write(path, dict(read_json(path), rang=True))
    return None if view and view.get("asked") else view


def settle(is_settling):
    """Every check that is there has passed, and checks.py only makes sure that no other starts."""
    def note():
        path = flight_file()
        if not path or not path.is_file():
            return
        with locked(path):
            flight = read_json(path)
            if flight and flight.get("settling", False) != is_settling:
                write(path, dict(flight, settling=is_settling))
    quietly(note)


def interrupt(session):
    """The person pressed Esc: nothing goes on until they write, also in a Claude that is started again."""
    rest(session, lambda: False)


def land():
    """Everything on the route is dealt with; what was never started counts as skipped."""
    path = flight_file()
    if path and path.is_file():
        quietly(change, lambda flight: flight.update(landed=True))
