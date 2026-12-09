# -*- coding: utf-8 -*-
# runner: both
"""生物寻路把盛宴、派、篮子当障碍（对照表 B-216、B-243；篮子是同一个毛病）：JE 的 FeastBlock（java:170-173）/ PieBlock（java:204-207）/
BasketBlock（java:171-174）isPathfindable 一律假，原版 1.20.1 WalkNodeEvaluator.getBlockPathTypeRaw（java:534-535）据此把这一格当 BLOCKED
（不从这一格穿过去，上面那格算能站的地面）。网易的 netease:pathable（官方文档：value 缺省 false；true 寻路时当空气，false 当障碍物、可在上方行走）照 JE 写 false。
不写的时候引擎按什么算没核实（Strata 知识库：和原版 BedBlock / SlabBlock::checkIsPathable 是同一个判定点；原版基岩的蛋糕、地毯答的是可走），
所以照 JE 明着写上。读回来的值由游戏内自检 Server/Debug/McdkFeastTest.mcdk_test_feast_pathable 读（GetBlockBasicInfo 的 pathable；
2026-12-09 实机：37 个盛宴 / 派方块读回都是 False）；生物真的绕不绕没量。篮子两种：JE 的 bamboo_basket 是这边的 arris:basket，wooden_basket 同名。
旁边有 JE 的源码（.refs/FarmersDelight）时再核一遍那三个类确实返回 false。
"""
from __future__ import print_function

import io
import os
import re

import blockkit
import fdtest

OBSTACLE = {"value": False}
BASKETS = ("wooden_basket", "bamboo_basket")


def _foodBlocks():
    names = []
    for javaName in blockkit.PIES + blockkit.FEASTS:
        names += blockkit.oursOf(javaName)
    return names


def _baskets():
    names = []
    for javaName in BASKETS:
        names += blockkit.oursOf(javaName)
    return names


def testEveryFeastAndPieBlockIsAnObstacleForPathfinding():
    blocks = blockkit.blocks()
    names = _foodBlocks()
    assert len(names) == 37
    wrong = [name for name in names if blocks[name]["components"].get("netease:pathable") != OBSTACLE]
    assert not wrong, wrong


def testBothBasketsAreObstaclesForPathfinding():
    blocks = blockkit.blocks()
    assert _baskets() == ["arris:wooden_basket", "arris:basket"]
    wrong = [name for name in _baskets() if blocks[name]["components"].get("netease:pathable") != OBSTACLE]
    assert not wrong, wrong


def testNoOtherBlockIsMadeAnObstacleThisWay():
    expected = set(_foodBlocks()) | set(_baskets())
    others = sorted(name for name, block in blockkit.blocks().items()
                    if block["components"].get("netease:pathable") == OBSTACLE and name not in expected)
    assert others == [], others


def testJavasFeastPieAndBasketBlocksSayTheyAreNotPathfindable():
    root = blockkit.JE_SOURCE
    if not os.path.isdir(root):
        print("  （没有 .refs/FarmersDelight，跳过对照 JE 源码）")
        return
    for name in ("FeastBlock.java", "PieBlock.java", "BasketBlock.java"):
        source = io.open(os.path.join(root, "block", name), encoding="utf-8").read()
        found = re.search(r"boolean isPathfindable\([^)]*\)\s*\{\s*return (\w+);", source)
        assert found and found.group(1) == "false", name


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
