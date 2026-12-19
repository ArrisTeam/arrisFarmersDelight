# -*- coding: utf-8 -*-
# runner: py3
"""绳子的方块 JSON 和模型对照 JE（FD 1.3.4 RopeBlock）：横向连什么（对照表 A-206）、系在钟上的样子（A-207）。

JE RopeBlock 继承原版 IronBarsBlock：点侧面放下的那一刻连实心的面（树叶、南瓜这些例外除外）、铁栏杆一类、墙
（getStateWithConnections：tieToAnythingValid）；点顶面 / 底面放下、之后邻居一变（updateShape）就只认 tieToRopeAndWalls——
`instanceof IronBarsBlock`（原版的铁栏杆、玻璃板、16 种染色玻璃板，和绳子自己）或者在 #minecraft:walls 里。
这边连不连靠 netease:connection（按方块名列名单，引擎每次画、每次算选取框时看邻居在不在名单里）和模型 / 选取框里的 query.is_connect：
名单里是绳子、原版的铁栏杆、玻璃板、染色玻璃板、墙（墙的名字和绳栅栏门的"在墙里"那张名单是同一张），另有钟（为了上面那一段系在钟上的样子，
见 testTheBellTieShowsWhenTheBlockAboveConnects；代价是旁边挨着钟时也往钟那边伸臂，JE 不伸）。"连实心的面"名单表达不了
（只在点侧面放下的那一刻连、邻居一变就断，按方块名常连会把从天花板挂下来、贴着墙的每一节绳子都连到墙上），没做，记在 docs/ARCHITECTURE.md「和 JE 的出入」。
原版的玻璃板、铁栏杆、墙自己连不连过来是引擎的事（JE 里它们连绳子，因为绳子是 IronBarsBlock），这边改不了。
"""
from __future__ import print_function

import io
import json
import os

import blockkit
import fdtest

ROPE = "arris:rope"
GATE = "arris:rope_fence_gate"
BELL = "minecraft:bell"
COLORS = ("white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray", "light_gray", "cyan", "purple", "blue", "brown",
          "green", "red", "black")
# JE 1.20.1 里继承 IronBarsBlock 的原版方块（Blocks.java：IRON_BARS、GLASS_PANE 是 IronBarsBlock，16 种 *_STAINED_GLASS_PANE 是
# StainedGlassPaneBlock extends IronBarsBlock），换成基岩版的名字（教育版的强化玻璃板 hard_* 不算：JE 没有）
IRON_BARS_LIKE = ("minecraft:iron_bars", "minecraft:glass_pane") + tuple("minecraft:%s_stained_glass_pane" % color for color in COLORS)


def _walls():
    return blockkit.components(GATE)["netease:connection"]["blocks"]


def testRopeConnectsToRopesBarsPanesAndWalls():
    names = blockkit.components(ROPE)["netease:connection"]["blocks"]
    assert names == sorted(set(names)), "排好序、不重复"
    walls = _walls()
    assert len(walls) >= 20 and all(name.endswith("_wall") for name in walls)
    expected = (ROPE, BELL) + IRON_BARS_LIKE + tuple(walls)
    assert sorted(names) == sorted(expected), sorted(set(names) ^ set(expected))
    for name in ("minecraft:stone", "minecraft:oak_fence", "minecraft:glass", "arris:rope_fence"):
        assert name not in names, name


def testEveryVanillaNameExists():
    path = fdtest.vanilla("blocks.json")
    if path is None:
        print("跳过：本机没有原版资源包")
        return
    with io.open(path, encoding="utf-8") as handle:
        vanilla = set("minecraft:" + key for key in json.load(handle) if key != "format_version")
    missing = [name for name in blockkit.components(ROPE)["netease:connection"]["blocks"] if name.startswith("minecraft:") and name not in vanilla]
    assert not missing, missing


def testTheArmsAndTheirBoxesFollowTheConnections():
    # 选取框：中间一根柱子 + 四条按 query.is_connect 开关的臂（JE 的 IronBarsBlock 形状），碰撞没有；模型的四条臂同样按 is_connect 显示，
    # 另有上面那一段（系在钟上，见下一条）按 is_connect(1)
    clip = blockkit.components(ROPE)["netease:aabb"]["clip"]
    assert "enable" not in clip[0] and sorted(box["enable"] for box in clip[1:]) == ["query.is_connect(%d)" % face for face in (2, 3, 4, 5)]
    bones = dict((bone["name"], bone.get("enable")) for bone in blockkit.model(ROPE)["bones"])
    assert sorted(value for value in bones.values() if value) == ["query.is_connect(%d)" % face for face in (1, 2, 3, 4, 5)]


def testTheBellTieShowsWhenTheBlockAboveConnects():
    # JE（对照表 A-207）：上面是钟时 TIED_TO_BELL，多画 rope_bell_tie——中间那根往上伸进钟那一格 6 像素（7..9 × 16..22 × 7..9）。
    # 网易方块模型骨骼的 enable 只有 query.is_connect（Strata 知识库：引擎求 enable 时只给邻居、位置和朝向），钟进了名单以后 is_connect(1)
    # 对上面是钟、是绳子都为真：这一段 x、z 各收进 1/16 像素（网易模型坐标的最小刻度），上面是绳子时整个藏在那一节绳子中间那根柱子里面
    # （柱子用的贴图第 7、8 列每一行都不透明），露出来的只有钟（和上面是玻璃板、铁栏杆、墙这种名单里的方块时）
    bones = dict((bone["name"], bone) for bone in blockkit.model(ROPE)["bones"])
    tie = bones["bell_tie"]
    assert tie["enable"] == "query.is_connect(1)" and len(tie["cubes"]) == 1
    low, high = blockkit.cubeBounds(tie["cubes"][0])
    assert (low, high) == ((7.0625, 16, 7.0625), (8.9375, 22, 8.9375)), (low, high)
    uv = tie["cubes"][0]["uv"]
    # 贴图是按面乘好明暗的那张（2 x 2 拼四份，tests/test_rope_shades.py）：南北第一格、东西 +16 列、朝下 +16 行、朝上都加
    assert uv["north"] == uv["south"] == {"texture": 1, "uv": [9, 10], "uv_size": [-2, 6]}
    assert uv["east"] == uv["west"] == {"texture": 1, "uv": [23, 10], "uv_size": [2, 6]}
    assert uv["up"] == {"texture": 1, "uv": [25, 25], "uv_size": [-2, -2]} and uv["down"] == {"texture": 1, "uv": [7, 23], "uv_size": [2, 2]}
    post = [cube for cube in bones["center"]["cubes"]]
    assert [blockkit.cubeBounds(cube) for cube in post] == [((7, 0, 7), (9, 16, 9))]
    image = _ropeTexture()
    if image is not None:
        assert all(image.getpixel((column, row))[3] == 255 for column in (7, 8) for row in range(16)), "柱子那两列要不透明，藏得住"


def _ropeTexture():
    try:
        from PIL import Image
    except ImportError:
        return None
    return Image.open(os.path.join(fdtest.ROOT, "rp", "textures", "blocks", "rope.png")).convert("RGBA")


def testTheBellTieIsJavasModel():
    folder = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "resources", "assets", "farmersdelight", "models", "block")
    if not os.path.isdir(folder):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    with io.open(os.path.join(folder, "rope_bell_tie.json"), encoding="utf-8") as handle:
        [element] = json.load(handle)["elements"]
    assert element["from"] == [7, 16, 7] and element["to"] == [9, 22, 9]
    assert element["faces"]["north"]["uv"] == [9, 10, 7, 16] and element["faces"]["east"]["uv"] == [7, 10, 9, 16]
    assert element["faces"]["up"]["uv"] == [7, 7, 9, 9] == element["faces"]["down"]["uv"]


def testJavasRuleIsIronBarsAndWalls():
    path = os.path.join(blockkit.JE_SOURCE, "block", "RopeBlock.java")
    if not os.path.isfile(path):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    text = blockkit.readJava("block", "RopeBlock.java")
    assert "class RopeBlock extends IronBarsBlock" in text
    assert "return state.getBlock() instanceof IronBarsBlock || state.is(BlockTags.WALLS);" in text
    assert "setValue(PROPERTY_BY_DIRECTION.get(facing), tieToRopeAndWalls(facingState))" in text      # 邻居一变只认这两类


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
