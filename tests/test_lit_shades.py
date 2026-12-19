# -*- coding: utf-8 -*-
# runner: py3
"""会发光的网易方块模型照 JE 按面变暗：本包是还剩几份的闪亮沙拉，四个阶段（模型、明暗图由 tools/gen_salad_shades.py 写）

方块发光时引擎不走 use_ao 那一支，写着 true 也是六面一样亮（2026-12-19 第十九轮实机），所以 use_ao 关着、明暗乘进贴图：
- 本包每个发光的、用网易方块模型的方块都查：use_ao 关着，每个面指的那一格就是 JE 该多暗（朝上 1、朝下 0.5、侧面南北 0.8 / 东西 0.6 取中间的 0.7，
  斜的取最近的方向，正好 45 度取平均），没有厚度的只贴一面；新加的发光方块忘了做就红；
- 有 .refs 时逐面和 JE 的模型比：四个角的位置、UV（换回原图里的）都一样，该亮的（shade: false 的发光浆果）没变暗，模型和贴图是生成器现在写的；
- 明暗图逐像素是原图乘暗的四份。
"""
from __future__ import print_function

import os
import sys

import blockkit
import fdtest
import pngkit
from test_je_model_convert import canonical, engineFace, jeFace

sys.path.insert(0, os.path.join(fdtest.ROOT, "tools"))
import facekit  # noqa: E402
import gen_salad_shades as Tool  # noqa: E402

BERRY = [3, 1, 3]                       # 发光浆果的大小：JE 写了 shade: false，哪一面都不变暗
SKIP = "跳过：没有 JE 的源码（.refs/FarmersDelight，或者 FD_JE_ASSETS）"


def _glowing():
    """{方块: 它的网易模型}：本包发光的。"""
    looks, found = blockkit.resourceBlocks(), {}
    for name, (components, _description) in blockkit.blockDefinitions().items():
        light = (components.get("minecraft:block_light_emission") or {}).get("emission") or 0
        if light > 0 and looks[name].get("netease_model"):
            found[name] = blockkit.model(looks[name]["netease_model"])
    return found


def _cubes(geometry):
    return [cube for bone in geometry["bones"] for cube in bone["cubes"]]


def _rotation(cube):
    """立方体自己的转动换回 JE 元素的写法（网易的绕 x、y 取反）；没有转动是 None。"""
    turns = [{"axis": axis, "angle": sign * angle} for axis, sign, angle in zip("xyz", (-1, -1, 1), cube.get("rotation") or ()) if angle]
    assert len(turns) <= 1, cube
    return turns[0] if turns else None


def _unbaked(geometry, face):
    """这个面 (多亮, 换回原图里的)：指着明暗图的照那一格，UV 没出那一格。"""
    name = geometry["description"]["textures"][face["texture"]]
    if not name.endswith(Tool.SHADED):
        return 1.0, face
    edges = [(start, start + length) for start, length in zip(face["uv"], face["uv_size"])]
    column, row = (int(min(pair) >= 16) for pair in edges)
    assert all(16 * cell <= min(pair) and max(pair) <= 16 * cell + 16 for cell, pair in zip((column, row), edges)), ("出了自己那一格", face)
    return Tool.SHADES[column + 2 * row], dict(face, uv=[face["uv"][0] - 16 * column, face["uv"][1] - 16 * row])


def testEveryGlowingModelCarriesTheShading():
    glowing, seen = _glowing(), set()
    assert sorted(glowing) == ["arris:gleaming_salad_block_" + stage for stage in Tool.STAGES], sorted(glowing)
    for name, geometry in sorted(glowing.items()):
        description = geometry["description"]
        assert description["use_ao"] is False, (name, "发光的开着 use_ao 也不变暗")
        assert description["textures"][0] == "arris:gleaming_salad", (name, "打碎时的碎屑用头一张：JE 的 particle")
        assert [size["width"] for size in description["textures_descriptions"]] == [32 if key.endswith(Tool.SHADED) else 16 for key in description["textures"]], name
        for cube in _cubes(geometry):
            assert 0 not in cube["size"] or len(cube["uv"]) == 1, (name, cube["origin"], "没有厚度的两面都贴")
            for direction, face in cube["uv"].items():
                wanted = 1.0 if cube["size"] == BERRY else facekit.shade(direction, _rotation(cube))
                assert _unbaked(geometry, face)[0] == wanted, (name, cube["origin"], direction, wanted)
                seen.add(wanted)
    assert seen == {1.0, 0.85, 0.7, 0.5}, seen


def testEveryFaceIsWhereJavaPutsIt():
    if not os.path.isdir(os.path.join(Tool.JE, "models")):
        print(SKIP)
        return
    for stage in Tool.STAGES:
        geometry, elements = blockkit.model("arris:gleaming_salad_block_" + stage), Tool.elements(stage)["elements"]
        assert len(_cubes(geometry)) == len(elements), stage
        for element, cube in zip(elements, _cubes(geometry)):
            assert set(cube["uv"]) <= set(element["faces"]) and len(cube["uv"]) == (1 if 0 in cube["size"] else len(element["faces"])), (stage, element["name"])
            for direction, face in cube["uv"].items():
                light, plain = _unbaked(geometry, face)
                assert light == Tool.brightness(element, direction), (stage, element["name"], direction)
                assert canonical(engineFace(dict(cube, uv={direction: plain}), direction)) == canonical(jeFace(element, direction)), (stage, element["name"], direction)


def testTheSheetsAreTheShadedPictures():
    terrain, used = blockkit.terrainTextures(), set()
    for geometry in _glowing().values():
        used |= set(key for key in geometry["description"]["textures"] if key.endswith(Tool.SHADED))
    assert used == {"arris:gleaming_salad_bowl_shade", "arris:gleaming_salad_details_shade", "arris:tray_bottom_shade"}, used
    for key in sorted(used):
        sheet, plain = (pngkit.read(os.path.join(blockkit.RP, terrain[name] + ".png"))[2] for name in (key, key[:-len(Tool.SHADED)]))
        assert len(sheet) == 2 * len(plain) == 32 and len(sheet[0]) == 2 * len(plain[0]) == 32, key
        for index, light in enumerate(Tool.SHADES):
            cell = [row[16 * (index % 2):16 * (index % 2) + 16] for row in sheet[16 * (index // 2):16 * (index // 2) + 16]]
            for got, wanted in zip(sum(cell, []), sum(plain, [])):
                assert got == tuple(int(value * light + 0.5) for value in wanted[:3]) + wanted[3:] or got[3] == 0 == wanted[3], (key, light, got, wanted)


def testTheCommittedFilesAreTheGeneratedOnes():
    if not os.path.isdir(os.path.join(Tool.JE, "models")):
        print(SKIP)
        return
    assert Tool.main(["--check"]) == 0, "先跑 py -3 tools/gen_salad_shades.py"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
