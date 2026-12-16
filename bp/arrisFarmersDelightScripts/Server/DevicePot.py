# -*- coding: utf-8 -*-
"""DevicePot - 设备接口的厨锅：状态（原料格、容器格、成品格、预览槽、在煮什么、热不热）和放料、取东西（服务端）

格子就是锅的容器格（0–5 原料、6 容器、7 成品，Helpers/PotContainer）：放料、取东西直接读写它们，和漏斗、经典界面里拿放是一回事——
锅照原样煮（放进原料格的记成自动放进来的，HandCooking.fedAutomatically：FD 原样一份一份煮，不等沉浸式交互前置的厨师搅，
同一步里厨师也手放了料也是这样），开着经典界面的人由界面库按引擎的容器改动推过去，没有声音（界面里拿放也没有）。
写格子要核对（引擎的 SpawnItemToContainer 有写不进去的时候）：每写一格就读回来，按那一格实际变了几个算 moved / items，不按想写的；
取几格的东西先读完、算好每格取几个再写，哪一格没写成就停在那里，前面取成的照样交出去（ok 为真、error 是 internal，打了日志）。
和玩家的出入：从成品格取走（pot.output）照经典界面取走的那一份算经验（PotContainer.rollExperience 先算好，真取出来了才 forgetExperience 清零：
锅记着的份数一次给完；simulate 给不掷零头的期望 pendingExperience），只把数交给调用方（回答的 experience），不生成经验球；
也不记"做过几份"（HandCooking.addMade：沉浸式交互前置里玩家亲手做菜开星用的）。
"在煮什么"（view 的 cooking）照 HandCooking.cook 判这一步煮不煮：有热源、料配得上、预览槽空着或是同一道菜、成品放得下（满 64 或一叠），
锅在等厨师搅（HandCooking.waitsForStir：厨师在工位放的料、要求搅拌、这会儿没在搅）也是 None；
这一份还剩几秒是锅每一步写进方块实体数据的 timer，一份几秒照配方表的 CookTime 乘配置的倍率（PotCooking.timeFor）。
"""
import time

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
    """容器格 slot 换成 count 个 item（0 个是空格），写完读回来：返回那一格现在有几个这种东西（按名字和 aux 认；空格、别的东西是 0）。
    引擎没写进去（SpawnItemToContainer 返回 False）时格子不变，读回来的就是原来的数。"""
    stack = ItemData.copyOf(item, count) if count > 0 else {}
    compFactory.CreateItem(levelId).SpawnItemToContainer(stack, slot, blockPos, dimensionId)
    now = _cell(dimensionId, blockPos, slot)
    same = now is not None and now["newItemName"] == item["newItemName"] and (now.get("newAuxValue") or 0) == (item.get("newAuxValue") or 0)
    return now["count"] if same else 0


def _shown(item):
    return ItemData.copyOf(item) if item else None


def view(dimensionId, blockPos, blockName, blockEntityData):
    cells = [_cell(dimensionId, blockPos, slot) for slot in INPUTS]
    pending = PotContainer.preview(blockEntityData) or None
    output = _cell(dimensionId, blockPos, PotContainer.RESULT_SLOT)
    hot = IsHeatedAt(blockPos, dimensionId)           # 和 ext.devices.isHeated 同一个函数（锅判自己热不热的同一条规则）
    match = getExtensionApi("server").recipes.matchCooking(cells) if any(cells) else None
    waiting = HandCooking.waitsForStir(dimensionId, blockPos, time.time())
    return {"heated": hot, "inputs": [_shown(cell) for cell in cells],
            "container": _shown(_cell(dimensionId, blockPos, PotContainer.VESSEL_SLOT)), "output": _shown(output),
            "pending": _shown(pending), "cooking": None if waiting else _cooking(match, pending, hot, blockEntityData), "match": match,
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
        return _insertInput(request, blockEntityData) if request.action == "pot.ingredient" else _insertVessel(request)
    if request.action == "pot.output":
        return _take(request, (PotContainer.RESULT_SLOT,), blockEntityData)
    if request.action == "pot.ingredient":
        return _take(request, INPUTS if request.slot is None else (request.slot,))
    return _take(request, (PotContainer.VESSEL_SLOT,))


def _insertInput(request, blockEntityData):
    """放进一个原料格：给了 slot 放那一格（空的，或者同样的东西叠上去）；没给放序号最小的空格，不往有东西的格子上叠。
    放进去了就记成自动放进来的料（锅的下一步按 FD 原样煮，不等厨师搅）。"""
    cells = [_cell(request.dimensionId, request.pos, slot) for slot in INPUTS]
    if request.slot is None:
        free = [slot for slot in INPUTS if cells[slot] is None]
        if not free:
            return Calls.refused(Calls.FULL)
        answer = _put(request, free[0], None)
    else:
        answer = _put(request, request.slot, cells[request.slot])
    if answer["ok"] and not request.simulate:
        HandCooking.fedAutomatically(request.dimensionId, request.pos, blockEntityData)
    return answer


def _insertVessel(request):
    slot = PotContainer.VESSEL_SLOT
    return _put(request, slot, _cell(request.dimensionId, request.pos, slot))


def _put(request, slot, cell):
    """把请求里的东西放进容器格 slot（cell 是那一格现在的东西）：别的东西 occupied，叠满了 full；写完读回来，按实际多了几个算 moved。"""
    item = request.item
    if cell is not None and not CanStack(cell, item):
        return Calls.refused(Calls.OCCUPIED)
    have = cell["count"] if cell else 0
    room = GetMaxStack(item) - have
    if room <= 0:
        return Calls.refused(Calls.FULL)
    wanted = request.wanted()
    moved = min(wanted, room)
    if request.simulate:
        return Calls.reply(True, Calls.partial(moved, wanted), moved=moved)
    done = min(moved, max(0, _write(request.dimensionId, request.pos, slot, cell or item, have + moved) - have))
    if done <= 0:
        return Calls.broken("厨锅的容器格 %d 没写进去（要放 %d 个）" % (slot, moved))
    if done < moved:
        Calls.complain("厨锅的容器格 %d 只写进去 %d 个（要放 %d 个）" % (slot, done, moved))
        return Calls.reply(True, Calls.INTERNAL, moved=done)
    return Calls.reply(True, Calls.partial(moved, wanted), moved=moved)


def _plan(request, slots):
    """每一格取几个：[(格, 那一格的东西, 取几个)]，按 slots 的先后，够数了就不再往下读（只读不写）。"""
    budget, plan = request.count, []
    for slot in slots:
        if budget == 0:
            break
        cell = _cell(request.dimensionId, request.pos, slot)
        if cell is None:
            continue
        moved = cell["count"] if budget is None else min(budget, cell["count"])
        budget = None if budget is None else budget - moved
        plan.append((slot, cell, moved))
    return plan


def _take(request, slots, blockEntityData=None):
    """按 slots 的先后取出最多 count 个（None：全部）进 items；给了方块实体数据（成品格）就照经典界面取走成品算经验。
    先读完、算好（_plan），再一格一格写（_takeOut）；一件都没取出来什么都不算（经验也不动）。"""
    plan = _plan(request, slots)
    if not plan:
        return Calls.refused(Calls.EMPTY)
    if request.simulate:
        experience = PotContainer.pendingExperience(blockEntityData) if blockEntityData is not None else 0.0
        return Calls.reply(True, moved=sum(moved for _slot, _cell, moved in plan),
                           items=Piles([ItemData.copyOf(cell, moved) for _slot, cell, moved in plan]), experience=experience)
    rolled = PotContainer.rollExperience(blockEntityData) if blockEntityData is not None else 0
    taken, stopped = _takeOut(request, plan)
    if not taken:
        return Calls.refused(Calls.INTERNAL)
    experience = 0.0
    if blockEntityData is not None:                    # 真取出来了才结算经验：记着的份数清零，数交给调用方
        PotContainer.forgetExperience(blockEntityData)
        experience = rolled
    return Calls.reply(True, stopped, moved=sum(item["count"] for item in taken), items=Piles(taken), experience=experience)


def _takeOut(request, plan):
    """照 _plan 一格一格写回去、读回来核对：返回 (取出来的 [物品字典, ...], 停下的原因)。哪一格读回来少了不到要取的数（引擎没写进去），
    或者写的时候抛了异常（前面已经取出来几件时），停在这一格、原因是 internal（打一条带调用栈的日志）：前面取成的照样交出去，
    不能因为这一格出错让它们凭空没了；一件都还没取出来时异常照样往外抛（门面回 internal）。"""
    taken = []
    for slot, cell, moved in plan:
        try:
            now = _write(request.dimensionId, request.pos, slot, cell, cell["count"] - moved)
        except Exception:  # noqa: BLE001 - 前面几格已经从锅里取出来了：交给调用方，不能让它们凭空没了
            if not taken:
                raise
            Calls.complain("厨锅的容器格 %d 写的时候出错，前面取出来的照样交出去" % slot, raised=True)
            return taken, Calls.INTERNAL
        got = min(moved, max(0, cell["count"] - now))
        if got > 0:
            taken.append(ItemData.copyOf(cell, got))
        if got < moved:
            Calls.complain("厨锅的容器格 %d 没取出来（要取 %d 个，取出 %d 个）" % (slot, moved, got))
            return taken, Calls.INTERNAL
    return taken, None
