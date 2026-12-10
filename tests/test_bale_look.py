# -*- coding: utf-8 -*-
# runner: py3
"""稻草捆、稻米捆的朝向和样子（对照表 A-161）：方块 JSON、tools/gen_bales.py 的生成物、每个朝向六个面逐像素对 JE。

JE：稻草捆是柱状方块（原版 RotatedPillarBlock：axis 是点的那一面的轴），稻米捆 FACING 就是点的那一面（RiceBaleBlock.getStateForPlacement）。
这边是新管线（几何 + 材质实例）的方块：方块态 arris:axis / arris:facing 选 permutation，放下时 Server/Straw.py 照点的面写（规则 Shared/Rules/BaleFacing）。
逐像素那一条不走生成器的换算：自己把基岩 full_block 每一面的每个像素对回 JE 模型的那个点（原版 BlockModelRotation 的 rotateYXZ(-y, -x, 0)、
BlockElement 的缺省 UV、BlockFaceUV 的 rotation），取 JE 贴图的那个像素比。基岩 full_block 每一面贴图的右 / 上（底面和 JE 差 180°）照 gen_tatami，
榻榻米 2026-11-18 实机核过。
"""
from __future__ import print_function

import importlib.util
import io
import json
import math
import os
import subprocess
import sys

import blockkit
import fdtest

TOOL = os.path.join(fdtest.ROOT, "tools", "gen_bales.py")
JE = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src")
JE_STATES = os.path.join(JE, "generated", "resources", "assets", "farmersdelight", "blockstates")
JE_MODELS = os.path.join(JE, "generated", "resources", "assets", "farmersdelight", "models", "block")
JE_TEXTURES = os.path.join(JE, "main", "resources", "assets", "farmersdelight", "textures", "block")
CLIENT_JAR = os.path.expanduser(os.path.join("~", ".gradle", "caches", "fabric-loom", "1.20.1", "minecraft-client.jar"))
STRAW, RICE = "arris:straw_bale", "arris:rice_bale"
Facing = fdtest.load("Shared.Rules.BaleFacing")


def _tool():
    if fdtest.TOOLS not in sys.path:
        sys.path.append(fdtest.TOOLS)
    spec = importlib.util.spec_from_file_location("gen_bales", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _readJson(path):
    with io.open(path, encoding="utf-8") as f:
        return json.load(f)


# ---- 方块 JSON ----

def testStatesAndOnePermutationPerOrientation():
    for block, state, values in ((STRAW, Facing.AXIS, ["y", "x", "z"]), (RICE, Facing.FACING, ["up", "down", "north", "south", "west", "east"])):
        description, components = blockkit.description(block), blockkit.components(block)
        assert description["states"] == {state: values, Facing.LEGACY_DIRECTION: [0, 1, 2, 3]}, block
        assert list(Facing.AXES if block == STRAW else Facing.FACINGS) == values and list(Facing.LEGACY_DIRECTIONS) == [0, 1, 2, 3]
        conditions = [part["condition"] for part in blockkit.blocks()[block]["permutations"]]
        assert conditions == ["q.block_state('%s') == '%s'" % (state, value) for value in values], block
        # 新管线才认 permutations 里的贴图；朝向由方块态管，不要 netease:face_directional（它只有四个水平朝向，按玩家朝向定）
        assert components["minecraft:geometry"] == "minecraft:geometry.full_block" and "netease:face_directional" not in components, block
        assert "netease:connection" not in components and "netease:render_layer" not in components, block
        assert blockkit.resourceBlocks()[block] == {"sound": "grass"}, "新管线的方块 blocks.json 只留声音：%s" % block


def testTheOtherPropertiesAreKept():
    # 摔落减伤（R 波）、挡光 15、抗爆、锄挖得快、可燃、燃料、掉落：换成新写法，数不变
    for block in (STRAW, RICE):
        parts = blockkit.components(block)
        assert parts["netease:on_before_fall_on"] == {"send_python_event": True}, block
        assert parts["minecraft:light_dampening"] == 15 and parts["netease:solid"] == {"value": True}, block
        assert parts["minecraft:destructible_by_mining"] == {"seconds_to_destroy": 0.5}, block
        assert parts["minecraft:destructible_by_explosion"] == {"explosion_resistance": 2.5}, block
        assert parts["netease:tier"] == {"destroy_special": False, "digger": "hoe", "level": 0}, block
        assert parts["minecraft:flammable"] == {"catch_chance_modifier": 60, "destroy_chance_modifier": 20}, block
        assert parts["minecraft:redstone_conductivity"] == {"redstone_conductor": True}, block
        assert parts["minecraft:loot"] == "loot_tables/%s.json" % block.split(":")[1], block
    assert blockkit.components(STRAW)["netease:fuel"] == {"duration": 50} and "netease:fuel" not in blockkit.components(RICE)


def testTheGeneratedFilesAreCurrent():
    result = subprocess.run([sys.executable, TOOL, "--check"], capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0, result.stdout + result.stderr


def testTheDefaultLookIsTheUprightOne():
    # 物品图标、没对上 permutation 时用 components 里那一份：就是竖着的（稻草捆）/ 朝上的（稻米捆）
    for block in (STRAW, RICE):
        parts = blockkit.blocks()[block]
        assert parts["components"]["minecraft:material_instances"] == parts["permutations"][0]["components"]["minecraft:material_instances"]


# ---- 抄的 JE 数据 ----

def testTheJavaStatesAreCopiedRight():
    if not os.path.isdir(JE_STATES):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    tool = _tool()
    for block, name in ((STRAW, "straw_bale"), (RICE, "rice_bale")):
        variants = _readJson(os.path.join(JE_STATES, name + ".json"))["variants"]
        for key, variant in variants.items():
            model, x, y = tool.SPECS[block]["variants"][key.split("=")[1]]
            parent = _readJson(os.path.join(JE_MODELS, variant["model"].split("/")[-1] + ".json"))["parent"]
            assert parent == "minecraft:block/" + model and (x, y) == (variant.get("x", 0), variant.get("y", 0)), (block, key)
        assert len(variants) == len(tool.SPECS[block]["values"]), block


def testTheVanillaModelsAreCopiedRight():
    if not os.path.isfile(CLIENT_JAR):
        print("跳过：没有 JE 的客户端 jar（~/.gradle/caches/fabric-loom/1.20.1/minecraft-client.jar）")
        return
    import zipfile
    tool = _tool()
    with zipfile.ZipFile(CLIENT_JAR) as jar:
        def model(name):
            found = json.loads(jar.read("assets/minecraft/models/block/%s.json" % name).decode("utf-8"))
            if "elements" not in found:
                found["elements"] = model(found["parent"].split("/")[-1])["elements"]
            return found
        for name, faces in tool.JE_MODELS.items():
            found = model(name)
            [element] = found["elements"]
            assert element["from"] == [0, 0, 0] and element["to"] == [16, 16, 16], name
            for face, (key, rotation) in faces.items():
                written = element["faces"][face]
                assert found["textures"][written["texture"][1:]] == "#" + key, (name, face)
                assert written.get("rotation", 0) == rotation and "uv" not in written, (name, face)


# ---- 逐像素对 JE ----

_NORMALS = {"down": (0, -1, 0), "up": (0, 1, 0), "north": (0, 0, -1), "south": (0, 0, 1), "west": (-1, 0, 0), "east": (1, 0, 0)}
_FACE_OF = dict((vector, face) for face, vector in _NORMALS.items())
_BEDROCK_FRAME = {"up": ("east", "north"), "down": ("west", "north"), "north": ("west", "up"), "south": ("east", "up"),
                  "west": ("south", "up"), "east": ("north", "up")}


def _rotX(point, degrees):
    """原版 rotateX：绕 +X 转 degrees 度（右手）。"""
    x, y, z = point
    c, s = round(math.cos(math.radians(degrees)), 9), round(math.sin(math.radians(degrees)), 9)
    return (x, y * c - z * s, y * s + z * c)


def _rotY(point, degrees):
    x, y, z = point
    c, s = round(math.cos(math.radians(degrees)), 9), round(math.sin(math.radians(degrees)), 9)
    return (x * c + z * s, y, -x * s + z * c)


def _toModel(point, x, y):
    """世界里（方块中心为原点）的点回到 JE 模型里：BlockModelRotation 是 rotateYXZ(-y, -x, 0)，模型的点先绕 X 转 -x、再绕 Y 转 -y；倒过来走。"""
    return _rotX(_rotY(point, y), x)


def _jeUv(face, point):
    """BlockElement.uvsByFace（整格 0..16）：模型里的点（方块中心为原点）在这一面的 (u, v)。"""
    x, y, z = ((value + 0.5) * 16 for value in point)
    return {"down": (x, 16 - z), "up": (x, z), "north": (16 - x, 16 - y), "south": (x, 16 - y),
            "west": (z, 16 - y), "east": (16 - z, 16 - y)}[face]


def _turnUv(uv, rotation):
    """BlockFaceUV 的 rotation：顶点拿后面第 rotation / 90 个角的 UV，等于把 (u, v) 换成 (v, 16 - u) 这么多次。"""
    u, v = uv
    for _ in range(rotation // 90 % 4):
        u, v = v, 16 - u
    return u, v


def _image(path):
    from PIL import Image
    return Image.open(path).convert("RGBA")


def _javaPixel(textures, model, x, y, worldFace, column, row):
    right, up = (_NORMALS[name] for name in _BEDROCK_FRAME[worldFace])
    normal = _NORMALS[worldFace]
    point = tuple(normal[k] * 0.5 + right[k] * ((column + 0.5) / 16 - 0.5) + up[k] * (0.5 - (row + 0.5) / 16) for k in range(3))
    modelFace = _FACE_OF[tuple(int(round(value)) for value in _toModel(normal, x, y))]
    key, rotation = model[modelFace]
    u, v = _turnUv(_jeUv(modelFace, _toModel(point, x, y)), rotation)
    return textures[key].getpixel((min(15, int(math.floor(u))), min(15, int(math.floor(v)))))


def testEveryFaceOfEveryOrientationLooksLikeJava():
    if not os.path.isdir(JE_TEXTURES):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    tool = _tool()
    terrain = blockkit.terrainTextures()
    checked = 0
    for block, spec in tool.SPECS.items():
        textures = dict((key, _image(os.path.join(JE_TEXTURES, os.path.basename(path) + ".png"))) for key, (_name, path) in spec["sources"].items())
        for value, permutation in zip(spec["values"], blockkit.blocks()[block]["permutations"]):
            modelName, x, y = spec["variants"][value]
            model = tool.JE_MODELS[modelName]
            for face, instance in permutation["components"]["minecraft:material_instances"].items():
                if face == "*":
                    continue
                ours = _image(os.path.join(fdtest.ROOT, "rp", terrain[instance["texture"]] + ".png"))
                for column in range(16):
                    for row in range(16):
                        assert ours.getpixel((column, row)) == _javaPixel(textures, model, x, y, face, column, row), (block, value, face, column, row)
                checked += 1
    assert checked == (3 + 6) * 6, checked


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
