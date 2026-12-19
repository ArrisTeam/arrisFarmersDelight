# -*- coding: utf-8 -*-
"""facekit - 网易方块模型的面：没有厚度的面片留哪一面、JE 里这个面多暗（开发工具 gen_salad_shades 用；和末地乐事的 tools/facekit.py 一样）

JE 的模型里没有厚度的元素（沙拉的菜叶）正反两面都贴图，画的时候剔掉背面，从哪边看都只看得到朝着自己的那一面。
网易方块模型挂在 alpha 渲染层时不剔背面（2026-12-19 在下界乐事里实机看到的）：两面都写，同一个平面上就叠着两张图，左右不对称的、明暗不一样的
抢来抢去。所以只留看得见的那一面：有点朝上的留朝上的；竖直的留朝外的（从方块的中轴往外）；正好过中轴的两面一样，留先写的。
坐标是 JE 的（像素，x 东、y 上、z 南）；元素自己的转动（rotation）转了以后才算朝哪边。

JE 按面朝的方向变暗（Level.getShade：上 1、下 0.5、南北 0.8、东西 0.6，斜的面取最近的方向 FaceBakery.calculateFacing），和柔和光照是两件事；
网易方块模型里两样绑在 use_ao 上：开着是按面变暗、照它朝着的那一格的光（那一格是实心方块就是黑的），关着六面一样亮。shade 给出 JE 的那个数，
关着 use_ao 的模型拿它乘进贴图。
"""
import math

PAIRS = (("east", "west"), ("up", "down"), ("north", "south"))        # 沿 x / y / z 没有厚度时的两面；一样好时留前一个
NORMALS = {"east": (1, 0, 0), "west": (-1, 0, 0), "up": (0, 1, 0), "down": (0, -1, 0), "south": (0, 0, 1), "north": (0, 0, -1)}
GROUND = (8.0, -1e6, 8.0)                                             # 面从这一点往外朝的算看得见：地底下很深的一点
EPSILON = 1e-6
SIDE = 0.7                                                            # JE 南北 0.8、东西 0.6：模型画的时候不知道方块朝哪边，取中间
BRIGHTNESS = {"up": 1.0, "down": 0.5, "north": SIDE, "south": SIDE, "west": SIDE, "east": SIDE}


def turned(vector, rotation):
    """JE 元素的转动（绕正轴右手，度）作用在一个方向上；没有转动的原样返回。"""
    angle = math.radians((rotation or {}).get("angle") or 0)
    if not angle:
        return tuple(float(v) for v in vector)
    (x, y, z), cos, sin = vector, math.cos(angle), math.sin(angle)
    return {"x": (x, y * cos - z * sin, y * sin + z * cos), "y": (x * cos + z * sin, y, z * cos - x * sin),
            "z": (x * cos - y * sin, x * sin + y * cos, z)}[rotation["axis"]]


def middle(start, end, rotation):
    """元素转过以后的中心。"""
    center = [(low + high) / 2.0 for low, high in zip(start, end)]
    if not (rotation or {}).get("angle"):
        return tuple(center)
    origin = rotation["origin"]
    return tuple(origin[i] + moved for i, moved in enumerate(turned([center[i] - origin[i] for i in range(3)], rotation)))


def hidden(start, end, rotation, directions, base=GROUND):
    """没有厚度、两面都贴图的元素该去掉的那一面；有厚度的、只贴了一面的是 None。directions 是这个元素画得出来的面。"""
    for axis, (first, second) in enumerate(PAIRS):
        if start[axis] != end[axis] or first not in directions or second not in directions:
            continue
        outward = sum(n * (c - b) for n, c, b in zip(turned(NORMALS[first], rotation), middle(start, end, rotation), base))
        return second if outward > -EPSILON else first
    return None


def shade(direction, rotation):
    """JE 里这个面多亮（1 是不变暗）：转过以后最近的那个方向的数；正好斜在两个方向中间的取平均（JE 那里由浮点误差决定算哪个）。"""
    normal = turned(NORMALS[direction], rotation)
    near = dict((name, sum(a * b for a, b in zip(normal, axis))) for name, axis in NORMALS.items())
    best = [BRIGHTNESS[name] for name, dot in near.items() if dot > max(near.values()) - EPSILON]
    return round(sum(best) / len(best), 3)
