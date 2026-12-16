# -*- coding: utf-8 -*-
"""CabinetScene - Server/Debug/McdkCabinetTest 摆的场地：七个橡木橱柜的位置、摆法、往里放的东西，读格子、数掉落物、还原（服务端自检用；不进发布包）

场地在第一个玩家脚下那一层：+z 4 那一排四个由玩家放（面朝南 / 北 / 东 / 西各一个，PlayerUseItemToPos 点下面那块石头的顶面），
+z 6 那一排一个 /setblock 摆、一个 SetBlockNew 不带 aux 摆（这两个 facing_direction 不是 2..5、不来放下的事件）；拆的那一个离开别的几格
（+x -6、+z 8，SetBlockNew 摆），它掉的东西不和别的混。每个格子下面一块石头、上面一格空气；服务端只收离玩家不超过 8 格的"开"
（CabinetOpeners.stillValid），要开的那几个都在 8 格以内（tooFar 核）。自定义箱子要先放空气、延后再放（官方文档），SetBlockNew 摆的两个由定时器放。
"""
import math

from . import SceneUndo
from .. import CabinetDoors
from ..Helpers import Fx
from ..Helpers.Engine import compFactory, levelId, DestroyEntity, GetEngineTypeStr, SetCarriedItem
from ...Shared.Rules import CabinetLook, CabinetOpeners

CABINET, STONE, AIR, ITEM_ENTITY = "arris:oak_cabinet", "minecraft:stone", "minecraft:air", "minecraft:item"
# 玩家放的四个：(标签, 玩家的 yaw, (x 偏移, z 偏移), 放出来该是的 arris:facing = 柜门那一面，朝着玩家；facing_direction 2026-12-09 实机是 2 / 3 / 4 / 5)
PLACED = (("faces_south", 0.0, (-4, 4), "north"), ("faces_north", 180.0, (-2, 4), "south"),
          ("faces_east", -90.0, (2, 4), "west"), ("faces_west", 90.0, (4, 4), "east"))
COMMAND, SCRIPTED, BROKEN = ("command", (-2, 6)), ("scripted", (1, 6)), ("broken", (-6, 8))
LABELS = tuple(label for label, _yaw, _offset, _facing in PLACED) + (COMMAND[0], SCRIPTED[0], BROKEN[0])
REPORTED = ("faces_north", "faces_west", "command", "scripted")        # 照客户端的样子报开 / 关的：要在玩家 8 格以内
SCENE = ((-8, -1, 2), (7, 3, 11))                                     # 数掉落物的整个场地（相对玩家脚下那格，含两头）
BROKEN_AREA = ((-8, -1, 6), (-4, 3, 10))                              # 拆掉的那一个掉的东西落在这一块里（别的橱柜都不在里面）
NAME = "自检剑"
# 柜门那一面的中心，相对方块原点（照 JE：方块中心沿 FACING 走半格）
DOORS = {"north": (0.5, 0.5, 0.0), "south": (0.5, 0.5, 1.0), "west": (0.0, 0.5, 0.5), "east": (1.0, 0.5, 0.5)}


def offsets():
    return dict([(label, offset) for label, _yaw, offset, _facing in PLACED] + [COMMAND, SCRIPTED, BROKEN])


def block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    return {"name": info.get("name"), "aux": info.get("aux") or 0}


def states(pos, dim):
    return dict(compFactory.CreateBlockState(levelId).GetBlockStates(pos, dim) or {})


def put(pos, name, dim, aux=0, handling=0):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": aux}, handling, dim)


def goods(playerId):
    """往每个橱柜里放的东西：{格: 物品字典}——一组苹果、带锋利 III 和耐久的改了名的钻石剑、本包的卷心菜、一根原木、粗制的药水（附加值 4）。"""
    sword = {"newItemName": "minecraft:diamond_sword", "newAuxValue": 0, "count": 1, "enchantData": [(9, 3)], "durability": 1000}
    compFactory.CreateItem(playerId).SetCustomName(sword, NAME)
    return {0: {"newItemName": "minecraft:apple", "newAuxValue": 0, "count": 64}, 1: sword,
            2: {"newItemName": "arris:cabbage", "newAuxValue": 0, "count": 16}, 13: {"newItemName": "minecraft:oak_log", "newAuxValue": 0, "count": 1},
            26: {"newItemName": "minecraft:potion", "newAuxValue": 4, "count": 1}}


def slots(pos, dim):
    """27 格读出来（带 userData）。"""
    itemComp = compFactory.CreateItem(levelId)
    return [itemComp.GetContainerItem(pos, slot, dim, True) for slot in range(CabinetLook.SLOTS)]


def changedSlots(pos, dim, before):
    """和 before 比，对不上的格子 [格, 原来的物品名, 现在的物品名]。"""
    now = slots(pos, dim)
    return [[slot, (before[slot] or {}).get("newItemName"), (now[slot] or {}).get("newItemName")]
            for slot in range(CabinetLook.SLOTS) if (before[slot] or None) != (now[slot] or None)]


def area(run, low=None, high=None):
    base = run["base"]
    low, high = low or SCENE[0], high or SCENE[1]
    return (tuple(base[axis] + low[axis] for axis in range(3)), tuple(base[axis] + high[axis] + 1 for axis in range(3)))


def itemsIn(run, low=None, high=None):
    """场地里（或者 low..high 这一块里）的掉落物实体，start 之前就在的不算。"""
    first, last = area(run, low, high)
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, first, last, run["dim"]) or []
    return [entityId for entityId in found if GetEngineTypeStr(entityId) == ITEM_ENTITY and entityId not in run["items_before"]]


def strays(run):
    """场地里新出来的掉落物，拆掉的那一个（broken，在 BROKEN_AREA 里）掉的不算。"""
    broken = set(itemsIn(run, *BROKEN_AREA))
    return [entityId for entityId in itemsIn(run) if entityId not in broken]


def describe(entityIds):
    """掉落物按物品合起来：[[物品名, 附加值, 一共几个]]，排好序（一叠东西掉成几个实体也算一样）。"""
    itemComp, total = compFactory.CreateItem(levelId), {}
    for entityId in entityIds:
        item = itemComp.GetDroppedItem(entityId, True) or {}
        key = (item.get("newItemName"), item.get("newAuxValue"))
        total[key] = total.get(key, 0) + (item.get("count") or 0)
    return sorted([name, aux, count] for (name, aux), count in total.items())


def record(sent):
    """给 Server/Helpers/Fx 的 Call 套一层：发出去的放声调用记进 sent；返回原来的 Call（用完放回去）。"""
    original = Fx.Call

    def call(target, endpoint, data=None, original=original):
        if endpoint == "OnPlaySound":
            sent.append(dict(data))
        return original(target, endpoint, data)

    Fx.Call = call
    return original


def placed(run):
    """读七个橱柜的方块态：玩家放的该朝着玩家（柜门那一面 = PLACED 写的），另外三个是缺省（朝北）；都关着。"""
    found, wants = {}, dict((label, facing) for label, _yaw, _offset, facing in PLACED)
    for label in LABELS:
        pos = run["cells"][label]
        got = dict(block(pos, run["dim"]), states=states(pos, run["dim"]), want=wants.get(label, "north"))
        got["ok"] = got["name"] == CABINET and got["states"].get(CabinetLook.FACING) == got["want"] \
            and got["states"].get(CabinetLook.OPEN) == CabinetLook.CLOSED
        found[label] = got
    return found


def fill(run):
    """每个橱柜里放上 goods 那五样，记下读回来的 27 格（之后每一步都和它比）；返回每个放进去了几样。"""
    things, itemComp, filled = goods(run["player"]), compFactory.CreateItem(levelId), {}
    run["before"] = {}
    for label in LABELS:
        pos = run["cells"][label]
        filled[label] = sum(1 for slot, item in sorted(things.items()) if itemComp.SpawnItemToContainer(dict(item), slot, pos, run["dim"]))
        run["before"][label] = slots(pos, run["dim"])
    return filled


def door(run, label):
    """label 那个橱柜柜门那一面的中心（照它该朝的那一面）。"""
    pos, facing = run["cells"][label], run["placed"][label]["want"]
    return tuple(pos[axis] + DOORS[facing][axis] for axis in range(3))


def tick(run, label):
    """替引擎给 label 那一格来一次随机刻（Server/CabinetDoors 的处理函数）。"""
    x, y, z = run["cells"][label]
    CabinetDoors.OnCabinetRandomTick({"posX": x, "posY": y, "posZ": z, "dimensionId": run["dim"], "fullName": CABINET})


def base(playerId):
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    return (int(math.floor(x)), int(math.floor(y)), int(math.floor(z)))


def cells(origin):
    return dict((label, (origin[0] + dx, origin[1], origin[2] + dz)) for label, (dx, dz) in offsets().items())


def layout(run):
    """[(位置, 方块)]：每个格子先记上面那格、再记它、再记下面那格（还原时倒着放：下面先回来）。"""
    found = []
    for label in LABELS:
        x, y, z = run["cells"][label]
        found += [((x, y + 1, z), AIR), ((x, y, z), AIR), ((x, y - 1, z), STONE)]
    return found


def tooFar(run):
    """要报开的几个里离玩家（脚下）超过 8 格的：服务端不收这样的"开"。"""
    foot = compFactory.CreatePos(run["player"]).GetFootPos()
    return [label for label in REPORTED if foot is None or not CabinetOpeners.stillValid(foot, run["cells"][label])]


def putBack(run):
    """McdkCabinetRealTest 把玩家挪到柜门前面过的：放回原来的位置、朝向、飞不飞（没挪过什么都不做）。"""
    came = run.pop("real_from", None)
    if came:
        compFactory.CreatePos(run["player"]).SetFootPos(came["foot"])
        compFactory.CreateRot(run["player"]).SetRot(came["rot"])
        compFactory.CreateFly(run["player"]).ChangePlayerFlyState(came["flying"])


def restore(run):
    """柜里的东西先清空（拆的时候不往外掉），方块（按方块状态，SceneUndo）、手里的东西、朝向（被挪过的玩家还有位置）放回去，
    场地里新出来的掉落物删掉。返回没放回去的格子 [[坐标, 要的方块名, 读到的方块名]]。"""
    putBack(run)
    itemComp, dim = compFactory.CreateItem(levelId), run["dim"]
    for label in LABELS:
        pos = run["cells"][label]
        if block(pos, dim)["name"] == CABINET:
            for slot in range(CabinetLook.SLOTS):
                itemComp.SpawnItemToContainer({"newItemName": AIR, "count": 0}, slot, pos, dim)
    failed = SceneUndo.restore(run["saved"], dim)
    for entityId in itemsIn(run):
        DestroyEntity(entityId)
    SetCarriedItem(run["player"], run["hand"])
    compFactory.CreateRot(run["player"]).SetRot(run["rot"])
    return failed
