# -*- coding: utf-8 -*-
"""ItemCrumbs - 经典砧板切一件时飞的物品碎片：在哪、几颗、散多开、初速、什么颜色（双端，纯规则）

JE（FD 1.3.4）：CuttingBoardBlockEntity.spawnCuttingParticles（java:148-150）
    level.sendParticles(new ItemParticleOption(ParticleTypes.ITEM, stack), x + 0.5, y + 0.2, z + 0.5, 5, 0.1, 0.1, 0.1, 0.05)
客户端（原版 1.20.1 ClientPacketListener.handleParticleEvent:2297-2306）每颗放在起点加各轴高斯（标准差 0.1）的地方，给的速度是各轴高斯（标准差 0.05 格/刻）。
碎片是 BreakingItemParticle（BreakingItemParticle.java:18-39）：先照 Particle 的构造（Particle.java:63-72，给的速度是 0）取立方体 [-0.4, 0.4]³ 里的随机方向、
归一到 (r1 + r2 + 1) × 0.06 格/刻、y 再加 0.1 格/刻，整个乘 0.1，再加上给的那个速度——所以给的高斯（标准差 1 格/秒）占大头，自带的那一份只有
0.12 ~ 0.36 格/秒、外加向上 0.2 格/秒。往后和方块碎屑（TerrainParticle，Shared/Rules/BlockCrumbs）是同一个 Particle：重力 0.04 格/刻²（gravity 1）、
每刻 × 0.98、寿命 4 / (r × 0.9 + 0.1) 刻、半边长 0.05 ~ 0.1 格（quadSize / 2）。颜色是物品图标的一小块、不压暗（BreakingItemParticle 不改 rCol，
TerrainParticle 是 × 0.6）。JE 只发给所在那一格的中心离起点不到 32 格的玩家（同 BlockCrumbs.inReach）。

基岩版没有能带任意物品贴图的碎片粒子（对照表 B-171）：用本包的 arris:item_crumbs（rp/particles/arris_item_crumbs.json），原版的白像素染成这件东西的颜色
（FoodColors，没有记录的用 DEFAULT_COLOR）。个数、散布、给的速度是发射器变量；高斯都换成同样标准差的均匀分布（半宽 √3 σ，粒子文件里乘）；
自带的那一份速度、重力、阻力、寿命、大小在粒子文件里照上面的数写（格/秒），除了速度乘的 0.1 和颜色，和 arris:block_crumbs 一样。
"""
PARTICLE = "arris:item_crumbs"
TICKS = 20                               # JE 一秒 20 刻：给的速度是格/刻，粒子文件里是格/秒
DEFAULT_COLOR = 0xE0D0A0                 # 没有颜色记录的东西（和站点的 BoardFx.DEFAULT_COLOR 同一个）

# 一阵碎片：(方块内的起点, 个数, 起点散布 σ（格）, 给的速度 σ（格/刻）)
BOARD = ((0.5, 0.2, 0.5), 5, 0.1, 0.05)


def startOf(kind, blockPos):
    """这一阵在世界里从哪起：方块的角加上 kind 的起点。"""
    return tuple(float(corner) + shift for corner, shift in zip(blockPos, kind[0]))


def emitterVariables(kind, color):
    """粒子发射器的变量：(名字, 值) 的列表。颜色不压暗；给的速度换成格/秒。"""
    _offset, count, spread, speed = kind
    tint = [((int(color) >> shift) & 0xFF) / 255.0 for shift in (16, 8, 0)]
    return [("variable.tint_r", tint[0]), ("variable.tint_g", tint[1]), ("variable.tint_b", tint[2]),
            ("variable.count", float(count)), ("variable.spread", float(spread)), ("variable.speed", float(speed) * TICKS)]
