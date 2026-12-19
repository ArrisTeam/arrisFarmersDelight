# -*- coding: utf-8 -*-
# runner: both
"""绳子、爬绳番茄藤中间那根绳子按面变暗，逐面、逐像素和 JE 比（贴图由 tools/gen_rope_shades.py 写）。

JE 画方块按面变暗：朝上 1、朝下 0.5、南北 0.8、东西 0.6（模型写 shade: false 的不变暗）；绳子的几个模型、template_crop_with_rope 中间那根都没写，藤的十字写了。
这边两个网易模型关着 use_ao，六面一样亮，明暗乘在 <名>_shade.png 里：2 x 2 拼四份，模型的面取自己那一格。
番茄藤四个阶段共用一个模型、贴图名单写在 blocks.json 的 model_textures 里，这样写引擎会清掉模型的尺寸表，UV 一律按 16 x 16 算，
所以那张 32 x 32 的图在模型里也按 16 x 16 写（一格 8 x 8）；绳子的名单写在模型里，按 32 x 32 写。
"""
from __future__ import print_function

import json
import os

import blockkit
import fdtest
import pngkit
from test_je_model_convert import engineFace, jeFace, matrix, rotate

TEXTURES = os.path.join(fdtest.ROOT, "rp", "textures", "blocks")
JE = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "resources", "assets", "farmersdelight")
SHADES = {"up": 1.0, "down": 0.5, "north": 0.8, "south": 0.8, "west": 0.6, "east": 0.6}
TURN = {"north": "east", "east": "south", "south": "west", "west": "north", "up": "up", "down": "down"}
# 连着哪一面（query.is_connect 的号）-> JE 的模型和 blockstate 的 y
PARTS = {None: ("rope_post", 0), 1: ("rope_bell_tie", 0), 2: ("rope_side", 0), 5: ("rope_side", 90), 3: ("rope_side_alt", 0), 4: ("rope_side_alt", 90)}
SKIP = "跳过：没有 JE 的源码（.refs/FarmersDelight）"


def _java(model, turn=0):
    """[(四个角, 明暗, 贴图名, UV 的范围)]：JE 这个模型按 blockstate 的 y 转过以后的每个面；不变暗的元素（shade: false）不要。"""
    with open(os.path.join(JE, "models", "block", model + ".json"), "rb") as handle:
        data, found = json.loads(handle.read().decode("utf-8")), []
    for element in data["elements"]:
        if element.get("shade") is False:
            continue
        for side, face in element["faces"].items():
            vertices = [(tuple(value + 8 for value in rotate([value - 8 for value in point], "y", -turn)), uv) for point, uv in jeFace(dict(element, rotation=None), side)]
            for _step in range(turn // 90):
                side = TURN[side]
            found.append((_corners(vertices), SHADES[side], face["texture"][1:], data["textures"]))
    return found


def _corners(vertices):
    return sorted((tuple(round(value, 3) + 0.0 for value in point), tuple(uv)) for point, uv in vertices)


def _ours(bone, cubes, cell):
    """[(四个角, 第几格)]：引擎画得出来的面，UV 换回一格 16 x 16 里的。cell：模型里一格写多大。"""
    turned, found = matrix(bone.get("rotation") or [0, 0, 0], bone.get("pivot") or [0, 0, 0]), []
    for cube in cubes:
        for side, face in cube["uv"].items():
            if 0 in face["uv_size"]:
                assert face["uv_size"] == [0, 0], (bone["name"], side, "两个都写 0 才不出面")
                continue
            assert face["texture"] == 1, (bone["name"], side, "面取明暗图")
            vertices = engineFace(dict(cube, rotation=cube.get("rotation") or [0, 0, 0], pivot=cube.get("pivot") or [0, 0, 0]), side)
            middle = [sum(uv[axis] for _point, uv in vertices) / 4.0 for axis in (0, 1)]
            column, row = int(middle[0] // cell), int(middle[1] // cell)
            back = [((uv[0] - column * cell) * 16.0 / cell, (uv[1] - row * cell) * 16.0 / cell) for _point, uv in vertices]
            assert all(0 <= value <= 16 for uv in back for value in uv), (bone["name"], side, "没出自己那一格")
            found.append((_corners([(turned(point), uv) for (point, _uv), uv in zip(vertices, back)]), column + 2 * row))
    return found


def _near(one, two, slack):
    return all(abs(a - b) <= slack for (point, _uv), (other, _st) in zip(one, two) for a, b in zip(point, other)) and [uv for _p, uv in one] == [uv for _p, uv in two]


def _matched(ours, theirs, sheet, slack=0.001, both=False):
    """每个面：位置、UV 和 JE 的某一面一样，取的那一格逐像素是 JE 的图乘 JE 的明暗。返回对上了 JE 的哪几面。"""
    cells, hit = pngkit.read(os.path.join(TEXTURES, sheet + ".png"))[2], set()
    for corners, cell in ours:
        mine = [index for index, (other, _shade, _key, _names) in enumerate(theirs) if _near(corners, other, slack)]
        assert len(mine) == 1, (sheet, corners, mine)
        _other, shade, key, names = theirs[mine[0]]
        name = names.get(key, {"rope_side": "farmersdelight:block/tomatoes_coiled_rope", "rope_top": "farmersdelight:block/rope_top"}.get(key))
        picture = pngkit.read(os.path.join(JE, "textures", "block", name.split("/")[1] + ".png"))[2]
        for y in range(16):
            for x in range(16):
                r, g, b, alpha = picture[y][x]
                wanted = (int(r * shade + 0.5), int(g * shade + 0.5), int(b * shade + 0.5), alpha)
                got = cells[y + 16 * (cell // 2)][x + 16 * (cell % 2)]
                assert got == wanted or alpha == 0 == got[3], (sheet, cell, x, y, got, wanted)
        hit.add(mine[0])
    return hit


def testEveryFaceOfTheRopeIsAsDarkAsJavas():
    if not os.path.isdir(JE):
        print(SKIP)
        return
    seen = set()
    for bone in blockkit.model("arris:rope")["bones"]:
        connect = int(bone["enable"].split("(")[1].rstrip(")")) if bone.get("enable") else None
        theirs = _java(*PARTS[connect])
        # 系在钟上那一段收进 1/16 像素（藏得进上面那一节绳子），别的位置和 JE 一样
        hit = _matched(_ours(bone, bone["cubes"], 16), theirs, "rope_shade", 0.07 if connect == 1 else 0.001)
        if connect in (None, 1):
            assert len(hit) == 6, (bone["name"], "六个面都在")
        else:
            assert len(hit) == 1 and len(set(shade for _c, shade, _k, _n in theirs)) == 1, (bone["name"], "一条臂一片，JE 两面一样暗")
        seen.add(connect)
    assert seen == set(PARTS)


def testTheVinesRopeIsAsDarkAsJavas():
    if not os.path.isdir(JE):
        print(SKIP)
        return
    [bone] = blockkit.model("arris:crop_with_rope")["bones"]
    post = [cube for cube in bone["cubes"] if 0 not in cube["size"]]
    assert len(_matched(_ours(bone, post, 8), _java("template_crop_with_rope"), "tomatoes_coiled_rope_shade")) == 6
    planes = [face for cube in bone["cubes"] if 0 in cube["size"] for face in cube["uv"].values() if any(face["uv_size"])]
    assert len(planes) == 2 and all(face["texture"] == 0 for face in planes), "藤的两片不变暗，用原图"


def testTheTextureListsFitTheSizes():
    rope, vine = blockkit.model("arris:rope")["description"], blockkit.model("arris:crop_with_rope")["description"]
    assert rope["textures"] == ["arris:rope", "arris:rope_shade"] and [size["width"] for size in rope["textures_descriptions"]] == [16, 32]
    assert [size["width"] for size in vine["textures_descriptions"]] == [16, 16], "引擎会清掉，按 16 算：写成别的就是两套"
    assert rope["use_ao"] is False and vine["use_ao"] is False, "开着就再暗一次"
    with open(os.path.join(fdtest.ROOT, "rp", "blocks.json"), "rb") as handle:
        blocks = json.loads(handle.read().decode("utf-8-sig"))
    for stage in range(4):
        entry = blocks["arris:tomatoes_vine_stage%d" % stage]
        assert entry["model_textures"] == ["arris:tomatoes_vine_stage%d" % stage, "arris:tomatoes_coiled_rope_shade"] and "model_item_texture" in entry, stage
        assert "model_textures_descriptions" not in entry, stage


def testTheUnshadedRopeIsJavas():
    if not os.path.isdir(JE):
        print(SKIP)
        return
    assert pngkit.read(os.path.join(TEXTURES, "rope.png"))[2] == pngkit.read(os.path.join(JE, "textures", "block", "rope.png"))[2]


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
