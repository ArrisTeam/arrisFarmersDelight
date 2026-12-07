# -*- coding: utf-8 -*-
"""Backstabbing - 背刺魔咒：玩家从背后打中目标时伤害加成（服务端）

照 JE 的 BackstabbingEnchantment.BackstabbingEvent（LivingHurtEvent）：伤害来源是玩家、主手物品带背刺、伤害来的位置
（近战是玩家的位置，弹射物是弹射物的位置）在目标视线背后，就把伤害乘上去，并在玩家那里响一声暴击音。规则见
Shared/Rules/Backstabbing.py。DamageEvent 的 damage 是护甲结算前的值，和 JE 改的是同一步。
"""
from .EventRegistry import registerHandler
from .Helpers.Engine import compFactory, GetCarriedItem, GetEngineTypeStr
from .Helpers.Fx import ToAllPlayerPlaySound
from ..Shared.Rules import Backstabbing as Rules

PLAYER = "minecraft:player"
# JE BackstabbingEnchantment（java:79）：PLAYER_ATTACK_CRIT 1.0 / 1.0，在攻击者的位置。基岩版 3.10 原版有暴击声 game.player.attack.critical
# （采样 sounds/mob/player/attack/crit1-3，名字对得上 JE 的 entity/player/attack/crit1-3）；它每个采样自带 0.2（JE 的自带 0.7），
# 引擎把调用的音量钳在 1，补不回来。原来用的是重击声 game.player.attack.strong
CRIT_SOUND = ("game.player.attack.critical", 1.0, 1.0)


@registerHandler("DamageEvent")
def OnBackstab(args):
    attackerId, targetId = args.get("srcId"), args.get("entityId")
    if not attackerId or attackerId == targetId or GetEngineTypeStr(attackerId) != PLAYER:
        return
    level = Rules.levelOf(GetCarriedItem(attackerId, True))
    if level <= 0:
        return
    sourceId = args.get("projectileId") or attackerId
    sourcePos = compFactory.CreatePos(sourceId).GetFootPos() or compFactory.CreatePos(attackerId).GetFootPos()
    targetPos = compFactory.CreatePos(targetId).GetFootPos()
    rot = compFactory.CreateRot(targetId).GetRot()
    if not sourcePos or not targetPos or not rot or not Rules.isBehind(Rules.lookOf(rot), targetPos, sourcePos):
        return
    args["damage"] = Rules.damageOf(float(args.get("damage") or 0), level)
    attackerPos = compFactory.CreatePos(attackerId).GetFootPos()
    if attackerPos:
        ToAllPlayerPlaySound(compFactory.CreateDimension(attackerId).GetEntityDimensionId(), attackerPos, *CRIT_SOUND)
