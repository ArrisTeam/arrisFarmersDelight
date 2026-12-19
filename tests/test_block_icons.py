# -*- coding: utf-8 -*-
# runner: py3
"""写了 minecraft:item_visual 的方块：背包里的图标和 JE 物品模型画出来的一样。

新格式的方块物品缺省画方块的缺省状态。item_visual 另给物品一份几何和材质，图标、手里、掉在地上、展示框都画它；每个场合怎么摆写在几何（1.21.0 起）的
item_display_transforms 里，没写的场合用引擎的缺省值（Strata 引擎研究 ITEM_RENDER_ENGINE §6.4、BLOCK_GEOMETRY_ENGINE §9）。图标里一槽的矩阵是
平移 · Rx · Ry · Rz · 缩放，屏幕 x 往右、y 往上、看的人在 +z（世界的南），和 JE 的 ItemTransform 一样（2026-12-19 实机：缺省 (30, 45, 0) 的图标左面是西、右面是南，
亮度正好是 0.73、0.5）。
- 11 种橱柜：JE 的物品模型是 block/orientable，display.gui 在 block/block 里：柜门露在右边。只改 gui，别的场合和不写 item_visual 时一样
  （几何的 UV 同 full_block、材质是缺省状态那一份、item_display_transforms 里只有 gui）。
- 两种蘑菇菌落：JE 的物品模型是一张平图（item/generated，stage3 那张满的一丛）；不写时画的是缺省状态，一颗小蘑菇。几何是这张图挤成 1 像素厚的（tests/test_flat_items.py），
  正对着、占满一格。材质要关掉按面变暗：引擎画图标时南北面只有 0.5 亮（BLOCK_GEOMETRY_ENGINE §7.2；玉米乐事的玉米片 2026-12-19 实机就是暗了一半）。
"""
from __future__ import print_function

import io
import json
import math
import os
import zipfile

import blockkit
import fdtest
from test_bale_look import CLIENT_JAR
from test_je_model_convert import jeFace, rotate

CABINETS = ["arris:%s_cabinet" % wood for wood in blockkit.CABINET_WOODS]
COLONIES = ["arris:%s_mushroom_colony" % color for color in ("brown", "red")]
FACES = {"down": (0, -1, 0), "up": (0, 1, 0), "north": (0, 0, -1), "south": (0, 0, 1), "west": (-1, 0, 0), "east": (1, 0, 0)}
# 新格式几何每个面四个顶点取哪一头（x, y, z；0 小 1 大；文件的 +x 朝世界西），次序配 UV 的四个角 (u, v)、(u, v+h)、(u+w, v+h)、(u+w, v)（BLOCK_GEOMETRY_ENGINE §3.6）
CORNERS = {"down": ((0, 0, 0), (0, 0, 1), (1, 0, 1), (1, 0, 0)), "up": ((0, 1, 1), (0, 1, 0), (1, 1, 0), (1, 1, 1)),
           "north": ((0, 1, 0), (0, 0, 0), (1, 0, 0), (1, 1, 0)), "south": ((1, 1, 1), (1, 0, 1), (0, 0, 1), (0, 1, 1)),
           "west": ((1, 1, 0), (1, 0, 0), (1, 0, 1), (1, 1, 1)), "east": ((0, 1, 1), (0, 0, 1), (0, 0, 0), (0, 1, 0))}
# 引擎画 minecraft:geometry.full_block 时每个面贴图的右、上朝哪（底面和 JE 差半圈；榻榻米、稻草捆实机核过）
FULL_BLOCK = {"up": ("east", "north"), "down": ("west", "north"), "north": ("west", "up"), "south": ("east", "up"), "west": ("south", "up"), "east": ("north", "up")}
ORIENTABLE = {"up": "top", "down": "top", "north": "front", "east": "side", "south": "side", "west": "side"}      # JE block/orientable，面都不转（test_cabinet_look 对着 jar 核）
JE_GUI = {"rotation": [30, 225, 0], "translation": [0, 0, 0], "scale": [0.625, 0.625, 0.625]}                    # JE block/block 的 display.gui


def _visuals():
    """{方块: (item_visual, 方块的 components)}：行为包里写了 item_visual 的。"""
    return dict((name, (parts["minecraft:item_visual"], parts)) for name, (parts, _description) in blockkit.blockDefinitions().items() if "minecraft:item_visual" in parts)


def _geometry(identifier):
    root, found = os.path.join(fdtest.ROOT, "rp", "models", "blocks"), []
    for name in sorted(os.listdir(root)):
        document = blockkit.readJson(os.path.join(root, name))
        found += [(document["format_version"], body) for body in document["minecraft:geometry"] if body["description"]["identifier"] == identifier]
    assert len(found) == 1, (identifier, len(found))
    return found[0]


def _cubes(identifier):
    """图标几何里的立方体，每个是 {面: [(JE 方块坐标里的位置, UV)]}。撑图标外框的零尺寸小方块画不出东西，不算（tests/test_flat_items.py）。"""
    _version, body = _geometry(identifier)
    cubes = [cube for bone in body["bones"] for cube in bone["cubes"] if any(cube["size"])]
    assert not any("rotation" in part for part in body["bones"] + cubes)
    return [_faces(cube) for cube in cubes]


def _faces(cube):
    found = {}
    for face, spec in cube["uv"].items():
        (u, v), (w, h) = spec["uv"], spec["uv_size"]
        points = [[cube["origin"][axis] + cube["size"][axis] * pick for axis, pick in enumerate(picks)] for picks in CORNERS[face]]
        found[face] = list(zip([(8 - x, y, z + 8) for x, y, z in points], [(u, v), (u, v + h), (u + w, v + h), (u + w, v)]))
    return found


def _turned(vector, rotation):
    x, y, z = rotation
    return rotate(rotate(rotate(vector, "z", z), "y", y), "x", x)


def _seen(faces, gui):
    """照 gui 摆好以后正对着看得见的面：{面: 四个角 [(屏幕 x, 屏幕 y, u, v)]}，像素，格子中心是原点。"""
    found = {}
    for face, corners in faces.items():
        if _turned(FACES[face], gui["rotation"])[2] < 1e-6:
            continue
        placed = []
        for point, uv in corners:
            x, y, _z = _turned([(value - 8) * scale for value, scale in zip(point, gui["scale"])], gui["rotation"])
            dx, dy, _dz = gui.get("translation", (0, 0, 0))
            placed.append((round(x + dx, 3) + 0.0, round(y + dy, 3) + 0.0) + tuple(uv))
        found[face] = sorted(placed)
    return found


def testOnlyTheseBlocksHaveTheirOwnIcon():
    assert sorted(_visuals()) == sorted(CABINETS + COLONIES), sorted(_visuals())


def testCabinetIconsShowTheDoorLikeJavas():
    java = _seen(dict((face, jeFace({"from": [0, 0, 0], "to": [16, 16, 16], "faces": {face: {"uv": [0, 0, 16, 16]}}}, face)) for face in FACES), JE_GUI)
    assert set(java) == {"up", "north", "east"}, sorted(java)
    assert all(corner[0] >= 0 for corner in java["north"]) and all(corner[0] <= 0 for corner in java["east"]), "JE：柜门在右边，左边是侧面"
    terrain, visuals = blockkit.terrainTextures(), _visuals()
    for name in CABINETS:
        visual, _parts = visuals[name]
        version, body = _geometry(visual["geometry"])
        assert version == "1.21.0", "item_display_transforms 从 1.21.0 起才认"
        (cube,) = _cubes(visual["geometry"])
        ours = _seen(cube, body["item_display_transforms"]["gui"])
        assert ours == java, (name, ours, java)
        for face in java:
            path = terrain[visual["material_instances"][face]["texture"]]
            assert path == "textures/blocks/%s_%s" % (name.split(":")[1], ORIENTABLE[face]), (name, face, path)


def testInTheHandAndOnTheGroundCabinetsLookAsBefore():
    """item_visual 也管手里、掉在地上、展示框：几何和材质跟方块的缺省状态一样，摆法一个都不写，引擎就用原来那几个缺省值。"""
    for name in CABINETS:
        visual, parts = _visuals()[name]
        assert parts["minecraft:geometry"] == "minecraft:geometry.full_block" and "minecraft:transformation" not in parts, name
        assert visual["material_instances"] == parts["minecraft:material_instances"], name
    _version, body = _geometry(visual["geometry"])
    assert list(body["item_display_transforms"]) == ["gui"]
    (cube,) = _cubes(visual["geometry"])
    for face, corners in cube.items():
        right, up = [FACES[side] for side in FULL_BLOCK[face]]
        for point, (u, v) in corners:
            along = [sum((value - 8) * part for value, part in zip(point, side)) for side in (right, up)]
            assert (u, v) == (8 + along[0], 8 - along[1]), (face, point, (u, v), "和 full_block 贴得不一样")


def testColonyIconsAreJavasFlatPictures():
    assets = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src")
    terrain = blockkit.terrainTextures()
    for name in COLONIES:
        visual, _parts = _visuals()[name]
        version, body = _geometry(visual["geometry"])
        assert version == "1.21.0", "item_display_transforms 从 1.21.0 起才认"
        seen = [_seen(cube, body["item_display_transforms"]["gui"]) for cube in _cubes(visual["geometry"])]
        assert set(face for faces in seen for face in faces) == {"south"}, (name, "正对着：看得见的只有正面")
        for faces in seen:
            assert all((x + 8, 8 - y) == (u, v) for x, y, u, v in faces.get("south", ())), (name, faces, "占满一格：屏幕上第几个像素就是图里第几个像素")
        (instance,) = visual["material_instances"].values()
        assert instance["render_method"] == "alpha_test" and instance["face_dimming"] is False and instance["ambient_occlusion"] is False, (name, "不按面变暗")
        short, path = name.split(":")[1], terrain[instance["texture"]]
        assert path == "textures/blocks/%s_stage3" % short, path
        if not os.path.isdir(assets):
            print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
            return
        item = blockkit.readJson(os.path.join(assets, "generated", "resources", "assets", "farmersdelight", "models", "item", short + ".json"))
        assert item["parent"] == "minecraft:item/generated" and item["textures"]["layer0"] == "farmersdelight:block/%s_stage3" % short, item
        with io.open(os.path.join(assets, "main", "resources", "assets", "farmersdelight", "textures", "block", short + "_stage3.png"), "rb") as java:
            with io.open(os.path.join(fdtest.ROOT, "rp", path + ".png"), "rb") as ours:
                assert java.read() == ours.read(), short


def testJavasDisplayIsCopiedRight():
    if not os.path.isfile(CLIENT_JAR):
        print("跳过：没有 JE 的客户端 jar（%s）" % CLIENT_JAR)
        return
    with zipfile.ZipFile(CLIENT_JAR) as jar:
        name = "block/orientable"
        while True:
            model = json.loads(jar.read("assets/minecraft/models/%s.json" % name).decode("utf-8"))
            if "gui" in model.get("display", {}):
                break
            name = model["parent"].split(":")[-1]
    assert (name, model["display"]["gui"]) == ("block/block", JE_GUI)
    folder = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "generated", "resources", "assets", "farmersdelight", "models")
    if not os.path.isdir(folder):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    for cabinet in (name.split(":")[1] for name in CABINETS):
        with io.open(os.path.join(folder, "item", cabinet + ".json"), encoding="utf-8") as handle:
            item = json.load(handle)
        with io.open(os.path.join(folder, "block", cabinet + ".json"), encoding="utf-8") as handle:
            block = json.load(handle)
        assert item == {"parent": "farmersdelight:block/" + cabinet} and block["parent"] == "minecraft:block/orientable" and "display" not in block, cabinet


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
