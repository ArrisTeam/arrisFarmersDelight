# -*- coding: utf-8 -*-
"""gen_cabinets - 11 种橱柜的方块 JSON（新格式 1.21.90 的 netease:block_chest：方块态 arris:facing / arris:open，每个状态一条 permutation 的
material_instances）、顶面转好的贴图和 terrain_texture.json 里的登记、背包图标用的几何（开发工具，py -3 运行，要 Pillow）

JE（FD 1.3.4）：blockstates/<木头>_cabinet.json 按 facing 转 y（north 0、east 90、south 180、west 270），open=true 用 <木头>_cabinet_open 模型；
两个模型的父模型都是原版 1.20.1 的 block/orientable（经 orientable_with_bottom、cube：front 在北面，东 / 南 / 西是 side，上面 top，下面也是 top，
面都不带 rotation），开着的那个 front 换成 <木头>_cabinet_front_open。换算和 tools/gen_tatami.py 是同一套（gen_tatami.turnedLook：JE 顶点的 UV、
方块状态的 y 转动，换到基岩 full_block 每一面的贴图坐标；榻榻米 2026-11-18、两种捆 2026-12-10 实机核过）：柜门那张图贴到朝向那一面，
顶面、底面的 top 跟着朝向转（转好的图 <木头>_cabinet_top_cw90 / 180 / 270；基岩 full_block 的底面和 JE 差 180°，换算里算进去了）。
为什么不用 minecraft:transformation 整块转：见 docs/ARCHITECTURE.md「篮子、绳子、安全网、炉灶」的橱柜一条。
方块 JSON 整份由这里写，components 是手写的：十一种木头只有名字、掉落表和燃料不同（绯红、诡异的不是燃料，JE 的 ModItems 同）。
方块态的名字、取值的意思在 Shared/Rules/CabinetLook.py（两边由 tests/test_cabinet_look.py 对账）；rp/blocks.json 里这 11 个只留声音
（新管线的方块不读 blocks.json 的贴图）。JE 的开门贴图（<木头>_cabinet_front_open.png）是原图，这里不生成、只登记。
背包图标：方块物品画的是缺省状态（朝北），引擎缺省的图标转角是 (30, 45, 0)，露出南面和西面，看不到柜门；JE 的 block/block 是 (30, 225, 0)，柜门在右边。
所以写 minecraft:item_visual 指一份整格的几何（ITEM_GEOMETRY，六面的 UV 和 full_block 一样，材质就是缺省状态的），只在它的 item_display_transforms 里把 gui
写成 JE 的。item_visual 连手里、掉在地上、展示框的样子一起管（Strata 引擎研究 ITEM_RENDER_ENGINE §6.4）：那几个场合不写，引擎用缺省的摆法，和不写 item_visual 时一样。
用法：py -3 tools/gen_cabinets.py [--check]
"""
from __future__ import print_function

import io
import json
import os
import re
import sys
from collections import OrderedDict

from PIL import Image

from gen_tatami import FACES, TURN_SUFFIX, turnedLook

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RP = os.path.join(ROOT, "rp")
BLOCKS = os.path.join(ROOT, "bp", "netease_blocks")
TERRAIN_JSON = os.path.join(RP, "textures", "terrain_texture.json")
FORMAT = "1.21.90"
ITEM_GEOMETRY, ITEM_GEOMETRY_FORMAT = "geometry.farmersdelight.cabinet_item", "1.21.0"          # item_display_transforms 从 1.21.0 起才认
ITEM_GEOMETRY_FILE = os.path.join(RP, "models", "blocks", "farmersdelight_cabinet_item.geo.json")
# 原版 1.20.1 的 block/block（orientable 的祖先）的 display.gui：tests/test_block_icons.py 对着客户端 jar 核
JE_GUI = OrderedDict([("rotation", [30, 225, 0]), ("translation", [0, 0, 0]), ("scale", [0.625, 0.625, 0.625])])
WOODS = ("oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove", "cherry", "bamboo", "crimson", "warped")
NOT_FUEL = ("crimson", "warped")
FACING_STATE, OPEN_STATE = "arris:facing", "arris:open"
FACINGS = ("north", "south", "west", "east")      # 头一个是缺省：JE 的缺省状态是 FACING north、OPEN false
OPENS = (0, 1)
JE_Y = OrderedDict([("north", 0), ("east", 90), ("south", 180), ("west", 270)])     # JE blockstates 里每个 facing 的 y
# 原版 1.20.1 的 block/orientable（经 orientable_with_bottom、cube）：面 -> (贴图键, rotation)
JE_MODEL = {"up": ("top", 0), "down": ("top", 0), "north": ("front", 0), "east": ("side", 0), "south": ("side", 0), "west": ("side", 0)}
_TRANSPOSE = (None, Image.Transpose.ROTATE_270, Image.Transpose.ROTATE_180, Image.Transpose.ROTATE_90)   # PIL 的角度是逆时针
_OURS = re.compile(r"^arris:(%s)_cabinet_(front_open|top_cw(90|180|270))$" % "|".join(WOODS))      # 这里登记的 terrain_texture 名字
_ROTATED_FILE = re.compile(r"^(%s)_cabinet_top_cw(90|180|270)\.png$" % "|".join(WOODS))            # 这里生成的图


def identifier(wood):
    return "arris:%s_cabinet" % wood


def blockFile(wood):
    return os.path.join(BLOCKS, "arris_%s_cabinet.json" % wood)


def textureName(wood, key, turns=0):
    """terrain_texture.json 里的名字；key 是 front / front_open / side / top。"""
    return "arris:%s_cabinet_%s%s" % (wood, key, TURN_SUFFIX[turns])


def texturePath(wood, key, turns=0):
    return "textures/blocks/%s_cabinet_%s%s" % (wood, key, TURN_SUFFIX[turns])


def appearance(facing, opened):
    """朝 facing、开没开着时世界里六个面的样子：{世界面: (贴图键, 顺时针转几个直角)}，按基岩 full_block 的贴图坐标。"""
    front = "front_open" if opened else "front"
    return dict((face, (front if key == "front" else key, turns))
                for face, (key, turns) in turnedLook(JE_MODEL, 0, JE_Y[facing]).items())


def usedTurns():
    """顶面贴图用到的转角（0 不算：原图就是）。"""
    found = set()
    for facing in FACINGS:
        for opened in OPENS:
            found.update(turns for key, turns in appearance(facing, opened).values() if key == "top")
    return sorted(turns for turns in found if turns)


def instances(wood, facing, opened):
    look = appearance(facing, opened)
    found = OrderedDict([("*", {"texture": textureName(wood, "side")})])
    for face in FACES:
        found[face] = {"texture": textureName(wood, *look[face])}
    return found


def components(wood):
    """手写的组件（改成新格式之前的旧格式 1.10 里有的，一样不丢）："""
    found = {
        # 硬度、抗爆照 JE（2.5 / 2.5；抗爆写 JE × 5，tests/test_block_strength）；挡光 15（tests/test_block_light）
        "minecraft:destructible_by_mining": {"seconds_to_destroy": 2.5},
        "minecraft:destructible_by_explosion": {"explosion_resistance": 12.5},
        "minecraft:light_dampening": 15,
        "minecraft:geometry": "minecraft:geometry.full_block",
        "minecraft:item_visual": {"geometry": ITEM_GEOMETRY, "material_instances": instances(wood, FACINGS[0], OPENS[0])},
        "minecraft:material_instances": instances(wood, FACINGS[0], OPENS[0]),
        "minecraft:loot": "loot_tables/%s_cabinet.json" % wood,
        # 旧格式里引擎自己补的：1.21.30 以下、没写 material_instances 的方块按红石导体算（Strata 引擎研究 behavior_components §12）；
        # 新格式缺省不导电，照写（JE 的橱柜 copy 木桶，整格实心，导电）
        "minecraft:redstone_conductivity": {"redstone_conductor": True},
        "netease:block_chest": {"chest_capacity": 3, "custom_description": "橱柜", "mute": True},
        # 没人开着却还是开门的（服务器停掉、崩掉时有人开着）随机刻里换回关门（Server/CabinetDoors.OnCabinetRandomTick）
        "netease:random_tick": {"enable": True, "tick_to_script": True},
        "netease:solid": {"value": True},
        "netease:tier": {"destroy_special": False, "digger": "hatchet", "level": 0},
    }
    if wood not in NOT_FUEL:
        found["netease:fuel"] = {"duration": 15}
    return found


def itemGeometry():
    """图标用的整格几何。面不写 material_instance：引擎按面名找材质。顶面的 uv 从对角写起、uv_size 取负才和 full_block 一样（正着写差半圈），底面正着写就一样。"""
    uv = OrderedDict((face, OrderedDict([("uv", [16, 16]), ("uv_size", [-16, -16])] if face == "up" else [("uv", [0, 0]), ("uv_size", [16, 16])])) for face in FACES)
    cube = OrderedDict([("origin", [-8, 0, -8]), ("size", [16, 16, 16]), ("uv", uv)])
    description = OrderedDict([("identifier", ITEM_GEOMETRY), ("texture_width", 16), ("texture_height", 16), ("visible_bounds_width", 2),
                               ("visible_bounds_height", 2.5), ("visible_bounds_offset", [0, 0.75, 0])])
    body = OrderedDict([("description", description), ("bones", [OrderedDict([("name", "cabinet"), ("pivot", [0, 0, 0]), ("cubes", [cube])])]),
                        ("item_display_transforms", OrderedDict([("gui", JE_GUI)]))])
    return OrderedDict([("format_version", ITEM_GEOMETRY_FORMAT), ("minecraft:geometry", [body])])


def states():
    return OrderedDict([(FACING_STATE, list(FACINGS)), (OPEN_STATE, list(OPENS))])


def permutations(wood):
    return [OrderedDict([("components", {"minecraft:material_instances": instances(wood, facing, opened)}),
                         ("condition", "q.block_state('%s') == '%s' && q.block_state('%s') == %d" % (FACING_STATE, facing, OPEN_STATE, opened))])
            for facing in FACINGS for opened in OPENS]


def blockDocument(wood):
    description = OrderedDict([("category", "arris_farmers_delight"), ("identifier", identifier(wood)), ("register_to_creative_menu", True),
                               ("states", states())])
    body = OrderedDict([("components", components(wood)), ("description", description), ("permutations", permutations(wood))])
    return OrderedDict([("format_version", FORMAT), ("minecraft:block", body)])


def _readText(path):
    with io.open(path, encoding="utf-8") as f:
        return f.read()


def _readJson(path):
    return json.loads(_readText(path), object_pairs_hook=OrderedDict)


def _render(document, sortKeys):
    """缩进 4、中文不转义、末尾不换行；方块 JSON 的键排好序，terrain_texture.json 保持原来的顺序（和 gen_tatami、gen_bales 同一个写法）。"""
    return json.dumps(document, indent=4, sort_keys=sortKeys, ensure_ascii=False)


def _writeText(path, text):
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def terrainDocument():
    """terrain_texture.json：开门贴图登记在关门那张后面，转好的顶面登记在顶面后面；不再用到的删掉。"""
    document = _readJson(TERRAIN_JSON)
    data = OrderedDict()
    for name, entry in document["texture_data"].items():
        if _OURS.match(name):
            continue
        data[name] = entry
        for wood in WOODS:
            if name == textureName(wood, "front"):
                data[textureName(wood, "front_open")] = {"textures": texturePath(wood, "front_open")}
            elif name == textureName(wood, "top"):
                for turns in usedTurns():
                    data[textureName(wood, "top", turns)] = {"textures": texturePath(wood, "top", turns)}
    document["texture_data"] = data
    return document


def images():
    """{文件（相对 rp，带 .png）: 转好的顶面}。"""
    out = OrderedDict()
    for wood in WOODS:
        source = Image.open(os.path.join(RP, texturePath(wood, "top") + ".png")).convert("RGBA")
        for turns in usedTurns():
            out[texturePath(wood, "top", turns) + ".png"] = source.transpose(_TRANSPOSE[turns])
    return out


def _staleImages(wanted):
    folder = os.path.join(RP, "textures", "blocks")
    return sorted("textures/blocks/" + name for name in os.listdir(folder)
                  if _ROTATED_FILE.match(name) and "textures/blocks/" + name not in wanted)


def check():
    problems = []
    for wood in WOODS:
        path = blockFile(wood)
        if not os.path.isfile(path) or _readText(path) != _render(blockDocument(wood), sortKeys=True):
            problems.append("%s 不是最新的" % os.path.basename(path))
        if not os.path.isfile(os.path.join(RP, texturePath(wood, "front_open") + ".png")):
            problems.append("缺 JE 的开门贴图 %s.png" % texturePath(wood, "front_open"))
    if not os.path.isfile(ITEM_GEOMETRY_FILE) or _readText(ITEM_GEOMETRY_FILE) != _render(itemGeometry(), sortKeys=False):
        problems.append("图标的几何 %s 不是最新的" % os.path.basename(ITEM_GEOMETRY_FILE))
    if _readText(TERRAIN_JSON) != _render(terrainDocument(), sortKeys=False):
        problems.append("terrain_texture.json 里橱柜开门贴图、转角顶面的登记不是最新的")
    wanted = images()
    for path, image in wanted.items():
        full = os.path.join(RP, path)
        if not os.path.isfile(full):
            problems.append("缺图 " + path)
        elif Image.open(full).convert("RGBA").tobytes() != image.tobytes():
            problems.append("图不对 " + path)
    problems += ["多余的图 " + path for path in _staleImages(wanted)]
    return problems


def write():
    for wood in WOODS:
        _writeText(blockFile(wood), _render(blockDocument(wood), sortKeys=True))
    _writeText(ITEM_GEOMETRY_FILE, _render(itemGeometry(), sortKeys=False))
    _writeText(TERRAIN_JSON, _render(terrainDocument(), sortKeys=False))
    wanted = images()
    for path, image in wanted.items():
        image.save(os.path.join(RP, path))
    for path in _staleImages(wanted):
        os.remove(os.path.join(RP, path))
    print("方块 %d 个、permutations 各 %d 条，转角图 %d 张" % (len(WOODS), len(FACINGS) * len(OPENS), len(wanted)))


def main(argv):
    if "--check" in argv:
        problems = check()
        for problem in problems:
            print(problem)
        return 1 if problems else 0
    write()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
