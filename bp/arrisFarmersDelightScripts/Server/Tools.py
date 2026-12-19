# -*- coding: utf-8 -*-
"""Tools - 刀与洋葱的战利品、刀的磨损、煎锅打人的音效、扔烂番茄（服务端）

刀的额外掉落和洋葱掉落照 JE 的战利品修饰器，概率与掉落表在 Shared/Data/MobLoot.py，结算在 Shared/Rules/MobLoot.py。
刀的磨损照 JE（打一下、挖掉硬度不是 0 的方块各 1 点）：引擎多扣的退回去（OnKnifeDurability），引擎不扣的自己扣（OnKnifeMinesBlock，规则 Shared/Rules/KnifeWear.py）。
煎锅打人的音效照 JE 的 playSkilletAttackSound（重击 / 轻击，挑法在 Shared/Rules/SkilletRules.AttackClock，音量音调 attackSound）。
烂番茄扔出去、砸中东西的声音照 JE 的 RottenTomatoItem / RottenTomatoEntity（Shared/Rules/RottenTomato.py），打中玩家不击退（OnRottenTomatoKnock）。
"""
import random
import time

from .EventRegistry import registerHandler
from .Helpers.Engine import compFactory, levelId, GetCarriedItem, GetEngineTypeStr
from .Helpers.Fx import ToAllPlayerPlaySound
from .Helpers.Items import IsKnife
from .Helpers.Player import SetCarriedDurability, SetNotCreateItem
from ..Shared.Data.MobLoot import KNIFE_HAM, PROJECTILES
from ..Shared.Rules import KnifeWear, MobLoot, RottenTomato
from ..Shared.Rules.SkilletRules import SKILLET_ITEM, AttackClock, attackSound, wearAfter

PLAYER = "minecraft:player"
_swings = AttackClock()


def _killerPlayer(attackerId):
    # 击杀者是玩家（含玩家射出的箭、三叉戟）时返回玩家 ID，否则 None
    if not attackerId:
        return None
    attackerType = GetEngineTypeStr(attackerId)
    if attackerType == PLAYER:
        return attackerId
    if attackerType in PROJECTILES:
        ownerId = compFactory.CreateActorOwner(attackerId).GetEntityOwner()
        if ownerId and GetEngineTypeStr(ownerId) == PLAYER:
            return ownerId
    return None


@registerHandler("EntityDieLoottableServerEvent")
def OnMobLoot(args):
    # 手里拿着刀杀死生物额外掉落（皮革、羽毛、火腿……），幼年的不掉（JE 的幼年动物不掷战利品表：LivingEntity.shouldDropLoot）；
    # 玩家杀死僵尸、灾厄村民有概率掉洋葱（用什么武器都行；怪物一类 JE 幼年的照掷，小僵尸也掉）
    playerId = _killerPlayer(args.get("attacker"))
    if playerId is None:
        return
    dieEntityId = args["dieEntityId"]
    entityName = GetEngineTypeStr(dieEntityId)
    handItemDict = GetCarriedItem(playerId, True)
    looting = MobLoot.enchantLevel(handItemDict, MobLoot.LOOTING)
    drops = []
    if handItemDict and IsKnife(handItemDict["newItemName"]) and not compFactory.CreateEntityDefinitions(dieEntityId).IsBaby():
        burning = entityName in KNIFE_HAM and bool(compFactory.CreateAttr(dieEntityId).IsEntityOnFire())
        drops.extend(MobLoot.knifeDrops(entityName, burning, looting))
    drops.extend(MobLoot.onionDrops(entityName, looting))
    if drops:
        itemList = args["itemList"]
        itemList.extend(MobLoot.lootEntries(drops))
        args["itemList"] = itemList
        args["dirty"] = True


@registerHandler("PlayerAttackEntityEvent")
def OnSkilletAttack(args):
    playerId = args["playerId"]
    itemDict = GetCarriedItem(playerId)
    if itemDict and itemDict["newItemName"] == SKILLET_ITEM:
        dimensionId = compFactory.CreateDimension(playerId).GetEntityDimensionId()
        ToAllPlayerPlaySound(dimensionId, compFactory.CreatePos(playerId).GetFootPos(),
                             *attackSound(_swings.sound(playerId, time.time()), random.random()))


@registerHandler("ItemDurabilityChangedServerEvent", match=IsKnife)
def OnKnifeDurability(args):
    # JE 的刀打一下、挖一块都只掉 1 点（KnifeItem.hurtEnemy、DiggerItem.mineBlock）。实机：农夫乐事的刀（组件式）打一下引擎扣 2 点（2026-12-09），
    # 旧格式的剑类刀（下游登记的）挖一块引擎扣 2 点（2026-11-26）。多出来的退回去，和煎锅同一条规则（修复变大的不动；引擎说不能改时只能算了）
    if args.get("canChange") is not False:
        args["durability"] = wearAfter(args["durabilityBefore"], args["durability"])


def WearHeldKnife(playerId, held):
    """手上这把刀照 JE 的 hurtAndBreak(1) 磨一点（Helpers/Player.SetCarriedDurability：创造模式、耐久魔咒免掉的不磨，剩余耐久降到 0 以下就碎了）；
    碎了在玩家那里响一声破碎（JE 的 broadcastBreakEvent）。held 要是带 userData 取的整件物品，写回去别的数据原样。"""
    SetCarriedDurability(playerId, held, compFactory.CreateDimension(playerId).GetEntityDimensionId(), compFactory.CreatePos(playerId).GetFootPos())


@registerHandler("DestroyBlockEvent")
def OnKnifeMinesBlock(args):
    # JE：刀是 DiggerItem，挖掉硬度不是 0 的方块掉 1 点（mineBlock）。农夫乐事的五把刀是组件式物品，引擎挖方块一点不扣（2026-12-09 实机），这里扣；
    # 硬度是引擎的 destroyTime（方块已经没了，按事件给的方块名问）。下游的旧格式刀引擎自己扣，不在这里
    playerId = args.get("playerId")
    held = GetCarriedItem(playerId, True) if playerId else None
    if not held or held["newItemName"] not in KnifeWear.OWN_KNIVES:
        return
    hardness = (compFactory.CreateBlockInfo(levelId).GetBlockBasicInfo(args["fullName"]) or {}).get("destroyTime")
    if KnifeWear.wearsWhenMining(hardness):
        WearHeldKnife(playerId, held)


@registerHandler("ItemUseAfterServerEvent", match=RottenTomato.ITEM)
def OnThrowRottenTomato(args):
    playerId = args["entityId"]
    SetNotCreateItem(playerId, args["itemDict"])
    dimensionId = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    ToAllPlayerPlaySound(dimensionId, compFactory.CreatePos(playerId).GetFootPos(), RottenTomato.THROW_SOUND,
                         RottenTomato.THROW_VOLUME, RottenTomato.throwPitch(random.random()))
    compFactory.CreateProjectile(levelId).CreateProjectileEntity(playerId, RottenTomato.ITEM)


@registerHandler("DamageEvent")
def OnRottenTomatoKnock(args):
    # JE：烂番茄打中玩家不击退（Player.hurt 对 0 伤害直接返回），打中生物照常击退。基岩投掷物组件的击退分不了目标：打中玩家的这一下在这里关掉击退。
    # 伤害 0、不击退、不点火的一下引擎整个不算（Strata 引擎研究 COMBAT_ENGINE §2.1），和 JE 的"玩家这一下什么都没发生"一样
    projectileId = args.get("projectileId")
    if projectileId and GetEngineTypeStr(projectileId) == RottenTomato.ITEM and not RottenTomato.knocksBack(GetEngineTypeStr(args["entityId"])):
        args["knock"] = False


@registerHandler("ProjectileDoHitEffectEvent")
def OnRottenTomatoHit(args):
    projectileId = args["id"]
    if GetEngineTypeStr(projectileId) != RottenTomato.ITEM:
        return
    dimensionId = compFactory.CreateDimension(projectileId).GetEntityDimensionId()
    for _ in range(RottenTomato.hitSounds(args["hitTargetType"])):
        ToAllPlayerPlaySound(dimensionId, (args["x"], args["y"], args["z"]), RottenTomato.HIT_SOUND, RottenTomato.HIT_VOLUME,
                             RottenTomato.hitPitch(random.random(), random.random()))
