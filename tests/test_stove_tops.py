# -*- coding: utf-8 -*-
# runner: py3
"""炉灶六个面的贴图逐像素对 JE：顶面的图转过半圈（tools/gen_stove_tops.py 写的 stove_top*_cw180）。

JE 的炉灶按 facing 转 y，模型是 orientable_with_bottom（每个面整格、不带 rotation）：顶面那张图的上沿朝炉口。引擎画带 netease:face_directional 的旧格式整格方块
（Strata 引擎研究 BLOCK_LEGACY_ENGINE §3.3 的翻转码、§10.3 的两张表；2026-12-19 在同一种写法的下界炉灶上实机量过四个朝向的顶面）：贴顶面时图的上沿朝背面，
四个朝向都差半圈；底面、四个侧面两边一样。这里不走生成器：四个朝向、每个面、每一帧，同一个点两边各取一个像素比。
"""
from __future__ import print_function

import os
import subprocess
import sys

import blockkit
import fdtest
import test_bale_look as Java

TOOL = os.path.join(fdtest.ROOT, "tools", "gen_stove_tops.py")
LIT, UNLIT = "arris:stove", "arris:stove_extinguish"
JE_LOOK = {LIT: {"north": "stove_front_on", "up": "stove_top_on"}, UNLIT: {"north": "stove_front", "up": "stove_top"}}      # 别的：side、bottom
JE_Y = {"north": 0, "east": 90, "south": 180, "west": 270}
FACES = ("down", "up", "north", "south", "west", "east")
# 引擎：朝 k 时世界的每一面贴写在哪一面的图（§10.3 的贴图面表），和顶、底的翻转码（侧面都是 0）
MAPPED = {"north": FACES, "south": ("down", "up", "south", "north", "east", "west"),
          "west": ("down", "up", "east", "west", "north", "south"), "east": ("down", "up", "west", "east", "south", "north")}
FLIP = {"north": {"up": 3, "down": 0}, "south": {"up": 0, "down": 3}, "west": {"up": 1, "down": 1}, "east": {"up": 2, "down": 2}}
# 满方块每个面按翻转码的 (s, t)，t 向下（§3.3 的表）
ENGINE_UV = {
    "down": (lambda x, y, z: (x, 1 - z), lambda x, y, z: (1 - z, 1 - x), lambda x, y, z: (z, x), lambda x, y, z: (1 - x, z)),
    "up": (lambda x, y, z: (x, z), lambda x, y, z: (z, 1 - x), lambda x, y, z: (1 - z, x), lambda x, y, z: (1 - x, 1 - z)),
    "north": (lambda x, y, z: (1 - x, 1 - y),), "south": (lambda x, y, z: (x, 1 - y),),
    "west": (lambda x, y, z: (z, 1 - y),), "east": (lambda x, y, z: (1 - z, 1 - y),)}


def _points(face):
    """这一面每个像素的中心（方块左下北角为原点，0..1）。"""
    axis = [index for index, value in enumerate(Java._NORMALS[face]) if value][0]
    for a in range(16):
        for b in range(16):
            rest = [(a + 0.5) / 16, (b + 0.5) / 16]
            rest.insert(axis, 1.0 if Java._NORMALS[face][axis] > 0 else 0.0)
            yield tuple(rest)


def _texel(image, frame, s, t):
    return image.getpixel((min(15, int(s * 16)), frame * 16 + min(15, int(t * 16))))


def _differences(up=None):
    """{(方块, 朝向, 面)}：哪些面有像素和 JE 不一样。up 给一个 {方块: 图}，顶面换成它（看没转的原图是不是真的对不上）。"""
    found = set()
    terrain, blocks = blockkit.terrainTextures(), blockkit.resourceBlocks()
    for block, look in JE_LOOK.items():
        ours = dict((face, Java._image(os.path.join(fdtest.ROOT, "rp", terrain[blocks[block]["textures"][face]] + ".png"))) for face in FACES)
        if up:
            ours["up"] = up[block]
        theirs = dict((face, Java._image(os.path.join(Java.JE_TEXTURES, look.get(face, "stove_bottom" if face == "down" else "stove_side") + ".png"))) for face in FACES)
        for facing, y in JE_Y.items():
            for face in FACES:
                source = MAPPED[facing][FACES.index(face)]
                engine = ENGINE_UV[face][FLIP[facing].get(face, 0)]
                modelFace = Java._FACE_OF[tuple(int(round(value)) for value in Java._toModel(Java._NORMALS[face], 0, y))]
                assert ours[source].size == theirs[modelFace].size, (block, facing, face)
                for frame in range(ours[source].height // 16):
                    for point in _points(face):
                        u, v = Java._jeUv(modelFace, Java._toModel(tuple(value - 0.5 for value in point), 0, y))
                        if _texel(ours[source], frame, *engine(*point)) != _texel(theirs[modelFace], frame, u / 16.0, v / 16.0):
                            found.add((block, facing, face))
                            break
    return found


def testEveryFaceLooksLikeJava():
    if not os.path.isdir(Java.JE_TEXTURES):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    assert not _differences(), sorted(_differences())
    raw = dict((block, Java._image(os.path.join(Java.JE_TEXTURES, look["up"] + ".png"))) for block, look in JE_LOOK.items())
    assert _differences(raw) == set((block, facing, "up") for block in JE_LOOK for facing in JE_Y), "没转的原图四个朝向的顶面都对不上"


def testTheBlockstateTurnsWithTheFacing():
    if not os.path.isdir(Java.JE_STATES):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    for key, variant in Java._readJson(os.path.join(Java.JE_STATES, "stove.json"))["variants"].items():
        values = dict(part.split("=") for part in key.split(","))
        look = JE_LOOK[LIT if values["lit"] == "true" else UNLIT]
        model = Java._readJson(os.path.join(Java.JE_MODELS, variant["model"].split("/")[-1] + ".json"))
        assert variant.get("y", 0) == JE_Y[values["facing"]] and "x" not in variant and not variant.get("uvlock"), key
        assert model["parent"] == "minecraft:block/orientable_with_bottom", key
        assert model["textures"] == dict((name, "farmersdelight:block/" + texture) for name, texture in
                                         (("front", look["north"]), ("top", look["up"]), ("side", "stove_side"), ("bottom", "stove_bottom"))), key


def testTheAnimationsKeepJavasPace():
    """会动的两张（火口、灶面）照 JE 的 .png.mcmeta：frametime 写 ticks_per_frame；interpolate 写 blend_frames——引擎缺省是往下一帧混的，不混要写 false。"""
    entries = dict((entry["atlas_tile"], entry) for entry in blockkit.readJson(os.path.join(blockkit.RP, "textures", "flipbook_textures.json")))
    pace = dict((name, (entry["ticks_per_frame"], entry.get("blend_frames", True))) for name, entry in entries.items())
    assert pace == {"arris:stove_top_on_cw180": (8, True), "arris:stove_front_on": (3, False)}, pace
    for name, found in pace.items():
        path = os.path.join(Java.JE_TEXTURES, name.split(":")[1].replace("_cw180", "") + ".png.mcmeta")
        if os.path.isfile(path):
            animation = Java._readJson(path)["animation"]
            assert "frames" not in animation and found == (animation["frametime"], animation["interpolate"]), (name, animation)


def testOnlyTheTurnedTopsShip():
    if os.path.isdir(Java.JE_TEXTURES):
        result = subprocess.run([sys.executable, TOOL, "--check"], capture_output=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        assert result.returncode == 0, result.stdout.decode("utf-8", "replace") + "\n先跑 py -3 tools/gen_stove_tops.py"
    terrain, blocks = blockkit.terrainTextures(), blockkit.resourceBlocks()
    tops = sorted(blocks[block]["textures"]["up"] for block in JE_LOOK)
    assert tops == ["arris:stove_top_cw180", "arris:stove_top_on_cw180"] and all(terrain[name] == "textures/blocks/" + name.split(":")[1] for name in tops), tops
    flipbook = [entry["atlas_tile"] for entry in blockkit.readJson(os.path.join(blockkit.RP, "textures", "flipbook_textures.json"))]
    assert "arris:stove_top_on_cw180" in flipbook and "arris:stove_top_on" not in flipbook, flipbook
    assert "arris:stove_top" not in terrain and "arris:stove_top_on" not in terrain, "没转的不登记、不进包"
    shipped = [name for name in os.listdir(os.path.join(blockkit.RP, "textures", "blocks")) if name.startswith("stove_top")]
    assert sorted(shipped) == ["stove_top_cw180.png", "stove_top_on_cw180.png"], shipped


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
