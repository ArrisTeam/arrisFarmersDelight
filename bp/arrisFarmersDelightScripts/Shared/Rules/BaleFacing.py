# -*- coding: utf-8 -*-
"""BaleFacing - 稻草捆、稻米捆放下时朝哪：照 JE 看点的那一面（双端，纯规则）

JE（对照表 A-161）：稻草捆是柱状方块（原版 RotatedPillarBlock.getStateForPlacement：axis = 点的那一面的轴——点顶 / 底竖着放，
点侧面横着放），稻米捆 FACING = 点的那一面（RiceBaleBlock.getStateForPlacement，六个朝向）。这边两个都是新管线的方块，样子由方块态选
permutation（tools/gen_bales.py 照 JE 的方块状态和模型生成），放下时 Server/Straw.py 在 EntityPlaceBlockAfterServerEvent 里照它写方块态。
face 是那个事件的 face：被点的那一面，网易 Facing 枚举 0 下 1 上 2 北 3 南 4 西 5 东（榻榻米用的同一个事件，实机核过）。
/setblock、/fill、结构放下的不发放置事件，是缺省状态：竖着（稻草捆）、朝上（稻米捆），JE 的缺省也是这样。

旧存档：改之前两个方块是 netease:face_directional（方块态 direction，四个水平朝向；样子只有顶面、底面的贴图跟着转 0 / 90 / 180 / 270 度，
侧面都一样），存档里每一块记着方块态 {"direction": 0..3} 和 val（aux）= direction（读开发世界的 LevelDB 看到的）。
引擎读档是按 val 拆进新方块的方块态（2026-12-10 实机，3.10.0.467018：用改之前的版本摆两种捆各 aux 0..3 共 8 块、存盘，换这一版完整重启，
Server/Debug/McdkBaleTest.mcdk_test_bale_old_read 读回来 8 块都还是那种捆、都是竖着 / 朝上，LEGACY_DIRECTION 读到 0, 1, 2, 3, 0, 1, 2, 3——
跟着原来的 aux，aux 也还是 0..3；同一天的探针里旧格式的箱子方块换成带自定义状态的新格式以后，存档里的 aux 2..5 也是按位重新拆的）。
自定义状态按名字降序从低位排进 aux（榻榻米那条、这两种捆实机量的都是这样：GetBlockAuxValueFromStates 给"稻草捆横着 x"4、"稻米捆朝北"8），
LEGACY_DIRECTION 的名字比 AXIS、FACING 大，占最低两位，旧的 0..3 全落进它，AXIS / FACING 那几位是 0——取值表的头一个，竖着 / 朝上。
所以 LEGACY_DIRECTION 不是多余的，不能去掉，名字也不能改得比 AXIS / FACING 小、取值不能少于四个：那样旧的 aux 1..3 就落进 AXIS / FACING 的位
（照这个排法推，没量过：稻草捆 1 / 2 读成横着 x / z，稻米捆 1..3 读成朝下 / 北 / 南），旧捆一进世界就躺倒、侧过去了。
tests/test_bale_facing.py 的 testOldSavesStayUprightThroughTheLegacyState 守着方块 JSON 里的这一条。样子不看它，新放的一直是 0；
旧的捆只是顶面 / 底面的贴图不再跟着原来的朝向转。
"""
STRAW_BALE = "arris:straw_bale"
RICE_BALE = "arris:rice_bale"
BALES = (STRAW_BALE, RICE_BALE)
# 方块态和取值（取值表的头一个是缺省）。取值写字符串：序号只有"在取值表里第几个"这一种，头一个就是序号 0
AXIS = "arris:axis"                      # 稻草捆：JE 的 axis
AXES = ("y", "x", "z")
FACING = "arris:facing"                  # 稻米捆：JE 的 facing
FACINGS = ("up", "down", "north", "south", "west", "east")
LEGACY_DIRECTION = "arris:legacy_direction"     # 旧存档按 aux 读进来的位，不能去掉（见上面的说明）
LEGACY_DIRECTIONS = (0, 1, 2, 3)
FACE_NAMES = ("down", "up", "north", "south", "west", "east")      # 事件的 face：网易 Facing 枚举的顺序
_AXIS_OF_FACE = ("y", "y", "z", "z", "x", "x")


def placedStates(blockName, face):
    """玩家点 face 那一面放下 blockName：要写的方块态；不是这两种捆、face 读不懂时什么都不写。"""
    if face not in range(len(FACE_NAMES)):
        return {}
    if blockName == STRAW_BALE:
        return {AXIS: _AXIS_OF_FACE[face]}
    if blockName == RICE_BALE:
        return {FACING: FACE_NAMES[face]}
    return {}
