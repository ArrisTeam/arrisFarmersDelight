# -*- coding: utf-8 -*-
# runner: both
"""盛宴、派要下面撑着的游戏内自检（Server/Debug/McdkFeastTest）里每一项期望的掉落：不是测撑不撑得住（那在 test_feast_support.py），
是保证自检的期望和方块真的会掉的东西对得上——期望写错了，游戏里报"没过"的是自检自己。2026-12-09 主会话实机：吃过两份的蜂蜜火腿下面没了，
掉 1 根骨头 + 1 个碗，自检的期望只写了碗。JE 的 honey_glazed_ham_block 战利品表：不是整份（servings != 4）掉碗、骨头各一个；
这边 stage1 ~ 3 和吃剩的盘子共用 loot_tables/honey_glazed_ham.json，也是碗 + 骨头。期望照两边核：写进期望的每一项掉落 = 那个方块的战利品表。
"""
from __future__ import print_function

import io
import json
import os

import blockkit
import fakeengine
import fdtest
import skilletkit

world = fakeengine.install()
skilletkit.extend(world)
T = fdtest.load("Server.Debug.McdkFeastTest")
JE_LOOT = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "generated", "resources", "data", "farmersdelight", "loot_tables", "blocks")


def _ours(blockName):
    """这边方块的战利品表里每个条目的 (物品, 数量)（这几张表都是一池一个条目、set_count 定值）。"""
    table = blockkit.blocks()[blockName]["components"]["minecraft:loot"]["table"]
    with io.open(os.path.join(fdtest.ROOT, "bp", table), encoding="utf-8") as handle:
        pools = json.load(handle)["pools"]
    found = []
    for pool in pools:
        for entry in pool["entries"]:
            counts = [function["count"] for function in entry.get("functions", ()) if function["function"] == "set_count"]
            found.append((entry["name"], counts[0]["min"] if counts else 1))
    return sorted(found)


def testEveryCheckedDropIsWhatThatBlocksLootTableDrops():
    checked = [case for case in T.CASES if case[7] is not None]
    assert [case[0] for case in checked] == ["ham", "pie", "control"]
    for case in checked:
        assert sorted(case[7]) == _ours(case[2]), (case[0], case[7], _ours(case[2]))


def testTheHamLeavesABowlAndABoneAsInJava():
    ham = [case for case in T.CASES if case[0] == "ham"][0]
    assert sorted(ham[7]) == [("minecraft:bone", 1), ("minecraft:bowl", 1)]
    path = os.path.join(JE_LOOT, "honey_glazed_ham_block.json")
    if not os.path.isfile(path):
        print("  （没有 .refs/FarmersDelight，跳过对照 JE 的战利品表）")
        return
    with io.open(path, encoding="utf-8") as handle:
        pools = json.load(handle)["pools"]
    notWhole = sorted(entry["name"].split(":")[-1] for pool in pools for entry in pool["entries"]
                      if pool["conditions"][0]["condition"] == "minecraft:inverted")
    assert notWhole == ["bone", "bowl"], notWhole


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
