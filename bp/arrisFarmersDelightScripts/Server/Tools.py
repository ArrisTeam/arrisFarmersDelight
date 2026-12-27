# -*- coding: utf-8 -*-
"""Tools - 刀与洋葱的战利品、刀的磨损、煎锅打人的音效、扔烂番茄（服务端）

刀的额外掉落（看击杀者的主手，不限玩家）和洋葱掉落（只给玩家、车万女仆的女仆）照 JE 的战利品修饰器，概率与掉落表在 Shared/Data/MobLoot.py，结算在 Shared/Rules/MobLoot.py。
刀的磨损照 JE（打一下、挖掉硬度不是 0 的方块各 1 点）：引擎多扣的退回去（OnKnifeDurability），引擎不扣的自己扣（OnKnifeMinesBlock，规则 Shared/Rules/KnifeWear.py）。
煎锅打人的音效照 JE 的 playSkilletAttackSound（重击 / 轻击，挑法在 Shared/Rules/SkilletRules.AttackClock，音量音调 attackSound）。
烂番茄扔出去、砸中东西的声音照 JE 的 RottenTomatoItem / RottenTomatoEntity（Shared/Rules/RottenTomato.py），打中玩家不击退（OnRottenTomatoKnock）。
"""
import random
import time

from .EventRegistry import registerHandler
from .Helpers.Engine import compFactory, levelId, ItemPosType, NOBODY, GetCarriedItem, GetEngineTypeStr
from .Helpers.Fx import ToAllPlayerPlaySound
from .Helpers.Items import IsKnife
from .Helpers.Player import SetCarriedDurability, SetNotCreateItem
from ..Shared.Data.MobLoot import KNIFE_HAM, ONION_MOBS, PROJECTILES
from ..Shared.Rules import KnifeWear, MobLoot, RottenTomato
from ..Shared.Rules.SkilletRules import SKILLET_ITEM, AttackClock, attackSound, wearAfter

# 洋葱给谁：JE 写着 killed_by_player，看的是 LivingEntity.hurt 记的 lastHurtByPlayer——玩家打的记玩家，驯服的动物打的记它的主人（原版只有狼，
# Forge 1.20.1 的补丁改成所有 TamableAnimal，车万女仆的 EntityMaid 就是）。这边放开女仆这一种，别的非玩家没有
ONION_KILLERS = ("minecraft:player", "ysm_maid:maid")
_swings = AttackClock()


def _killerOf(attackerId):
    # 击杀者（JE 战利品上下文的 killer）：箭、三叉戟算射它的那个，别的就是打的那个；没有（摔死、发射器射的箭……）是 None
    if attackerId not in NOBODY and GetEngineTypeStr(attackerId) in PROJECTILES:
        attackerId = compFactory.CreateActorOwner(attackerId).GetEntityOwner()
    return None if attackerId in NOBODY else attackerId


@registerHandler("EntityDieLoottableServerEvent")
def OnMobLoot(args):
    # 主手拿着刀杀死生物额外掉落（皮革、羽毛、火腿……）：JE 的 scavenging_* 只看击杀者的主手，玩家、女仆、捡了刀的僵尸都算；
    # 幼年的不掉（JE 的幼年动物不掷战利品表：LivingEntity.shouldDropLoot）。洋葱只有玩家、女仆（ONION_KILLERS）杀死僵尸、灾厄村民
    # 才有概率掉（用什么武器都行；怪物一类 JE 幼年的照掷，小僵尸也掉）。什么生物死了都来：不会多掉东西的到第一步为止
    dieEntityId = args["dieEntityId"]
    entityName = GetEngineTypeStr(dieEntityId)
    killerId = _killerOf(args.get("attacker")) if MobLoot.hasExtras(entityName) else None
    if killerId is None:
        return
    handItemDict = compFactory.CreateItem(killerId).GetEntityItem(ItemPosType.CARRIED, 0, True)      # 玩家、生物都读得到（GetPlayerItem 只认玩家）
    looting = MobLoot.enchantLevel(handItemDict, MobLoot.LOOTING)
    drops = []
    if handItemDict and IsKnife(handItemDict["newItemName"]) and not compFactory.CreateEntityDefinitions(dieEntityId).IsBaby():
        burning = entityName in KNIFE_HAM and bool(compFactory.CreateAttr(dieEntityId).IsEntityOnFire())
        drops.extend(MobLoot.knifeDrops(entityName, burning, looting))
    if entityName in ONION_MOBS and GetEngineTypeStr(killerId) in ONION_KILLERS:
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
