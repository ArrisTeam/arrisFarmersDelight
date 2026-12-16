# -*- coding: utf-8 -*-
"""DevicePot - 设备接口的厨锅：状态（原料格、容器格、成品格、预览槽、在煮什么、热不热）和放料、取东西（服务端）

格子就是锅的容器格（0–5 原料、6 容器、7 成品，Helpers/PotContainer）：放料、取东西直接读写它们，和漏斗、经典界面里拿放是一回事——
锅照原样煮（这样放进来的不算厨师手放的：FD 原样一份一份煮），开着经典界面的人由界面库按引擎的容器改动推过去，没有声音（界面里拿放也没有）。
和玩家的出入：从成品格取走（pot.output）照经典界面取走的那一份算经验（PotContainer.takeExperience：锅记着的份数一次给完、清零；
simulate 给不掷零头的期望 pendingExperience），只把数交给调用方（回答的 experience），不生成经验球；也不记"做过几份"
（HandCooking.addMade：沉浸式交互前置里玩家亲手做菜开星用的）。
"在煮什么"（view 的 cooking）照 HandCooking.cook 判这一步煮不煮：有热源、料配得上、预览槽空着或是同一道菜、成品放得下（满 64 或一叠）；
这一份还剩几秒是锅每一步写进方块实体数据的 timer，一份几秒照配方表的 CookTime 乘配置的倍率（PotCooking.timeFor）。
"""
from . import HandCooking
from .Helpers import PotContainer
from .Helpers.Engine import compFactory, levelId
from .Helpers.Heat import IsHeatedAt
from .Helpers.Items import CanStack, GetMaxStack, Piles
from ..Api.ExtensionApi import DeviceCalls as Calls
from ..Api.ExtensionApi.Facade import getExtensionApi
from ..Shared.Rules import CookingPot as CookingPotRules
from ..Shared.Rules import PotStation
from ..Shared.Rules.HandsOn import ItemData, PotCooking

BLOCKS = PotStation.POT_BLOCKS
INPUTS = tuple(range(PotContainer.INPUT_SLOTS))


def _cell(dimensionId, blockPos, slot):
    """容器格 slot 里的东西（连数据一起读）；空格是 None。"""
    item = compFactory.CreateItem(levelId).GetContainerItem(blockPos, slot, dimensionId, True)
    return item if item and item.get("newItemName") and (item.get("count") or 0) > 0 else None


def _write(dimensionId, blockPos, slot, item, count):
    """容器格 slot 换成 count 个 item（0 个是空格）。"""
    stack = ItemData.copyOf(item, count) if count > 0 else {}
    compFactory.CreateItem(levelId).SpawnItemToContainer(stack, slot, blockPos, dimensionId)


def _shown(item):
    return ItemData.copyOf(item) if item else None


def view(dimensionId, blockPos, blockName, blockEntityData):
    cells = [_cell(dimensionId, blockPos, slot) for slot in INPUTS]
    pending = PotContainer.preview(blockEntityData) or None
    output = _cell(dimensionId, blockPos, PotContainer.RESULT_SLOT)
    hot = IsHeatedAt(blockPos, dimensionId)           # 和 ext.devices.isHeated 同一个函数（锅判自己热不热的同一条规则）
    match = getExtensionApi("server").recipes.matchCooking(cells) if any(cells) else None
    return {"heated": hot, "inputs": [_shown(cell) for cell in cells],
            "container": _shown(_cell(dimensionId, blockPos, PotContainer.VESSEL_SLOT)), "output": _shown(output),
            "pending": _shown(pending), "cooking": _cooking(match, pending, hot, blockEntityData), "match": match,
            "idle": not any(cells) and pending is None and output is None}


def _cooking(match, pending, hot, blockEntityData):
    """这一步锅在不在煮、煮的是什么、这一份还剩几秒（条件照 HandCooking.cook）；不在煮是 None。"""
    if not hot or match is None:
        return None
    meal = match["result"]
    if pending and pending["newItemName"] != meal["newItemName"]:
        return None                                    # 预览槽被别的菜占着
    limit = max(HandCooking.FD_MEAL_LIMIT, PotContainer.maxStackOf(meal["newItemName"], meal["newAuxValue"]))
    if (pending["count"] if pending else 0) + (meal.get("count") or 1) > limit:
        return None                                    # 成品放不下
    total = float(PotCooking.timeFor(CookingPotRules.cookSecondsOf(meal["newItemName"])))
    timer = blockEntityData["timer"]
    known = isinstance(timer, (int, float)) and not isinstance(timer, bool)
    return {"result": meal, "recipeId": match["id"], "remaining": min(max(float(timer), 0.0), total) if known else total,
            "total": total, "container": match["container"]}


def act(request, blockEntityData, actor):
    """pot.ingredient / pot.container 放进去，pot.output / pot.ingredient / pot.container 取出来。"""
    if request.verb == Calls.INSERT:
        return _insertInput(request) if request.action == "pot.ingredient" else _insertVessel(request)
    if request.action == "pot.output":
        return _take(request, (PotContainer.RESULT_SLOT,), blockEntityData)
    if request.action == "pot.ingredient":
        return _take(request, INPUTS if request.slot is None else (request.slot,))
    return _take(request, (PotContainer.VESSEL_SLOT,))


def _insertInput(request):
    """放进一个原料格：给了 slot 放那一格（空的，或者同样的东西叠上去）；没给放序号最小的空格，不往有东西的格子上叠。"""
    cells = [_cell(request.dimensionId, request.pos, slot) for slot in INPUTS]
    if request.slot is None:
        free = [slot for slot in INPUTS if cells[slot] is None]
        if not free:
            return Calls.refused(Calls.FULL)
        return _put(request, free[0], None)
    return _put(request, request.slot, cells[request.slot])


def _insertVessel(request):
    slot = PotContainer.VESSEL_SLOT
    return _put(request, slot, _cell(request.dimensionId, request.pos, slot))


def _put(request, slot, cell):
    """把请求里的东西放进容器格 slot（cell 是那一格现在的东西）：别的东西 occupied，叠满了 full。"""
    item = request.item
    if cell is not None and not CanStack(cell, item):
        return Calls.refused(Calls.OCCUPIED)
    have = cell["count"] if cell else 0
    room = GetMaxStack(item) - have
    if room <= 0:
        return Calls.refused(Calls.FULL)
    wanted = request.wanted()
    moved = min(wanted, room)
    if not request.simulate:
        _write(request.dimensionId, request.pos, slot, cell or item, have + moved)
    return Calls.reply(True, Calls.partial(moved, wanted), moved=moved)


def _take(request, slots, blockEntityData=None):
    """按 slots 的先后取出最多 count 个（None：全部）进 items；给了方块实体数据（成品格）就照经典界面取走成品算经验。"""
    budget, taken = request.count, []
    for slot in slots:
        cell = _cell(request.dimensionId, request.pos, slot)
        if cell is None or budget == 0:
            continue
        moved = cell["count"] if budget is None else min(budget, cell["count"])
        budget = None if budget is None else budget - moved
        taken.append(ItemData.copyOf(cell, moved))
        if not request.simulate:
            _write(request.dimensionId, request.pos, slot, cell, cell["count"] - moved)
    if not taken:
        return Calls.refused(Calls.EMPTY)
    experience = 0.0
    if blockEntityData is not None:
        experience = PotContainer.pendingExperience(blockEntityData) if request.simulate else PotContainer.takeExperience(blockEntityData)
    return Calls.reply(True, moved=sum(item["count"] for item in taken), items=Piles(taken), experience=experience)
