# -*- coding: utf-8 -*-
# runner: py3
"""画成平图的方块物品（两种蘑菇菌落）拿在手里、挂在展示框里，和普通平面物品（苹果）一样大、一样摆。

引擎画这两种物品走两条矩阵链（Strata 引擎研究 ITEM_RENDER_ENGINE §4、§6.4、§8、§9；常量抄自 Strata 的 src/core/item/transforms.ts、blockItem.ts、firstPerson.ts，
那边和 DLL 里真跑出来的矩阵逐个比过）。都从挂上手的骨骼（第一人称是镜头，展示框是框面）之后算起：
- 平面物品：手里的固定变换 · 物品变换 · 挤出的网格（列、厚度、行，像素）；
- 数据驱动的方块：这一槽的底座 · 手里那一挪 · 几何 item_display_transforms 的这一槽（平移 / 16 · Rx · Ry · Rz · 缩放，左手两槽先镜像：平移 x、转角 y 和 z 取反） · 方块。
槽没写时用引擎的缺省值，那是给立体方块的（第三人称 [70, 45, 0]、缩放 0.375），平图那样拿是歪的。这里把两条链各算一遍，平图正反两面的八个角要和苹果的重合
（2026-12-20 起几何是贴图挤成 1 像素厚的，和苹果一样厚：tests/test_flat_items.py）。2026-12-19、12-20 用 Strata 渲过：苹果，和贴着苹果图的平图，叠在一起重合。
背包里那张图标多大（gui 的 fit_to_frame）不在这里，在 tests/test_flat_items.py。
没改的：掉在地上（ground）比苹果大一成，看不出来；戴在头上（head）用不到，这几样戴不上。第一人称挥手的那一下引擎乘在槽的后面，平图转的轴和苹果不一样，停下来就一样。
"""
from __future__ import print_function

import importlib
import math
import os
import sys

import fdtest as kit

sys.path.insert(0, os.path.join(kit.ROOT, "tools"))
Gen = importlib.import_module("gen_flat_items")
GENERIC = [("t", 0.3125, 0.1875, -0.1875), ("s", 0.375), ("z", 60), ("x", -90), ("z", 20)]                     # 普通物品手里的固定变换，主手、副手一样
IN_HAND = [("s", 1.5), ("y", 50), ("z", 335), ("t", 0.075, -0.245, -0.1), ("s", 1 / 16), ("z", 90), ("x", -90), ("y", -90), ("t", 0, 0, -16)]
HAND_STEP = ("t", 0, 0.15625, -0.1875)
# 槽 -> (苹果的链, 我们在这一槽的矩阵之前的链)
CHAINS = {
    "thirdperson_righthand": (GENERIC + IN_HAND, [("x", 90), ("z", 180), HAND_STEP]),
    "thirdperson_lefthand": (GENERIC + IN_HAND, [("t", 0.125, 0, 0), ("x", 90), ("z", 180), HAND_STEP]),
    "firstperson_righthand": ([("y", 45), ("s", 0.4)] + IN_HAND, []),
    "firstperson_lefthand": ([("x", 90), ("t", -1.25, -1.125, 0), ("z", -80), ("y", -20), ("t", -0.3125, 0.25, -0.03125), ("s", 1 / 16)], [("t", -0.56, -0.52, -0.72)]),
    "fixed": ([("t", -0.25, 0.25, 0.546875), ("x", 90), ("s", 0.5 / 16)], [("t", 0, 0, 0.5625), ("y", 180), ("s", 0.5)]),
}
DEFAULTS = {"thirdperson_righthand": {"rotation": [70, 45, 0], "translation": [0, 2.5, 0], "scale": [0.375, 0.375, 0.375]}}


def _place(steps, point):
    """一串变换作用在一个点上：写在前面的在外面（引擎右乘），所以从后往前做。转角是度，右手。"""
    x, y, z = point
    for step in reversed(steps):
        if step[0] == "t":
            x, y, z = x + step[1], y + step[2], z + step[3]
        elif step[0] == "s":
            x, y, z = x * step[1], y * step[1], z * step[1]
        else:
            c, s = math.cos(math.radians(step[1])), math.sin(math.radians(step[1]))
            if step[0] == "x":
                y, z = y * c - z * s, y * s + z * c
            elif step[0] == "y":
                x, z = x * c + z * s, z * c - x * s
            else:
                x, y = x * c - y * s, x * s + y * c
    return x, y, z


def _slot(name, written):
    mirror, (x, y, z), (rx, ry, rz) = -1 if name.endswith("lefthand") else 1, written.get("translation", (0, 0, 0)), written["rotation"]
    assert len(set(written["scale"])) == 1, (name, "等比缩放")
    return [("t", mirror * x / 16, y / 16, z / 16), ("x", rx), ("y", mirror * ry), ("z", mirror * rz), ("s", written["scale"][0])]


def _worst(name, written):
    """平图的八个角离苹果的最远差多少像素。图的左上角在 -x、+y，正面朝 +z；苹果的网格厚 1 像素，y = 1 那一面是正面。"""
    apple, before = CHAINS[name]
    pairs = [(_place(apple, (column, depth, row)), _place(before + _slot(name, written), (column / 16 - 0.5, 0.5 - row / 16, (depth - 0.5) / 16)))
             for column in (0, 16) for row in (0, 16) for depth in (0, 1)]
    return max(math.sqrt(sum((a - b) ** 2 for a, b in zip(one, two))) for one, two in pairs) * 16


def testItIsHeldLikeAnApple():
    for body in Gen.readJson(Gen.OUT)["minecraft:geometry"]:
        item, written = body["description"]["identifier"], body["item_display_transforms"]
        assert set(cube["origin"][2] + end for cube in body["bones"][0]["cubes"] for end in (0, cube["size"][2])) == {-0.5, 0.5}, (item, "厚 1 像素，方块中心在正中")
        for name in sorted(CHAINS):
            assert name in written, (item, name, "没写就是引擎给立体方块的缺省摆法")
            assert _worst(name, written[name]) < 0.02, (item, name, written[name], "离苹果差几像素", round(_worst(name, written[name]), 3))


def testTheEnginesDefaultWouldBeCrooked():
    """这条算法分得出歪的：引擎给立体方块的缺省摆法，角上差 7 个多像素。"""
    for name, written in DEFAULTS.items():
        assert _worst(name, written) > 7, (name, _worst(name, written))


if __name__ == "__main__":
    raise SystemExit(kit.run(globals()))
