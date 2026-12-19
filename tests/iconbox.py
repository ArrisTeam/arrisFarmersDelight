# -*- coding: utf-8 -*-
"""新格式方块物品的背包图标画在格子的哪一块，照引擎的算法算（tests/test_flat_items.py、test_icon_sizes.py 用）。

引擎分两步（Strata 引擎研究 JSONUI_ITEM_RENDERER_ENGINE §6.2 的 18AA8DCB0；3.9、3.10 的机器码都拿出来真跑过，和这里的数一样）：
1. 照几何 item_display_transforms 的 gui 槽摆：平移 · Rx · Ry · Rz · 缩放，没写是 (30, 45, 0)、0.625。竖向的中心在格子正中，横向的写死在离格子左边 8 个单位的地方；
2. 取全部顶点的外框，等比缩放到放得进 (1/4, 1/4) 到 (S, S)、居中。这一步是 gui 槽的 fit_to_frame，不写是开的；写 false 就停在第一步，S 不是 16 时横向偏 (16 − S) / 2。
S 是格子里画物品的边长，单位是界面单位。原版经典背包是 16，别处什么大小都有，所以照 SIDES 三档算。
一个面写了 uv 就有 4 个顶点，面积是零也有：画不出东西，但算进外框；没写 uv 的一个顶点都没有。
四个包（农夫乐事、下界乐事、蟹农乐事、玉米乐事）各有一份这个文件，一字不差。
"""
from __future__ import print_function

import math

SIDES = (11, 16, 25)
DEFAULT_GUI = {"rotation": [30, 45, 0], "scale": [0.625, 0.625, 0.625]}
MARGIN = 0.25                       # 引擎在格子左边、上边留的
# 朝哪面 -> (哪根轴, 小的还是大的那一头)；文件的 +x 朝西
FACES = {"west": (0, 1), "east": (0, 0), "down": (1, 0), "up": (1, 1), "north": (2, 0), "south": (2, 1)}


def vertices(body):
    """几何的顶点，离方块中心几像素（x 朝东、y 朝上、z 朝南）：(画得出东西的, 全部的)。"""
    drawn, every = [], []
    cubes = [cube for bone in body["bones"] for cube in bone.get("cubes", ())]
    assert not any(part.get("rotation") for part in body["bones"] + cubes), (body["description"]["identifier"], "转过的立方体这里没算")
    for cube in cubes:
        for face in cube["uv"]:
            axis, end = FACES[face]
            ends = [(end,) if one == axis else (0, 1) for one in range(3)]
            (x0, x1), (y0, y1), (z0, z1) = [(start, start + size) for start, size in zip(cube["origin"], cube["size"])]
            corners = [(-(x0, x1)[a], (y0, y1)[b] - 8, (z0, z1)[c]) for a in ends[0] for b in ends[1] for c in ends[2]]
            every += corners
            if all(size for one, size in enumerate(cube["size"]) if one != axis):
                drawn += corners
    return drawn, every


def placed(points, gui, side, middle):
    """第一步。middle 是横向的中心：引擎写死 8，JE 是格子正中。"""
    (a, b, c), shift, found = [math.radians(angle) for angle in gui["rotation"]], gui.get("translation", (0, 0, 0)), []
    for point in points:
        x, y, z = [value * scale for value, scale in zip(point, gui["scale"])]
        x, y = x * math.cos(c) - y * math.sin(c), x * math.sin(c) + y * math.cos(c)
        x, z = x * math.cos(b) + z * math.sin(b), z * math.cos(b) - x * math.sin(b)
        y = y * math.cos(a) - z * math.sin(a)
        found.append((middle + (x + shift[0]) * side / 16, side / 2 - (y + shift[1]) * side / 16))
    return found


def box(points):
    """(左, 上, 右, 下)。"""
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


def apart(one, two):
    """两块的四条边最多差多少。"""
    return max(abs(a - b) for a, b in zip(one, two))


def icon(body, side):
    """引擎把这份几何画在格子的哪一块：(左, 上, 右, 下)，界面单位，格子左上角是 (0, 0)。"""
    gui = body.get("item_display_transforms", {}).get("gui", DEFAULT_GUI)
    drawn, every = [placed(points, gui, side, 8) for points in vertices(body)]
    if gui.get("fit_to_frame", True):
        left, top, right, bottom = box(every)
        scale, middle = min((side - MARGIN) / (right - left), (side - MARGIN) / (bottom - top)), (side + MARGIN) / 2
        drawn = [(middle + (x - (left + right) / 2) * scale, middle + (y - (top + bottom) / 2) * scale) for x, y in drawn]
    return box(drawn)
