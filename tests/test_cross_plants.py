# -*- coding: utf-8 -*-
# runner: both
"""十字形、井字形植物的面片和 JE 的模型一样大、一样高、图一样正。

JE 的十字（原版 block/cross、农夫乐事的 template_crop_cross、template_crop_with_rope）两片面绕 y 转 45°、带 rescale：14.4 像素的面片放大 √2 倍，
实际长 20.36 像素，投到地上是 0.8 到 15.2。以前本包写的是 16 像素，比 JE（和原版的花）窄两成。长在耕地上的那两种从 -1 起、到 15，原版 block/cross 从 0 到 16。
井字形的（原版 block/crop：洋葱、小麦、胡萝卜、马铃薯、甜菜根）四片 16 像素，本来就对。
JE 每片面两侧各贴一张、剔背面；这边 alpha 层不剔背面，一片只贴一面，所以核对的是：画得出来的每个面都和 JE 那一片的某一面四个角、UV 都一样，JE 的每一片都有一面。
两种蘑菇菌落用的是新格式的几何（geometry.wild_crop）：2026-12-19 实机才看出来还窄着（14.4 宽、15 高，贴图最下面那行没画），上一次只查了网易方块模型。
所以另有一条把资源包里转 45° 的薄片全扫一遍：新加的十字形不登记进 PLANES 就是红的。
"""
from __future__ import print_function

import json
import math
import os

import fdtest
from test_je_model_convert import engineFace, jeFace, matrix

JE = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src")
CENTRE = [8, 8, 8]


def _cross(low):
    """JE 的十字，底在 low。"""
    turn = {"origin": CENTRE, "axis": "y", "angle": 45, "rescale": True}
    return [{"from": [0.8, low, 8], "to": [15.2, low + 16, 8], "rotation": turn, "sides": ("north", "south")},
            {"from": [8, low, 0.8], "to": [8, low + 16, 15.2], "rotation": turn, "sides": ("west", "east")}]


CROP = [{"from": [x, -1, 0], "to": [x, 15, 16], "sides": ("west", "east")} for x in (4, 12)] + \
       [{"from": [0, -1, z], "to": [16, 15, z], "sides": ("north", "south")} for z in (4, 12)]
# 模型 -> (JE 的父模型, 面片)
PLANES = {"web_preset": ("farmersdelight:block/template_crop_cross", _cross(-1)), "crop_with_rope": ("farmersdelight:block/template_crop_with_rope", _cross(-1)),
          "cross": ("minecraft:block/cross", _cross(0)), "crop": ("minecraft:block/crop", CROP)}
PLANES.update(("wild_" + name, ("minecraft:block/cross", _cross(0))) for name in ("beetroots", "cabbages", "carrots", "onions", "potatoes", "tomatoes"))
PLANES["sandy_shrub"] = ("minecraft:block/cross", _cross(0))
COLONY = "geometry.wild_crop"           # 两种蘑菇菌落各档（长出来之前的单株蘑菇也是它，JE 那时是原版的蘑菇，同样是 block/cross）
PLANES[COLONY] = ("minecraft:block/cross", _cross(0))
# 转 45° 的薄片里不是 20.36 像素长的：瓜藤两片 JE 是 0 到 16 带 rescale（原版 block/stem_growth*、attached_stem），tests/test_stems_files 逐个模型比
STEMS, STEM_WIDTH = ("rich_soil_stem_growth", "rich_soil_attached_stem_"), 16 * math.sqrt(2)
# 用这几个共用模型的方块 -> JE 的模型名（JE 的父模型要是上面那个）
SHARED = {"web_preset": ["cabbages_stage%d" % n for n in range(8)] + ["budding_tomatoes_stage%d" % n for n in range(4)] + ["tomatoes_stage%d" % n for n in range(4)],
          "cross": ["rice_stage%d" % n for n in range(4)] + ["rice_supporting"] + ["rice_panicles_stage%d" % n for n in range(4)],
          "crop": ["onions_stage%d" % n for n in range(4)], "crop_with_rope": ["tomatoes_on_rope_stage%d" % n for n in range(4)]}
BLOCKS = {"web_preset": ("cabbages_stage", "budding_tomatoes_"), "cross": ("rice_stage", "rice_supporting", "rice_upper_crop_stage", "rich_soil_torchflower"),
          "crop": ("onions_stage", "rich_soil_beetroot", "rich_soil_carrots", "rich_soil_potatoes", "rich_soil_wheat"), "crop_with_rope": ("tomatoes_vine_stage",)}


def _read(*parts):
    with open(os.path.join(*parts), "rb") as handle:
        return json.loads(handle.read().decode("utf-8-sig"))


def _rescaled(plane):
    """JE FaceBakery 的 rescale：转之前把另外两根轴上离 origin 的距离放大 1 / cos(angle)。"""
    start, end = list(plane["from"]), list(plane["to"])
    if plane.get("rotation"):
        factor = 1 / math.cos(math.radians(plane["rotation"]["angle"]))
        for axis in (0, 2):
            start[axis], end[axis] = [CENTRE[axis] + (value - CENTRE[axis]) * factor for value in (start[axis], end[axis])]
    return start, end


def _jeFaces(planes):
    """[(第几片, 四个角)]：JE 每一片的两面。井字形的 JE 两面的图正好重合，十字的每面都从左到右贴一整张。"""
    found = []
    for index, plane in enumerate(planes):
        start, end = _rescaled(plane)
        for side in plane["sides"]:
            for uv in ([0, 0, 16, 16], [16, 0, 0, 16]) if planes is CROP else ([0, 0, 16, 16],):
                element = {"from": start, "to": end, "faces": {side: {"uv": uv}}}
                if plane.get("rotation"):
                    element["rotation"] = plane["rotation"]
                found.append((index, _corners(jeFace(element, side))))
    return found


def _corners(vertices):
    """四个角，按位置排好（坐标留两位小数：模型里写的是四位）。"""
    return sorted((tuple(round(value, 2) + 0.0 for value in point), tuple(uv)) for point, uv in vertices)


def _same(one, two):
    return all(abs(a - b) < 0.011 for (p, uv), (q, st) in zip(one, two) for a, b in zip(p + uv, q + st))


def _models():
    """{名字: 骨骼}：网易方块模型（去掉 arris:）和新格式的几何（geometry.…）。新格式的原点在方块底面中心，x、z 各挪 8 像素就是网易的写法，
    转动和侧面的 UV 两边一样（Strata 引擎研究 BLOCK_GEOMETRY_ENGINE §3.6、§11）。"""
    found = {}
    for folder in ("netease_block", "blocks"):
        root = os.path.join(fdtest.ROOT, "rp", "models", folder)
        for fileName in sorted(name for name in os.listdir(root) if name.endswith(".json")):
            document = _read(root, fileName)
            if "netease:block_geometry" in document:
                model = document["netease:block_geometry"]
                found[model["description"]["identifier"].split(":")[-1]] = model["bones"]
            for model in document.get("minecraft:geometry", ()):
                found[model["description"]["identifier"]] = [dict(_moved(bone), cubes=[_moved(cube) for cube in bone.get("cubes", ())]) for bone in model["bones"]]
    return found


def _moved(thing):
    return dict(thing, **dict((key, [thing[key][0] - 8, thing[key][1], thing[key][2] + 8]) for key in ("origin", "pivot") if key in thing))


def _drawn(bones):
    """[四个角]：引擎画得出来、有面积的面片（骨骼自己的转动也算上；绳子那样有厚度的不算）。"""
    found = []
    for bone in bones:
        for cube in bone["cubes"]:
            for side, face in cube["uv"].items():
                thin = {"east": 0, "west": 0, "north": 2, "south": 2}.get(side)
                if thin is None or cube["size"][thin] != 0 or 0 in face["uv_size"]:
                    continue
                turned = matrix(bone.get("rotation") or [0, 0, 0], bone.get("pivot") or [0, 0, 0])
                vertices = engineFace(dict(cube, rotation=cube.get("rotation") or [0, 0, 0], pivot=cube.get("pivot") or [0, 0, 0]), side)
                found.append(_corners([(turned(point), uv) for point, uv in vertices]))
    return found


def testEveryPlaneIsAsWideAndHighAsJavas():
    models = _models()
    for name, (_parent, planes) in sorted(PLANES.items()):
        drawn, theirs = _drawn(models[name]), _jeFaces(planes)
        assert len(drawn) == len(planes), (name, len(drawn), "一片只贴一面")
        hits = [[index for index, corners in theirs if _same(corners, mine)] for mine in drawn]
        assert all(hits), (name, "有面片和 JE 的哪一面都对不上", drawn)
        assert sorted(set(index for hit in hits for index in hit)) == list(range(len(planes))), (name, hits, "JE 的每一片都要有一面")


def testNoCrossIsLeftOut():
    """资源包里绕竖轴转 45° 的薄片全在上面那几张表里，长度都是 JE 的。"""
    found = {}
    for name, bones in _models().items():
        for bone in bones:
            for cube in bone.get("cubes", ()):
                turn = (bone.get("rotation") or [0, 0, 0])[1] + (cube.get("rotation") or [0, 0, 0])[1]
                if min(cube["size"][0], cube["size"][2]) < 0.1 and round(turn) % 90 == 45:
                    found.setdefault(name, set()).add(round(max(cube["size"][0], cube["size"][2]), 2))
    stems = set(name for name in found if name.startswith(STEMS))
    assert len(stems) == 12 and set(found) - stems == set(PLANES) - {"crop"} | {"wild_rice"}, (sorted(found), "新加的十字形登记进 PLANES")
    for name, lengths in sorted(found.items()):
        assert lengths == {round(STEM_WIDTH if name in stems else 14.4 * math.sqrt(2), 2)}, (name, lengths)


def testWildRiceIsTwoCrossesHigh():
    """野生稻是一个方块画两格高（JE 是上下两个方块各一个十字）：一样宽，高 32，图取 32 × 32 那张中间的 16 列。"""
    drawn = _drawn(_models()["wild_rice"])
    tall = [dict(plane, to=[plane["to"][0], 32, plane["to"][2]]) for plane in _cross(0)]
    theirs = [[(point, (uv[0] + 8, uv[1] * 2)) for point, uv in corners] for _index, corners in _jeFaces(tall)]
    assert len(drawn) == 2 and all(any(_same(corners, mine) for corners in theirs) for mine in drawn), drawn


def testTheBlocksUseTheRightShape():
    blocks = _read(fdtest.ROOT, "rp", "blocks.json")
    for model, prefixes in BLOCKS.items():
        used = sorted(name for name, entry in blocks.items() if isinstance(entry, dict) and entry.get("netease_model") == "arris:" + model)
        assert used and all(name.split(":")[1].startswith(prefixes) for name in used), (model, used)
        wanted = sorted(name for name, entry in blocks.items() if isinstance(entry, dict) and name.split(":")[1].startswith(prefixes))
        assert used == wanted, (model, set(used) ^ set(wanted))
    for color in ("brown", "red"):
        block = _read(fdtest.BP, "netease_blocks", color + "_mushroom_colony.json")["minecraft:block"]
        shapes = [look["components"].get("minecraft:geometry") for look in [block] + block["permutations"]]
        assert [shape for shape in shapes if shape] == [COLONY], (color, shapes, "八个 growth 都用这一份")


def testJavasParentsAreTheOnesWeCopied():
    folder = os.path.join(JE, "generated", "resources", "assets", "farmersdelight", "models", "block")
    if not os.path.isdir(folder):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    names = dict((je, model) for model, found in SHARED.items() for je in found)
    names.update((model, model) for model in PLANES if model.startswith("wild_") or model == "sandy_shrub")
    names.update(wild_rice_bottom="cross", wild_rice_top="cross")
    names.update(("%s_mushroom_colony_stage%d" % (color, n), COLONY) for color in ("brown", "red") for n in range(4))
    for je, model in sorted(names.items()):
        assert _read(folder, je + ".json")["parent"] == PLANES[model][0], (je, model)
    for template, low in (("template_crop_cross", -1), ("template_crop_with_rope", -1)):
        elements = _read(JE, "main", "resources", "assets", "farmersdelight", "models", "block", template + ".json")["elements"][-2:]
        for element, plane in zip(elements, _cross(low)):
            assert (element["from"], element["to"], element["rotation"]) == (plane["from"], plane["to"], plane["rotation"]), (template, element)
            assert all(element["faces"][side]["uv"] == [0, 0, 16, 16] for side in plane["sides"]), template


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
