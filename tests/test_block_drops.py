# -*- coding: utf-8 -*-
# runner: both
"""拆下来的物品 aux 是 0：带方块态的方块都由战利品表掉东西，表里给出本包这些方块的物品时写 set_data 0（对照表 L-002）。

JE：物品没有方块态，一种方块拆下来只有一种物品（橱柜、篮子、榻榻米垫的朝向、绳栅栏门开没开都不跟着物品走）。
网易：带方块态的自定义方块不写战利品表时，引擎掉它自己、方块态打包成 aux 跟进物品（docs/ARCHITECTURE.md「引擎坑」：配了对的榻榻米掉 aux 8；
2026-12-07 实机：橱柜、两种篮子、短垫、长垫的脚、关着的绳栅栏门、砧板、点着的炉灶拆下来物品的 aux 就是朝向）。这样的物品捡起来能和 aux 0 的
叠在一起，可脚本里按 (名字, 0) 查表的地方认不出（砧板的拆解配方 Shared/Data/Cutting 是 (名字, 0) 键）。
带方块态的：netease:face_directional（direction）、netease:block_chest（注册时引擎自己加朝向）、description 里写的自定义状态（榻榻米、菌落）。
它们都要写 minecraft:loot（顶层，或者每个 permutation 里）；表里凡是给出"本包带方块态的方块的物品"的条目，都带 set_data 0
（菌落满龄时剪刀剪下的菌落：实机量过不写也是 aux 0，照样写明）。只掉自己的那些，表里就是一条 1 个、aux 0 的自己。
厨锅、煎锅拆下来的物品由脚本掉（Server/CookingPotItem、SkilletItem，战利品表是空的）：厨锅给 aux 0，煎锅掉的是存着的那件煎锅物品（另一个物品）。
"""
from __future__ import print_function

import blockkit
import fdtest

# 拆下来掉一个自己（aux 0）的方块：方块 -> 掉的物品（长垫的头掉长垫子 = 脚的物品，开着的门掉关着的门，熄着的炉灶掉点着的炉灶）
SELF_DROPPING = dict([("arris:%s_cabinet" % wood, "arris:%s_cabinet" % wood) for wood in blockkit.CABINET_WOODS]
                     + [(name, name) for name in ("arris:basket", "arris:wooden_basket", "arris:tatami_half_mat", "arris:tatami_full_mat",
                                                  "arris:rope_fence_gate", "arris:cutting_board", "arris:stove", "arris:rice_bag",
                                                  "arris:rice_bale", "arris:straw_bale", "arris:tatami")]
                     + [("arris:tatami_full_mat_head", "arris:tatami_full_mat"), ("arris:rope_fence_gate_open", "arris:rope_fence_gate"),
                        ("arris:stove_extinguish", "arris:stove")])


def _stated():
    return dict((identifier, block) for identifier, block in blockkit.blocks().items() if blockkit.hasStates(block))


def _setsDataZero(entry):
    functions = entry.get("functions", [])
    return any(function["function"] == "set_data" and function.get("data") == 0 and not function.get("conditions") for function in functions)


def testEveryBlockWithAStateDropsThroughALootTable():
    missing = []
    for identifier, block in sorted(_stated().items()):
        permutations = block.get("permutations", [])
        if "minecraft:loot" not in block["components"] and not (permutations and all(
                "minecraft:loot" in permutation["components"] for permutation in permutations)):
            missing.append(str(identifier))
    assert not missing, "带方块态、没写战利品表的方块（引擎掉自己、方块态进 aux）：%s" % missing


def testEveryDropOfAStatedBlocksItemSetsDataZero():
    stated, wrong = _stated(), []
    for identifier, block in sorted(blockkit.blocks().items()):
        for path in blockkit.lootPaths(block):
            for entry in blockkit.lootEntries(blockkit.readLoot(path)):
                if entry.get("type") == "item" and entry["name"] in stated and not _setsDataZero(entry):
                    wrong.append("%s 的 %s 给 %s" % (str(identifier), str(path), str(entry["name"])))
    assert not wrong, "给出带方块态的方块物品、没写 set_data 0：\n" + "\n".join(sorted(set(wrong)))


def testSelfDroppingBlocksDropOneOfTheirItem():
    for identifier, item in sorted(SELF_DROPPING.items()):
        paths = blockkit.lootPaths(blockkit.blocks()[identifier])
        assert len(paths) == 1, (identifier, paths)
        table = blockkit.readLoot(paths[0])
        assert len(table["pools"]) == 1 and table["pools"][0]["rolls"] == 1, identifier
        entries = blockkit.lootEntries(table)
        assert [(entry["type"], entry["name"]) for entry in entries] == [("item", item)], (identifier, entries)
        counts = [function["count"] for function in entries[0].get("functions", []) if function["function"] == "set_count"]
        assert counts in ([], [1], [{"min": 1, "max": 1}]), (identifier, counts)
        assert _setsDataZero(entries[0]), identifier


def testTheListCoversTheBlocksThatUsedToDropTheirDirection():
    # 2026-12-07 实机拆下来 aux = 朝向的那几种（对照表 L-002）都在上面的表里
    for identifier in ["arris:oak_cabinet", "arris:basket", "arris:wooden_basket", "arris:tatami_half_mat", "arris:tatami_full_mat",
                       "arris:rope_fence_gate", "arris:cutting_board", "arris:stove"]:
        assert identifier in SELF_DROPPING and blockkit.hasStates(blockkit.blocks()[identifier]), identifier


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
