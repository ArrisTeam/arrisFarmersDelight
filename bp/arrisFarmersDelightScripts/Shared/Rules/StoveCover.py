# -*- coding: utf-8 -*-
"""StoveCover - 炉灶上面那格算不算盖住了烤架（双端，纯规则）

FD 的 AbstractStoveBlock.isStoveTopCovered（java:206-211）：上面那格方块的形状（getShape，选取框那一套，不是碰撞）和烤架区
GRILLING_AREA = box(3, 0, 3, 13, 1, 13)（那格最底下 1 像素、中间 10x10）有交集就算盖住——锅（2..14 x 0..10）、煎锅（1..15 x 0..4）、砧板、
地毯、火把、花、下半砖、贴地的火（BaseFireBlock 的 DOWN_AABB 0..1 像素）都碰得到；空气、水、岩浆、上半砖、开着的活板门（贴在一边的薄板）、
结构空位（正中 5..11 的小方块）、光源方块（服务端读到的形状是空的）碰不到。
盖住了：烤架不是烤架（HoD 的炉灶站点不开、摆不上去），FD 每刻把烤架上的东西全丢出来（AbstractStoveBlockEntity.serverTick 的
shouldDropItems -> dropAllItems），右键放食物 PASS（手里的东西照常用出去）。
基岩版：给了 box（引擎 GetBlockClip 的选取框包围盒、相对这一格，Shared/Rules/BoardSupport.boxOf 换算）就看它和烤架区有没有交集；
选取框说不准的按名字：火（JE 的形状是贴地一层；基岩版火的选取框是什么样没量过）算盖住，上面那几样碰不到的照旧不算。
没给 box（沉浸式交互前置的炉灶站点那几处只传名字）就只认名字：除了碰不到的那几样都算盖住（上半砖、开着的活板门这类边角会多算）。
经典玩法（Server/Stove.py）传 box。
"""
NOT_COVERING = frozenset(("minecraft:air", "minecraft:cave_air", "minecraft:void_air", "minecraft:water", "minecraft:flowing_water",
                          "minecraft:lava", "minecraft:flowing_lava", "minecraft:light_block", "minecraft:structure_void"))
FLOOR_PLATES = frozenset(("minecraft:fire", "minecraft:soul_fire"))
GRILL = (3.0 / 16.0, 0.0, 3.0 / 16.0, 13.0 / 16.0, 1.0 / 16.0, 13.0 / 16.0)     # 烤架区 (minX, minY, minZ, maxX, maxY, maxZ)，占方块边长的比例
EMPTY = ()                                                                       # 选取框六个数全 0（BoardSupport.EMPTY）
EDGE = 1.0e-4                                                                    # 贴着边不算交集（JE 的 joinIsNotEmpty 要有体积）


def covers(blockName, box=None):
    """这个名字的方块放在炉灶正上方，算不算盖住了烤架（没有名字 = 没加载 = 不算）。box：那一格选取框的包围盒（相对这一格），None 是没给。"""
    if not blockName or blockName in NOT_COVERING:
        return False
    if box is None or blockName in FLOOR_PLATES:
        return True
    if box == EMPTY:
        return False
    return all(box[axis] < GRILL[3 + axis] - EDGE and box[3 + axis] > GRILL[axis] + EDGE for axis in range(3))
