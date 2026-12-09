# -*- coding: utf-8 -*-
"""BlockCrumbs - 盛菜、吃派、切派、收菌落时飞的方块碎屑：在哪、几颗、散多开、什么颜色（双端，纯规则）

JE 在这几处调 ServerLevel.sendParticles(new BlockParticleOption(ParticleTypes.BLOCK, state), x, y, z, count, d, d, d, speed)：
    盛一份盛宴   FeastBlock.takeServing（java:129-131）        方块中心        3 颗  0.1  0.001   饭卷拼盘不放（RiceRollMedleyBlock 传 hasServingParticles 假）
    吃一块派     PieBlock.consumeBite（java:148-151）          (0.5, 0.3, 0.5)  3 颗  0.1  0.001
    刀切一块派   PieBlock.cutSlice（java:167-173）             (0.5, 0.3, 0.5)  3 颗  0.1  0.001
    剪刀剪菌落   MushroomColonyBlock.use（java:69）            方块中心        3 颗  0.1  0.001
    刀割菌落     MushroomColonyBlock.use（java:82）            方块中心       10 颗  0.2  0.1
state 是变之前的那个方块状态（盛之前的那一级、咬之前的派、收之前的菌落年龄）。客户端收到以后每颗（原版 1.20.1 ClientPacketListener.handleParticleEvent:2297-2306）
放在中心加各轴高斯（标准差 d）的地方；碎屑是 TerrainParticle（继承 Particle 的构造，Particle.java:63-72）：速度先取立方体 [-0.4, 0.4]³ 里的随机方向
（加上那个按 speed 掷的高斯），再归一到 (r1 + r2 + 1) × 0.15 × 0.4 格/刻，y 再加 0.1 格/刻——speed 只把方向歪一点，不改大小，这边不传。
往后：重力 0.04 格/刻²（gravity 1）、每刻 × 0.98、寿命 4 / (r × 0.9 + 0.1) 刻、半边长 0.05 ~ 0.1 格、颜色是方块"粒子贴图"的一小块 × 0.6（TerrainParticle.java:24-42）。

基岩版没有能带任意方块贴图的碎屑粒子（同 B-171 砧板的碎屑），用本包的 arris:block_crumbs（rp/particles/arris_block_crumbs.json）：
一个白像素（原版 textures/particle/pixel）染成这块方块"粒子贴图"的颜色 × SHADE。贴图是哪张照 JE 的方块模型（"particle"，Shared/Data/CrumbTextures），
颜色由 tools/gen_crumb_colors.py 从 JE 的贴图按 HoD 的 FoodColors.sample 算好放在 Shared/Data/CrumbColors.py。散布、个数、颜色是发射器变量，
起点的高斯换成同样标准差的均匀分布（半宽 √3 σ，粒子文件里乘）；速度、重力、阻力、寿命、大小在粒子文件里照上面的数写（格/秒）。
服务端广播给全体，客户端按维度和距离收：JE 只发给所在那一格的中心离起点不到 RANGE 格的玩家（ServerLevel.sendParticles:1108-1119，inReach）。
下游往盛宴、派的表里追加的方块没有贴图记录：不飞碎屑（和煎锅上的熟色一样，没有颜色的不画）。
"""
import math

from ..Data.CrumbTextures import COLONIES, PARTICLE_TEXTURES
from .ColonyRules import ageOfGrowth

PARTICLE = "arris:block_crumbs"
SHADE = 0.6                              # TerrainParticle 的 rCol = gCol = bCol = 0.6
RANGE = 32.0                             # JE 的 ServerLevel.sendParticles：玩家所在那一格的中心离得比这近才发（不是"远距离"粒子）

# 一阵碎屑：(方块内的起点, 个数, 散布 σ（格）)
SERVE = ((0.5, 0.5, 0.5), 3, 0.1)
PIE = ((0.5, 0.3, 0.5), 3, 0.1)
COLONY_SHEARS = ((0.5, 0.5, 0.5), 3, 0.1)
COLONY_KNIFE = ((0.5, 0.5, 0.5), 10, 0.2)
NO_SERVING_CRUMBS = "arris:rice_roll_medley_block"      # 饭卷拼盘的各级都以它开头


def textureOf(blockName, growth=None):
    """这块方块碎屑用 JE 的哪张贴图；菌落按收之前的 JE 年龄（growth 是 arris:growth）。没有记录返回 None。"""
    pattern = COLONIES.get(blockName)
    if pattern is not None:
        return None if growth is None else pattern % ageOfGrowth(growth)
    if blockName.startswith(NO_SERVING_CRUMBS):
        return None
    return PARTICLE_TEXTURES.get(blockName)


def burst(kind, blockPos, texture, colors):
    """发给客户端的一阵碎屑：kind 是上面的 SERVE / PIE / COLONY_*，texture 是 textureOf 给的，colors 是 Shared/Data/CrumbColors 的表。
    没有贴图、贴图没有颜色返回 None（不发）。"""
    color = colors.get(texture) if texture else None
    if color is None:
        return None
    offset, count, spread = kind
    at = tuple(float(corner) + shift for corner, shift in zip(blockPos, offset))
    return {"at": at, "count": count, "spread": spread, "color": color}


def inReach(foot, at):
    """玩家（脚下的位置 foot）收不收得到起点在 at 的一阵：JE 的 player.blockPosition().closerToCenterThan(at, 32)——
    玩家所在那一格的中心到 at 严格小于 RANGE。"""
    center = [math.floor(value) + 0.5 for value in foot]
    return sum((center[axis] - at[axis]) ** 2 for axis in range(3)) < RANGE * RANGE


def emitterVariables(color, count, spread):
    """粒子发射器的变量：(名字, 值) 的列表，颜色已经乘上 SHADE。"""
    shaded = [((int(color) >> shift) & 0xFF) / 255.0 * SHADE for shift in (16, 8, 0)]
    return [("variable.tint_r", shaded[0]), ("variable.tint_g", shaded[1]), ("variable.tint_b", shaded[2]),
            ("variable.count", float(count)), ("variable.spread", float(spread))]
