# -*- coding: utf-8 -*-
"""StoveBurn - 踩在点燃的炉灶上被烫（双端，纯规则）

JE AbstractStoveBlock.burnEntitySteppingOnStove（FD 1.3.4），实体站在点燃的炉灶上每刻判一次：
炉灶点燃、实体碰撞盒碰到炉面上那块烤架区（GRILLING_AREA = Block.box(3, 0, 3, 13, 1, 13)，平移到炉灶上面一格）、
不在潜行（isSteppingCarefully）、不防火（fireImmune）、是生物（LivingEntity）、脚上没有冰霜行者，
才 hurt(STOVE_BURN, 1.0)：半颗心，之后靠无敌帧每 10 刻（0.5 秒）扎一下。
STOVE_BURN 不在 is_fire 标签里，所以抗火药水挡不住、火焰保护不加成；护甲、普通保护照常减伤（没有 bypasses_armor）；
没有攻击者（getSimpleDamageSource），不击退。
基岩版的伤害类型取 campfire（Server/Stove.BURN_CAUSE）：引擎的"是火焰伤害"只认 fire、fire_tick、lava、magma
（Strata 引擎研究 17_entity_combat damage.md §1.1：fire_immune 的免疫、抗火都按它），campfire 不在里面，所以 JE 的 fireImmune()
那一条要自己判：实体现在的组件里有没有 minecraft:fire_immune（FireImmunity，按实体类型记）。
JE 每刻都 hurt、靠无敌帧挡成 10 刻一下；这边每刻都判便宜的几条（hotFloor：烤架区、潜行、防火），照无敌帧的周期才真调引擎的 Hurt
（HurtPacer），挨烫的节奏不变。冰霜行者要读脚上那一格，只在真要扎的那一刻才读（HurtPacer.step 的 confirm）：以前每个踩炉事件都调
GetEquItemEnchant(FOOT_SLOT)，脚上没东西时引擎每调一次往调试日志写一行 get_item_damaged_value_by_equ armor item none（2026-12-17
第七轮、第八轮实机：4 秒 322 / 328 行，行数正好是玩家、猪的踩炉事件数；网易的调试日志本来就占用户的 C 盘）。现在读的是脚上那件的物品字典
（Server/Stove._frostWalker：GetEntityItem(ARMOR_POS, FOOT_SLOT)），看它的 enchantData（bootsHaveFrostWalker）。
"""
# 烤架区（相对炉灶上面一格的西北下角，单位格）：JE 的 Block.box(3, 0, 3, 13, 1, 13) 除以 16
GRILL_LOW = (3 / 16.0, 0.0, 3 / 16.0)
GRILL_HIGH = (13 / 16.0, 1 / 16.0, 13 / 16.0)
# 一次烫的伤害
DAMAGE = 1.0
# 冰霜行者的附魔号（ModAPI 的 EnchantType.FrostWalker）、鞋子的盔甲槽号（ArmorSlotType.FOOT）、盔甲栏（ItemPosType.ARMOR）
FROST_WALKER = 25
FOOT_SLOT = 3
ARMOR_POS = 3
# JE 的 fireImmune()（EntityType 的 fireImmune）在基岩版是实体定义里的这个组件
FIRE_IMMUNE = "minecraft:fire_immune"
# 引擎算"火焰伤害"（fire_immune 免疫、抗火挡得住、火焰保护加成）的伤害类型（Strata 引擎研究 damage.md §1.1，3.9 反编译 ActorDamageSource 槽 4）
FIRE_CAUSES = frozenset(["fire", "fire_tick", "lava", "magma"])
# JE 的无敌帧：挨了一下以后 invulnerableTime = 20，hurt 要等它降到 10 才收——同样大的伤害 10 刻扎一下；一秒 20 刻
COOLDOWN_TICKS = 10
COOLDOWN_SECONDS = COOLDOWN_TICKS / 20.0
# 记着的实体超过这么多个就顺手丢掉冷却已过的（随区块卸载的实体不来 EntityRemoveEvent，记录别越攒越多）
PRUNE_AT = 64


def grillBox(stovePos):
    """点燃的炉灶在 stovePos 时，烤架区的世界坐标盒子。"""
    x, y, z = stovePos
    return ((x + GRILL_LOW[0], y + 1 + GRILL_LOW[1], z + GRILL_LOW[2]), (x + GRILL_HIGH[0], y + 1 + GRILL_HIGH[1], z + GRILL_HIGH[2]))


def entityBox(footPos, width, height):
    half = width / 2.0
    return ((footPos[0] - half, footPos[1], footPos[2] - half), (footPos[0] + half, footPos[1] + height, footPos[2] + half))


def touchesGrill(stovePos, footPos, width, height):
    """实体的碰撞盒碰没碰到烤架区（边贴边不算，与 AABB.intersects 一致）。"""
    grill = grillBox(stovePos)
    box = entityBox(footPos, width, height)
    return all(box[0][i] < grill[1][i] and box[1][i] > grill[0][i] for i in range(3))


def hasFrostWalker(enchants):
    """鞋子的附魔表 [(附魔号, 等级), ...] 里有没有冰霜行者（等级 > 0）；没有附魔时引擎给 None。"""
    return any(kind == FROST_WALKER and level > 0 for kind, level in (enchants or ()))


def bootsHaveFrostWalker(itemDict):
    """脚上那件的物品字典（GetEntityItem 读的，没东西是 None）带不带冰霜行者：看它的 enchantData。"""
    return bool(itemDict) and (itemDict.get("count") or 0) > 0 and hasFrostWalker(itemDict.get("enchantData"))


def hotFloor(touching, sneaking, living, fireImmune):
    """冰霜行者以外的几条（每刻都判的便宜的）：碰到烤架区、是生物、没潜行、不防火。fireImmune 是不带参数的函数（前面的不烫了就不问）。"""
    return bool(touching and living and not sneaking and not fireImmune())


def burns(touching, sneaking, living, fireImmune, frostWalker):
    """JE 的几条豁免合起来：都不豁免才烫。

    fireImmune、frostWalker 是不带参数的函数（要问引擎，前面的条件已经不烫了就不问；先问防火，和 JE 的先后一样）。
    游戏里冰霜行者不在这里问：Server/Stove 每刻只判 hotFloor，冰霜行者交给 HurtPacer.step 的 confirm，真要扎的那一刻才读脚上那一格。
    """
    return hotFloor(touching, sneaking, living, fireImmune) and not frostWalker()


class FireImmunity(object):
    """实体类型防不防火（JE 的 fireImmune() 是实体类型的属性）：第一次问到这种实体时读一次它现在的组件（引擎的 GetComponents），按类型记着。"""

    def __init__(self):
        self.known = {}

    def of(self, entityType, readComponents):
        if entityType not in self.known:
            self.known[entityType] = FIRE_IMMUNE in (readComponents() or {})
        return self.known[entityType]


class HurtPacer(object):
    """照 JE 的无敌帧周期才真调 Hurt：每个实体距上一次调满 COOLDOWN_TICKS 刻才放行。

    刻数用站立事件数（碰没碰到烤架、潜没潜行都算：JE 的无敌帧照样一刻一刻地减）；离开过炉灶（事件断了）就看墙上时间，过了 COOLDOWN_SECONDS
    也算满。两样哪个先到都行。2026-12-17 第八轮实机：站在炉灶上时引擎一刻发两次 OnStandOnBlockServerEvent（2 秒 80 ~ 84 次），
    所以数满 10 次是第 5 刻：那一次真调被引擎自己的无敌帧挡掉，第 10 刻那一次才扎得进去——掉血照旧 10 刻一下（两段 2 秒玩家 4 / 4、猪 5 / 4），
    真调 Hurt、读脚上那件是 2 秒 8 ~ 9 次。没为它改成数满 20 次：那样正好第 10 刻才调，引擎的无敌帧那一刻要是还没过，就成了 20 刻一下、掉血少一半。
    按实体记；冷却过了、这一刻又不烫的记录丢掉，实体没了（EntityRemoveEvent，调 forget）也丢掉，记着的多了顺手清掉冷却已过的。
    """

    def __init__(self):
        self.last = {}           # 实体 id -> [上一次放行的时间（秒）, 之后又来过几次站立事件]

    def step(self, entityId, now, burning, confirm=None):
        """站立事件来一次：burning 是这一刻照 JE 烫不烫（便宜的那几条）。返回这一次要不要真调 Hurt。
        confirm：不带参数的函数，冷却满了、burning 又是真时才问的最后一条（冰霜行者：要读脚上那一格）；它说不，这一刻就当不烫。"""
        last = self.last.get(entityId)
        cooled = last is None or last[1] + 1 >= COOLDOWN_TICKS or now - last[0] >= COOLDOWN_SECONDS
        if burning and cooled and (confirm is None or confirm()):
            if last is None and len(self.last) >= PRUNE_AT:
                self._prune(now)
            self.last[entityId] = [now, 0]
            return True
        if last is not None and cooled:
            del self.last[entityId]
        elif last is not None:
            last[1] += 1
        return False

    def forget(self, entityId):
        """实体没了：丢掉它的记录。"""
        self.last.pop(entityId, None)

    def _prune(self, now):
        for entityId in [key for key, value in self.last.items() if now - value[0] >= COOLDOWN_SECONDS]:
            del self.last[entityId]
