# -*- coding: utf-8 -*-
"""PumpkinCarving - 拿刀右键南瓜：雕成雕刻南瓜、弹出 4 颗南瓜种子（服务端）

照 JE：刀带 SHEARS_CARVE，原版 PumpkinBlock.use 对它和对剪刀一样（规则、数和出处在 Shared/Rules/PumpkinCarve.py）。
是不是刀照别处同一条规则（Server/Helpers/Items.IsKnife：knifeList、arris:knife、common:knife），下游的刀也雕。
优先级 60：排在物品放成方块（98）之后、种稻 / 骨粉 / 菌落（50）之前（见 Server/ModServer.py 的优先级表）；用上了就认领。
"""
import random

from .EventRegistry import registerHandler
from .Helpers.Drops import PopItem
from .Helpers.Engine import compFactory, levelId, GetCarriedItem
from .Helpers.Fx import ToAllPlayerPlaySound
from .Helpers.Items import IsKnife
from .Helpers.Player import SetPlayerUsedCD
from .Tools import WearHeldKnife
from ..Shared.Rules import PumpkinCarve as Rules


@registerHandler("ServerItemUseOnEvent", match=Rules.PUMPKIN, priority=60)
def OnCarvePumpkin(args):
    itemDict = args["itemDict"]
    playerId = args["entityId"]
    if not itemDict or not IsKnife(itemDict["newItemName"]) or compFactory.CreatePlayer(playerId).isSneaking() is True:
        return
    args["ret"] = True                                 # 刀自己没有对方块的用法；按住右键每刻重发时也一样
    if SetPlayerUsedCD(playerId) is True:
        return True
    pos = (args["x"], args["y"], args["z"])
    dimensionId = args["dimensionId"]
    rot = compFactory.CreateRot(playerId).GetRot()
    facing = Rules.carvedFacing(args["face"], rot[1] if rot else 0.0)
    compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": Rules.CARVED, "aux": 0}, 0, dimensionId)
    compFactory.CreateBlockState(levelId).SetBlockStates(pos, {Rules.FACING_STATE: facing}, dimensionId)
    ToAllPlayerPlaySound(dimensionId, (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5), *Rules.SOUND)
    where, motion = Rules.seedDrop(pos, facing, random)
    PopItem(dimensionId, where, {"newItemName": Rules.SEEDS, "newAuxValue": 0, "count": Rules.SEED_COUNT}, motion)
    held = GetCarriedItem(playerId, True)
    if held and held["newItemName"] == itemDict["newItemName"]:
        WearHeldKnife(playerId, held)
    return True
