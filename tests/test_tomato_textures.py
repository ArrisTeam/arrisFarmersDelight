# -*- coding: utf-8 -*-
# runner: both
"""番茄这几族方块用的贴图和 JE 的原图逐像素一样（对照表 L-003）。

JE 的 blockstates（budding_tomatoes.json、tomatoes.json、tomatoes_on_rope 的模型）：番茄苗年龄 0-3 用 budding_tomatoes_stage0..3，
地上那株番茄藤 0-3 用 tomatoes_stage0..3（ropelogged = false；绑在旧绳子上的 true 才用 tomatoes_old_stage*），绳上的番茄藤用 tomatoes_on_rope_stage0..3。
这边：番茄苗那一族（CropGrowth 的 arris:budding_tomatoes_stage，年龄轴接上地上的番茄藤）每一级方块在 rp/blocks.json 的 model_textures
→ terrain_texture.json → png；绳上的番茄藤（arris:tomatoes_vine_stage0..3）的网易模型把绳子画在贴图正中两列（x 7、8），别的像素是 JE 的 tomatoes_on_rope_stage*。
2026-12-10 之前地上那株 0 龄（budding_tomatoes_stage3）用的是 tomatoes_on_rope_stage0 那张（和 tomatoes_old_stage0 一个轮廓），复核时逐像素比出来的。
没有 .refs（别人的机器、CI）跳过。
"""
from __future__ import print_function

import io
import json
import os

import fdtest
import pngkit

CropGrowth = fdtest.load("Shared.Rules.CropGrowth")
RP = os.path.join(fdtest.ROOT, "rp")
JE = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "resources", "assets", "farmersdelight", "textures", "block")
BUDDING = "arris:budding_tomatoes_stage"
VINE = "arris:tomatoes_vine_stage"
ROPE_COLUMNS = (7, 8)


def _json(path):
    with io.open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def _texturePath(blockName):
    """方块 → 它的网易模型贴图（blocks.json 的 model_textures 第一张）→ terrain_texture.json 的文件（不带扩展名）。"""
    key = _json(os.path.join(RP, "blocks.json"))[blockName]["model_textures"][0]
    textures = _json(os.path.join(RP, "textures", "terrain_texture.json"))["texture_data"][key]["textures"]
    return os.path.join(RP, (textures[0] if isinstance(textures, list) else textures) + ".png")


def _pixels(path):
    return pngkit.read(path)[2]


def _javaOfBudding(stage):
    """番茄苗那一族第 stage 级对 JE 的哪张图：年龄轴 = 苗 0-3 接地上的番茄藤 0-3，每一级是 JE 的哪个年龄看 CropGrowth.ageRange。"""
    low, _high = CropGrowth.ageRange(BUDDING, stage)
    return "budding_tomatoes_stage%d" % low if low < 4 else "tomatoes_stage%d" % (low - 4)


def testEveryBuddingAndGroundTomatoStageIsJavasPicture():
    if not os.path.isdir(JE):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    for stage in range(CropGrowth.lastStage(BUDDING) + 1):
        name = CropGrowth.stageName(BUDDING, stage)
        java = _javaOfBudding(stage)
        assert _pixels(_texturePath(name)) == _pixels(os.path.join(JE, java + ".png")), (name, java)


def testTheGroundTomatoAtAgeZeroIsNotTheOldRopeLoggedPicture():
    """L-003：地上那株 0 龄是 tomatoes_stage0，不是绑在旧绳子上的 tomatoes_old_stage0（也不是绳上的 tomatoes_on_rope_stage0）。"""
    if not os.path.isdir(JE):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    ours = _pixels(_texturePath(CropGrowth.stageName(BUDDING, CropGrowth.stageOfAge(BUDDING, 4))))
    for wrong in ("tomatoes_old_stage0", "tomatoes_on_rope_stage0"):
        assert ours != _pixels(os.path.join(JE, wrong + ".png")), wrong


def testTheRopeTomatoesAreJavasPictureWithTheRopeDrawnInTheMiddle():
    if not os.path.isdir(JE):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    for stage in range(CropGrowth.lastStage(VINE) + 1):
        ours = _pixels(_texturePath(CropGrowth.stageName(VINE, stage)))
        java = _pixels(os.path.join(JE, "tomatoes_on_rope_stage%d.png" % stage))
        for y in range(16):
            for x in range(16):
                if x not in ROPE_COLUMNS:
                    assert ours[y][x] == java[y][x], (stage, x, y)


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
