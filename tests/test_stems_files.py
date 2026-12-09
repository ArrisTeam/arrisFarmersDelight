# -*- coding: utf-8 -*-
# runner: py3
"""沃土耕地上的南瓜茎、西瓜茎的文件：tools/gen_stems.py 生成的方块 JSON、战利品表、模型、贴图和登记是最新的；名字、掉落、颜色、模型的高度对着 JE 1.20.1。
方块属性（被推就碎、被流水冲掉、形状、挡光）在 test_block_*.py 的表里（blockkit.VANILLA_CROPS）。"""
from __future__ import print_function

import importlib.util
import os
import subprocess
import sys

import blockkit
import fdtest

TOOL = os.path.join(fdtest.ROOT, "tools", "gen_stems.py")
FRUITS = {"pumpkin": ("minecraft:pumpkin_seeds", "南瓜茎", "结果的南瓜茎"), "melon": ("minecraft:melon_seeds", "西瓜茎", "结果的西瓜茎")}
FACINGS = ("north", "east", "south", "west")


def _tool():
    spec = importlib.util.spec_from_file_location("gen_stems", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def testGeneratedFilesAreCurrent():
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    result = subprocess.run([sys.executable, "-W", "ignore", TOOL, "--check"], capture_output=True, env=env)
    assert result.returncode == 0, result.stdout.decode("utf-8", "replace") + "\n先跑 py -3 tools/gen_stems.py"


def testNamesAreJavasChineseNames():
    # JE 1.20.1 的 zh_cn.json：block.minecraft.pumpkin_stem 南瓜茎、attached_pumpkin_stem 结果的南瓜茎，西瓜同样
    names = blockkit.langNames()
    for fruit, (_seed, stem, attached) in FRUITS.items():
        for age in range(8):
            assert names.get("tile.arris:rich_soil_%s_stem%d.name" % (fruit, age)) == stem, (fruit, age)
        for facing in FACINGS:
            assert names.get("tile.arris:rich_soil_attached_%s_stem_%s.name" % (fruit, facing)) == attached, (fruit, facing)


def _seedChances(path, seed):
    table = blockkit.readLoot(path)
    chances = []
    for pool in table["pools"]:
        assert pool["rolls"] == 1 and len(pool["entries"]) == 1 and pool["entries"][0]["name"] == seed
        assert pool["entries"][0]["functions"] == [{"function": "set_count", "count": 1}]
        chances.append(pool["conditions"][0]["chance"])
    return chances


def testDropsAreJavasBinomials():
    # 原版 1.20.1 loot_tables/blocks/pumpkin_stem.json：年龄 a 掉 binomial(3, (a + 1) / 15)；attached_*_stem.json：binomial(3, 8 / 15)
    blocks = blockkit.blocks()
    for fruit, (seed, _stem, _attached) in FRUITS.items():
        for age in range(8):
            paths = blockkit.lootPaths(blocks["arris:rich_soil_%s_stem%d" % (fruit, age)])
            assert len(paths) == 1
            assert [round(chance, 6) for chance in _seedChances(paths[0], seed)] == [round((age + 1) / 15.0, 6)] * 3, (fruit, age)
        for facing in FACINGS:
            paths = blockkit.lootPaths(blocks["arris:rich_soil_attached_%s_stem_%s" % (fruit, facing)])
            assert [round(chance, 6) for chance in _seedChances(paths[0], seed)] == [round(8 / 15.0, 6)] * 3, (fruit, facing)


def testOnlyTheGrowingStemsTickAndAllHearTheirNeighbours():
    blocks = blockkit.blocks()
    for fruit in FRUITS:
        for age in range(8):
            components = blocks["arris:rich_soil_%s_stem%d" % (fruit, age)]["components"]
            assert components["netease:random_tick"] == {"enable": True, "tick_to_script": True}
            assert components["netease:neighborchanged_sendto_script"] == {"value": True}
        for facing in FACINGS:
            components = blocks["arris:rich_soil_attached_%s_stem_%s" % (fruit, facing)]["components"]
            assert "netease:random_tick" not in components, "JE 的 AttachedStemBlock 没有 randomTicks"
            assert components["netease:neighborchanged_sendto_script"] == {"value": True}


def testColoursAreJavasBlockColors():
    tool = _tool()
    assert [tool.ageTint(age) for age in range(8)] == [(age * 32, 255 - age * 8, age * 4) for age in range(8)]
    assert tool.ATTACHED_TINT == ((14731036 >> 16) & 255, (14731036 >> 8) & 255, 14731036 & 255)


def testModelsAreJavasStemModels():
    # stem_growth<a>：从 y = −1 起、高 2a + 2，贴图取上面 2a + 2 行；stem_fruit：交叉面高 8，竖着的一片 9 × 16 伸向瓜
    for age in range(8):
        geometry = blockkit.model("arris:rich_soil_stem_growth%d" % age)
        cubes = [cube for bone in geometry["bones"] for cube in bone["cubes"]]
        assert len(cubes) == 2 and geometry["description"]["use_ao"] is False
        for cube in cubes:
            assert cube["origin"][1] == -1 and cube["size"][1] == 2 * age + 2 and cube["rotation"][1] in (45, -45), (age, cube)
            assert all(face["uv_size"][1] == 2 * age + 2 for face in cube["uv"].values())
    reach = {"north": (2, -1), "south": (2, 1), "west": (0, -1), "east": (0, 1)}
    for facing in FACINGS:
        geometry = blockkit.model("arris:rich_soil_attached_stem_%s" % facing)
        flat = [cube for bone in geometry["bones"] for cube in bone["cubes"] if "rotation" not in cube]
        assert len(flat) == 1 and flat[0]["size"][1] == 16
        low, high = blockkit.cubeBounds(flat[0])
        axis, sign = reach[facing]
        assert (low[axis], high[axis]) == ((0, 9) if sign < 0 else (7, 16)), (facing, low, high)


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
