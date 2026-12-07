# -*- coding: utf-8 -*-
# runner: both
"""旧联动接口保活（Server/LegacyApi.py）。

"arris" 不是真的实体：引擎每 18000 帧（10 分钟）清一次"主人不是现存实体"的组件，之后 CreateModAttr("arris") 给的是一个新的空组件，
三个函数都取不到（3.10 实机）。LegacyApi 导入时挂一次，LoadServerAddonScriptsAfter 起一个每秒的定时器：工厂这会儿给的组件上
三个键一个都取不到，就三个都挂回去。这里用一个会"清扫"的假工厂：清扫之后下一次 CreateModAttr("arris") 给新的空组件。
后半是游戏内自检 Server/Debug/McdkLegacyKeepTest 的两半对着假引擎跑一遍（字段名、判定、还原周期）。
"""
from __future__ import print_function

import io
import os
import sys
import types

import fdtest

ENGINE = fdtest.SCRIPTS + ".Server.Helpers.Engine"
# linkage.md 写给下游的三个键名：照抄，不从 LegacyApi 里取（这里要守的就是它们一个字母都不变）
KEYS = ("ArrisFarmersDelightInterface", "ArrisFarmersDelightObtain", "ArrisAddCookingPotRecipe")


class FakeModAttr(object):
    def __init__(self):
        self.attrs = {}
        self.sets = 0

    def GetAttr(self, key, default=None):
        return self.attrs.get(key, default)

    def SetAttr(self, key, value):
        self.sets += 1
        self.attrs[key] = value
        return True


class FakeGameComp(object):
    def __init__(self):
        self.repeating = []          # [(秒, 函数)]
        self.cancelled = []

    def AddRepeatedTimer(self, seconds, func, *args):
        self.repeating.append((seconds, func))
        return "timer%d" % len(self.repeating)

    def CancelTimer(self, timer):
        self.cancelled.append(timer)


class FakeEntityMgr(object):
    def __init__(self):
        self.mCheckEntityFrame = 18000


class FakeApp(object):
    def __init__(self):
        self.cnt = 3614
        self.mEntityMgr = FakeEntityMgr()


class FakeEngineGame(object):
    def __init__(self):
        self.mServerInstance = FakeApp()


# 自检照 3.10 引擎的样子找服务端的 App：CreateModAttr 这个方法所在模块的全局 game 的 mServerInstance——假工厂的方法定义在本模块，就是这一个
game = FakeEngineGame()


class FakeFactory(object):
    def __init__(self):
        self.modAttrs = {}
        self.gameComp = FakeGameComp()
        self.broken = 0              # 大于 0 时 CreateModAttr 抛异常（还剩几次）

    def CreateModAttr(self, owner):
        if self.broken:
            self.broken -= 1
            raise RuntimeError("假引擎：CreateModAttr 出错")
        if owner not in self.modAttrs:
            self.modAttrs[owner] = FakeModAttr()
        return self.modAttrs[owner]

    def CreateGame(self, levelId):
        return self.gameComp

    def sweep(self, owner="arris"):
        """引擎的清扫：主人不是现存实体的组件销毁，下一次 CreateModAttr 给一个新的空组件。"""
        self.modAttrs.pop(owner, None)


class Clock(object):
    """自检用 time.time() 算空了几秒：换成手拨的钟。"""

    def __init__(self):
        self.now = 1000.0

    def time(self):
        return self.now


FACTORY = FakeFactory()
_engine = types.ModuleType(ENGINE)
_engine.compFactory = FACTORY
_engine.levelId = "level"
sys.modules[ENGINE] = _engine

Registry = fdtest.load("Server.EventRegistry")
Contract = fdtest.load("Api.LegacyModAttr")
LegacyApi = fdtest.load("Server.LegacyApi")
AT_IMPORT = dict(FACTORY.CreateModAttr("arris").attrs)          # 导入 LegacyApi 时挂上的
Cutting = fdtest.load("Shared.Data.Cutting")
SelfTest = fdtest.load("Server.Debug.McdkLegacyKeepTest")
CLOCK = Clock()
SelfTest.time = CLOCK
FUNCTIONS = {"ArrisFarmersDelightInterface": Contract.ArrisFarmersDelightInterface,
             "ArrisFarmersDelightObtain": Contract.ArrisFarmersDelightObtain,
             "ArrisAddCookingPotRecipe": Contract.AddCookingPotRecipe}


def _arris():
    return FACTORY.CreateModAttr("arris")


def _fresh():
    """模块导入时挂好的样子：组件上三个函数都在，定时器还没起。"""
    FACTORY.modAttrs.clear()
    FACTORY.broken = 0
    LegacyApi.hang(_arris())
    del LegacyApi._timer[:]
    del FACTORY.gameComp.repeating[:]
    del FACTORY.gameComp.cancelled[:]
    SelfTest._run.clear()
    game.mServerInstance.mEntityMgr.mCheckEntityFrame = 18000


def _keeper():
    """LoadServerAddonScriptsAfter 起的那个定时器的回调。"""
    found = [func for seconds, func in FACTORY.gameComp.repeating if seconds == LegacyApi.KEEP_SECONDS]
    assert len(found) == 1, FACTORY.gameComp.repeating
    return found[0]


# ---------------- 挂、查、挂回去 ----------------

def testImportHangsTheThreeFunctionsUnderTheNamesInLinkageMd():
    assert sorted(AT_IMPORT) == sorted(KEYS), sorted(AT_IMPORT)
    for key in KEYS:
        assert AT_IMPORT[key] is FUNCTIONS[key], key
    with io.open(os.path.join(fdtest.ROOT, "linkage.md"), encoding="utf-8") as handle:
        linkage = handle.read()
    for key in KEYS:
        assert u'GetAttr("%s")' % key in linkage, "linkage.md 里写给下游的键名：%s" % key


def testOneCheckHangsThemBackOnTheEmptyComponentTheSweepLeaves():
    _fresh()
    FACTORY.sweep()
    empty = _arris()
    assert empty.attrs == {}, "清扫以后工厂给的是新的空组件"
    assert LegacyApi.keep(FACTORY) is True
    assert _arris() is empty and sorted(empty.attrs) == sorted(KEYS)
    for key in KEYS:
        assert empty.attrs[key] is FUNCTIONS[key], key


def testNothingIsHungAgainWhileTheyAreThere():
    _fresh()
    modAttr = _arris()
    before = modAttr.sets
    for _ in range(3):
        assert LegacyApi.keep(FACTORY) is False
    assert modAttr.sets == before, "没被换时不重复挂"


def testSomethingAnotherModPutUnderOneOfTheKeysIsLeftAlone():
    _fresh()
    wrapper = lambda target: None      # noqa: E731 - 别的模组包了一层再挂回同一个键
    _arris().SetAttr("ArrisFarmersDelightObtain", wrapper)
    assert LegacyApi.keep(FACTORY) is False
    assert _arris().attrs["ArrisFarmersDelightObtain"] is wrapper


def testTheKeeperStartsOnceAtLoadServerAddonScriptsAfterAndChecksEverySecond():
    _fresh()
    Registry.dispatch("ClientLoadAddonsFinishServerEvent", {"playerId": "p1"})
    assert FACTORY.gameComp.repeating == [], "不等玩家进服：专用服务器上世界可能一直没人"
    Registry.dispatch("LoadServerAddonScriptsAfter", {})
    Registry.dispatch("LoadServerAddonScriptsAfter", {})
    assert [seconds for seconds, _func in FACTORY.gameComp.repeating] == [1.0], FACTORY.gameComp.repeating
    keeper = _keeper()
    before = LegacyApi.keepReport()
    keeper()
    FACTORY.sweep()
    keeper()
    assert sorted(_arris().attrs) == sorted(KEYS), "清扫之后下一次检查就挂回去"
    keeper()
    after = LegacyApi.keepReport()
    assert after["checks"] - before["checks"] == 3 and after["rehung"] - before["rehung"] == 1, (before, after)


def testAnErrorInTheKeeperIsPrintedAndTheNextCheckGoesOn():
    _fresh()
    Registry.dispatch("LoadServerAddonScriptsAfter", {})
    keeper = _keeper()
    FACTORY.sweep()
    FACTORY.broken = 1
    keeper()                           # 定时器边界：出错只打印，不往外抛
    assert "arris" not in FACTORY.modAttrs
    keeper()
    assert sorted(_arris().attrs) == sorted(KEYS)


# ---------------- 游戏内自检的两半 ----------------

def _watcher():
    found = [func for seconds, func in FACTORY.gameComp.repeating if seconds == SelfTest.WATCH_STEP]
    assert len(found) == 1, FACTORY.gameComp.repeating
    return found[0]


def _tick(seconds, watcher, keeper=None):
    """时间往前拨 seconds，观察定时器看一次（keeper 给了的话先让 LegacyApi 查一次）。"""
    CLOCK.now += seconds
    if keeper is not None:
        keeper()
    watcher()


def _started():
    _fresh()
    Registry.dispatch("LoadServerAddonScriptsAfter", {})
    keeper = _keeper()
    for _ in range(3):
        keeper()
    started = SelfTest.mcdk_test_legacy_keep_start()
    assert started["ok"] is True and started["frame"] == 18000 and started["checksAtStart"] >= 3, started
    assert game.mServerInstance.mEntityMgr.mCheckEntityFrame == SelfTest.FAST_FRAMES == 300
    return keeper, _watcher()


def testTheSelfTestSeesTheSweepAndTheThreeFunctionsComeBackWithinASecond():
    keeper, watcher = _started()
    for _ in range(5):
        _tick(0.1, watcher)
    FACTORY.sweep()
    _tick(0.1, watcher)                # 观察到组件换了、三个函数没了
    for _ in range(4):
        _tick(0.1, watcher)
    _tick(0.1, watcher, keeper)        # LegacyApi 挂回去：空了 0.5 秒
    for _ in range(20):
        _tick(0.1, watcher)
    result = SelfTest.mcdk_test_legacy_keep_collect()
    assert result["ok"] is True, result
    assert result["swept"] is True and result["sweeps"] == 1 and result["gaps"] == [0.5] and result["openGap"] is None, result
    assert result["functions"] is True and result["sameKnifeList"] is True and result["rehung"] == 1 and result["frame"] == 18000, result
    assert game.mServerInstance.mEntityMgr.mCheckEntityFrame == 18000, "collect 把周期还原"
    assert FACTORY.gameComp.cancelled, "观察定时器停了"


def testWithoutASweepTheSelfTestFails():
    keeper, watcher = _started()
    for _ in range(10):
        _tick(0.1, watcher, keeper)
    result = SelfTest.mcdk_test_legacy_keep_collect()
    assert result["ok"] is False and result["swept"] is False and result["functions"] is True, result
    assert game.mServerInstance.mEntityMgr.mCheckEntityFrame == 18000


def testCollectRightAfterASweepCountsTheOpenGapAndStillRestoresTheFrame():
    keeper, watcher = _started()
    _tick(0.1, watcher)
    FACTORY.sweep()
    _tick(0.2, watcher, keeper)        # 第一次清扫：挂回去了
    _tick(0.1, watcher)
    FACTORY.sweep()                    # 第二次清扫，collect 正赶上还没挂回去
    CLOCK.now += 0.3
    result = SelfTest.mcdk_test_legacy_keep_collect()
    assert result["sweeps"] == 2 and result["functions"] is False and result["openGap"] == 0.3, result
    assert result["sameKnifeList"] is None and result["ok"] is True, result
    assert game.mServerInstance.mEntityMgr.mCheckEntityFrame == 18000
    assert SelfTest.mcdk_test_legacy_keep_collect()["error"] == "not started"


def testAGapLongerThanTheLimitFails():
    keeper, watcher = _started()
    FACTORY.sweep()
    _tick(0.1, watcher)
    for _ in range(30):
        _tick(0.1, watcher)            # 3 秒没人挂回去（定时器没在跑）
    _tick(0.1, watcher, keeper)
    result = SelfTest.mcdk_test_legacy_keep_collect()
    assert result["ok"] is False and result["gaps"] and result["gaps"][0] > SelfTest.GAP_LIMIT, result


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
