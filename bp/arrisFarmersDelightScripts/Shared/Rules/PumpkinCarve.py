# -*- coding: utf-8 -*-
"""PumpkinCarve - 拿刀雕南瓜（双端，纯规则）

JE：刀带 SHEARS_CARVE（KnifeItem.KNIFE_ACTIONS），原版 PumpkinBlock.use 对能 SHEARS_CARVE 的工具（PumpkinBlock.java:25-47）：
- 雕刻南瓜的脸朝哪：点到的面是侧面就朝那一面；点顶面、底面朝着玩家（player.getDirection().getOpposite()）；
- 换成朝那边的雕刻南瓜，在方块那里响 PUMPKIN_CARVE（1.0 / 1.0）；
- 从脸那一面弹出 4 颗南瓜种子：位置 (x + 0.5 + 朝向x × 0.65, y + 0.1, z + 0.5 + 朝向z × 0.65)，
  初速 (0.05 × 朝向x + nextDouble() × 0.02, 0.05, 0.05 × 朝向z + nextDouble() × 0.02)；
- 工具 hurtAndBreak(1)（Shared/Rules/KnifeWear.hurt）。潜行拿着东西右键时 JE 不调方块的 use（shouldSneakBypass），不雕。
基岩：雕刻南瓜的朝向是方块状态 minecraft:cardinal_direction（south / west / north / east，缺省 south；Strata 知识库的原版方块表，3.9 DLL），
值是脸朝的方向（和 JE 的 FACING 一个意思）[推断：游戏内自检 McdkKnifeTest.mcdk_test_knife_carve 读回来核]；声音是原版的 pumpkin.carve。
点到的面是 ServerItemUseOnEvent 的 face（Facing 枚举：0 下 1 上 2 北 3 南 4 西 5 东）；玩家朝向从 GetRot 的偏航角算，
照 JE 的 Direction.fromYRot（偏航 0 朝南、90 朝西，基岩一样 [推断：自检量]）。
"""
import math

PUMPKIN = "minecraft:pumpkin"
CARVED = "minecraft:carved_pumpkin"
FACING_STATE = "minecraft:cardinal_direction"
SEEDS = "minecraft:pumpkin_seeds"
SEED_COUNT = 4
SOUND = ("pumpkin.carve", 1.0, 1.0)
SEED_OUT = 0.65             # 种子离方块中心往脸那边多远
SEED_HEIGHT = 0.1           # 离方块底多高
SEED_SPEED, SEED_JITTER, SEED_UP = 0.05, 0.02, 0.05

_SIDES = {2: "north", 3: "south", 4: "west", 5: "east"}
_STEP = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}
_OPPOSITE = {"north": "south", "south": "north", "west": "east", "east": "west"}
_BY_YAW = ("south", "west", "north", "east")      # JE 的二维序号 0..3


def playerFacing(yaw):
    """玩家水平朝哪（JE Direction.fromYRot：floor(偏航 / 90 + 0.5) & 3）。"""
    return _BY_YAW[int(math.floor(yaw / 90.0 + 0.5)) & 3]


def carvedFacing(face, yaw):
    """雕出来的脸朝哪：点侧面朝那一面，点顶面 / 底面朝着玩家（他朝向的反方向）。"""
    if face in _SIDES:
        return _SIDES[face]
    return _OPPOSITE[playerFacing(yaw)]


def seedDrop(pos, facing, rand):
    """南瓜种子从哪弹出、初速多少：((x, y, z), (vx, vy, vz))，每刻几格；rand 要有 random()（[0, 1)，JE 的 nextDouble）。"""
    dx, dz = _STEP[facing]
    where = (pos[0] + 0.5 + dx * SEED_OUT, pos[1] + SEED_HEIGHT, pos[2] + 0.5 + dz * SEED_OUT)
    motion = (SEED_SPEED * dx + rand.random() * SEED_JITTER, SEED_UP, SEED_SPEED * dz + rand.random() * SEED_JITTER)
    return where, motion
