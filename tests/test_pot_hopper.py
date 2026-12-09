# -*- coding: utf-8 -*-
# runner: both
"""厨锅接漏斗（bp/netease_blocks/arris_cooking_pot.json 的 netease:block_container.hopper）对照 JE（对照表 B-097）。

JE（CookingPotBlockEntity.getCapability + CookingPotItemHandler）：方块上面（UP，以及不分面的 null）给"输入"那一份，别的五个面（下面、四个侧面）
给"输出"那一份。输入那份只往原料格 0-5 放、也只从 0-5 取；输出那份只往容器格 7 放、只从成品格 8 取。所以上面的漏斗往原料格放，侧面的漏斗
往容器格放（什么东西都收：ItemStackHandler 的 isItemValid 没改写），下面的漏斗只抽成品格。
这边的格子（Shared/Rules/CookingPotBook）：0-5 食材、6 容器、7 成品；JE 的展示格 6 在这边是方块实体数据里的预览槽，不在引擎容器里。

基岩的字段（官方文档《自定义容器》的 hopper 字段，3.8 的更新说明，Strata 知识库反编译的 NeteaseContainerBlockActor::canPushInItem /
canPullOutItem 与 NeteaseBlockContainerComponentDescription::initializeFromNetwork）：
- input 为真时按 input_slot 收：[{face: 面, slot: [格…]}]，引擎按 (格, 面) 查——表里没有这个面就拒，这个面的 slot 是空表就那个面全收；
- output 为真时按 output_slot 出：一张格号表（不分面：canPullOutItem 不看面；漏斗只从它上面那个容器抽，所以就是"下面的漏斗"）。
面的编号照基岩的 Facing（0 下、1 上、2 北、3 南、4 西、5 东），给的是"容器被碰到的那个面"：反编译的原版熔炉 canPushInItem 只让面 1 进 0 号格
（上面的漏斗进原料），canPullOutItem 只让面 0 出。这两条都还没在游戏里量过：游戏内自检 Server/Debug/McdkPotHopperTest 看上面漏斗里的
胡萝卜落在哪一格就知道面怎么编（落进 0-5 = 照上面写的；落进 6 号格 = 引擎给的是漏斗自己的朝向，表要上下对调）。
"""
from __future__ import print_function

import io
import json
import os
import re

import fdtest

POT_JSON = os.path.join(fdtest.ROOT, "bp", "netease_blocks", "arris_cooking_pot.json")
HANDLER = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "java", "vectorwing", "farmersdelight", "common", "block",
                       "entity", "inventory", "CookingPotItemHandler.java")
Book = fdtest.load("Shared.Rules.CookingPotBook")

DOWN, UP, SIDES = 0, 1, (2, 3, 4, 5)
# JE 的格号 -> 这边的格号（展示格 6 不在引擎容器里）
JE_TO_OURS = dict([(index, index) for index in range(6)] + [(7, Book.VESSEL_SLOT), (8, Book.RESULT_SLOT)])
INGREDIENTS = list(range(Book.INPUT_SLOTS))
# JE 推出来的表：每个面的漏斗能往哪几格放；下面的漏斗能抽哪几格
JE_INSERT = dict([(UP, INGREDIENTS), (DOWN, [Book.VESSEL_SLOT])] + [(face, [Book.VESSEL_SLOT]) for face in SIDES])
JE_EXTRACT_BELOW = [Book.RESULT_SLOT]


def _hopper():
    with io.open(POT_JSON, encoding="utf-8") as handle:
        block = json.load(handle)
    return block["minecraft:block"]["components"]["netease:block_container"].get("hopper")


def testTheHopperFieldFollowsJavasItemHandler():
    hopper = _hopper()
    assert hopper, "没写 hopper 字段：引擎当全通（2026-12-07 实机：上、侧的漏斗往哪一格都放，下面的漏斗把食材、碗、成品全抽走）"
    assert hopper.get("input") is True and hopper.get("output") is True
    faces = {}
    for entry in hopper["input_slot"]:
        assert entry["face"] not in faces, "同一个面写了两次：%r" % (entry,)
        faces[entry["face"]] = sorted(entry["slot"])
    assert faces == JE_INSERT, faces
    assert sorted(hopper["output_slot"]) == JE_EXTRACT_BELOW, "output_slot 是一张格号表（3.8 更新说明的写法），只出成品格"


def testEveryFaceIsListedSoNoFaceFallsBackToAllSlots():
    """input_slot 里没写的面引擎拒（反编译：按面查不到就不收），写了面却给空 slot 表是那个面全收——六个面都写、每个面都给格子。"""
    entries = _hopper()["input_slot"]
    assert sorted(entry["face"] for entry in entries) == [DOWN, UP] + list(SIDES)
    assert all(entry["slot"] for entry in entries)


def testTheTableIsRederivedFromJavasSource():
    """旁边有 JE 的源码时，从 CookingPotItemHandler 重新读一遍格号和分面：上面（和 null）进出原料格，别的面进容器格、出成品格。"""
    if not os.path.exists(HANDLER):
        print("跳过：没有 .refs/FarmersDelight")
        return
    with io.open(HANDLER, encoding="utf-8") as handle:
        source = handle.read()
    constants = dict((name, int(value)) for name, value in re.findall(r"int (SLOTS_INPUT|SLOT_CONTAINER_INPUT|SLOT_MEAL_OUTPUT) = (\d+);", source))
    assert constants == {"SLOTS_INPUT": 6, "SLOT_CONTAINER_INPUT": 7, "SLOT_MEAL_OUTPUT": 8}, constants
    insert = re.search(r"insertItem\(.*?\n(.*?)\n\t}", source, re.S).group(1)
    extract = re.search(r"extractItem\(.*?\n(.*?)\n\t}", source, re.S).group(1)
    for body, other in ((insert, "slot == SLOT_CONTAINER_INPUT"), (extract, "slot == SLOT_MEAL_OUTPUT")):
        assert "side == null || side.equals(Direction.UP)" in body and "slot < SLOTS_INPUT" in body and other in body, body
    upper = [JE_TO_OURS[index] for index in range(constants["SLOTS_INPUT"])]
    assert JE_INSERT[UP] == upper
    assert all(JE_INSERT[face] == [JE_TO_OURS[constants["SLOT_CONTAINER_INPUT"]]] for face in (DOWN,) + SIDES)
    assert JE_EXTRACT_BELOW == [JE_TO_OURS[constants["SLOT_MEAL_OUTPUT"]]]


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
