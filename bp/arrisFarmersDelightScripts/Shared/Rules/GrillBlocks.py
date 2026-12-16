# -*- coding: utf-8 -*-
"""GrillBlocks - 炉灶的两种方块（点着的 / 熄着的）、哪些方块能摆烤位、熄着时 FD 的件怎么冷却、什么东西点得着 / 灭得了（双端，纯规则）

JE 的炉灶只有一个方块，点没点着是方块状态 LIT（AbstractStoveBlock.java:53）：放食物、开站点、画烤架都不看 LIT（use 对 LIT 只分点火 / 灭火，:66-77），
只有"烤不烤"看（AbstractStoveBlockEntity.serverTick:104-108：点着 cookAndOutputItems，熄着 coolItems）。基岩版的方块状态改不了名字，
点着的是 arris:stove，熄着的是另一个方块 arris:stove_extinguish（bp/netease_blocks/arris_stove_extinguish.json），点火 / 灭火就是换方块（Server/StoveSwap.py）。
对外的两张名单不动（下游按引用读，linkage.md）：StoveList = 会烤东西的（点着的）炉灶，CanProvideHeatBlockList = 给上面的锅和煎锅热的方块，
熄着的方块不在里面：熄着的灶上不烤、不烫脚、不给锅热。"能摆东西 / 开站点 / 要画"是另一个说法：灶方块 = 点着的 + 熄着的（GRILL_BLOCKS，活的）。
点着的 -> 熄着的是 Shared/Data/Cooking.StoveUnlitDict（UNLIT_OF 就是它）：农夫乐事自己的一对，加上新接口 ext.registerStove(点着的, unlit=熄着的)
登记的下游炉灶（农夫乐事替它点火 / 灭火、换方块带东西）。只往 StoveList 追加、没登记熄灭版的炉灶照旧只有点着的，点不灭也灭不了（twinOf 回 None）。
上面盖住了照 JE 处理（放不上、东西掉出来、站点不开）只对 Cooking.StoveCoverList 里的炉灶（checksCover）：JE 的 isStoveTopCovered 只判农夫乐事自己的 StoveBlock。
"""
from ..Data.Cooking import StoveCoverList, StoveList, StoveStillList, StoveUnlitDict

UNLIT_OF = StoveUnlitDict      # 点着的炉灶 -> 熄着的孪生方块（就是那张表：新接口登记的、客户端表同步并进来的都在里面；不是对外契约）

COOL_PER_SECOND = 2.0      # 熄着时 FD 的件每刻进度 -2（AbstractStoveBlockEntity.java:147），烤的时候每刻 +1（:120）：凉得比烤得快一倍；都按真实时间

FLINT_AND_STEEL, FIRE_CHARGE = "minecraft:flint_and_steel", "minecraft:fire_charge"
WATER_BUCKETS = ("minecraft:water_bucket",)       # FD 的 #forge:buckets/water（CommonTags.Items.BUCKETS_WATER），原版里只有水桶
IGNITE, EXTINGUISH = "ignite", "extinguish"
WEAR, SPEND, EMPTY = "wear", "spend", "empty"      # 用掉什么：磨损 1 点耐久（hurtAndBreak）/ 少一个（shrink）/ 换成剩余物（getCraftingRemainingItem，空桶）
SOUND_IGNITE, SOUND_CHARGE, SOUND_FIZZ = "fire.ignite", "mob.ghast.fireball", "random.fizz"     # FLINTANDSTEEL_USE / FIRECHARGE_USE / 灭火声
SOUND_FOOD = ("block.lantern.place", 0.5, 1.0)       # 放食物上去（AbstractStoveBlock.java:140 的 LANTERN_PLACE 0.5 / 1.0）：(声音名, 音量, 音调)


def isLit(blockName):
    """点着的炉灶：StoveList 里的（下游追加的也算）。"""
    return blockName in StoveList


def litOf(blockName):
    """熄着的方块 -> 它点着时是哪个方块；不是熄着的炉灶是 None（表是活的，每次现查：几座炉灶，几条）。"""
    if not blockName:
        return None
    return next((lit for lit, unlit in UNLIT_OF.items() if unlit == blockName), None)


def isUnlit(blockName):
    return litOf(blockName) is not None


def isGrill(blockName):
    """能摆烤位、开站点、要画烤架的方块：点着的和熄着的。"""
    return isLit(blockName) or isUnlit(blockName)


def twinOf(blockName):
    """点火 / 灭火要换成的方块：点着的 -> 熄着的，熄着的 -> 点着的；没有孪生方块的炉灶（只往 StoveList 追加、没登记熄灭版的）是 None。"""
    return UNLIT_OF.get(blockName) or litOf(blockName) if blockName else None


def checksCover(blockName):
    """这座炉灶上面盖住了要不要照 JE 处理（放不上去、烤架上的东西掉出来、站点不开）：点着的在 StoveCoverList 里，或者熄着的、点着时在里面。
    JE 的 AbstractStoveBlock.isStoveTopCovered 开头就是 instanceof StoveBlock，下游继承 AbstractStoveBlock 的炉灶不判（Cooking.StoveCoverList）。"""
    return bool(blockName) and (blockName in StoveCoverList or litOf(blockName) in StoveCoverList)


def ticksWhenUnlit(blockName):
    """熄着的这座炉灶还走不走一步（照原样烤的那件往回凉、盖住了掉东西，JE 的 AbstractStoveBlockEntity.serverTick 熄着也跑）：
    点着的、农夫乐事自己的熄着的都走；ext.registerStove(..., unlitTicks=False) 登记的熄着时不走（StoveStillList：JE 里熄着时没有 ticker）。"""
    return litOf(blockName) not in StoveStillList


def twinProblem(lit, unlit):
    """ext.registerStove(lit, unlit=unlit) 登记熄灭版之前查：两个是同一个方块、熄灭版本身是点着的炉灶、熄灭版已经是别的炉灶的、
    这座炉灶已经有别的熄灭版、点着的这个是别的炉灶的熄灭版，都不行（一个方块只能在一对里当一个角色）。返回哪里不对（文字）；没问题是 None。"""
    if unlit == lit:
        return "熄灭版和点着的是同一个方块"
    if unlit in StoveList:
        return "熄灭版 %s 是一座点着的炉灶（在 StoveList 里）" % unlit
    if litOf(unlit) not in (None, lit):
        return "%s 已经是 %s 的熄灭版" % (unlit, litOf(unlit))
    if UNLIT_OF.get(lit) not in (None, unlit):
        return "%s 已经有熄灭版 %s" % (lit, UNLIT_OF[lit])
    if litOf(lit) is not None:
        return "%s 是 %s 的熄灭版" % (lit, litOf(lit))
    return None


class GrillBlocks(object):
    """"in" 判断的活容器：点着的炉灶（StoveList，下游追加的也在）加上熄着的孪生方块。前置包登记站点只用 in
    （Server/Station.binds、Client/Registry.behaviorOf），所以给它这个对象：附属包追加的炉灶照旧开站，熄着的那个方块也开站（HoD 的 StoveStation.opens 不看 LIT）。
    只读：顺序是 StoveList 在前、熄着的在后，能取长度、按下标取、遍历（GrillStation.STOVE_BLOCKS 原来就是 StoveList 这个列表，别处的写法不用改）。"""

    def __contains__(self, blockName):
        return isGrill(blockName)

    def __iter__(self):
        return iter(self._all())

    def __len__(self):
        return len(self._all())

    def __getitem__(self, index):
        """原来 STOVE_BLOCKS 就是 StoveList 这个列表：按下标取（第 0 个还是 arris:stove）、切片的写法照旧能用。"""
        return self._all()[index]

    @staticmethod
    def _all():
        return list(StoveList) + sorted(set(UNLIT_OF.values()))

    def __repr__(self):
        return "GrillBlocks(%r)" % (list(self),)


GRILL_BLOCKS = GrillBlocks()


def cooledTimer(timer, seconds, total):
    """熄着的炉灶上 FD 原样烤的那一件：倒数的计时过了 seconds 秒之后是多少（AbstractStoveBlockEntity.coolItems，java:139-150）。
    计时是"还剩几秒烤好"，烤满 total 秒（Server/Stove.COOK_TIMER）；烤了多少 = total - timer，每秒凉 COOL_PER_SECOND 秒，不会凉过 0
    （clamp(进度 - 2, 0, 总时长)）；一点没烤的（进度 <= 0）不动（:145 的 continue）。"""
    if timer is None:
        return total
    if timer >= total:
        return timer
    return min(total, timer + COOL_PER_SECOND * seconds)


def useOf(lit, itemName, itemType):
    """手里的东西对这座炉灶有没有点火 / 灭火的用法（AbstractStoveBlock.use：点着的先看 tryToExtinguish，熄着的先看 tryToIgnite）。
    返回 (动作, 用掉什么, 声音) 或 None。灭火：铲子（ToolActions.SHOVEL_DIG，引擎的物品类型 shovel）磨损 1 点，水桶换成空桶；
    点火：打火石磨损 1 点，火焰弹少一个。创造模式的不磨不少不换由调用方管（JE 的 instabuild / hurtAndBreak）。"""
    if lit:
        if itemType == "shovel":
            return (EXTINGUISH, WEAR, SOUND_FIZZ)
        if itemName in WATER_BUCKETS:
            return (EXTINGUISH, EMPTY, SOUND_FIZZ)
    else:
        if itemName == FLINT_AND_STEEL:
            return (IGNITE, WEAR, SOUND_IGNITE)
        if itemName == FIRE_CHARGE:
            return (IGNITE, SPEND, SOUND_CHARGE)
    return None


def fireSound(use, roll, other):
    """点火 / 灭火那一声的 (声音名, 音量, 音调)（AbstractStoveBlock.tryToIgnite / tryToExtinguish），use 是 useOf 的返回，roll / other 是两个 [0, 1) 的随机数：
    打火石 FLINTANDSTEEL_USE 1.0、音调 nextFloat() * 0.4 + 0.8（java:85）；火焰弹 FIRECHARGE_USE 1.0、(nextFloat() - nextFloat()) * 0.2 + 1.0（:94）；
    铲子是 levelEvent 1009（:111）= LevelRenderer 里 playLocalSound(pos, FIRE_EXTINGUISH, 0.5, 2.6 + (nextFloat() - nextFloat()) * 0.8)（原版 1.20.1
    LevelRenderer.java:2654-2656；JE 的客户端把音调钳到 2，SoundMix 照钳）；水桶 GENERIC_EXTINGUISH_FIRE 1.0 / 1.0（:120）。都在方块中心放。"""
    action, cost, name = use
    if action == IGNITE:
        return (name, 1.0, 0.8 + 0.4 * roll) if cost == WEAR else (name, 1.0, 1.0 + 0.2 * (roll - other))
    return (name, 0.5, 2.6 + 0.8 * (roll - other)) if cost == WEAR else (name, 1.0, 1.0)


def isTool(itemName, itemType):
    """炉灶自己用的工具（点火的、灭火的）：不管炉灶这会儿点着没点着都不算"不能烹饪的东西"（JE 里点着的炉灶拿打火石什么也不提示）。"""
    return itemName in (FLINT_AND_STEEL, FIRE_CHARGE) or itemName in WATER_BUCKETS or itemType == "shovel"
