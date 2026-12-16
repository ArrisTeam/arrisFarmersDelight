# -*- coding: utf-8 -*-
"""CabinetDoors - 橱柜开 / 关门的那两个时刻：客户端报来谁开了、关了哪个橱柜，按格子数人头，响开门 / 关门声、换开着 / 关着门的样子（服务端）

JE 的 CabinetBlockEntity（ContainerOpenersCounter）：第一个人打开时响开门声、方块态 OPEN 置真，最后一个人离开时响关门声、OPEN 置假
（规则 Shared/Rules/CabinetOpeners；先放声音再改方块态）；声音在柜门那一面的中心放（Shared/Rules/JeSounds.cabinetDoor），木桶的开 / 关声 0.5、
音调 0.9 ~ 1.0。对照表 A-194、C-232、A-193。样子是本包橱柜的方块态 arris:open（Server/CabinetStates.apply：先把柜里的东西取出来、改、原样放回；
下游加进 cabinetList 的旧格式橱柜没有这个方块态，只响声音）。
柜门朝哪（Shared/Rules/CabinetLook.doorFront）：本包的橱柜按方块态 arris:facing 读（新格式的 aux 是几个方块态拼起来的，不再等于朝向）；
下游加进 cabinetList 的旧格式橱柜照旧按 aux 读（原版箱子的 facing_direction，Placement.chestFrontOfAux，2026-12-09 实机）。
服务端没有容器开 / 关的事件；客户端的 ClientChestOpenEvent / ClientChestCloseEvent 对橱柜（netease:block_chest）来（2026-12-09 实机），
Client/CabinetDoors.py 收到是橱柜就报到端点 CabinetDoorReport：玩家 id 只信框架注入的；开的那一格要在这个玩家现在的维度里真是橱柜、
离他不超过 8 格（原版 Container.stillValidBlockEntity）；关不带坐标，就是他开着的那一个。
每 0.25 秒（JE 每 5 刻）重数一遍：下线了、换了维度、走出方块往外扩 5 格的盒子的玩家不算了（到 0 也响关门声、换回关门）；那一格不是橱柜了（被拆）就不算、不响。
没人开着却还开着门的（服务器停掉、崩掉时有人开着，存档里留着开门的样子）：随机刻（netease:random_tick）里这一格没人开着就换回关门、不响
（OnCabinetRandomTick；JE 没有这一步）。默认的随机刻速度下一格平均约 87 秒轮到一次（2.35 / 4096 每刻，见 docs/ARCHITECTURE.md「作物生长与耕地」）。
下游的柜子（cabinetList 或方块标签 farmersdelight:cabinets 里的，CabinetStates.isCabinet）一样数人头、响声音；带 arris:open 的也换样子，
方块 JSON 写了 netease:random_tick（tick_to_script）的随机刻里也关门。
"""
import random

from ..QuModLibs.Server import AllowCall, InjectHttpPlayerId
from . import CabinetStates
from .CabinetStates import isCabinet
from .EventRegistry import registerHandler
from .Helpers.Engine import compFactory, levelId, serverApi, GetBlockAux, GetBlockName
from .Helpers.Fx import ToAllPlayerPlaySound
from ..Shared.Rules import CabinetLook, CabinetOpeners as Rules, JeSounds

openers = Rules.Openers()
_timer = []


def _doors(events):
    """开 / 关门的那两个时刻（这一格从没人到有人、从有人到没人）：在柜门那一面放声音，换成开着 / 关着门的样子。"""
    for kind, (dimensionId, blockPos) in events:
        opened = kind == Rules.OPEN
        sound = JeSounds.CABINET_OPEN if opened else JeSounds.CABINET_CLOSE
        states = compFactory.CreateBlockState(levelId).GetBlockStates(blockPos, dimensionId)
        spot = JeSounds.cabinetDoor(blockPos, CabinetLook.doorFront(states, GetBlockAux(blockPos, dimensionId)))
        ToAllPlayerPlaySound(dimensionId, spot, sound, JeSounds.CABINET_VOLUME, JeSounds.cabinetPitch(random.random()))
        CabinetStates.apply(blockPos, dimensionId, {CabinetLook.OPEN: CabinetLook.OPENED if opened else CabinetLook.CLOSED})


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
        _doors(openers.close(playerId))
        return
    blockPos = _blockPos(data.get("pos"))
    dimensionId, at = _where(playerId)
    if data.get("open") is not True or blockPos is None or at is None:
        return
    if not isCabinet(GetBlockName(blockPos, dimensionId)) or not Rules.stillValid(at, blockPos):
        return
    _doors(openers.open(playerId, (dimensionId, blockPos)))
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
            _doors(openers.drop(playerId))


def _ensureTimer():
    if not _timer:
        _timer.append(compFactory.CreateGame(levelId).AddRepeatedTimer(Rules.RECHECK_SECONDS, recheck))


@registerHandler("DelServerPlayerEvent")
def OnCabinetOpenerLeft(args):
    _doors(openers.drop(args.get("id")))


@registerHandler("BlockRandomTickServerEvent", match=isCabinet)
def OnCabinetRandomTick(args):
    # 这一格没人开着、样子却还开着门（存档里留下的）：换回关门，不响。有人开着的不动
    blockPos, dimensionId = (args["posX"], args["posY"], args["posZ"]), args["dimensionId"]
    if not openers.count((dimensionId, blockPos)):
        CabinetStates.apply(blockPos, dimensionId, {CabinetLook.OPEN: CabinetLook.CLOSED})
