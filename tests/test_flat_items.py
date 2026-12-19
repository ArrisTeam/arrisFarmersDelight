# -*- coding: utf-8 -*-
# runner: py3
"""画成平图的方块物品（minecraft:item_visual 指的平图几何，tools/gen_flat_items.py 写）：贴图挤成 1 像素厚，和引擎画普通平面物品的网格一样。

- 几何文件是最新的，每件各用各的一份；背包里正对着，材质关掉按面变暗（引擎画图标时南北面只有 0.5 亮，2026-12-19 实机）；
- 背包图标和 JE 一样大：图里一个像素是一格的 1/16，引擎那步"缩放到撑满一格"关掉了（_icon 照引擎的算法算，开着时的大小和实机截图逐格比过）；
- 正面、背面合起来正好盖住贴图里不透明的像素，图是正的，两面对得上；
- 侧面：不透明的像素朝透明邻居（或者图外）的那一边都有，别处没有，贴的是它自己那一排的颜色；连着的合成一条，条数是另外拿 Pillow 数的（COUNTS）。
每个面四个顶点配 UV 的哪个角照 Strata 引擎研究 BLOCK_GEOMETRY_ENGINE §3.6（CORNERS）。怎么摆在 tests/test_held_icons.py。
"""
from __future__ import print_function

import importlib
import os
import sys

import fdtest as kit

sys.path.insert(0, os.path.join(kit.ROOT, "tools"))
Gen = importlib.import_module("gen_flat_items")

# 方块 -> (不透明的像素, 朝上、朝下、朝左、朝右的侧面各几条)
COUNTS = {"arris:brown_mushroom_colony": (115, 17, 10, 12, 15), "arris:red_mushroom_colony": (138, 19, 11, 15, 15)}
# 方块 -> 一格 64 像素的背包里，不关 fit_to_frame 时引擎把它画成多大（宽, 高）：2026-12-20 第二十一轮实机，七件都和截图对上
FITTED = {"arris:brown_mushroom_colony": (59, 63), "arris:red_mushroom_colony": (63, 63)}
# 每个面四个顶点取哪一头（x, y, z；0 小 1 大；文件的 +x 朝西），次序配 UV 的 (u, v)、(u, v+h)、(u+w, v+h)、(u+w, v)
CORNERS = {"down": ((0, 0, 0), (0, 0, 1), (1, 0, 1), (1, 0, 0)), "up": ((0, 1, 1), (0, 1, 0), (1, 1, 0), (1, 1, 1)),
           "north": ((0, 1, 0), (0, 0, 0), (1, 0, 0), (1, 1, 0)), "south": ((1, 1, 1), (1, 0, 1), (0, 0, 1), (0, 1, 1)),
           "west": ((1, 1, 0), (1, 0, 0), (1, 0, 1), (1, 1, 1)), "east": ((0, 1, 1), (0, 0, 1), (0, 0, 0), (0, 1, 0))}
SIDES = {"up": (0, -1), "down": (0, 1), "west": (-1, 0), "east": (1, 0)}        # 从正面看，图的左边是西


def _corners(cube):
    """(朝哪面, [(离图左边几个像素, 离图上边几个像素, 深度, u, v)])：一片的四个角。"""
    ((face, spec),) = cube["uv"].items()
    assert len([size for size in cube["size"] if size == 0]) == 1, (cube, "一片没有厚度，只贴一面")
    (u, v), (w, h), found = spec["uv"], spec["uv_size"], []
    for picks, uv in zip(CORNERS[face], ((u, v), (u, v + h), (u + w, v + h), (u + w, v))):
        x, y, z = [cube["origin"][axis] + cube["size"][axis] * picks[axis] for axis in range(3)]
        found.append((8 - x, 16 - y, z) + uv)
    return face, found


def _pixels(face, corners):
    """这一片贴的是图里哪些像素；贴歪了、贴了别的像素就报错。"""
    (left, right), (top, bottom), depths = [(min(values), max(values)) for values in list(zip(*corners))[:3]]
    if face in ("south", "north"):
        assert depths == ((0.5, 0.5) if face == "south" else (-0.5, -0.5)), (face, corners)
        assert all((u, v) == (x, y) for x, y, _z, u, v in corners), (face, corners, "哪个位置就是图里的哪个位置，两面都一样")
        return [(x, y) for x in range(left, right) for y in range(top, bottom)]
    assert depths == (-0.5, 0.5), (face, corners, "从背面到正面")
    if face in ("up", "down"):
        row = top if face == "up" else top - 1
        assert all(u == x for x, _y, _z, u, _v in corners) and set(corner[4] for corner in corners) == {row, row + 1}, (face, corners, "贴自己那一行")
        return [(x, row) for x in range(left, right)]
    column = left if face == "west" else left - 1
    assert all(v == y for _x, y, _z, _u, v in corners) and set(corner[3] for corner in corners) == {column, column + 1}, (face, corners, "贴自己那一列")
    return [(column, y) for y in range(top, bottom)]


def _icon(body, fit):
    """背包图标占一格（64 像素）里的哪一块：(左, 上, 宽, 高)。引擎先照 gui 槽摆，正对着时一格正好 16 个单位；fit_to_frame 开着时再取全部顶点的外框
    （面积是零的侧面也有顶点，也算），等比缩放到放得进 (1/4, 1/4) 到 (16, 16)、居中。"""
    points = [corner[:2] for cube in body["bones"][0]["cubes"] for corner in _corners(cube)[1]]
    (left, right), (top, bottom) = [(min(values), max(values)) for values in zip(*points)]
    wide, high = right - left, bottom - top
    if fit:
        scale = min(15.75 / wide, 15.75 / high)
        wide, high = wide * scale, high * scale
        left, top = 8.125 - wide / 2, 8.125 - high / 2
    return tuple(int(round(value * 4)) for value in (left, top, wide, high))


def _bodies():
    """{几何名: 几何}：生成的那个文件里的。"""
    document = Gen.readJson(Gen.OUT)
    assert document["format_version"] == "1.21.0", "item_display_transforms 从 1.21.0 起才认"
    return dict((body["description"]["identifier"], body) for body in document["minecraft:geometry"])


def testTheFileIsCurrentAndEveryItemHasItsOwnGeometry():
    assert Gen.main(["--check"]) == 0
    bodies, used = _bodies(), []
    for folder, _folders, files in os.walk(os.path.join(Gen.BP, "netease_blocks")):
        for name in files:
            block = Gen.readJson(os.path.join(folder, name))["minecraft:block"]
            visual = block["components"].get("minecraft:item_visual", {})
            shape = visual.get("geometry")
            shape = shape["identifier"] if isinstance(shape, dict) else shape
            if shape in bodies:
                used.append((shape, block["description"]["identifier"]))
                assert bodies[shape]["item_display_transforms"]["gui"] == {"rotation": [0, 0, 0], "scale": [1, 1, 1], "fit_to_frame": False}, (shape, "正对着、原大小")
                looks = dict((key, value) for key, value in visual["material_instances"]["*"].items() if key != "texture")
                assert looks == {"render_method": "alpha_test", "ambient_occlusion": False, "face_dimming": False}, (shape, looks)
    assert sorted(used) == sorted((shape, name) for name, (shape, _png) in Gen.visuals().items()), used
    assert len(bodies) == len(used) == len(COUNTS) and set(Gen.BLOCKS) == set(COUNTS), used


def testTheMeshIsThePictureExtruded():
    bodies = _bodies()
    for name, (shape, png) in sorted(Gen.visuals().items()):
        rows = Gen.solidPixels(png)
        solid = set((x, y) for y in range(16) for x in range(16) if rows[y][x])
        covered, pieces = dict((face, []) for face in CORNERS), dict((face, 0) for face in CORNERS)
        (bone,) = bodies[shape]["bones"]
        for cube in bone["cubes"]:
            face, corners = _corners(cube)
            covered[face] += _pixels(face, corners)
            pieces[face] += 1
        for face, pixels in covered.items():
            assert len(pixels) == len(set(pixels)), (name, face, "有两片叠在一起")
        assert set(covered["south"]) == set(covered["north"]) == solid, (name, "正面、背面的轮廓就是贴图里不透明的像素")
        counted = [len(solid)]
        for face in ("up", "down", "west", "east"):
            dx, dy = SIDES[face]
            bare = set((x, y) for x, y in solid if (x + dx, y + dy) not in solid)
            assert set(covered[face]) == bare, (name, face, "只朝透明的邻居出", sorted(bare ^ set(covered[face])))
            runs = len([1 for x, y in bare if (x - abs(dy), y - abs(dx)) not in bare])
            assert pieces[face] == runs, (name, face, pieces[face], runs, "连着的合成一条")
            counted.append(pieces[face])
        assert tuple(counted) == COUNTS[name], (name, counted)


def testTheInventoryIconIsAsBigAsJavas():
    bodies = _bodies()
    for name, (shape, png) in sorted(Gen.visuals().items()):
        rows = Gen.solidPixels(png)
        xs, ys = [x for y in range(16) for x in range(16) if rows[y][x]], [y for y in range(16) for x in range(16) if rows[y][x]]
        java = (min(xs) * 4, min(ys) * 4, (max(xs) + 1 - min(xs)) * 4, (max(ys) + 1 - min(ys)) * 4)
        fit = bodies[shape]["item_display_transforms"]["gui"].get("fit_to_frame", True)
        assert _icon(bodies[shape], fit) == java, (name, _icon(bodies[shape], fit), java, "JE 的图标就是这张图原样贴在格子里")
        assert _icon(bodies[shape], True)[2:] == FITTED[name], (name, _icon(bodies[shape], True), "不关的话引擎放大成这么大，算法和实机对不上了")


def testTheReaderSeesWhatPillowSees():
    try:
        from PIL import Image
    except ImportError:
        print("跳过：没有 Pillow")
        return
    for _shape, png in Gen.visuals().values():
        with Image.open(png) as image:
            alpha = image.convert("RGBA").getchannel("A")
            assert Gen.solidPixels(png) == [[alpha.getpixel((x, y)) > 1 for x in range(16)] for y in range(16)], png


if __name__ == "__main__":
    raise SystemExit(kit.run(globals()))
