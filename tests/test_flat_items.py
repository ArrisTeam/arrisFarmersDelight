# -*- coding: utf-8 -*-
# runner: py3
"""画成平图的方块物品（minecraft:item_visual 指的平图几何，tools/gen_flat_items.py 写）：贴图挤成 1 像素厚，和引擎画普通平面物品的网格一样。

- 几何文件是最新的，每件各用各的一份；背包里正对着，材质关掉按面变暗（引擎画图标时南北面只有 0.5 亮，2026-12-19 实机）；
- 背包图标和 JE 一样大、在同一个地方：两个零尺寸的小方块把外框撑成引擎要缩放到的那一块，"缩放到撑满、居中"这一步就不动它。格子边长算 11、16、25 三档；
  算法在 tests/iconbox.py，拿实机量过的数核对；
- 正面、背面合起来正好盖住贴图里不透明的像素，图是正的，两面对得上；
- 侧面：不透明的像素朝透明邻居（或者图外）的那一边都有，别处没有，贴的是它自己那一排的颜色；连着的合成一条，条数是另外拿 Pillow 数的（COUNTS）。
每个面四个顶点配 UV 的哪个角照 Strata 引擎研究 BLOCK_GEOMETRY_ENGINE §3.6（CORNERS）。怎么摆在 tests/test_held_icons.py。
"""
from __future__ import print_function

import importlib
import io
import os
import sys

import fdtest as kit
import iconbox as IconBox

sys.path.insert(0, os.path.join(kit.ROOT, "tools"))
Gen = importlib.import_module("gen_flat_items")

# 方块 -> (不透明的像素, 朝上、朝下、朝左、朝右的侧面各几条)
COUNTS = {"arris:brown_mushroom_colony": (115, 17, 10, 12, 15), "arris:red_mushroom_colony": (138, 19, 11, 15, 15)}
# 实机量过的两种错，核对 iconbox 的算法。不撑外框：一格 64 像素里引擎把它画成多大（宽, 高），2026-12-20 第二十一轮，七件都和截图对上；
# 写 fit_to_frame: false：格子边长 -> 横向偏几个单位，第二十四轮，竖向不偏
FITTED = {"arris:brown_mushroom_colony": (59, 63), "arris:red_mushroom_colony": (63, 63)}
SHIFTED = {11.3: 2.6, 16: 0, 25: -4.4}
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
                assert bodies[shape]["item_display_transforms"]["gui"] == {"rotation": [0, 0, 0], "scale": [1, 1, 1]}, (shape, "正对着、原大小")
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
        for cube in bodies[shape]["bones"][0]["cubes"]:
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


def _java(png, side):
    """JE 的图标就是这张图原样贴在格子里：不透明的像素占哪一块。"""
    rows = Gen.solidPixels(png)
    xs, ys = zip(*[(x, y) for y in range(16) for x in range(16) if rows[y][x]])
    return [value * side / 16 for value in (min(xs), min(ys), max(xs) + 1, max(ys) + 1)]


def testTheInventoryIconIsWhereJavaDrawsIt():
    bodies = _bodies()
    for name, (shape, png) in sorted(Gen.visuals().items()):
        for side in IconBox.SIDES:
            icon, java = IconBox.icon(bodies[shape], side), _java(png, side)
            assert IconBox.apart(icon, java) < IconBox.MARGIN + 1e-9, (name, side, icon, java)
            if side == 16 and min(java) > IconBox.MARGIN:
                assert IconBox.apart(icon, java) < 1e-9, (name, icon, java, "没碰到最左一列、最上一行的，原版背包里一个像素不差")


def testTheFrameIsTwoPointsThatDrawNothing():
    """撑外框的两个小方块没有大小，从哪边看都没有东西；写着一面 uv，不写引擎就不出顶点，白放。"""
    for body in _bodies().values():
        _icon, frame = body["bones"]
        assert [(cube["size"], len(cube["uv"])) for cube in frame["cubes"]] == [([0, 0, 0], 1)] * 2, frame
        assert IconBox.vertices(dict(body, bones=[frame]))[0] == []


def testTheArithmeticIsTheEngines():
    bodies = _bodies()
    for name, (shape, png) in sorted(Gen.visuals().items()):
        bare = dict(bodies[shape], bones=bodies[shape]["bones"][:1])
        left, top, right, bottom = IconBox.icon(bare, 16)
        assert (round((right - left) * 4), round((bottom - top) * 4)) == FITTED[name], (name, left, top, right, bottom)
        bare["item_display_transforms"] = {"gui": {"rotation": [0, 0, 0], "scale": [1, 1, 1], "fit_to_frame": False}}
        for side, shift in SHIFTED.items():
            off = [ours - java for ours, java in zip(IconBox.icon(bare, side), _java(png, side))]
            assert abs(off[0] - shift) < 0.3 and abs(off[0] - off[2]) < 1e-6 and max(abs(off[1]), abs(off[3])) < 1e-6, (name, side, off)


def testNobodyTurnsTheFittingOff():
    for folder, _folders, files in os.walk(os.path.join(Gen.RP, "models")):
        for name in files:
            with io.open(os.path.join(folder, name), encoding="utf-8") as handle:
                assert "fit_to_frame" not in handle.read(), (name, "写成 false 图标会横向偏，见 tools/gen_flat_items.py")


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
