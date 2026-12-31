# -*- coding: utf-8 -*-
"""gen_board_icon - 砧板的背包图标：砧板贴图里模型顶面用到的那几块，别处透明（开发工具，py -3 运行，要 Pillow）

砧板是方块实体画的方块（blocks.json 的 client_entity 写了 hand_model_use_client_entity），背包里只能画 block_icon 那一张图。
JE 1.3.4 的 cutting_board.png 第 15 行是板子四周侧面用的深色一条，整张拿来当图标，最底下就多一条深色；所以照方块实体几何
（rp/models/entity/cutting_board.geo.json 的 bone 骨骼）里每个立方体朝上那一面取的那块，把 rp/textures/blocks/cutting_board.png
里的这些像素拷到 cutting_board_icon.png，别的像素透明。tests/test_cutting_board_model.py 照同样的规则逐像素核对。
用法：py -3 tools/gen_board_icon.py [--check]
"""
from __future__ import print_function

import io
import json
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEOMETRY = os.path.join(ROOT, "rp", "models", "entity", "cutting_board.geo.json")
SOURCE = os.path.join(ROOT, "rp", "textures", "blocks", "cutting_board.png")
OUT = os.path.join(ROOT, "rp", "textures", "blocks", "cutting_board_icon.png")


def topAreas():
    """[(u0, v0, u1, v1)]：几何里每个立方体朝上那一面取的那块（贴图像素，左上角起）。"""
    with io.open(GEOMETRY, encoding="utf-8-sig") as handle:
        (geometry,) = json.load(handle)["minecraft:geometry"]
    (bone,) = [bone for bone in geometry["bones"] if bone["name"] == "bone"]
    found = []
    for cube in bone["cubes"]:
        (u, v), (w, h) = cube["uv"]["up"]["uv"], cube["uv"]["up"]["uv_size"]
        found.append((min(u, u + w), min(v, v + h), max(u, u + w), max(v, v + h)))
    return found


def icon():
    source = Image.open(SOURCE).convert("RGBA")
    made = Image.new("RGBA", source.size, (0, 0, 0, 0))
    for u0, v0, u1, v1 in topAreas():
        for y in range(int(v0), int(v1)):
            for x in range(int(u0), int(u1)):
                made.putpixel((x, y), source.getpixel((x, y)))
    return made


def main(argv):
    made = icon()
    if os.path.isfile(OUT):
        current = Image.open(OUT).convert("RGBA")
        if current.size == made.size and current.tobytes() == made.tobytes():
            return 0
    if "--check" in argv:
        print("不是最新的 cutting_board_icon.png：py -3 tools/gen_board_icon.py")
        return 1
    made.save(OUT, optimize=True)
    print("写了 cutting_board_icon.png")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
