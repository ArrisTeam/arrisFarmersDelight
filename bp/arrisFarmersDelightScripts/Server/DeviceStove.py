# -*- coding: utf-8 -*-
"""DeviceStove - 设备接口的炉灶：状态（点着没有、盖没盖住、六个烤位）和把东西一件一件放上空烤位（服务端）

炉灶 = 农夫乐事认的全部灶方块：点着的（StoveList，registerStove 登记的也在）和熄着的孪生方块（Shared/Rules/GrillBlocks.GRILL_BLOCKS）。
放上去走经典右键的同一步（Server/StoveStock 的 placeFood + placed）：一个烤位一件、FD 原样从头烤 30 秒、广播、声音和玩家做同一下一样（附近的人看得到世界外观时报 placed），
也是先结算（改烤位的数据）、再表现（广播、声音出错不影响回答，Helpers/Settle）。烤位上的东西整件存（ItemData.stored），读出来换回物品字典的样子。
和玩家的出入：一次可以放好几件（玩家一下一件），东西不从执行者手里扣（放了几件在 moved）；熄着的炉灶照样能放（照原玩法，只是不烤，调用方看 lit）。
放不上去照 JE 什么也不说（said 是空的）：烤不了的东西、数据存不进方块实体数据的（ItemData.storable）wrong_item，上面盖住了 covered，没有空烤位 full。
刚点着 / 熄灭、换方块带过去的东西还没写进新方块实体的那一刻（StoveSwap.pending），门那里就当这一格读不到设备（Server/DeviceApi.py）。
只缺几个烤位键的炉灶逐格补缺省值（StoveStock.EnsureStoveData），已经有的烤位不动。烤好的照原玩法从灶面弹出来，接口不另外交给调用方；
沉浸式交互前置的手动翻面模式里烤好的留在烤位上（slots[i].done），v1 没有取它的动作。
换炉灶（replace，ext.devices.replaceStove）：把一座认的炉灶换成另一座认的炉灶，和点火 / 灭火同一步（StoveSwap.swap），给下游"一座炉灶几种火"用
（下界乐事的普通火 / 灵魂火是两个方块）；下游不用再自己搬农夫乐事炉灶方块实体里的键。
"""
from . import HandGrill, Stove, StoveSwap
from .Helpers.BlockItems import DropLegacyDisplays
from .Helpers.Engine import compFactory, levelId, GetBlockEntityData
from ..Api.ExtensionApi import DeviceCalls as Calls
from ..Shared.Rules import GrillBlocks, GrillStation, Grilling
from ..Shared.Rules.HandsOn import Grill, ItemData

BLOCKS = GrillBlocks.GRILL_BLOCKS           # 活的：下游追加进 StoveList 的炉灶也在里面


def _grillOf(dimensionId, blockPos, blockEntityData):
    """手放的进度（HandGrill：两面分开烤、等人翻）：内存里有就用它，重启后还没接上的读存档（不建对象）；都没有是 None。"""
    hand = HandGrill.peek(dimensionId, blockPos)
    if hand is not None:
        return hand.grill
    saved = blockEntityData[HandGrill.SAVE_KEY]
    if not saved:
        return None
    grill = Grill.Grill(GrillStation.PLACES)
    return grill if grill.load(saved) else None


def _slot(blockEntityData, place, grill):
    item = HandGrill.slotItem(blockEntityData, place)
    if item is None:
        return {"item": None, "result": None, "remaining": None, "total": None, "done": False}
    cooked = Grilling.resultOf(item["newItemName"], item.get("newAuxValue") or 0)
    byHand = grill is not None and grill.byHand(place)
    remaining = total = None
    if not byHand:                                     # FD 原样：从 COOK_TIMER 倒数到 0（熄着时往回凉，见 Server/Stove._cool）
        data = blockEntityData[str(place)] or {}
        timer = data.get("cookTimer")
        total = float(Stove.COOK_TIMER)
        known = isinstance(timer, (int, float)) and not isinstance(timer, bool)
        remaining = min(max(float(timer), 0.0), total) if known else total
    return {"item": ItemData.restored(item), "result": {"newItemName": cooked, "newAuxValue": item.get("newAuxValue") or 0, "count": 1}
            if cooked else None, "remaining": remaining, "total": total, "done": byHand and GrillStation.isDone(item["newItemName"])}


def view(dimensionId, blockPos, blockName, blockEntityData):
    grill = _grillOf(dimensionId, blockPos, blockEntityData)
    slots = [_slot(blockEntityData, place, grill) for place in range(Stove.STOVE_SLOTS)]
    free = len([slot for slot in slots if slot["item"] is None])
    return {"lit": GrillBlocks.isLit(blockName), "covered": Stove.covered(dimensionId, blockPos, blockName), "slots": slots, "free": free,
            "idle": free == Stove.STOVE_SLOTS}


def act(request, blockEntityData, actor):
    """stove.item：把 item 最多 count 件一件一件放进空烤位（序号从小到大）。"""
    item = request.item
    if not Grilling.canCook(item["newItemName"], item["newAuxValue"]):           # 营火配方：表，或引擎的配方（蛋也收，照原玩法）
        return Calls.refused(Calls.WRONG_ITEM)
    if not ItemData.storable(item):
        return Calls.refused(Calls.WRONG_ITEM)
    if Stove.covered(request.dimensionId, request.pos):
        return Calls.refused(Calls.COVERED)
    free = Stove.freeSlots(blockEntityData)
    if not free:
        return Calls.refused(Calls.FULL)
    wanted = request.wanted()
    places = free[:wanted]
    if not request.simulate:
        Stove.EnsureStoveData(blockEntityData)
        DropLegacyDisplays(blockEntityData)
        Stove.placeFood(blockEntityData, item, places)
        Stove.placed(request.dimensionId, request.pos, blockEntityData, places)
    return Calls.reply(True, Calls.partial(len(places), wanted), moved=len(places))


def replace(pos, dimensionId, newName):
    """ext.devices.replaceStove 的服务端（门面查过坐标、维度、方块名的写法）：pos 上认的炉灶（点着的、熄着的：GrillBlocks.isGrill）换成 newName，
    六个烤位、烤到哪、手放的进度、朝向带过去，换的那一下旧方块的移除不当拆炉灶，世界里的展示重发（StoveSwap.swap，和点火 / 灭火同一步）；
    不响声、不扣东西、没有执行者的门、不看盖没盖住。这一格不是认的炉灶（区块没加载读到的是空气）、方块实体数据读不到又没有还没写进去的快照
    → not_a_device（读不到时换了，东西会跟着旧的方块实体没了）；newName 不是认的炉灶 → not_a_stove；已经是它 → ok、什么都不做；
    引擎没换成（SetBlockNew 答 False）→ internal、打日志，什么都没变。刚换过、快照还没写进新方块实体时再换：接着带那一份（StoveSwap）。"""
    block = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dimensionId)
    current = block.get("name") if block else None
    if not GrillBlocks.isGrill(current) or not (GetBlockEntityData(dimensionId, pos) or StoveSwap.pending(dimensionId, pos)):
        return Calls.outcome(False, Calls.NOT_A_DEVICE)
    if not GrillBlocks.isGrill(newName):
        return Calls.outcome(False, Calls.NOT_A_STOVE)
    if newName == current or StoveSwap.swap(dimensionId, pos, newName):
        return Calls.outcome(True)
    Calls.complain("炉灶 %r 换成 %r：引擎没换成（SetBlockNew 答 False：区块没加载、离玩家太远……），什么都没变" % (current, newName))
    return Calls.outcome(False, Calls.INTERNAL)
