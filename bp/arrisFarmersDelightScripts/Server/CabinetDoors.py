# -*- coding: utf-8 -*-
"""CabinetDoors - 橱柜的开门 / 关门声：客户端报来谁开了、关了哪个橱柜，按格子数人头（服务端）

JE 的 CabinetBlockEntity（ContainerOpenersCounter）：第一个人打开响开门声、最后一个人离开响关门声（规则 Shared/Rules/CabinetOpeners），
在柜门那一面的中心放（Shared/Rules/JeSounds.cabinetDoor），木桶的开 / 关声 0.5、音调 0.9 ~ 1.0。对照表 A-194、C-232。
柜门朝哪按橱柜的 aux 读：橱柜是 netease:block_chest，aux 是原版箱子的 facing_direction（Shared/Rules/Placement.chestFrontOfAux，2026-12-09 实机）。
服务端没有容器开 / 关的事件；客户端的 ClientChestOpenEvent / ClientChestCloseEvent 对橱柜（netease:block_chest）来（2026-12-09 实机），
Client/CabinetDoors.py 收到是橱柜就报到端点 CabinetDoorReport：玩家 id 只信框架注入的；开的那一格要在这个玩家现在的维度里真是橱柜、
离他不超过 8 格（原版 Container.stillValidBlockEntity）；关不带坐标，就是他开着的那一个。
每 0.25 秒（JE 每 5 刻）重数一遍：下线了、换了维度、走出方块往外扩 5 格的盒子的玩家不算了（到 0 也响关门声）；那一格不是橱柜了（被拆）就不算、不响。
"""
import random

from ..QuModLibs.Server import AllowCall, InjectHttpPlayerId
from .EventRegistry import registerHandler
from .Helpers.Engine import compFactory, levelId, serverApi, GetBlockAux, GetBlockName
from .Helpers.Fx import ToAllPlayerPlaySound
from ..Shared.Data import Tags
from ..Shared.Data.Blocks import cabinetList
from ..Shared.Rules import CabinetOpeners as Rules, ItemTags, JeSounds
from ..Shared.Rules.Placement import chestFrontOfAux

openers = Rules.Openers()
_timer = []


def isCabinet(blockName):
    """橱柜：名单（活的，下游可追加）∪ 方块标签 farmersdelight:cabinets。"""
    return ItemTags.blockListed(blockName, cabinetList, Tags.CABINETS)


def _play(events):
    for kind, (dimensionId, blockPos) in events:
        sound = JeSounds.CABINET_OPEN if kind == Rules.OPEN else JeSounds.CABINET_CLOSE
        spot = JeSounds.cabinetDoor(blockPos, chestFrontOfAux(GetBlockAux(blockPos, dimensionId)))
        ToAllPlayerPlaySound(dimensionId, spot, sound, JeSounds.CABINET_VOLUME, JeSounds.cabinetPitch(random.random()))


def _blockPos(value):
    """客户端报来的坐标：三个整数（列表或元组），别的一律不收。"""
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        return None
    if not all(isinstance(number, int) and not isinstance(number, bool) for number in value):
        return None
    return tuple(value)


def _where(playerId):
    """玩家现在的 (维度, 脚下的位置)；读不到是 (None, None)。"""
    pos = compFactory.CreatePos(playerId).GetFootPos()
    if pos is None:
        return None, None
    return compFactory.CreateDimension(playerId).GetEntityDimensionId(), pos


@AllowCall
@InjectHttpPlayerId
def CabinetDoorReport(playerId, data):
    """端点：玩家 id 是框架注入的调用者，数据见 report。"""
    report(playerId, data)


def report(playerId, data):
    """playerId 报来的 {"open": True, "pos": [x, y, z]}（打开了这个橱柜）或 {"open": False}（关了开着的那个）。"""
    if not playerId or not isinstance(data, dict):
        return
    if data.get("open") is False:
        _play(openers.close(playerId))
        return
    blockPos = _blockPos(data.get("pos"))
    dimensionId, at = _where(playerId)
    if data.get("open") is not True or blockPos is None or at is None:
        return
    if not isCabinet(GetBlockName(blockPos, dimensionId)) or not Rules.stillValid(at, blockPos):
        return
    _play(openers.open(playerId, (dimensionId, blockPos)))
    _ensureTimer()


def recheck():
    """JE 的 recheckOpeners：重数一遍开着橱柜的人。"""
    online = set(serverApi.GetPlayerList() or ())
    for playerId, place in openers.openers():
        dimensionId, blockPos = place
        if not isCabinet(GetBlockName(blockPos, dimensionId)):
            openers.forget(place)
            continue
        where, at = _where(playerId) if playerId in online else (None, None)
        if where != dimensionId or at is None or not Rules.inReach(at, blockPos):
            _play(openers.drop(playerId))


def _ensureTimer():
    if not _timer:
        _timer.append(compFactory.CreateGame(levelId).AddRepeatedTimer(Rules.RECHECK_SECONDS, recheck))


@registerHandler("DelServerPlayerEvent")
def OnCabinetOpenerLeft(args):
    _play(openers.drop(args.get("id")))
