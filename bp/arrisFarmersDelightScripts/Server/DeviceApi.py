# -*- coding: utf-8 -*-
"""DeviceApi - 设备接口 ext.devices 的服务端：认这一格是哪种设备、过后五道门、交给那种设备的模块；被 ModServer 导入时就把实现交进门面（服务端）

门面（Api/ExtensionApi/Devices.py）查完入参（bad_args）才到这里。按契约的先后：这一格不是设备（不是 blocks() 列的方块、区块没加载——
没加载的区块里读到的是空气——、方块实体数据读不到；炉灶刚点着 / 熄灭、换方块带过去的东西还没写进新方块实体（StoveSwap.pending）也算读不到，
这时放上去的会被随后写进去的快照盖掉，view 同样是 None）→ not_a_device；action 和这种设备对不上 → bad_action；执行者不存在 / 死了 → denied；
不在这个维度 → wrong_dimension；脚下到方块中心超过 7 格 → too_far。四种设备各一个模块（DevicePot / DeviceBoard / DevicePan / DeviceStove），
各有 BLOCKS、view(维度, 坐标, 方块名, 方块实体数据) -> 那种设备自己的键、act(请求, 方块实体数据, 执行者) -> 回答。
isHeated（"这一格下面热不热"）是 Helpers/Heat.IsHeatedAt：和厨锅 / 煎锅判自己热不热同一条规则，这一格是什么方块都行。
replaceStove（把一座炉灶换成另一座）是 DeviceStove.replace：不是执行者的动作，不过上面那几道门，自己判这一格和要换成的方块。
交进门面不等 LoadServerAddonScriptsAfter：别的模组的 LoadServerAddonScriptsAfter 和农夫乐事的谁先谁后没有保证，女仆可能比 ready 先用到它。
"""
from . import DeviceBoard, DevicePan, DevicePot, DeviceStove, StoveSwap
from .Helpers.Engine import compFactory, levelId, GetBlockEntityData, GetEngineTypeStr
from .Helpers.Heat import IsHeatedAt
from .Helpers.Player import IsCreative
from ..Api.ExtensionApi import DeviceCalls as Calls
from ..Api.ExtensionApi import Devices

_KINDS = ((Calls.POT, DevicePot), (Calls.BOARD, DeviceBoard), (Calls.SKILLET, DevicePan), (Calls.STOVE, DeviceStove))
_MODULES = dict(_KINDS)


class Actor(object):
    """执行者：设备模块只问它是不是创造模式的玩家（砧板切菜的耐久：创造模式的玩家不磨；别的实体没有游戏模式，照常磨）。"""

    def __init__(self, entityId):
        self.entityId = entityId
        self.creative = GetEngineTypeStr(entityId) == "minecraft:player" and IsCreative(entityId)


def blocks():
    """设备代码认的全部方块：{种类: [方块名, ...]}。"""
    return dict((kind, list(module.BLOCKS)) for kind, module in _KINDS)


def kindOf(blockName):
    """方块名是哪种设备；不是设备 None。"""
    for kind, module in _KINDS:
        if blockName and blockName in module.BLOCKS:
            return kind
    return None


def _device(pos, dim):
    """这一格的 (种类, 方块名, 方块实体数据)；不是设备、区块没加载、数据读不到（炉灶换方块的快照还没写进来也算）是 None。"""
    block = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim)
    name = block.get("name") if block else None
    kind = kindOf(name)
    data = GetBlockEntityData(dim, pos) if kind else None
    if not data or (kind == Calls.STOVE and StoveSwap.pending(dim, pos)):
        return None
    return (kind, name, data)


def view(pos, dim):
    found = _device(pos, dim)
    if found is None:
        return None
    kind, name, data = found
    state = _MODULES[kind].view(dim, pos, name, data)
    state.update({"kind": kind, "block": name, "pos": pos, "dimensionId": dim})
    return state


def _actorProblem(request):
    """执行者那三道门：不存在 / 死了、不在这个维度、脚下离方块中心太远；都过了是 None。"""
    actor = request.actor
    if not compFactory.CreateGame(levelId).IsEntityAlive(actor):
        return Calls.DENIED
    if compFactory.CreateDimension(actor).GetEntityDimensionId() != request.dimensionId:
        return Calls.WRONG_DIMENSION
    foot = compFactory.CreatePos(actor).GetFootPos()
    if not foot:
        return Calls.DENIED
    gap = [request.pos[axis] + 0.5 - foot[axis] for axis in range(3)]
    if sum(part * part for part in gap) > Calls.REACH * Calls.REACH:
        return Calls.TOO_FAR
    return None


def act(request):
    found = _device(request.pos, request.dimensionId)
    if found is None:
        return Calls.refused(Calls.NOT_A_DEVICE)
    kind, _name, data = found
    if Calls.ACTIONS[request.verb].get(request.action) != kind:
        return Calls.refused(Calls.BAD_ACTION)
    problem = _actorProblem(request)
    if problem is not None:
        return Calls.refused(problem)
    return _MODULES[kind].act(request, data, Actor(request.actor))


Devices.provide(blocks=blocks, view=view, act=act, heated=IsHeatedAt, replaceStove=DeviceStove.replace)
