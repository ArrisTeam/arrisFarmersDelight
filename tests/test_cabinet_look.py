# -*- coding: utf-8 -*-
# runner: py3
"""橱柜的朝向和开着门的样子（对照表 A-193）：方块 JSON、tools/gen_cabinets.py 的生成物、抄的 JE 数据、每个状态六个面逐像素对 JE、开门贴图是 JE 的原图。

JE（FD 1.3.4 CabinetBlock）：FACING（水平四向，柜门朝着放的人）和 OPEN（有人开着）；blockstates 按 facing 转 y、开着用 <木头>_cabinet_open 模型，
两个模型都是原版的 orientable（front / side / top，下面也是 top），开着的 front 是 <木头>_cabinet_front_open。这边的 11 种橱柜是新格式（1.21.90）的
netease:block_chest：方块态 arris:facing / arris:open 选 permutation（tools/gen_cabinets.py 生成）。
改成新格式之前（旧格式 1.10）的属性一样不丢：挖掘、抗爆、挡光、斧、燃料（绯红、诡异没有）、掉落表、箱子 3 行 "橱柜" 静音、实心，
红石导体（旧格式里没写 material_instances 的方块引擎自己按导体算，新格式要写明）。
逐像素那一条和 tests/test_bale_look.py 同一个做法、借它的函数（不走生成器的换算）：基岩 full_block 每一面的每个像素对回 JE 模型上那一点，取 JE 贴图的那个像素比。
"""
from __future__ import print_function

import importlib.util
import io
import json
import os
import subprocess
import sys
import zipfile

import blockkit
import fdtest
import pngkit
import test_bale_look

TOOL = os.path.join(fdtest.ROOT, "tools", "gen_cabinets.py")
JE = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src")
JE_STATES = os.path.join(JE, "generated", "resources", "assets", "farmersdelight", "blockstates")
JE_MODELS = os.path.join(JE, "generated", "resources", "assets", "farmersdelight", "models", "block")
JE_TEXTURES = os.path.join(JE, "main", "resources", "assets", "farmersdelight", "textures", "block")
WOODS = blockkit.CABINET_WOODS
FACINGS, OPENS = ["north", "south", "west", "east"], [0, 1]
# 改成新格式之前（旧格式 1.10，2026-12-10 的 main）每种木头的属性，换成新写法的键：数一样
KEPT = {
    "minecraft:destructible_by_mining": {"seconds_to_destroy": 2.5},
    "minecraft:destructible_by_explosion": {"explosion_resistance": 12.5},
    "minecraft:light_dampening": 15,
    "netease:block_chest": {"chest_capacity": 3, "custom_description": "橱柜", "mute": True},
    "netease:solid": {"value": True},
    "netease:tier": {"destroy_special": False, "digger": "hatchet", "level": 0},
    "minecraft:redstone_conductivity": {"redstone_conductor": True},
}
FUEL = {"duration": 15}
NOT_FUEL = ("crimson", "warped")


def _tool():
    if fdtest.TOOLS not in sys.path:
        sys.path.append(fdtest.TOOLS)
    spec = importlib.util.spec_from_file_location("gen_cabinets", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _readJson(path):
    with io.open(path, encoding="utf-8") as f:
        return json.load(f)


def _cabinet(wood):
    return "arris:%s_cabinet" % wood


def _cases():
    """permutation 的先后：每个朝向关着、开着各一条。"""
    return [(facing, opened) for facing in FACINGS for opened in OPENS]


# ---- 方块 JSON ----

def testStatesAndOnePermutationPerFacingAndDoor():
    blocks = blockkit.blocks()
    for wood in WOODS:
        block = blocks[_cabinet(wood)]
        assert block["description"]["states"] == {"arris:facing": FACINGS, "arris:open": OPENS}, wood
        conditions = [part["condition"] for part in block["permutations"]]
        assert conditions == ["q.block_state('arris:facing') == '%s' && q.block_state('arris:open') == %d" % case for case in _cases()], wood
        components = block["components"]
        # 新管线（几何 + 材质实例）才认 permutations 里的贴图；朝向由自己的方块态管（引擎给 block_chest 的 facing_direction 不按它转新格式的模型，
        # permutation 里也读不到它：2026-12-10 实机），不要 netease:face_directional（官方文档：用了 block_chest 就别再配它）
        assert components["minecraft:geometry"] == "minecraft:geometry.full_block" and "netease:face_directional" not in components, wood
        # 旧格式里的两个空壳：connection 的名单是空的，render_layer 在新管线里由材质实例的 render_method 定（Strata 引擎研究 BLOCK_LEGACY §5）
        assert "netease:connection" not in components and "netease:render_layer" not in components, wood


def testTheOtherPropertiesAreKept():
    for wood in WOODS:
        document = _readJson(os.path.join(blockkit.BLOCKS_DIR, "arris_%s_cabinet.json" % wood))
        assert document["format_version"] == "1.21.90", wood
        block = document["minecraft:block"]
        components, description = block["components"], block["description"]
        assert dict((key, components.get(key)) for key in KEPT) == KEPT, wood
        assert components.get("netease:fuel") == (None if wood in NOT_FUEL else FUEL), wood
        assert components["minecraft:loot"] == "loot_tables/%s_cabinet.json" % wood, wood
        assert components["netease:random_tick"] == {"enable": True, "tick_to_script": True}, "没人开着的开门样子随机刻里换回去：%s" % wood
        assert (description["identifier"], description["category"], description["register_to_creative_menu"]) == \
            (_cabinet(wood), "arris_farmers_delight", True), wood
        assert "minecraft:light_emission" not in components and "minecraft:block_light_emission" not in components, "不发光（缺省 0）：%s" % wood
        assert blockkit.resourceBlocks()[_cabinet(wood)].keys() == {"sound"}, "新管线的方块 blocks.json 只留声音：%s" % wood


def testTheGeneratedFilesAreCurrent():
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    result = subprocess.run([sys.executable, TOOL, "--check"], capture_output=True, env=env)
    assert result.returncode == 0, result.stdout.decode("utf-8", "replace") + "\n先跑 py -3 tools/gen_cabinets.py"


def testTheDefaultLookIsTheClosedNorthOne():
    # 没对上 permutation 时用 components 里那一份：关着门、柜门在北面（JE 的缺省状态，物品模型就是 <木头>_cabinet）；物品的样子也是它（tests/test_block_icons）
    for wood in WOODS:
        block = blockkit.blocks()[_cabinet(wood)]
        assert block["components"]["minecraft:material_instances"] == block["permutations"][0]["components"]["minecraft:material_instances"]


def testTheToolWritesTheSameNamesAsTheTest():
    tool = _tool()
    assert tool.WOODS == WOODS and list(tool.FACINGS) == FACINGS and list(tool.OPENS) == OPENS
    assert (tool.FACING_STATE, tool.OPEN_STATE) == ("arris:facing", "arris:open")


# ---- 抄的 JE 数据 ----

def testTheJavaStatesAreCopiedRight():
    if not os.path.isdir(JE_STATES):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    tool = _tool()
    for wood in WOODS:
        variants = _readJson(os.path.join(JE_STATES, "%s_cabinet.json" % wood))["variants"]
        assert len(variants) == len(_cases()), wood
        for key, variant in variants.items():
            values = dict(part.split("=") for part in key.split(","))
            opened = values["open"] == "true"
            assert variant["model"] == "farmersdelight:block/%s_cabinet%s" % (wood, "_open" if opened else ""), (wood, key)
            assert variant.get("y", 0) == tool.JE_Y[values["facing"]] and "x" not in variant and not variant.get("uvlock"), (wood, key)
            model = _readJson(os.path.join(JE_MODELS, variant["model"].split("/")[-1] + ".json"))
            assert model["parent"] == "minecraft:block/orientable", (wood, key)
            front = "front_open" if opened else "front"
            assert model["textures"] == {"front": "farmersdelight:block/%s_cabinet_%s" % (wood, front), "side": "farmersdelight:block/%s_cabinet_side" % wood,
                                         "top": "farmersdelight:block/%s_cabinet_top" % wood}, (wood, key)


def _resolved(jar, name):
    """原版模型 name 连同它的父模型：(元素, {贴图变量: 最后指到的变量名或贴图})，子模型的贴图盖过父模型的。"""
    found = json.loads(jar.read("assets/minecraft/models/block/%s.json" % name).decode("utf-8"))
    if "parent" in found:
        elements, textures = _resolved(jar, found["parent"].split("/")[-1])
    else:
        elements, textures = None, {}
    textures = dict(textures, **found.get("textures", {}))
    return found.get("elements", elements), textures


def testTheVanillaOrientableModelIsCopiedRight():
    if not os.path.isfile(test_bale_look.CLIENT_JAR):
        print("跳过：没有 JE 的客户端 jar（%s）" % test_bale_look.CLIENT_JAR)
        return
    tool = _tool()
    with zipfile.ZipFile(test_bale_look.CLIENT_JAR) as jar:
        elements, textures = _resolved(jar, "orientable")
    [element] = elements
    assert element["from"] == [0, 0, 0] and element["to"] == [16, 16, 16]

    def follow(variable):
        while variable.startswith("#") and variable[1:] in textures:
            variable = textures[variable[1:]]
        return variable[1:]

    for face, written in element["faces"].items():
        assert (follow(written["texture"]), written.get("rotation", 0)) == tool.JE_MODEL[face] and "uv" not in written, face


# ---- 逐像素对 JE ----

def testEveryFaceOfEveryStateLooksLikeJava():
    if not os.path.isdir(JE_TEXTURES):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    tool = _tool()
    terrain = blockkit.terrainTextures()
    checked = 0
    for wood in WOODS:
        java = dict((key, test_bale_look._image(os.path.join(JE_TEXTURES, "%s_cabinet_%s.png" % (wood, key))))
                    for key in ("front", "front_open", "side", "top"))
        for (facing, opened), permutation in zip(_cases(), blockkit.blocks()[_cabinet(wood)]["permutations"]):
            textures = {"front": java["front_open" if opened else "front"], "side": java["side"], "top": java["top"]}
            for face, instance in permutation["components"]["minecraft:material_instances"].items():
                if face == "*":
                    assert instance == {"texture": "arris:%s_cabinet_side" % wood}, (wood, facing, opened)
                    continue
                ours = test_bale_look._image(os.path.join(fdtest.ROOT, "rp", terrain[instance["texture"]] + ".png"))
                for column in range(16):
                    for row in range(16):
                        expected = test_bale_look._javaPixel(textures, tool.JE_MODEL, 0, tool.JE_Y[facing], face, column, row)
                        assert ours.getpixel((column, row)) == expected, (wood, facing, opened, face, column, row)
                checked += 1
    assert checked == len(WOODS) * len(_cases()) * 6, checked


def testTheOpenFrontsAreJavasPictures():
    if not os.path.isdir(JE_TEXTURES):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    terrain = blockkit.terrainTextures()
    for wood in WOODS:
        path = terrain["arris:%s_cabinet_front_open" % wood]
        assert path == "textures/blocks/%s_cabinet_front_open" % wood, (wood, path)
        ours = pngkit.read(os.path.join(fdtest.ROOT, "rp", path + ".png"))[2]
        assert ours == pngkit.read(os.path.join(JE_TEXTURES, "%s_cabinet_front_open.png" % wood))[2], wood


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
