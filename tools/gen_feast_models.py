# -*- coding: utf-8 -*-
"""gen_feast_models - 酿南瓜、寿司拼盘、蜜汁火腿、烤鸡、牧羊人派各阶段的网易方块模型照 JE 1.3.4 的方块模型写（开发工具，py -3 运行，要 .refs 里的 JE 源码）

JE 1.3 重画了这五样：贴图的排布整个换了，形状也跟着改——酿南瓜矮了一截（满份 8 像素高）、顶上的馅只有 1 像素厚、斜插的那根棍子换成一片甜浆果叶；
寿司拼盘的托盘换成带两条腿的木盘（贴图 platter），寿司卷错开摆在盘上；蜜汁火腿、烤鸡、牧羊人派的托盘（贴图 tray）多了一圈边，
吃过以后中间凹下 1 像素（盘底是各自的 *_leftovers），配菜、骨头、浆果叶这些做成立体的小块（*_side_dish、*_details）。
这边照 JE 1.3.4 的 models/block/<名>.json 用 tools/je_model_to_netease.py 的 convert 转（x 取反、顶面的 uv 倒着写、旋转的正负号……见那个文件），另外：
- 没有厚度的面片（甜浆果叶、火腿边上的叶子、烤鸡的脊骨和肋骨）只留看得见的那一面（tools/facekit.py）：网易方块模型挂 alpha 层时不剔背面，
  两面都写就叠在同一个平面上；
- 贴图：JE 的 farmersdelight:block/<名> 换成本包 terrain_texture.json 的短名 arris:<名>；JE 写的 particle 那张排第一（打碎方块时的碎屑用头一张），
  别的照第一次用到的先后；满的那一份（stage0）写 item_texture，背包里画 JE 的物品图；
- JE 的 shade: false、cullface 网易模型没有对应的写法，丢掉（同转换工具）。
碰撞盒、份数、朝向不归这里（方块 JSON 早就照 JE 1.3.4 的形状写了，见 docs/ARCHITECTURE.md「方块 JSON 照 JE 的方块属性」）。
tests/test_feast_models.py 用 --check 核对入库的是这里写出来的。用法：py -3 tools/gen_feast_models.py [--check]
"""
from __future__ import print_function

import io
import json
import os
import sys

import facekit
import je_model_to_netease as Converter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RP = os.path.join(ROOT, "rp")
OUT = os.path.join(RP, "models", "netease_block")
JE = os.environ.get("FD_JE_ASSETS") or os.path.join(ROOT, ".refs", "FarmersDelight", "src", "main", "resources", "assets", "farmersdelight")
# 本包的模型 -> (JE 的模型, 背包里的平面图标或 None)
MODELS = [("stuffed_pumpkin_block_stage%d" % stage, "stuffed_pumpkin_block_stage%d" % stage, "arris:stuffed_pumpkin_block_icon" if stage == 0 else None)
          for stage in range(4)]
MODELS += [("rice_roll_medley_block_stage%d" % stage, "rice_roll_medley_block_stage%d" % stage, "arris:rice_roll_medley_block_icon" if stage == 0 else None)
           for stage in range(8)]
MODELS += [("rice_roll_medley_block_leftover", "rice_roll_medley_block_leftovers", None)]
for _feast, _icon in (("honey_glazed_ham_block", "arris:honey_glazed_ham_icon"), ("roast_chicken_block", "arris:roast_chicken_block_icon"),
                      ("shepherds_pie_block", "arris:shepherds_pie_block_icon")):
    MODELS += [("%s_stage%d" % (_feast, stage), "%s_stage%d" % (_feast, stage), _icon if stage == 0 else None) for stage in range(4)]
    MODELS += [(_feast + "_leftover", _feast + "_leftovers", None)]


def java(name):
    """JE 的方块模型（读成 dict）。"""
    with io.open(os.path.join(JE, "models", "block", name + ".json"), encoding="utf-8") as handle:
        return json.load(handle)


def textureMap(model, terrain):
    """{JE 贴图变量: 本包的短名}：farmersdelight:block/<名> -> arris:<名>，短名必须已经登记在 terrain_texture.json 里。"""
    found = {}
    for key in model["textures"]:
        value = model["textures"][key]
        while value.startswith("#"):
            value = model["textures"][value[1:]]
        space, path = value.split(":", 1)
        if space != "farmersdelight" or not path.startswith("block/"):
            raise SystemExit("不认识的贴图 %s" % value)
        found[key] = "arris:" + path[len("block/"):]
        if found[key] not in terrain:
            raise SystemExit("terrain_texture.json 里没有 %s" % found[key])
    return found


def particleFirst(made, particle):
    """JE 写的 particle 那张挪到 description.textures 的第一个，各面的下标跟着改；它没用在哪个面上就报错。"""
    description = made["netease:block_geometry"]["description"]
    names = description["textures"]
    if particle not in names:
        raise SystemExit("%s 的 particle %s 没用在哪个面上" % (description["identifier"], particle))
    order = [particle] + [name for name in names if name != particle]
    for cube in made["netease:block_geometry"]["bones"][0]["cubes"]:
        for face in cube["uv"].values():
            face["texture"] = order.index(names[face["texture"]])
    description["textures"] = order


def model(ours, theirs, icon, terrain):
    """本包的一个网易方块模型（dict）：JE 的转过来，没有厚度的面片去掉看不见的那一面，JE 的 particle 排第一张。"""
    source = java(theirs)
    mapping = textureMap(source, terrain)
    made = Converter.convert(source, "arris:" + ours, icon or "", mapping)
    cubes = made["netease:block_geometry"]["bones"][0]["cubes"]
    for element, cube in zip(source["elements"], cubes):
        cube["uv"].pop(facekit.hidden(element["from"], element["to"], element.get("rotation"), element["faces"]), None)
    particleFirst(made, mapping["particle"])
    return made


def render(made):
    return json.dumps(made, indent=4, ensure_ascii=False, sort_keys=True) + "\n"


def main(argv):
    if not os.path.isdir(os.path.join(JE, "models", "block")):
        print("没有 JE 的源码（.refs/FarmersDelight，或者 FD_JE_ASSETS）")
        return 1
    with io.open(os.path.join(RP, "textures", "terrain_texture.json"), encoding="utf-8") as handle:
        terrain = json.load(handle)["texture_data"]
    check, stale = "--check" in argv, []
    for ours, theirs, icon in MODELS:
        path, text = os.path.join(OUT, ours + ".json"), render(model(ours, theirs, icon, terrain))
        current = None
        if os.path.isfile(path):
            with io.open(path, encoding="utf-8") as handle:
                current = handle.read()
        if current == text:
            continue
        stale.append(ours + ".json")
        if not check:
            with io.open(path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
    for name in stale:
        print(("不是最新的 " if check else "写了 ") + name)
    return 1 if stale and check else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
