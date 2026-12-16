# -*- coding: utf-8 -*-
"""CabinetStates - 改橱柜方块态（朝向 arris:facing、开没开着 arris:open）的唯一一处：柜里的东西先取出来、改、原样放回；放下时照引擎给的朝向写柜门（服务端）

直接 SetBlockStates 会把柜里的东西倒出来：新格式（1.21.90）的 netease:block_chest 改任何一个方块态，柜里的东西当场全掉成掉落物（2026-12-10 实机）。
所以 apply 照实机量过的做法，同一次调用里做完：27 格都读出来（GetContainerItem 带 userData）→ 有东西的格子清空（SpawnItemToContainer 放
minecraft:air、0 个）→ SetBlockStates → 原样放回（SpawnItemToContainer 放读出来的那个字典）。2026-12-10 实机做了几十次：逐格一模一样（附魔、耐久、
改过的名字、装着 5 个钻石的潜影盒），旁边没有掉落物，一次约 2 毫秒，中间不来 BlockRemoveServerEvent / DestroyBlockEvent / ServerPlaceBlockEntityEvent；
玩家开着箱子界面时这样改，界面不关、之后照常存取，关界面照来 ClientChestCloseEvent。
放回某一格返回 False 时（实机没碰到过）把那件东西照原样掉在橱柜上面、打一行日志：东西丢了救不回来。清空以后中途出错（SetBlockStates
抛异常）也一样：放回写在 finally 里，先放回（放不回的照旧掉在上面），再把异常抛出去。
只动"是橱柜、有要改的那几个方块态、值不一样"的（Shared/Rules/CabinetLook.toChange）：下游加进 cabinetList 的旧格式橱柜没有这两个方块态，不动。
是不是橱柜问 CabinetLook.isCabinet（cabinetList ∪ 方块标签 farmersdelight:cabinets）：下游带这两个方块态的新格式柜和本包的一样改。
放下（EntityPlaceBlockAfterServerEvent，玩家放的才来）：引擎给的 facing_direction 2 / 3 / 4 / 5 照写成 arris:facing（规则 CabinetLook.placedStates）；
命令、结构、脚本 SetBlockNew 摆的不来这个事件，留着缺省的朝北。
"""
from .EventRegistry import registerHandler
from .Helpers.Engine import compFactory, levelId, System, GetBlockName
from ..Shared.Rules import CabinetLook

EMPTY = {"newItemName": "minecraft:air", "count": 0}


def isCabinet(blockName):
    """橱柜：名单（活的，下游可追加）∪ 方块标签 farmersdelight:cabinets（Shared/Rules/CabinetLook.isCabinet）。"""
    return CabinetLook.isCabinet(blockName)


def _putBack(itemComp, pos, dimensionId, saved):
    """读出来的东西原样放回各自的格子；放不回去的那一件照原样掉在橱柜上面。"""
    for slot, item in enumerate(saved):
        if item and not itemComp.SpawnItemToContainer(item, slot, pos, dimensionId):
            System.CreateEngineItemEntity(item, dimensionId, (pos[0] + 0.5, pos[1] + 1.0, pos[2] + 0.5))
            print("[arrisFarmersDelight] 橱柜 %r 换样子时第 %d 格放不回去，掉在上面：%r" % (pos, slot, (item.get("newItemName"), item.get("count"))))


def apply(pos, dimensionId, wanted):
    """把 pos 那个橱柜的方块态改成 wanted（{方块态: 值}）写的；不是橱柜、缺这几个方块态、值都一样就什么都不做。返回改没改（SetBlockStates 的结果）。"""
    pos = tuple(pos)
    stateComp = compFactory.CreateBlockState(levelId)
    states = stateComp.GetBlockStates(pos, dimensionId)
    changes = CabinetLook.toChange(states, wanted)
    if not changes or not isCabinet(GetBlockName(pos, dimensionId)):
        return False
    itemComp = compFactory.CreateItem(levelId)
    saved = [itemComp.GetContainerItem(pos, slot, dimensionId, True) for slot in range(CabinetLook.SLOTS)]
    done = False
    try:
        for slot, item in enumerate(saved):
            if item:
                itemComp.SpawnItemToContainer(dict(EMPTY), slot, pos, dimensionId)
        updated = dict(states)
        updated.update(changes)
        done = stateComp.SetBlockStates(pos, updated, dimensionId)
    finally:
        _putBack(itemComp, pos, dimensionId, saved)
    return done is True


@registerHandler("EntityPlaceBlockAfterServerEvent", match=isCabinet)
def OnCabinetPlaced(args):
    # JE：FACING = 放的人水平朝向的反面（柜门朝着他）。引擎给的 facing_direction 就是这个朝向（2026-12-10 实机），只是不按它转新格式的模型：照它写柜门
    pos, dimensionId = (args["x"], args["y"], args["z"]), args["dimensionId"]
    apply(pos, dimensionId, CabinetLook.placedStates(compFactory.CreateBlockState(levelId).GetBlockStates(pos, dimensionId)))
