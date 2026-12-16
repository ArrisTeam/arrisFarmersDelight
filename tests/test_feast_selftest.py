# -*- coding: utf-8 -*-
# runner: both
"""盛宴、派要下面撑着的游戏内自检（Server/Debug/McdkFeastTest）里每一项期望的掉落：不是测撑不撑得住（那在 test_feast_support.py），
是保证自检的期望和方块真的会掉的东西对得上——期望写错了，游戏里报"没过"的是自检自己。2026-12-09 主会话实机：吃过两份的蜂蜜火腿下面没了，
掉 1 根骨头 + 1 个碗，自检的期望只写了碗。JE 的 honey_glazed_ham_block 战利品表：不是整份（servings != 4）掉碗、骨头各一个；
这边 stage1 ~ 3 和吃剩的盘子共用 loot_tables/honey_glazed_ham.json，也是碗 + 骨头。期望照两边核：写进期望的每一项掉落 = 那个方块的战利品表。
另外 start → collect 整条跑一遍（break 不跑，假装火腿下面没了、掉了东西）：搜掉落物的范围含两头那两格、收场收得走、按方块状态放回——
2026-12-17 第五轮实机碗落在火腿那格 +z 隔壁那一格，那时的范围不含终点那一格，碗没数到也没收走。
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
AIR, BONE, BOWL, STICK = "minecraft:air", "minecraft:bone", "minecraft:bowl", "minecraft:stick"
# 2026-12-17 第五轮实机：火腿那格 (-172, 64, -1)，碗落在 (-171.67, 64.125, 0.34)，相对那一格的西北下角 (0.33, 0.125, 1.34)
BOWL_MEASURED = (0.33, 0.125, 1.34)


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


def _playHam(drops, before=()):
    """start 摆好场地（玩家在 (0.5, 64, 0.5)，这一排从 (0, 64, 13) 起），假装火腿下面没了：火腿那格成了空气，drops 里的东西落在
    相对火腿那格西北下角的位置；再 collect。before：start 之前就在场地上的掉落物（世界坐标）。返回 (collect 的结果, before 的 id, drops 的 id)。"""
    world.reset()
    world.addPlayer("p1")
    T._run.clear()
    baseGame, basePos = world._Game, world._Pos

    def _Game(target):
        methods = dict(baseGame(target))
        methods["GetEntitiesInSquareArea"] = lambda entityId, low, high, dim: [       # 终点是坐标：终点那一格不在里面（和实机一样）
            eid for eid, entity in world.entities.items() if entity.get("type") == "minecraft:item" and eid not in world.destroyed
            and all(low[axis] <= entity["pos"][axis] < high[axis] for axis in range(3))]
        return methods

    def _Pos(target):
        methods = dict(basePos(target))
        methods["GetPos"] = lambda: world.entities[target]["pos"]
        return methods

    def _drop(name, pos):
        entityId = "drop%d" % len(world.entities)
        world.entities[entityId] = {"type": "minecraft:item", "pos": pos}
        world.itemEntities[entityId] = {"newItemName": name, "newAuxValue": 0, "count": 1}
        return entityId

    world._Game, world._Pos = _Game, _Pos
    try:
        old = [_drop(name, pos) for name, pos in before]
        assert T.mcdk_test_feast_support_start()["ok"] is True
        x, y, z = T._run["feast"]["positions"]["ham"]
        world.setBlock(x, y, z, AIR)
        fresh = [_drop(name, (x + dx, y + dy, z + dz)) for name, (dx, dy, dz) in drops]
        return T.mcdk_test_feast_support_collect(), old, fresh
    finally:
        world._Game, world._Pos = baseGame, basePos


def testTheHamsBowlInTheNextCellIsCountedAndSweptAway():
    """碗落在实机量到的地方（火腿那格 +z 隔壁那一格）：算进火腿的掉落、收场删掉；start 之前就在那一格的东西不算、不删；
    场地照原样（这里原来全是空气）放回，not_restored 是空的。"""
    result, old, fresh = _playHam([(BONE, (0.5, 0.125, 0.5)), (BOWL, BOWL_MEASURED)], before=[(STICK, (5.5, 64.2, 14.5))])
    ham = result["cases"]["ham"]
    assert ham["ok"] is True and ham["drops"] == {BONE: 1, BOWL: 1}, ham
    assert set(fresh) <= set(world.destroyed) and not set(old) & set(world.destroyed), (fresh, old, world.destroyed)
    assert result["not_restored"] == [] and T._run == {}, result["not_restored"]
    assert set(block["name"] for block in world.blocks.values()) == {AIR}, "场地放回原来的空气"


def testDropsAnywhereInTheRowsBandCountForTheirCase():
    """z 方向这一排前后各一格（_items 搜的那么宽）落的都算这一项的：骨头落在 -z 隔壁那一格的远端、碗落在 +z 隔壁那一格的远端。"""
    result, old, fresh = _playHam([(BONE, (0.5, 0.125, -0.9)), (BOWL, (0.5, 0.125, 1.95))])
    ham = result["cases"]["ham"]
    assert ham["ok"] is True and ham["drops"] == {BONE: 1, BOWL: 1}, ham
    assert set(fresh) <= set(world.destroyed), (fresh, world.destroyed)


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
