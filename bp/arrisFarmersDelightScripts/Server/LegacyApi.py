# -*- coding: utf-8 -*-
"""LegacyApi - 把联动契约 v1 的三个函数挂到 ModAttr("arris")，整局保住它们（服务端）

下游在 LoadServerAddonScriptsAfter 里 GetAttr 取用；函数本身与白名单见 Api/LegacyModAttr.py。
键名一个字母都不能动（linkage.md 写的就是这三个）。
"arris" 不是真的实体：引擎每 18000 帧（10 分钟）清一次"主人不是现存实体"的组件（ServerApp.TickApp 调
EntityMgrServer.CleanNonExistComponent），之后 CreateModAttr("arris") 给的是一个新的空组件，三个函数都取不到（3.10 实机）。
所以导入时挂一次，LoadServerAddonScriptsAfter 时起一个每 KEEP_SECONDS 秒的重复定时器（引擎的重复定时器清扫前后照常触发，3.10 实机）：
工厂这会儿给的组件上三个键一个都取不到，就三个都挂回去。不等玩家进服才起：专用服务器上世界可能空转很久，清扫照来。
"""
import traceback

from .EventRegistry import registerHandler
from .Helpers.Engine import compFactory, levelId
from ..Api.LegacyModAttr import ArrisFarmersDelightInterface, ArrisFarmersDelightObtain, AddCookingPotRecipe

MODATTR_OWNER = "arris"
# 清扫 10 分钟一次：被清到挂回去最多空这么久；一次检查就是取一次组件、查一个键
KEEP_SECONDS = 1.0
# ModAttr 的键 -> 函数
CONTRACT = (("ArrisFarmersDelightInterface", ArrisFarmersDelightInterface),
            ("ArrisFarmersDelightObtain", ArrisFarmersDelightObtain),
            ("ArrisAddCookingPotRecipe", AddCookingPotRecipe))
_timer = []
_kept = {"checks": 0, "rehung": 0}       # 定时器查过几次、挂回去过几次（游戏内自检读 keepReport()）


def hang(modAttr):
    """把三个函数挂到这个组件上。"""
    for key, func in CONTRACT:
        modAttr.SetAttr(key, func)


def keep(factory):
    """工厂这会儿给的 "arris" 组件上三个键一个都取不到（引擎清扫以后给的空组件），就三个都挂回去、返回 True；
    还有哪一个在就不动它、返回 False（别的模组往这几个键上 SetAttr 了自己的东西，不和它抢）。"""
    modAttr = factory.CreateModAttr(MODATTR_OWNER)
    for key, _func in CONTRACT:
        if modAttr.GetAttr(key) is not None:
            return False
    hang(modAttr)
    return True


def keepReport():
    """定时器查过几次（checks）、挂回去过几次（rehung）。"""
    return dict(_kept)


def _check():
    try:
        _kept["checks"] += 1
        if keep(compFactory):
            _kept["rehung"] += 1
    except Exception:  # noqa: BLE001 - 定时器边界：出错只打印，下一轮接着来
        print("[arrisFarmersDelight] 旧联动接口保活出错")
        traceback.print_exc()


@registerHandler("LoadServerAddonScriptsAfter")
def OnKeepLegacyApi(args=None):
    if not _timer:
        _timer.append(compFactory.CreateGame(levelId).AddRepeatedTimer(KEEP_SECONDS, _check))


hang(compFactory.CreateModAttr(MODATTR_OWNER))
