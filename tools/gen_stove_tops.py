# -*- coding: utf-8 -*-
"""gen_stove_tops - 炉灶顶面转了半圈的两张贴图 stove_top_cw180、stove_top_on_cw180（开发工具，py -3 运行，要 Pillow 和 .refs 里的 JE 源码）

JE 的炉灶（blockstates/stove.json 按 facing 转 y，模型的父模型是 orientable_with_bottom）顶面那张图的上沿朝炉口；引擎给带 netease:face_directional 的
旧格式整格方块贴顶面时图的上沿朝背面（翻转码只看朝向、不看哪张图：Strata 引擎研究 BLOCK_LEGACY_ENGINE §3.3、§10.3；2026-12-19 在同一种写法的
下界炉灶上实机量过四个朝向），四个朝向都差半圈。所以进包的是 JE 的图转了半圈的 <名>_cw180.png，rp/blocks.json 的 up、terrain_texture.json、
flipbook_textures.json 都指它，没转的原图不进包；会动的（一帧一帧竖着排）每帧各转各的，先后不变。底面两边算出来一样，原图直接用。
tests/test_stove_tops.py 照两边的规则逐像素核对。用法：py -3 tools/gen_stove_tops.py [--check]
"""
from __future__ import print_function

import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JE = os.path.join(ROOT, ".refs", "FarmersDelight", "src", "main", "resources", "assets", "farmersdelight", "textures", "block")
BLOCKS = os.path.join(ROOT, "rp", "textures", "blocks")
TOPS, HALF_TURN = ("stove_top", "stove_top_on"), "_cw180"


def turned(name):
    """JE 的 <name>.png 每一帧转半圈。"""
    source = Image.open(os.path.join(JE, name + ".png")).convert("RGBA")
    size, found = source.width, Image.new("RGBA", source.size)
    assert source.height % size == 0, name
    for top in range(0, source.height, size):
        found.paste(source.crop((0, top, size, top + size)).transpose(Image.Transpose.ROTATE_180), (0, top))
    return found


def check():
    problems = []
    for name in TOPS:
        path = os.path.join(BLOCKS, name + HALF_TURN + ".png")
        if not os.path.isfile(path) or Image.open(path).convert("RGBA").tobytes() != turned(name).tobytes():
            problems.append("%s%s.png 不是 JE 的 %s.png 转半圈" % (name, HALF_TURN, name))
    return problems


def main(argv):
    if not os.path.isdir(JE):
        print("没有 JE 的源码（.refs/FarmersDelight）")
        return 1
    if "--check" in argv:
        problems = check()
        for problem in problems:
            print(problem)
        return 1 if problems else 0
    for name in TOPS:
        turned(name).save(os.path.join(BLOCKS, name + HALF_TURN + ".png"), optimize=True)
        print("写了 %s%s.png" % (name, HALF_TURN))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
