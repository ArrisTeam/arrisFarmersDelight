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

# 橱柜开门（CabinetBlockEntity.playSound，java:124-131）：FD 的 block.cabinet.open 就是原版木桶的开门声（FD sounds.json），
# 采样 block/barrel/open1-2，基岩版 block.barrel.open 同；音量 0.5、音调 nextFloat() * 0.1 + 0.9。JE 在柜门那一面的中心放
# （方块中心沿 FACING 走半格）；这边的橱柜是 netease:block_chest，朝向读不读得到没量过，在方块中心放（差半格）。
CABINET_OPEN = "block.barrel.open"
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


def center(blockPos):
    """JE 的 playSound(BlockPos)：方块中心。"""
    return (blockPos[0] + 0.5, blockPos[1] + 0.5, blockPos[2] + 0.5)


def blockCenterOf(pos):
    """JE 的 playSound(entity.blockPosition())：实体所在那一格（坐标向下取整）的中心。"""
    return center((int(math.floor(pos[0])), int(math.floor(pos[1])), int(math.floor(pos[2]))))
