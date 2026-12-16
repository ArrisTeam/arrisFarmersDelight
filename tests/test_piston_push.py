# -*- coding: utf-8 -*-
# runner: both
"""活塞推不动、粘性活塞拉不走的方块（Shared/Rules/PistonPush.py）：JE 里带方块实体的那些（原版 PistonBaseBlock.isPushable 的 !state.hasBlockEntity()）。

名单对着 JE：本包的全部方块里，推不动的正好是 EXPECTED 这 18 个（厨锅、煎锅、点着 / 熄着的炉灶、砧板、11 种橱柜、竹篮、木篮）；
有 .refs 时从 JE 的源码再推一遍对账（ModBlocks 里注册成 EntityBlock 类的方块，加上 ModBlockEntityTypes 列着的，换成本包的名字）。
名单用的是活的表：下游往 StoveList、cabinetList、basketList、砧板站点的方块表里追加的方块一样推不动。
"""
from __future__ import print_function

import io
import json
import os
import re

import fdtest

PistonPush = fdtest.load("Shared.Rules.PistonPush")
Cooking = fdtest.load("Shared.Data.Cooking")
Blocks = fdtest.load("Shared.Data.Blocks")
CuttingStation = fdtest.load("Shared.Rules.CuttingStation")
Tags = fdtest.load("Shared.Data.Tags")
ItemTags = fdtest.load("Shared.Rules.ItemTags")

CABINETS = ["arris:%s_cabinet" % wood for wood in ("oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove", "cherry", "bamboo",
                                                   "crimson", "warped")]
EXPECTED = frozenset(["arris:cooking_pot", "arris:skillet", "arris:stove", "arris:stove_extinguish", "arris:cutting_board", "arris:basket",
                      "arris:wooden_basket"] + CABINETS)
# JE 的注册名 -> 本包的方块：竹篮这边叫 arris:basket；JE 的炉灶是一个方块（点没点着是 LIT 状态），这边点着、熄着是两个方块
JE_TO_OURS = {"bamboo_basket": ("arris:basket",), "stove": ("arris:stove", "arris:stove_extinguish")}
# 帆布告示牌（JE 里也带方块实体：立着的、挂墙的、悬挂的、挂墙悬挂的，17 色各一套）整套没做，见 docs/ARCHITECTURE.md「和 JE 的出入」
NOT_PORTED = re.compile(r"canvas_(wall_)?sign$")
JE = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "java", "vectorwing", "farmersdelight", "common")
BLOCKS_DIR = os.path.join(fdtest.BP, "netease_blocks")


def _identifiers():
    """bp/netease_blocks 下（含子目录）全部方块的标识。"""
    found = set()
    for root, _dirs, files in os.walk(BLOCKS_DIR):
        for name in files:
            if name.endswith(".json"):
                with io.open(os.path.join(root, name), encoding="utf-8-sig") as handle:
                    found.add(json.load(handle)["minecraft:block"]["description"]["identifier"])
    return found


def testExactlyTheBlocksWithABlockEntityInJavaAreUnpushable():
    ours = _identifiers()
    assert EXPECTED <= ours, "名单里的方块本包都要有：%r" % sorted(EXPECTED - ours)
    wrong = sorted(name for name in ours if PistonPush.unpushable(name) != (name in EXPECTED))
    assert not wrong, "推不推得动和 JE 对不上：%r" % wrong
    for name in ("minecraft:stone", "minecraft:obsidian", "minecraft:chest", "minecraft:piston", "minecraft:air"):
        assert not PistonPush.unpushable(name), "原版的方块引擎自己管：%s" % name


def testOneIsEnoughAndTheRestIsNotEvenRead():
    read = []

    def names(sequence):
        for name in sequence:
            read.append(name)
            yield name
    assert PistonPush.anyUnpushable(names(["minecraft:stone", "arris:cooking_pot", "minecraft:dirt"])) is True
    assert read == ["minecraft:stone", "arris:cooking_pot"], "碰到第一个推不动的就停，后面的名字不再取：%r" % read
    assert PistonPush.anyUnpushable(["minecraft:stone", "arris:apple_pie", "arris:tatami"]) is False
    assert PistonPush.anyUnpushable([]) is False


def testBlocksOtherModsAppendToTheLiveTablesAreUnpushableToo():
    for table, name in ((Cooking.StoveList, "mymod:stove"), (Blocks.cabinetList, "mymod:cabinet"), (Blocks.basketList, "mymod:basket"),
                        (CuttingStation.BOARD_BLOCKS, "mymod:board")):
        assert not PistonPush.unpushable(name), name
        table.append(name)
        try:
            assert PistonPush.unpushable(name), "下游追加进 %s 的方块也推不动" % name
        finally:
            table.remove(name)
        assert not PistonPush.unpushable(name), name


class _CabinetTag(object):
    def ready(self):
        return True

    def blocksOf(self, tag):
        return ["crabbersdelight:palm_cabinet"] if tag == Tags.CABINETS else None


def testADownstreamCabinetInTheCabinetTagIsUnpushable():
    """能力 cabinets：下游登记进方块标签 farmersdelight:cabinets（含 cabinets/wooden）的柜子也推不动（JE 里它也是 CabinetBlock）。"""
    assert not PistonPush.unpushable("crabbersdelight:palm_cabinet")
    ItemTags.setPort("server", _CabinetTag())
    try:
        assert PistonPush.unpushable("crabbersdelight:palm_cabinet")
        assert not PistonPush.unpushable("crabbersdelight:palm_planks")
    finally:
        ItemTags.setPort("server", None)
    assert not PistonPush.unpushable("crabbersdelight:palm_cabinet")


def _read(*parts):
    with io.open(os.path.join(JE, *parts), encoding="utf-8") as handle:
        return handle.read()


def _entityBlockClasses():
    """FD 自己的方块类里是 EntityBlock 的：extends BaseEntityBlock、implements 里写了 EntityBlock，或者父类是这样的 FD 类。"""
    parents, found = {}, set()
    for name in os.listdir(os.path.join(JE, "block")):
        if not name.endswith(".java"):
            continue
        match = re.search(r"class\s+(\w+)\s+extends\s+(\w+)([^{]*)\{", _read("block", name))
        if match:
            parents[match.group(1)] = match.group(2)
            if match.group(2) == "BaseEntityBlock" or re.search(r"\bEntityBlock\b", match.group(3)):
                found.add(match.group(1))
    grown = True
    while grown:
        grown = False
        for cls, parent in parents.items():
            if cls not in found and parent in found:
                found.add(cls)
                grown = True
    return found


def testTheListIsJavasOwn():
    if not os.path.isdir(JE):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    registered = dict((const, (name, cls)) for const, name, cls in
                      re.findall(r"(\w+)\s*=\s*BLOCKS\.register\(\s*\"(\w+)\"\s*,\s*\(\)\s*->\s*new\s+(\w+)\(", _read("registry", "ModBlocks.java")))
    classes = _entityBlockClasses()
    byClass = set(name for name, cls in registered.values() if cls in classes)
    byType = set(registered[const][0] for const in re.findall(r"ModBlocks\.(\w+)\.get\(\)", _read("registry", "ModBlockEntityTypes.java")))
    assert {"stove", "cooking_pot", "skillet", "cutting_board", "wooden_basket", "bamboo_basket", "mangrove_cabinet"} <= byClass, sorted(byClass)
    assert "mangrove_cabinet" not in byType, "红树木橱柜 ModBlockEntityTypes 漏写了，可它是 CabinetBlock（EntityBlock），照样推不动"
    assert len([name for name in byType if NOT_PORTED.search(name)]) == 68, "JE 的帆布告示牌：4 种 x 17 色"
    assert not [name for name in _identifiers() if NOT_PORTED.search(name)], "做了帆布告示牌就要把它算进名单"
    ours = set()
    for name in (byClass | byType):
        if not NOT_PORTED.search(name):
            ours.update(JE_TO_OURS.get(name, ("arris:" + name,)))
    assert ours == EXPECTED, "多出来的：%r；少了的：%r" % (sorted(ours - EXPECTED), sorted(EXPECTED - ours))


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
