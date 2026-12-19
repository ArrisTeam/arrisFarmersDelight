# -*- coding: utf-8 -*-
# runner: both
"""精准采集挖掉的方块照它的战利品表掉，不掉方块自己（Server/MinedBlocks、Server/Straw + 生成的 Shared/Data/MinedDrops）

JE 农夫乐事的方块战利品表没有一张看精准采集；基岩版的精准采集不查战利品表、掉方块自己（连着 aux）：2026-12-19 第十九轮实机扫出 112 个方块能挖出藏着的阶段 /
样子。真的处理函数、真的注册表在假引擎上走（tests/minedkit.py，掉落物照引擎当场合堆）：
- 本包每一种方块、带方块态的换几个 aux，拿精准采集的镐（连最后一下把镐挖坏的）、精准采集的剪刀挖：地上正好是它的战利品表掉的，自己一个不剩；
  地上先躺着的同样的几叠一个不少；空手挖的照旧；创造模式什么都不掉；
- 剪刀剪的野生作物、沙地灌木还是它自己；刀收的稻穗是稻米，精准采集的刀也是；时运、稻草照旧只往上加，不会换两遍；
- 表掷不出来、东西造不出来时留着引擎掉的；
- 两份生成的表是最新的；每个方块该掉几个到几个和 loottest 按概率算的一样；JE 那边确实没有一张表看精准采集；
- 游戏内自检 Server/Debug/McdkMinedBlocksTest 在这里先跑一遍：全过、场地和玩家身上的放回了；处理函数不在时报得出来。
"""
from __future__ import print_function

import os
import subprocess
import sys

import blockkit
import dropkit
import fdtest
import loottest
import minedkit
import skilletkit
import undokit
from minedkit import BARE, KNIFE, SHEARS, SILK, mine, scene, world

Data = fdtest.load("Shared.Data.MinedDrops")
Cases = fdtest.load("Server.Debug.MinedCases")
Straw = fdtest.load("Server.Straw")
MinedBlocks = fdtest.load("Server.MinedBlocks")
PotItem = fdtest.load("Shared.Rules.PotItem")
SkilletRules = fdtest.load("Shared.Rules.SkilletRules")
Slicing = fdtest.load("Shared.Data.Slicing")
ColonyRules = fdtest.load("Shared.Rules.ColonyRules")

SILK_SHEARS, SILK_KNIFE = dict(SHEARS, enchantData=[(16, 1)]), dict(KNIFE, enchantData=[(16, 1)])
PANICLE, RICE, STRAW = "arris:rice_panicle", "arris:rice", "arris:straw"
# 挖掉的不照战利品表、test_mined_drops 另核的：厨锅、煎锅的表是空的，东西由脚本掉；菌落几龄一张表、剪刀只剪满龄的
BY_SCRIPT = (PotItem.POT, SkilletRules.SKILLET_BLOCK) + ColonyRules.COLONY_BLOCKS
BLOCKS = blockkit.blocks()
TABLES = dict((path, blockkit.readLoot(path)) for block in BLOCKS.values() for path in blockkit.lootPaths(block))


def _chances(name, tool=None):
    return loottest.evaluate(TABLES[blockkit.lootPaths(BLOCKS[name])[0]], tool)


def _outcomes(name, tool=None):
    """照战利品表这一下可能掉的：{物品: 可能的个数}，一个都不掉也写着 0。没写表的是它自己一个。"""
    if not blockkit.lootPaths(BLOCKS[name]):
        return {name: {1}}
    return dict((item, set(count for count, chance in chances.items() if chance > 0)) for item, chances in _chances(name, tool).items())


def _plus(before, more):
    """地上先躺着 before，又掉了 more：一共有什么（和 mine() 给的一个写法）。"""
    have = {}
    for item, aux, count in tuple(before) + tuple(more):
        have[(item, aux)] = have.get((item, aux), 0) + count
    return sorted(key + (count,) for key, count in have.items())


def _fits(ground, outcomes, before=()):
    """地上的 [(物品, aux, 个数)] 去掉先躺着的 before 以后，正好是 outcomes 里的一种。"""
    left = dict(((item, aux), count) for item, aux, count in ground)
    for item, aux, count in before:
        left[(item, aux)] = left.get((item, aux), 0) - count
    got = dict((item, left.pop((item, 0), 0)) for item in outcomes)
    return all(got[item] in counts for item, counts in outcomes.items()) and not any(left.values())


def _turnedOnly(name, block):
    """只有朝向、掉自己的：精准采集掉的带着朝向（捡起来和 aux 0 的叠得到一起），不换。"""
    return blockkit.hasStates(block) and name not in Data.TABLES and _outcomes(name) == {name: {1}}


def _blocks():
    return [(name, block) for name, block in sorted(BLOCKS.items()) if name not in BY_SCRIPT]


def _data(name):
    return skilletkit.EngineData() if "netease:block_entity" in BLOCKS[name]["components"] else None


def testSilkTouchGivesWhatTheLootTableGives():
    wrong = []
    for name, block in _blocks():
        outcomes = _outcomes(name)
        for aux in (0, 1, 3, 18) if blockkit.hasStates(block) else (0,):
            for tool, breaks in ((SILK, False), (SILK, True), (SILK_SHEARS, False)):
                for pile in (0, 5):
                    before = [(item, 0, pile) for item in sorted(outcomes) if pile] + ([(name, aux, pile)] if pile and (aux or name not in outcomes) else [])
                    scene(name, aux, _data(name), tool, breaks=breaks, lying=before)
                    ground = mine()
                    itself = _turnedOnly(name, block) or name in Data.SHEARED and (breaks or tool is SILK_SHEARS)      # 剪刀剪的、看不出是什么工具的
                    if not (ground == _plus(before, [(name, aux, 1)]) if itself else _fits(ground, outcomes, before)):
                        wrong.append((name, aux, tool["newItemName"], breaks, before, ground))
    assert not wrong, (len(wrong), wrong[:6])


def testOtherToolsAreLeftAlone():
    """空手、普通的剪刀：地上是战利品表掉的，一样东西都没有换过。"""
    for name, _block in _blocks():
        if name in Slicing.pieSliceItems:
            continue
        for tool in (BARE, SHEARS):
            scene(name, 0, _data(name), tool)
            assert _fits(mine(), _outcomes(name, tool and tool["newItemName"])) and not world.destroyed, (name, tool, dropkit.ground(world))


def testCreativeDropsNothing():
    for name in sorted(Data.TABLES):
        scene(name, 0, _data(name), SILK, creative=True)
        assert mine() == [], name


def testAPanicleIsRiceOnlyForAKnife():
    for tool, wanted in ((SILK, [(PANICLE, 0, 1)]), (BARE, [(PANICLE, 0, 1)]), (KNIFE, [(RICE, 0, 1), (STRAW, 0, 1)]), (SILK_KNIFE, [(RICE, 0, 1), (STRAW, 0, 1)])):
        for before in ((), ((PANICLE, 0, 4),)):
            scene(Straw.RIPE_PANICLE, 0, None, tool, lying=before)
            assert mine() == _plus(before, wanted), (tool, before, dropkit.ground(world))


def testFortuneAndStrawOnlyAddToIt():
    """精准采集和时运附不到一把工具上（两边都互斥），命令能给：卷心菜照表掉，时运的种子只往上加；刀收的沃土小麦多一根稻草。"""
    for _again in range(60):
        scene("arris:cabbages_stage7", 0, None, dict(SILK, enchantData=[(16, 1), (18, 3)]))
        assert _fits(mine(), {"arris:cabbage": {1}, "arris:cabbage_seeds": set(range(1, 8))}), dropkit.ground(world)
        scene("arris:rich_soil_wheat7", 0, None, SILK_KNIFE)
        assert _fits(mine(), {"minecraft:wheat": {1}, "minecraft:wheat_seeds": {0, 1, 2, 3}, STRAW: {1}}), dropkit.ground(world)


def testWithoutARollOrADropTheEnginesOneStays():
    class Refusing(object):
        @staticmethod
        def CreateEngineItemEntity(_item, _dimensionId, _pos):
            return None
    helper, realLoot = fdtest.load("Server.Helpers.MinedDrops"), world._Loot
    realSystem = helper.System
    for name, aux in (("arris:cabbages_stage3", 0), ("arris:oak_cabinet", 18)):
        for module, attribute, fake in ((world, "_Loot", lambda target: {"GetLootItems": lambda *args: None}), (helper, "System", Refusing)):
            setattr(module, attribute, fake)
            try:
                scene(name, aux, _data(name), SILK)
                assert mine() == [(name, aux, 1)], (name, attribute, dropkit.ground(world))
            finally:
                world._Loot, helper.System = realLoot, realSystem


def testTheTablesAreCurrent():
    tool = os.path.join(fdtest.ROOT, "tools", "gen_mined_drops.py")
    code = subprocess.call(([sys.executable] if sys.version_info[0] == 3 else ["py", "-3"]) + ["-B", tool, "--check"], cwd=fdtest.ROOT)
    assert code == 0, "方块的战利品表变了：py -3 tools/gen_mined_drops.py 重新生成 Shared/Data/MinedDrops.py 和 Server/Debug/MinedCases.py"


def testTheCasesAreTheTablesRanges():
    assert sorted(Cases.CASES) == sorted(list(Data.TABLES) + [Straw.RIPE_PANICLE])
    for name, wanted in Cases.CASES.items():
        assert wanted == dict((item, loottest.spread(dist)) for item, dist in _chances(name).items()), (name, wanted)
    assert sorted(Cases.TURNED) == sorted(name for name in Cases.CASES if blockkit.hasStates(BLOCKS[name]))
    assert all(_outcomes(name, "minecraft:shears") == {name: {1}} != _outcomes(name) for name in Data.SHEARED) and len(Data.SHEARED) == 8


def testNoJavaLootTableLooksAtSilkTouch():
    folder = os.path.join(blockkit.JE_DATA, "farmersdelight", "loot_tables", "blocks")
    if not os.path.isdir(folder):
        print("没有 .refs/FarmersDelight：JE 的战利品表没核")
        return
    names = sorted(name for name in os.listdir(folder) if name.endswith(".json"))
    assert len(names) > 90
    for name in names:
        with open(os.path.join(folder, name)) as handle:
            assert "silk_touch" not in handle.read(), name


def _selfTest():
    world.reset()
    world.contents.clear()
    dropkit.selftest(world, skilletkit.EngineData)
    held = {"newItemName": "minecraft:stick", "newAuxValue": 0, "count": 5}
    world.addPlayer("p1", hand=dict(held), creative=True, pos=(0.5, 64.0, 5.5))
    world.flying.add("p1")
    watch = undokit.Watch(fdtest.load("Server.Debug.SceneUndo"), undokit.fakeWorld(world))
    try:
        report = fdtest.load("Server.Debug.McdkMinedBlocksTest").mcdk_test_mined_blocks()
    finally:
        watch.close()
    assert watch.cells and not watch.wrong(), watch.wrong()
    player = world.players["p1"]
    assert player["hand"] == held and player["creative"] is True and "p1" in world.flying and dropkit.ground(world) == [], player
    return report


def testTheInGameSelfTestRunsCleanHere():
    report = _selfTest()
    assert report["ok"] is True and report["wrong"] == [] and report["not_placed"] == [] and report["not_restored"] == [] and report["left"] == [], report
    assert report["mined"] == len(Cases.CASES) + len(Cases.TURNED) + 2 * len(Data.SHEARED) + 2 == 195, report


def testTheInGameSelfTestSeesTheOldWay():
    """精准采集还掉方块自己：除了 aux 0 的橱柜、两种捆、榻榻米（掉的就是它自己），全报出来。"""
    real = MinedBlocks.ReplaceDrops, Straw.ReplaceDrops
    MinedBlocks.ReplaceDrops = Straw.ReplaceDrops = lambda *args: None
    try:
        report = _selfTest()
    finally:
        MinedBlocks.ReplaceDrops, Straw.ReplaceDrops = real
    silk = sorted((row["block"], row["aux"]) for row in report["wrong"] if row["tool"] == "silk")
    right = [name for name, wanted in Cases.CASES.items() if wanted == {name: (1, 1)}]
    assert len(right) == 14, right
    assert report["ok"] is False and silk == sorted([(name, 0) for name in Cases.CASES if name not in right] + [(name, 1) for name in Cases.TURNED]), silk


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
