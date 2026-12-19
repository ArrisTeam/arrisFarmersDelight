# -*- coding: utf-8 -*-
"""gen_flat_items - 画成平图的方块物品：把图标贴图挤成 1 像素厚的几何（py -3 运行，只用标准库）

新格式的方块物品引擎一律当方块画；JE 的物品模型是一张图（item/generated）的，方块 JSON 另写 minecraft:item_visual，指一份平图几何。只用一张没有厚度的面片时，
第三人称从正面看只剩一条线，掉在地上转到侧面会消失一下（2026-12-20 实机）。引擎画普通平面物品是把贴图挤出 1 像素厚，这里照它的网格写
（Strata 引擎研究 ITEM_RENDER_ENGINE §3）：
- alpha > 1 的像素算实心。正面（南）、背面（北）只盖实心的像素，引擎一个像素一片，这里连着的合成矩形。不能各贴一张整图靠 alpha_test 丢掉透明的地方：
  正好侧对着镜头时，透明的那一截会漏出一丝黑线（2026-12-20 在 Strata 里看到的）；
- 侧面只朝透明的（或者图外的）邻居出，贴那一排像素自己的颜色，同一行、同一列连着的合成一条；
- 每一片是一个没有厚度的立方体，只贴一面：alpha_test 不剔背面，两面都贴会叠在一起闪；
- 厚 1 像素，原来那张面在正中。DISPLAY 的数是照那张面反解出来的（tests/test_held_icons.py），不用跟着改。
背包图标引擎另有一步：gui 槽的 fit_to_frame（不写是开的）取这件图标全部顶点在屏幕上的外框，面积是零的侧面也算，等比缩放到放得进这一格、再居中。几何只盖不透明的像素，
四边有空的图就被放大到撑满一格（2026-12-20 第二十一轮实机：椰子 40 × 40 变成 63 × 63），所以写 false，图里一个像素就是一格的 1/16。3.9、3.10 的引擎都反汇编读过
（图标函数是 JSONUI_ITEM_RENDERER_ENGINE §6.2 的 18AA8DCB0）。几何文件的版本别升到 1.21.130：从那一版起 false 只管不放大，顶满 16 像素的图照样缩到 63/64。
坐标和 UV 照 BLOCK_GEOMETRY_ENGINE §3.6：文件的 +x 朝西，图的第 c 列在 x = 7 - c 到 8 - c；朝上、朝下的面 u 从 x 小的一头算起，所以倒着写（uv_size 取负）。
引擎把每一面的 UV 往里收 1/32 像素（§4.3），侧面只有一个像素宽，也采不到旁边的像素。

哪件用哪份几何、贴哪张图都从方块 JSON 的 item_visual 读（贴图短名 -> terrain_texture.json -> PNG）。换了贴图、多了这种物品就重跑，tests/test_flat_items.py 核对是不是最新的。
农夫乐事、下界乐事、蟹农乐事、玉米乐事各有一份这个文件，只有 BP 到 BLOCKS 这几行不一样。

用法（仓库根目录下）：py -3 tools/gen_flat_items.py [--check]
"""
from __future__ import print_function

import argparse
import io
import json
import os
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BP = os.path.join(ROOT, "bp")
RP = os.path.join(ROOT, "rp")
OUT = os.path.join(RP, "models", "blocks", "farmersdelight_flat_items.geo.json")
BLOCKS = ("arris:brown_mushroom_colony", "arris:red_mushroom_colony")

FORMAT = "1.21.0"                   # item_display_transforms 从 1.21.0 起才认；别升到 1.21.130，见上面 fit_to_frame
SIZE = 16                           # 图和几何都是 16 × 16；引擎的厚度 = 图宽 / 16，正好 1 像素
SOLID_ABOVE = 1
# 背包里正对着、占满一格，掉在地上一半大（JE item/generated 的 gui、ground）。手里、展示框的数是照引擎画普通平面物品（苹果）那条矩阵链反解出来的，和苹果重合；
# 不写的槽引擎用给立体方块的缺省值，会拿歪；展示框要转 180°，不然露出来的是背面、左右反着
DISPLAY = {
    "gui": {"rotation": [0, 0, 0], "scale": [1, 1, 1], "fit_to_frame": False},
    "thirdperson_righthand": {"rotation": [15.5, -11.35, 14.96], "translation": [-2.19, 3.12, 2.56], "scale": [0.5625, 0.5625, 0.5625]},
    "thirdperson_lefthand": {"rotation": [15.5, 11.35, -14.96], "translation": [0.19, 3.12, 2.56], "scale": [0.5625, 0.5625, 0.5625]},
    "firstperson_righthand": {"rotation": [0, -85, 25], "translation": [-1.02, 3.94, 2.76], "scale": [0.6, 0.6, 0.6]},
    "firstperson_lefthand": {"rotation": [0, -80, 20], "translation": [6.56, 0.25, -5.95], "scale": [1, 1, 1]},
    "fixed": {"rotation": [0, 180, 0], "scale": [1, 1, 1]},
    "ground": {"translation": [0, 4, 0], "scale": [0.5, 0.5, 0.5]},
}


def readJson(path):
    with io.open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def _paeth(left, up, corner):
    guess = left + up - corner
    return min((abs(guess - left), 0, left), (abs(guess - up), 1, up), (abs(guess - corner), 2, corner))[2]


# PNG 每行开头那个字节说这一行是减掉什么存的（左、上、两者平均、Paeth）
PREDICTED = (lambda left, up, corner: 0, lambda left, up, corner: left, lambda left, up, corner: up, lambda left, up, corner: (left + up) // 2, _paeth)


def solidPixels(path):
    """PNG 里哪些像素算实心：一行一行的 [True / False]。只认 16 × 16、8 位 RGBA、不隔行的，别的抛 ValueError。"""
    with io.open(path, "rb") as handle:
        data = handle.read()
    offset, header, packed = 8, None, b""
    while offset < len(data):
        length, kind = struct.unpack(">I4s", data[offset:offset + 8])
        body = data[offset + 8:offset + 8 + length]
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            packed += body
        offset += 12 + length
    if header != (SIZE, SIZE, 8, 6, 0, 0, 0):
        raise ValueError("%s：只认 %d × %d、8 位 RGBA、不隔行的 PNG，这张是 %s" % (path, SIZE, SIZE, header))
    raw, stride, above, rows = zlib.decompress(packed), SIZE * 4, [0] * (SIZE * 4), []
    for y in range(SIZE):
        predicted, line = PREDICTED[raw[y * (stride + 1)]], list(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            left, corner = (line[i - 4], above[i - 4]) if i >= 4 else (0, 0)
            line[i] = (line[i] + predicted(left, above[i], corner)) & 255
        rows.append([alpha > SOLID_ABOVE for alpha in line[3::4]])
        above = line
    return rows


def sheets(solid):
    """正面、背面：[(从第几列, 到第几列之前, 从第几行, 到第几行之前)]，合起来正好是实心的像素，互不重叠。每一行连着的一段是一个矩形，下一行的同一段接着往下长。"""
    found, growing = [], {}
    for y in range(SIZE + 1):
        row, runs = solid[y] if y < SIZE else [False] * SIZE, {}
        starts = [x for x in range(SIZE) if row[x] and not (x and row[x - 1])]
        for start in starts:
            stop = next((x for x in range(start, SIZE) if not row[x]), SIZE)
            runs[(start, stop)] = growing.pop((start, stop), y)
        found += [run + (top, y) for run, top in growing.items()]
        growing = runs
    return sorted(found, key=lambda one: (one[2], one[0]))


def strips(solid):
    """侧面：[(朝哪面, 第几行 / 第几列, 从第几个像素, 到第几个之前)]。实心像素朝那一面的邻居是透明的或者在图外才有，连着的合成一条。"""
    def empty(x, y):
        return not (0 <= x < SIZE and 0 <= y < SIZE and solid[y][x])
    found = []
    for face, dx, dy in (("up", 0, -1), ("down", 0, 1), ("west", -1, 0), ("east", 1, 0)):
        for line in range(SIZE):
            start = None
            for i in range(SIZE + 1):
                x, y = (line, i) if dx else (i, line)
                bare = not empty(x, y) and empty(x + dx, y + dy)
                if bare and start is None:
                    start = i
                elif not bare and start is not None:
                    found.append((face, line, start, i))
                    start = None
    return found


def _piece(origin, size, face, uv, uvSize):
    return {"origin": origin, "size": size, "uv": {face: {"uv": uv, "uv_size": uvSize}}}


def cubes(solid):
    """背面、侧面、正面，每片一个没有厚度的立方体。"""
    back, sides, front = [], [], []
    for left, right, top, bottom in sheets(solid):
        wide, high = right - left, bottom - top
        back.append(_piece([8 - right, 16 - bottom, -0.5], [wide, high, 0], "north", [right, top], [-wide, high]))
        front.append(_piece([8 - right, 16 - bottom, 0.5], [wide, high, 0], "south", [left, top], [wide, high]))
    for face, line, start, stop in strips(solid):
        length = stop - start
        if face in ("up", "down"):
            origin = [8 - stop, (16 if face == "up" else 15) - line, -0.5]
            sides.append(_piece(origin, [length, 0, 1], face, [stop, line + 1], [-length, -1]))
        else:
            origin = [(8 if face == "west" else 7) - line, 16 - stop, -0.5]
            sides.append(_piece(origin, [0, length, 1], face, [line, start], [1, length]))
    return back + sides + front


def geometry(identifier, solid):
    return {"description": {"identifier": identifier, "texture_width": SIZE, "texture_height": SIZE,
                            "visible_bounds_width": 2, "visible_bounds_height": 2.5, "visible_bounds_offset": [0, 0.75, 0]},
            "bones": [{"name": "icon", "pivot": [0, 8, 0], "cubes": cubes(solid)}],
            "item_display_transforms": DISPLAY}


def visuals():
    """{方块: (item_visual 指的几何名, 贴的 PNG)}：BLOCKS 里的每一件，照它的方块 JSON。"""
    terrain, found = readJson(os.path.join(RP, "textures", "terrain_texture.json"))["texture_data"], {}
    for folder, _folders, files in os.walk(os.path.join(BP, "netease_blocks")):
        for name in files:
            block = readJson(os.path.join(folder, name))["minecraft:block"]
            if block["description"]["identifier"] in BLOCKS:
                visual = block["components"]["minecraft:item_visual"]
                shape, (instance,) = visual["geometry"], visual["material_instances"].values()
                found[block["description"]["identifier"]] = (shape["identifier"] if isinstance(shape, dict) else shape,
                                                             os.path.join(RP, *(terrain[instance["texture"]]["textures"] + ".png").split("/")))
    return found


def pretty(value, depth=0):
    """写得进一行（160 个字符）的写一行，写不进的拆开：一个立方体一行。"""
    flat, pad = json.dumps(value, ensure_ascii=False), "    " * depth
    if not isinstance(value, (dict, list)) or len(pad) + len(flat) <= 160:
        return flat
    isDict = isinstance(value, dict)
    inner = ["%s: %s" % (json.dumps(key), pretty(value[key], depth + 1)) for key in value] if isDict else [pretty(item, depth + 1) for item in value]
    return "%s\n%s    %s\n%s%s" % ("{" if isDict else "[", pad, (",\n%s    " % pad).join(inner), pad, "}" if isDict else "]")


def render():
    """几何文件的文本。"""
    found = visuals()
    return pretty({"format_version": FORMAT, "minecraft:geometry": [geometry(found[name][0], solidPixels(found[name][1])) for name in BLOCKS]}) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    text, path, current = render(), os.path.relpath(OUT, ROOT).replace(os.sep, "/"), None
    if os.path.isfile(OUT):
        with io.open(OUT, encoding="utf-8") as handle:
            current = handle.read()
    if current == text:
        print("%s 是最新的" % path)
        return 0
    if args.check:
        print("%s 不是最新的（py -3 tools/gen_flat_items.py 重新生成）" % path)
        return 1
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    print("写了 %s" % path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
