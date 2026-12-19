# -*- coding: utf-8 -*-
"""gen_flat_items - 方块物品自己的几何：画成平图的，把图标贴图挤成 1 像素厚；画立体的，照抄世界里那一份再撑好图标的外框（py -3 运行，只用标准库）

新格式的方块物品引擎一律当方块画；JE 的物品模型是一张图（item/generated）的，方块 JSON 另写 minecraft:item_visual，指一份平图几何。只用一张没有厚度的面片时，
第三人称从正面看只剩一条线，掉在地上转到侧面会消失一下（2026-12-20 实机）。引擎画普通平面物品是把贴图挤出 1 像素厚，这里照它的网格写
（Strata 引擎研究 ITEM_RENDER_ENGINE §3）：
- alpha > 1 的像素算实心。正面（南）、背面（北）只盖实心的像素，引擎一个像素一片，这里连着的合成矩形。不能各贴一张整图靠 alpha_test 丢掉透明的地方：
  正好侧对着镜头时，透明的那一截会漏出一丝黑线（2026-12-20 在 Strata 里看到的）；
- 侧面只朝透明的（或者图外的）邻居出，贴那一排像素自己的颜色，同一行、同一列连着的合成一条；
- 每一片是一个没有厚度的立方体，只贴一面：alpha_test 不剔背面，两面都贴会叠在一起闪；
- 厚 1 像素，原来那张面在正中。DISPLAY 的数是照那张面反解出来的（tests/test_held_icons.py），不用跟着改。

背包图标多大、在格子哪儿，引擎分两步算（JSONUI_ITEM_RENDERER_ENGINE §6.2 的 18AA8DCB0；3.9、3.10 的机器码都拿出来真跑过）。格子边长 S 个界面单位，原版经典背包是 16，别处什么大小都有：
1. 照 gui 槽摆。竖向的中心在格子正中，横向的写死在离格子左边 8 个单位的地方，S 不是 16 就偏 (16 − S) / 2；
2. 取全部顶点的外框，等比缩放到放得进 (1/4, 1/4) 到 (S, S)、居中：上一步偏的靠它拉回来。这一步是 gui 槽的 fit_to_frame，不写是开的。
外框比一格小的图标，第二步会放大到撑满：平图只盖不透明的像素，椰子 40 × 40 变成 63 × 63（2026-12-20 第二十一轮实机），矮的、小的方块也一样。写 fit_to_frame: false 是不放大了，
可是停在第一步，前置包里大小不是 16 的图标都横着偏出去（第二十四轮实机）。所以留着第二步，把外框撑成它在 S 是 16 时要缩放到的那一块：framePoints 在照 gui 摆好以后落在
(1/4, 1/4)、(16, 16) 这对角上的地方各放一个零尺寸的小方块。这样 S 是 16 时第二步什么都不动，和 JE 一个像素不差（图碰到最左一列、最上一行像素的，外框比那一块大，缩到 63/64）；
别的 S 图标也都在格子正中，从 11 到 25，四条边离 JE 最多 1/4 个单位。
引擎出不出一个面只看几何里写没写它的 uv，不看大小：写了一面 uv 的零尺寸方块有 4 个重合的顶点，算进外框，从哪边看都不画东西；不写 uv 就没有顶点，白放。

MODELS 是画立体的、不是整格的方块。世界里的几何不动，另给物品一份（方块 JSON 的 item_visual）：照抄世界里那一份，gui 照 JE 物品模型的 display.gui 写，加那两个点。
别的场合没写摆法，手里、掉在地上、展示框和没有 item_visual 时一样。
坐标和 UV 照 BLOCK_GEOMETRY_ENGINE §3.6：文件的 +x 朝西，图的第 c 列在 x = 7 - c 到 8 - c；朝上、朝下的面 u 从 x 小的一头算起，所以倒着写（uv_size 取负）。
引擎把每一面的 UV 往里收 1/32 像素（§4.3），侧面只有一个像素宽，也采不到旁边的像素。

哪件用哪份几何、贴哪张图都从方块 JSON 读（item_visual 的几何名、贴图短名 -> terrain_texture.json -> PNG）。换了贴图、改了 MODELS 里那些方块的几何、多了这种物品就重跑，
tests/test_flat_items.py 核对是不是最新的。农夫乐事、下界乐事、蟹农乐事、玉米乐事各有一份这个文件，只有 BP 到 MODELS 这几行不一样。

用法（仓库根目录下）：py -3 tools/gen_flat_items.py [--check]
"""
from __future__ import print_function

import argparse
import io
import json
import math
import os
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BP = os.path.join(ROOT, "bp")
RP = os.path.join(ROOT, "rp")
OUT = os.path.join(RP, "models", "blocks", "farmersdelight_flat_items.geo.json")
BLOCKS = ("arris:brown_mushroom_colony", "arris:red_mushroom_colony")
MODELS = {}                         # 画立体的、不是整格的方块 -> JE 物品模型的 display.gui（这个包没有）

OUT_MODELS = OUT.replace("_flat_items", "_item_models")

FORMAT = "1.21.0"                   # item_display_transforms 从 1.21.0 起才认
SIZE = 16                           # 图和几何都是 16 × 16；引擎的厚度 = 图宽 / 16，正好 1 像素
SOLID_ABOVE = 1
MARGIN = 0.25                       # 引擎把图标的外框缩放到 (MARGIN, MARGIN) 到 (S, S) 里
# 背包里正对着、占满一格，掉在地上一半大（JE item/generated 的 gui、ground）。手里、展示框的数是照引擎画普通平面物品（苹果）那条矩阵链反解出来的，和苹果重合；
# 不写的槽引擎用给立体方块的缺省值，会拿歪；展示框要转 180°，不然露出来的是背面、左右反着
DISPLAY = {
    "gui": {"rotation": [0, 0, 0], "scale": [1, 1, 1]},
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


def _unplaced(x, y, gui):
    """照 gui 摆好以后落在屏幕上 (x, y)（离格子中心几个单位，x 往右、y 往上）的那一点，摆之前在哪（离方块中心几像素，x 朝东、z 朝南）。
    gui 是 平移 · Rx · Ry · Rz · 缩放，这里倒着走。"""
    shift, (a, b, c) = gui.get("translation", [0, 0, 0]), [math.radians(angle) for angle in gui["rotation"]]
    x, y, z = x - shift[0], y - shift[1], -shift[2]
    y, z = y * math.cos(a) + z * math.sin(a), z * math.cos(a) - y * math.sin(a)
    x, z = x * math.cos(b) - z * math.sin(b), z * math.cos(b) + x * math.sin(b)
    x, y = x * math.cos(c) + y * math.sin(c), y * math.cos(c) - x * math.sin(c)
    return [value / scale for value, scale in zip((x, y, z), gui["scale"])]


def _number(value):
    value = round(value, 4)
    return int(value) if value == int(value) else value


def framePoints(gui):
    """撑外框的两个零尺寸小方块，照 gui 摆好以后在一格（16 个单位）的 (MARGIN, MARGIN)、(16, 16) 这一块的两个对角上。两条对角线挑占地方小的那条：
    一份几何在哪根轴上都不能超过 30 像素，超了引擎整份不要。"""
    left, right, top, bottom = MARGIN - 8, 8, 8 - MARGIN, -8
    found = [[_unplaced(x, y, gui) for x, y in pair] for pair in (((left, bottom), (right, top)), ((left, top), (right, bottom)))]
    best = min(found, key=lambda pair: round(max(abs(one - two) for one, two in zip(*pair)), 4))
    return [_piece([_number(-x), _number(y + 8), _number(z)], [0, 0, 0], "south", [0, 0], [1, 1]) for x, y, z in best]


def geometry(identifier, solid):
    return {"description": {"identifier": identifier, "texture_width": SIZE, "texture_height": SIZE,
                            "visible_bounds_width": 2, "visible_bounds_height": 2.5, "visible_bounds_offset": [0, 0.75, 0]},
            "bones": [{"name": "icon", "pivot": [0, 8, 0], "cubes": cubes(solid)}, {"name": "frame", "pivot": [0, 8, 0], "cubes": framePoints(DISPLAY["gui"])}],
            "item_display_transforms": DISPLAY}


def components():
    """{方块: 组件}：行为包里的全部方块。"""
    found = {}
    for folder, _folders, files in os.walk(os.path.join(BP, "netease_blocks")):
        for name in files:
            block = readJson(os.path.join(folder, name))["minecraft:block"]
            found[block["description"]["identifier"]] = block["components"]
    return found


def _identifier(shape):
    return shape["identifier"] if isinstance(shape, dict) else shape


def visuals():
    """{方块: (item_visual 指的几何名, 贴的 PNG)}：BLOCKS 里的每一件，照它的方块 JSON。"""
    terrain, blocks, found = readJson(os.path.join(RP, "textures", "terrain_texture.json"))["texture_data"], components(), {}
    for name in BLOCKS:
        visual = blocks[name]["minecraft:item_visual"]
        (instance,) = visual["material_instances"].values()
        found[name] = (_identifier(visual["geometry"]), os.path.join(RP, *(terrain[instance["texture"]]["textures"] + ".png").split("/")))
    return found


def itemModels():
    """MODELS 里每一件的物品几何：世界里（方块缺省状态）那一份换个名字，加撑外框的两个点和 gui。"""
    blocks, bodies, folder = components(), {}, os.path.join(RP, "models", "blocks")
    for name in sorted(os.listdir(folder)):
        for body in readJson(os.path.join(folder, name))["minecraft:geometry"]:
            bodies[body["description"]["identifier"]] = body
    found = []
    for name, gui in MODELS.items():
        body = bodies[_identifier(blocks[name]["minecraft:geometry"])]
        found.append({"description": dict(body["description"], identifier=_identifier(blocks[name]["minecraft:item_visual"]["geometry"])),
                      "bones": body["bones"] + [{"name": "frame", "pivot": [0, 8, 0], "cubes": framePoints(gui)}],
                      "item_display_transforms": {"gui": gui}})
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
    """{几何文件: 文本}。"""
    found = visuals()
    bodies = {OUT: [geometry(found[name][0], solidPixels(found[name][1])) for name in BLOCKS], OUT_MODELS: itemModels()}
    return dict((path, pretty({"format_version": FORMAT, "minecraft:geometry": body}) + "\n") for path, body in bodies.items() if body)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--check", action="store_true")
    args, stale = parser.parse_args(argv), 0
    for out, text in render().items():
        path, current = os.path.relpath(out, ROOT).replace(os.sep, "/"), None
        if os.path.isfile(out):
            with io.open(out, encoding="utf-8") as handle:
                current = handle.read()
        if current == text:
            print("%s 是最新的" % path)
        elif args.check:
            print("%s 不是最新的（py -3 tools/gen_flat_items.py 重新生成）" % path)
            stale = 1
        else:
            with io.open(out, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
            print("写了 %s" % path)
    return stale


if __name__ == "__main__":
    sys.exit(main())
