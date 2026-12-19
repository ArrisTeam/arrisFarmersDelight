# -*- coding: utf-8 -*-
"""gen_rope_shades - 绳子和爬绳番茄藤的贴图：JE 的原图，另加按面乘好明暗的 rope_shade、tomatoes_coiled_rope_shade（开发工具，py -3 运行，要 Pillow 和 .refs 里的 JE 源码）

JE 画方块按面变暗（朝上 1、南北 0.8、东西 0.6、朝下 0.5），绳子和番茄藤中间那根绳子没写 shade: false。这边两个网易模型都关着 use_ao，六面一样亮：
开着的话面照它朝着的那一格的光，那一格是实心方块就是黑的，绳子的臂又只有一片面，从哪边看都黑。所以把明暗乘进贴图：
2 x 2 拼起来的四份，左上南北、右上东西、左下朝下、右下朝上，模型的面取自己那一格（番茄藤的朝上、朝下 JE 用的是 rope_top）。
没乘的 rope.png、tomatoes_vine_stage*.png（JE 的 tomatoes_on_rope_stage*）和 JE 1.3.4 的像素一样。
tests/test_rope_shades.py 逐面和 JE 比。用法：py -3 tools/gen_rope_shades.py [--check]
"""
from __future__ import print_function

import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JE = os.path.join(ROOT, ".refs", "FarmersDelight", "src", "main", "resources", "assets", "farmersdelight", "textures", "block")
BLOCKS = os.path.join(ROOT, "rp", "textures", "blocks")
SHADES = (0.8, 0.6, 0.5, 1.0)                                   # 南北、东西、朝下、朝上
COPIES = dict([("rope", "rope")] + [("tomatoes_vine_stage%d" % stage, "tomatoes_on_rope_stage%d" % stage) for stage in range(4)])
# 明暗图 -> 四格各用 JE 的哪张图
SHEETS = {"rope_shade": ("rope",) * 4, "tomatoes_coiled_rope_shade": ("tomatoes_coiled_rope", "tomatoes_coiled_rope", "rope_top", "rope_top")}


def java(name):
    return Image.open(os.path.join(JE, name + ".png")).convert("RGBA")


def sheet(names):
    """四张 16 x 16 的图各乘各的明暗，拼成 2 x 2；透明度不变。"""
    found = Image.new("RGBA", (32, 32))
    for index, (name, shade) in enumerate(zip(names, SHADES)):
        cell = java(name).point([int(value * shade + 0.5) for value in range(256)] * 3 + list(range(256)))
        found.paste(cell, (16 * (index % 2), 16 * (index // 2)))
    return found


def pictures():
    found = dict((ours, java(theirs)) for ours, theirs in COPIES.items())
    found.update((name, sheet(names)) for name, names in SHEETS.items())
    return found


def main(argv):
    if not os.path.isdir(JE):
        print("没有 JE 的源码（.refs/FarmersDelight）")
        return 1
    stale = []
    for name, picture in sorted(pictures().items()):
        path = os.path.join(BLOCKS, name + ".png")
        if os.path.isfile(path) and Image.open(path).convert("RGBA").tobytes() == picture.tobytes():
            continue
        stale.append(name)
        if "--check" not in argv:
            picture.save(path, optimize=True)
        print(("不是最新的 " if "--check" in argv else "写了 ") + name + ".png")
    return 1 if stale and "--check" in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
