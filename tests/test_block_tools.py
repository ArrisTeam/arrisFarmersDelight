# -*- coding: utf-8 -*-
# runner: both
"""用对工具挖得快对照 JE：JE 的 mineable/<工具> 方块标签 = 网易的 netease:tier（digger：斧是 hatchet、锄 hoe、镐 pickaxe、锹 shovel）。

JE：FD 1.3.4 生成的 data/minecraft/tags/blocks/mineable/axe.json、hoe.json、pickaxe.json、shovel.json 列着本模组的方块；在标签里的方块，
拿对应的工具挖用工具的速度（原版 DiggerItem.getDestroySpeed）。要不要对的工具才掉东西是另一回事（requiresCorrectToolForDrops）：
FD 里只有炉灶（copy 砖块，原版 Blocks.java:214 写了 requiresCorrectToolForDrops）要镐才掉，别的空手也掉。
刀的那一类（farmersdelight:mineable/knife）不是这里的事：netease:tier 的 digger 只认这四种工具（docs/ARCHITECTURE.md「和 JE 的出入」）。
网易（官方文档《自定义方块 JSON 组件》netease:tier）：digger 是"用这个工具挖时有速度加成"；destroy_special 缺省 false，true 时
"只有使用 digger 设置的工具进行挖掘才会产生掉落物"；level 是 destroy_special 为 true 时要的工具等级（木 / 金 0、石 1、铁 2、钻石 3）。
所以标签里的方块都写 digger、level 0，只有炉灶 destroy_special 是 true（任何镐都行，砖块要的是木镐起）。
硬度是 0 的（沙生灌木）一碰就碎，工具快不快没有差别，不写。
旁边有 JE 的数据（.refs/FarmersDelight 的 generated 资源）时，把四张标签再读一遍对账。
"""
from __future__ import print_function

import os
import re

import blockkit
import fdtest

DIGGERS = {"axe": "hatchet", "hoe": "hoe", "pickaxe": "pickaxe", "shovel": "shovel"}
# JE 的 mineable 标签里本模组的方块（JE 注册名，生成的 data/minecraft/tags/blocks/mineable/<工具>.json）
JE_MINEABLE = {
    "axe": ("wooden_basket", "bamboo_basket", "rope_fence", "rope_fence_gate", "cutting_board")
           + tuple("%s_crate" % crop for crop in blockkit.CRATE_CROPS) + tuple("%s_cabinet" % wood for wood in blockkit.CABINET_WOODS)
           + ("sandy_shrub",) + blockkit.FEASTS,
    "hoe": ("rice_bale", "straw_bale"),
    "pickaxe": ("stove", "cooking_pot", "skillet"),
    "shovel": ("organic_compost", "rich_soil", "rich_soil_farmland"),
}
# 要用对的工具才掉东西的（JE 注册名）：炉灶 copy(Blocks.BRICKS)
REQUIRES_TOOL = ("stove",)
VANILLA_REQUIRES_TOOL = ("BRICKS",)        # 原版 1.20.1 Blocks.java:214


def _hardness(components):
    """硬度（test_block_strength 守着它等于 JE 的）：旧格式 destroy_time，新格式 destructible_by_mining；不写的一碰就碎。"""
    if "minecraft:destroy_time" in components:
        return components["minecraft:destroy_time"]["value"]
    if "minecraft:destructible_by_mining" in components:
        return components["minecraft:destructible_by_mining"]["seconds_to_destroy"]
    return 0.0


def _expectedTier(javaName, components):
    """这个方块该写的 netease:tier；不该写返回 None。"""
    tools = [tool for tool, names in JE_MINEABLE.items() if javaName in names]
    if not tools or not _hardness(components):
        return None
    assert len(tools) == 1, (javaName, tools)
    return {"destroy_special": javaName in REQUIRES_TOOL, "digger": DIGGERS[tools[0]], "level": 0}


def testEveryBlockInJavasMineableTagsHasTheTierOfThatTool():
    javaOf, wrong = blockkit.javaOf(), []
    for identifier, block in sorted(blockkit.blocks().items()):
        components = block["components"]
        expected = _expectedTier(javaOf[identifier], components)
        if components.get("netease:tier") != expected:
            wrong.append("%s（JE %s）：写的 %r，应为 %r" % (str(identifier), javaOf[identifier], components.get("netease:tier"), expected))
    assert not wrong, "挖掘工具和 JE 的 mineable 标签对不上：\n" + "\n".join(wrong)


def testTheHardnessZeroShrubNeedsNoTool():
    assert _hardness(blockkit.components("arris:sandy_shrub")) == 0.0 and "netease:tier" not in blockkit.components("arris:sandy_shrub")


def testTheTableIsJavasOwn():
    folder = os.path.join(blockkit.JE_DATA, "minecraft", "tags", "blocks", "mineable")
    if not os.path.isdir(folder) or not os.path.isdir(blockkit.JE_SOURCE):
        print("跳过：没有 JE 的源码和数据（.refs/FarmersDelight）")
        return
    for tool, names in sorted(JE_MINEABLE.items()):
        values = blockkit.readJson(os.path.join(folder, tool + ".json"))["values"]
        ours = [value.split(":", 1)[1] for value in values if value.startswith("farmersdelight:")]
        assert len(ours) == len(values), "标签里有别的写法（#标签 / 别的命名空间）：%r" % values
        assert sorted(ours) == sorted(names), (tool, sorted(set(ours) ^ set(names)))
    knife = blockkit.readJson(os.path.join(blockkit.JE_DATA, "farmersdelight", "tags", "blocks", "mineable", "knife.json"))["values"]
    assert "farmersdelight:rice_bag" in knife, "刀的那一张是另一回事（这里不管）"
    requires = set()
    for name, chunk in blockkit.javaRegistrations().items():
        copied = re.search(r"copy\(Blocks\.(\w+)\)", chunk)
        if "requiresCorrectToolForDrops()" in chunk or (copied and copied.group(1) in VANILLA_REQUIRES_TOOL):
            requires.add(name)
    assert requires == set(REQUIRES_TOOL), sorted(requires)


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
