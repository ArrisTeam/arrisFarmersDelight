# -*- coding: utf-8 -*-
"""JeSounds - 几处没有自己规则模块的方块 / 物品照 JE 放的声音：声音名、音量、音调、在哪放（双端，纯规则）

FD 1.3.4 的声音事件换成基岩版原版的声音名（FD 的 sounds.json 指到的原版事件，和这里的基岩版定义用的是同一套采样，各行注明），
音量、音调是 JE 调 level.playSound 时给的数；随机的音调由调用方给 [0, 1) 的随机数（测试里换成定值）。
JE 的 level.playSound(null, BlockPos, …) 在方块中心放（原版 1.20.1 Level.java:419-421），center 就是它；交给 Server/Helpers/Fx 放，
定义里自带的数在那里经 Shared/Rules/SoundMix 除掉（这里的几条原版定义什么都不自带）。
别的在各自的规则里：炉灶 GrillBlocks.fireSound、煎锅 SkilletRules / SkilletHandRules、绳栅栏门 RopeFence、摘番茄 TomatoVine、
砧板 BoardSounds / CutMaterials，刀切派和蛋糕 Shared/Data/Slicing。
"""
import math

from .Placement import FACING_VECTORS

# 橱柜开门 / 关门（CabinetBlockEntity.playSound，java:124-131）：FD 的 block.cabinet.open / close 就是原版木桶的开门 / 关门声（FD sounds.json），
# 基岩版 block.barrel.open / block.barrel.close 同（定义里没带音量音调）；音量 0.5、音调 nextFloat() * 0.1 + 0.9。JE 在柜门那一面的中心放
# （方块中心沿 FACING 走半格，cabinetDoor；柜门朝哪由 CabinetLook.doorFront 读：本包的橱柜看方块态 arris:facing，下游的旧格式橱柜看 aux）；
# 第一个人打开才响开门声、最后一个人离开才响关门声（Shared/Rules/CabinetOpeners，Server/CabinetDoors）。
CABINET_OPEN = "block.barrel.open"
CABINET_CLOSE = "block.barrel.close"
CABINET_VOLUME = 0.5
CABINET_PITCH = (0.9, 0.1)
# 吃一块派（PieBlock.consumeBite，java:148）：GENERIC_EAT（采样 random/eat1-3，基岩版 random.eat 同）0.8 / 0.8，方块中心
PIE_EAT = ("random.eat", 0.8, 0.8)
# 放下一个派（派的物品是 BlockItem，方块 copy 了 CAKE 的 SoundType.WOOL (1.0, 1.0)；原版 1.20.1 BlockItem.place，java:88-89）：
# block.wool.place，音量 (volume + 1) / 2 = 1.0、音调 pitch * 0.8 = 0.8，方块中心。采样 dig/cloth1-4，基岩版羊毛一类的放置声
# （原版 sounds.json 的 block_sounds.cloth.events.place）就是 dig.cloth，定义同是 sounds/dig/cloth1-4
PIE_PLACE = ("dig.cloth", 1.0, 0.8)
# 狗粮 / 马饲料喂驯服的动物（DogFoodItem / HorseFeedItem，java:66）：GENERIC_EAT / HORSE_EAT 0.8 / 0.8，
# 在动物所在那一格的中心（target.blockPosition()）
FEED_VOLUME, FEED_PITCH = 0.8, 0.8


def cabinetPitch(roll):
    return CABINET_PITCH[0] + roll * CABINET_PITCH[1]


def cabinetDoor(blockPos, front):
    """柜门那一面的中心：方块中心沿正面走半格。front 是柜门朝哪（CabinetLook.doorFront：0 南 1 西 2 北 3 东；本包的橱柜读方块态 arris:facing，
    下游的旧格式橱柜读 aux——原版箱子的 facing_direction，不是 direction 状态），放下时正面朝着玩家（JE 的 FACING = 玩家朝向的反方向）。
    None（旧格式的 aux 0 / 1：只有脚本、命令、结构摆得出来，四个侧面都没有柜门）在方块中心。"""
    if front is None:
        return center(blockPos)
    dx, dy, dz = FACING_VECTORS[front]
    return (blockPos[0] + 0.5 + dx / 2.0, blockPos[1] + 0.5 + dy / 2.0, blockPos[2] + 0.5 + dz / 2.0)


def center(blockPos):
    """JE 的 playSound(BlockPos)：方块中心。"""
    return (blockPos[0] + 0.5, blockPos[1] + 0.5, blockPos[2] + 0.5)


def blockCenterOf(pos):
    """JE 的 playSound(entity.blockPosition())：实体所在那一格（坐标向下取整）的中心。"""
    return center((int(math.floor(pos[0])), int(math.floor(pos[1])), int(math.floor(pos[2]))))
