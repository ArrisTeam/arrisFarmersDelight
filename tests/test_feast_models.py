# -*- coding: utf-8 -*-
# runner: py3
"""五种盛宴（酿南瓜、寿司拼盘、蜜汁火腿、烤鸡、牧羊人派）各阶段的网易方块模型照 JE 1.3.4（2026-12-31 换成 JE 1.3.4 的贴图时跟着改的）

- 全由 tools/gen_feast_models.py 从 JE 的方块模型转过来（JE 1.3 重画了这几样，贴图的排布和形状都换了）：有 .refs 时生成器 --check 要通过；
  没有时只查文件本身——标识、背包里的平面图只写在满的那份、贴图都登记了也有文件、没有厚度的面片只贴一面、头一张贴图（打碎时的碎屑用它）
  是 JE 写的 particle；
- 牧羊人派的侧面、切面：JE 1.3.4 的图画在第 9..15 行（旧图在第 10..16 行），贴这两张图的面从第 9 行起（满份派身 6 像素高，吃过以后派身
  往下沉进托盘的凹槽、7 像素高）。
"""
from __future__ import print_function

import os
import sys

import blockkit
import fdtest
import pngkit

sys.path.insert(0, os.path.join(fdtest.ROOT, "tools"))
import gen_feast_models as Tool  # noqa: E402

SKIP = "跳过：没有 JE 的源码（.refs/FarmersDelight，或者 FD_JE_ASSETS）"
# JE 模型里写的 particle：(还有份数的那几级, 空盘)
PARTICLES = {"stuffed_pumpkin": ("arris:stuffed_pumpkin_bottom", None), "rice_roll_medley": ("arris:platter", "arris:platter"),
             "honey_glazed_ham": ("arris:honey_glazed_ham", "arris:honey_glazed_ham_leftovers"),
             "roast_chicken": ("arris:roast_chicken", "arris:roast_chicken_leftovers"),
             "shepherds_pie": ("arris:shepherds_pie_top", "arris:shepherds_pie_leftovers")}
FEASTS = {"stuffed_pumpkin": 4, "rice_roll_medley": 9, "honey_glazed_ham": 5, "roast_chicken": 5, "shepherds_pie": 5}     # 几个方块（各级加空盘）
PIE = ("arris:shepherds_pie_side", "arris:shepherds_pie_inner")
FLAT_PAIRS = (("east", "west"), ("up", "down"), ("north", "south"))


def _java():
    return os.path.isdir(os.path.join(Tool.JE, "models", "block"))


def _cubes(geometry):
    return [cube for bone in geometry["bones"] for cube in bone.get("cubes", [])]


def testTheGeneratedModelsAreCurrent():
    if not _java():
        print(SKIP)
        return
    assert Tool.main(["--check"]) == 0, "先跑 py -3 tools/gen_feast_models.py"


def testEveryStageOfBothFeastsComesFromTheGenerator():
    looks = blockkit.resourceBlocks()
    made = set("arris:" + ours for ours, _theirs, _icon in Tool.MODELS)
    stages = set(name for name in looks if name.startswith(tuple("arris:%s_block_" % feast for feast in FEASTS)))
    assert stages == made and len(made) == sum(FEASTS.values()), sorted(stages ^ made)
    for name in sorted(made):
        assert looks[name].get("netease_model") == name, name


def testTheGeneratedModelsAreComplete():
    terrain = blockkit.terrainTextures()
    for ours, _theirs, icon in Tool.MODELS:
        geometry = blockkit.model("arris:" + ours)
        description = geometry["description"]
        assert description.get("item_texture") == icon, (ours, "背包里的平面图只写在满的那份")
        stages, leftover = PARTICLES[ours.split("_block_")[0]]
        wanted = leftover if ours.endswith("_leftover") else stages
        assert description["textures"][0] == wanted, (ours, "打碎时的碎屑用头一张：JE 写的 particle")
        assert description["textures_descriptions"] == [{"width": 16, "length": 16}] * len(description["textures"]), ours
        for key in description["textures"] + ([icon] if icon else []):
            assert key in terrain and blockkit.textureFileExists(terrain[key]), (ours, key)
            width, height, _rows = pngkit.read(os.path.join(blockkit.RP, terrain[key] + ".png"))
            assert (width, height) == (16, 16), (ours, key, width, height)
        for cube in _cubes(geometry):
            for axis, pair in enumerate(FLAT_PAIRS):
                if cube["size"][axis] == 0:
                    assert not all(direction in cube["uv"] for direction in pair), (ours, cube["origin"], "没有厚度的面片只贴一面")


def _rows(key):
    """贴图里有不透明像素的行（从上往下数）。"""
    _width, _height, rows = pngkit.read(os.path.join(blockkit.RP, blockkit.terrainTextures()[key] + ".png"))
    return sorted(y for y, row in enumerate(rows) if any(pixel[3] for pixel in row))


def testTheShepherdsPieSidesUseTheRowsJavaPaints():
    for key in PIE:
        assert _rows(key) == list(range(9, 16)), (key, "JE 1.3.4 的图画在第 9..15 行")
    for stage in ("stage0", "stage1", "stage2", "stage3"):
        geometry = blockkit.model("arris:shepherds_pie_block_" + stage)
        names, seen = geometry["description"]["textures"], 0
        for cube in _cubes(geometry):
            for direction, face in sorted(cube["uv"].items()):
                if names[face["texture"]] in PIE:
                    top, height = face["uv"][1], face["uv_size"][1]
                    assert min(top, top + height) == 9 and abs(height) == cube["size"][1] and abs(height) in (6, 7), (stage, cube["origin"], direction, face)
                    seen += 1
        assert seen >= 4, stage
    if not _java():
        print(SKIP)
        return
    pie = [element for element in Tool.java("shepherds_pie_block_stage0")["elements"]
           if element["faces"].get("north", {}).get("texture") == "#pie_side"]
    assert len(pie) == 1 and pie[0]["from"][1] == 2 and pie[0]["faces"]["north"]["uv"] == [2, 9, 14, 15], "JE 满份的派身"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
