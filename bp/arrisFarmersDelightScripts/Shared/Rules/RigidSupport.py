# -*- coding: utf-8 -*-
"""RigidSupport - 盛宴、派下面那格撑不撑得住：放得下放不下、会不会掉（双端，纯规则）

JE 的 FeastBlock（java:145-153）/ PieBlock（java:179-187）：canSurvive = canSupportRigidBlock(下面) = 下面那格
isFaceSturdy(UP, SupportType.RIGID)（原版 1.20.1 Block.java:235-237）：下面那格的支撑形状贴着顶面（y = 1）的那一片要盖住顶面外圈
2 像素宽的一圈（SupportType.RIGID_SUPPORT_SHAPE = 整格减去正中 12x12 的柱子，SupportType.java:25-31）——比砧板严
（砧板只看正中 2x2，Shared/Rules/BoardSupport）。放的时候不满足就放不下（BlockItem.canPlace）；下面那格变了（updateShape 的
facing == DOWN）不满足就变成空气，照战利品表掉东西（Block.updateOrDestroy -> destroyBlock(pos, true)）。
引擎给的是碰撞盒的包围盒（GetBlockCollision，世界坐标，见 BoardSupport 的说明和那里实机量过的读数）：顶到 y = 1、x 和 z 都盖满整格才算盖住外圈。
包围盒说不准的按名字，BoardSupport 那几样照用：灵魂沙、泥巴、脚手架、叠满八层的雪撑得住；树叶、蜂蜜块、仙人掌撑不住；原版楼梯只有倒着放的撑得住。
另外会和邻居连起来的方块（栅栏、墙、玻璃板、铁栏杆、紫颂植株）：Java 的顶面只是正中一根柱子加几条横档，盖不住外圈；
基岩版连满四面时碰撞盒的包围盒是整格，所以按名字判撑不住。
没查到碰撞盒（box 是 None）时退回只认空气和液体；下面没加载（名字是 None）不判——判错了会让东西放不下或到处掉。
"""
from . import BoardSupport as Board

CONNECTING = ("minecraft:chorus_plant", "minecraft:iron_bars")
CONNECTING_SUFFIXES = ("_fence", "_wall", "glass_pane")          # 原版的栅栏（含下界砖栅栏）、墙、玻璃板 / 染色玻璃板；本包的绳栅栏也是栅栏
EDGE = 1.0e-4                                                    # 浮点余量：0.9999 也算盖到边
TOP = 1.0 - EDGE


def _leaves(name):
    return "leaves" in name.split(":")[-1]


def _connects(name):
    return name in CONNECTING or name.endswith(CONNECTING_SUFFIXES)


def survives(belowName, aux=0, box=None):
    """下面那一格是 belowName（方块的 identifier，没加载是 None）、附加值 aux、碰撞盒 box（BoardSupport.boxOf 的结果）时，盛宴 / 派站不站得住。"""
    if belowName is None:
        return True
    if belowName == Board.AIR or belowName in Board.LIQUIDS:
        return False
    if belowName in Board.STURDY or (belowName == Board.SNOW and int(aux or 0) & 7 == 7):
        return True
    if belowName in Board.FLIMSY or _leaves(belowName) or _connects(belowName):
        return False
    if belowName.startswith("minecraft:") and belowName.endswith("_stairs"):
        return bool(int(aux or 0) & 4)                    # upside_down_bit：倒着放的楼梯顶面是整块
    if box is None:
        return True
    if box == Board.EMPTY:
        return False
    return box[1] < TOP <= box[4] and box[0] <= EDGE and box[2] <= EDGE and box[3] >= TOP and box[5] >= TOP
