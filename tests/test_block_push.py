# -*- coding: utf-8 -*-
# runner: both
"""被活塞推就碎对照 JE：JE 的 PushReaction.DESTROY = 网易的 netease:redstone_property {"value": "break_on_push"}。

JE（原版 PistonBaseBlock.isPushable / moveBlocks）：DESTROY 的方块被推就碎、照战利品表掉东西（dropResources），格子变成空气。
FD 1.3.4 的 ModBlocks 里哪些是 DESTROY：feastProperties()（六种盛宴）和 half_tatami_mat 写明了；copy 原版方块的照原版那一个——
小麦（WHEAT：卷心菜、洋葱、番茄苗、稻、稻穗）、高草（TALL_GRASS：沙生灌木、六种野生作物、野生稻）、两种蘑菇（两种菌落）、
蛋糕（CAKE：四种派）原版都写了 pushReaction(DESTROY)；地上的番茄藤（tomatoes：Properties.of() 起、没写）和挂绳番茄（写明 NORMAL）、
copy 羊毛 / 地毯 / 栅栏 / 木桶 / 干草块 / 泥土 / 耕地 / 木板 / 砖块的都是 NORMAL（被推着走）。
沃土耕地上的原版作物（bp/netease_blocks/vanilla/）在 JE 里那一格就是原版的小麦 / 胡萝卜 / 土豆 / 甜菜根 / 火把花苗 / 火把花，都是 DESTROY。
VANILLA_PUSH 是原版 1.20.1 Blocks.java 里这些方块的写法（行号在注释里）；旁边有 JE 的源码（.refs/FarmersDelight）时从 ModBlocks 再推一遍对账。

网易：redstone_property 官方文档只认 break_on_push 一个值；不写的自定义方块被活塞推着走（2026-12-07 实机：苹果派、烤鸡、
野生胡萝卜、菌落都被推走了，闪亮沙拉、短榻榻米垫写了，被推就碎并掉出自己）。
例外：长榻榻米垫 JE 是 NORMAL，这边两半都 break_on_push（有意差异：只推走一半会剩下一个孤零零的头，docs/ARCHITECTURE.md「榻榻米垫与绳栅栏」）。
带方块实体、推不动的（厨锅、煎锅、炉灶、砧板、橱柜、篮子：JE 的 isPushable 最后一句 !hasBlockEntity）由 Server/Pistons 在
PistonActionServerEvent 里取消（tests/test_piston_push.py），不写这个组件。
"""
from __future__ import print_function

import os
import re

import blockkit
import fdtest

DESTROY, NORMAL = "DESTROY", "NORMAL"
BREAK = {"value": "break_on_push"}
# JE 里是 DESTROY 的（其余移植了的 JE 方块都是 NORMAL）
JE_DESTROY = frozenset(("cabbages", "onions", "budding_tomatoes", "rice", "rice_panicles", "sandy_shrub", "wild_rice", "brown_mushroom_colony",
                        "red_mushroom_colony", "half_tatami_mat") + blockkit.WILD_CROPS + blockkit.PIES + blockkit.FEASTS)
# 原版 1.20.1 Blocks.java（反编译源码）里 FD copy 的方块、沃土耕地上的原版作物：PushReaction
VANILLA_PUSH = {"WHEAT": DESTROY,               # 242
                "TALL_GRASS": DESTROY,          # 600
                "BROWN_MUSHROOM": DESTROY,      # 208-210
                "RED_MUSHROOM": DESTROY,        # 211
                "CAKE": DESTROY,                # 340
                "CARROTS": DESTROY, "POTATOES": DESTROY,           # 480、481
                "BEETROOTS": DESTROY, "TORCHFLOWER_CROP": DESTROY,  # 702、699
                "TORCHFLOWER": DESTROY,         # 195
                "PUMPKIN_STEM": DESTROY, "MELON_STEM": DESTROY,                       # 392-397
                "ATTACHED_PUMPKIN_STEM": DESTROY, "ATTACHED_MELON_STEM": DESTROY,     # 386-391
                "BRICKS": NORMAL, "OAK_PLANKS": NORMAL, "HAY_BLOCK": NORMAL, "WHITE_WOOL": NORMAL, "BROWN_CARPET": NORMAL,
                "WHITE_CARPET": NORMAL, "OAK_FENCE": NORMAL, "BARREL": NORMAL, "DIRT": NORMAL, "FARMLAND": NORMAL}
# 有意和 JE 不一样的：长榻榻米垫两半都被推就碎
ON_PURPOSE = frozenset(blockkit.oursOf("full_tatami_mat"))


def _javaReaction(javaName):
    if javaName in blockkit.VANILLA_CROPS:
        return VANILLA_PUSH[javaName]
    return DESTROY if javaName in JE_DESTROY else NORMAL


def testBlocksJavaDestroysWhenPushedBreakOnPushAndNoOthers():
    javaOf, wrong = blockkit.javaOf(), []
    for identifier, block in sorted(blockkit.blocks().items()):
        component = block["components"].get("netease:redstone_property")
        expected = _javaReaction(javaOf[identifier]) == DESTROY or identifier in ON_PURPOSE
        if component != (BREAK if expected else None):
            wrong.append("%s（JE %s 是 %s）：%r" % (str(identifier), javaOf[identifier], _javaReaction(javaOf[identifier]), component))
    assert not wrong, "被推就碎和 JE 对不上：\n" + "\n".join(wrong)


def testEveryBlockIsInTheTable():
    defined, listed = set(blockkit.blocks()), set(blockkit.javaOf())
    assert not defined - listed, "bp/netease_blocks 里有、表里没有（写进 blockkit 的 OURS / VANILLA_CROPS）：%s" % sorted(defined - listed)
    assert not listed - defined, "表里有、bp/netease_blocks 里没有：%s" % sorted(listed - defined)


def testUnpushableBlocksDoNotBreakEither():
    # 推不动的由 Server/Pistons 整个取消，带了 break_on_push 引擎就会先把它们推碎
    PistonPush = fdtest.load("Shared.Rules.PistonPush")
    for identifier, block in sorted(blockkit.blocks().items()):
        if PistonPush.unpushable(identifier):
            assert "netease:redstone_property" not in block["components"], identifier


def _javaPush():
    """{JE 注册名: PushReaction}：ModBlocks 里写明的 pushReaction（copy 之后再写的盖掉 copy 来的），feastProperties() 里的，
    copy(Blocks.X) 的照 VANILLA_PUSH，copy(ModBlocks.Y.get()) 的照 Y，都没有的是缺省 NORMAL。"""
    source = blockkit.readJava("registry", "ModBlocks.java")
    feast = re.search(r"Properties feastProperties\(\)\s*\{(.*?)\}", source, re.S).group(1)
    constants = dict(re.findall(r"(\w+)\s*=\s*BLOCKS\.register\(\s*\"(\w+)\"", source))
    found = {}
    for name, chunk in blockkit.javaRegistrations().items():
        explicit = re.findall(r"pushReaction\(PushReaction\.(\w+)\)", chunk)
        copied = re.search(r"copy\(Blocks\.(\w+)\)", chunk)
        copiedOwn = re.search(r"copy\(ModBlocks\.(\w+)\.get\(\)\)", chunk)
        if explicit:
            found[name] = explicit[-1]
        elif "feastProperties()" in chunk:
            found[name] = re.findall(r"pushReaction\(PushReaction\.(\w+)\)", feast)[-1]
        elif copied:
            found[name] = VANILLA_PUSH[copied.group(1)]
        elif copiedOwn:
            found[name] = found[constants[copiedOwn.group(1)]]
        else:
            found[name] = NORMAL
    return found


def testTheTableIsJavasOwn():
    if not os.path.isdir(blockkit.JE_SOURCE):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    derived = _javaPush()
    assert sorted(derived) == sorted(blockkit.JAVA_BLOCKS), sorted(set(derived) ^ set(blockkit.JAVA_BLOCKS))
    destroy = set(name for name, reaction in derived.items() if reaction == DESTROY)
    assert destroy == JE_DESTROY, "多出来的：%r；少了的：%r" % (sorted(destroy - JE_DESTROY), sorted(JE_DESTROY - destroy))
    assert derived["tomatoes"] == NORMAL and derived["tomatoes_on_rope"] == NORMAL and derived["full_tatami_mat"] == NORMAL


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
