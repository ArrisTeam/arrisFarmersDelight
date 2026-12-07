# -*- coding: utf-8 -*-
"""McdkLegacyKeepTest - 旧联动接口（ModAttr("arris")）保活的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。**它改了引擎内部的一个数**：start 把引擎清"主人不是现存实体"的组件的周期
（EntityMgrServer.mCheckEntityFrame，缺省 18000 帧 = 10 分钟）改成 300 帧（10 秒），collect 再改回 start 时记下的数——
start 之后**必须调 collect**，不然这一局里每 10 秒清一次（重开游戏才回到缺省）。
    from arrisFarmersDelightScripts.Server.Debug import McdkLegacyKeepTest as T
    return T.mcdk_test_legacy_keep_start()
    return T.mcdk_test_legacy_keep_collect()      # 约 25 秒后
start 记下现在的周期、此刻工厂给的 "arris" 组件、Server/LegacyApi 的定时器已经查过几次（checksAtStart：大于 0 说明
LoadServerAddonScriptsAfter 时起的定时器在跑），再开一个每 WATCH_STEP 秒的观察定时器：看工厂给的组件换没换、三个函数在不在。
collect 停掉观察、还原周期，返回：
- swept / sweeps：这期间工厂给的组件换过没有、换了几次（换过才说明清扫真的来过）；
- gaps：每一次三个函数取不到、到又取得到，隔了几秒（LegacyApi 每秒查一次：都该在 GAP_LIMIT 以内）；
- functions：现在从 CreateModAttr("arris") 取三个函数，是不是 Api/LegacyModAttr 里的那三个；
  openGap：正赶上刚清扫完、还没挂回去时，离最后一次看见它们在过了几秒（这时 functions 是 False，openGap 在 GAP_LIMIT 以内也算过）；
- sameKnifeList：用取到的 ArrisFarmersDelightObtain 拿 "knifeList"，是不是 Shared/Data/Cutting.knifeList 那同一个列表（取不到函数时是 None）；
- checks / rehung：这期间 LegacyApi 的定时器查了几次（约每秒一次）、挂回去几次；frames：这期间过了几帧（每秒约 30）；frame：还原以后的周期。
引擎内部的入口（3.10 内省）：CreateModAttr 这个方法所在模块的全局 game 的 mServerInstance（.cnt 是帧数，.mEntityMgr.mCheckEntityFrame 是周期）。
"""
import time

from .. import LegacyApi
from ..Helpers.Engine import compFactory, levelId
from ...Api import LegacyModAttr
from ...Shared.Data import Cutting

FAST_FRAMES = 300
WATCH_STEP = 0.1
GAP_LIMIT = 1.5
# linkage.md 写给下游的键名和它们该是哪个函数（照抄，不从 LegacyApi 里取）
EXPECTED = (("ArrisFarmersDelightInterface", LegacyModAttr.ArrisFarmersDelightInterface),
            ("ArrisFarmersDelightObtain", LegacyModAttr.ArrisFarmersDelightObtain),
            ("ArrisAddCookingPotRecipe", LegacyModAttr.AddCookingPotRecipe))
_run = {}


def _serverApp():
    method = getattr(compFactory.CreateModAttr, "__func__", compFactory.CreateModAttr)
    return method.__globals__["game"].mServerInstance


def _arris():
    return compFactory.CreateModAttr(LegacyApi.MODATTR_OWNER)


def _functionsOn(modAttr):
    return all(modAttr.GetAttr(key) is func for key, func in EXPECTED)


def _note(run, modAttr, now):
    """记一次看到的组件：新的组件记下来；三个函数在不在，没了从什么时候起、回来时空了几秒。返回它们在不在。"""
    if not any(modAttr is seen for seen in run["seen"]):
        run["seen"].append(modAttr)
    present = _functionsOn(modAttr)
    if present:
        if run["gapFrom"] is not None:
            run["gaps"].append(round(now - run["gapFrom"], 2))
            run["gapFrom"] = None
        run["lastPresent"] = now
    elif run["gapFrom"] is None:
        run["gapFrom"] = now
    return present


def _watch():
    run = _run.get("keep")
    if run:
        _note(run, _arris(), time.time())


def mcdk_test_legacy_keep_start():
    """测试函数：清扫周期改成 FAST_FRAMES，开始观察；约 25 秒后调 collect（必须调：它把周期改回去）。"""
    if "keep" in _run:
        return {"case": "legacy_keep", "ok": False, "error": "already running"}
    app = _serverApp()
    now = time.time()
    modAttr = _arris()
    run = {"frame": app.mEntityMgr.mCheckEntityFrame, "cnt": app.cnt, "seen": [modAttr], "gaps": [], "gapFrom": None,
           "lastPresent": now, "kept": LegacyApi.keepReport(), "started": now}
    present = _functionsOn(modAttr)
    app.mEntityMgr.mCheckEntityFrame = FAST_FRAMES
    run["timer"] = compFactory.CreateGame(levelId).AddRepeatedTimer(WATCH_STEP, _watch)
    _run["keep"] = run
    return {"case": "legacy_keep_start", "ok": present, "functions": present, "frame": run["frame"], "cnt": run["cnt"],
            "checksAtStart": run["kept"]["checks"], "collect_after_seconds": 25}


def mcdk_test_legacy_keep_collect():
    """测试函数：停止观察、把清扫周期改回 start 时的数，返回这期间看到的清扫和挂回去的情况。"""
    run = _run.pop("keep", None)
    if not run:
        return {"case": "legacy_keep", "ok": False, "error": "not started"}
    compFactory.CreateGame(levelId).CancelTimer(run["timer"])
    app = _serverApp()
    app.mEntityMgr.mCheckEntityFrame = run["frame"]
    now = time.time()
    modAttr = _arris()
    functions = _note(run, modAttr, now)
    obtain = modAttr.GetAttr("ArrisFarmersDelightObtain") if functions else None
    kept = LegacyApi.keepReport()
    result = {"case": "legacy_keep", "swept": len(run["seen"]) > 1, "sweeps": len(run["seen"]) - 1, "gaps": run["gaps"],
              "openGap": None if functions else round(now - run["lastPresent"], 2), "functions": functions,
              "sameKnifeList": (obtain("knifeList") is Cutting.knifeList) if obtain else None,
              "checks": kept["checks"] - run["kept"]["checks"], "rehung": kept["rehung"] - run["kept"]["rehung"],
              "frames": app.cnt - run["cnt"], "frame": app.mEntityMgr.mCheckEntityFrame, "seconds": round(now - run["started"], 1)}
    settled = result["sameKnifeList"] is True if functions else result["openGap"] <= GAP_LIMIT
    result["ok"] = bool(result["swept"] and result["rehung"] >= 1 and all(gap <= GAP_LIMIT for gap in run["gaps"]) and settled)
    return result
