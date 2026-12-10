# -*- coding: utf-8 -*-
# runner: both
"""被流水冲掉对照 JE：网易的 netease:water_destory {"value": true}（官方文档的拼写就是 destory）。

JE（原版 FlowingFluid.canSpreadTo / canHoldFluid / spreadTo，WaterFluid.beforeDestroyingBlock）：流水流得进的格子，原来的方块照战利品表
掉东西（Block.dropResources），换成水。流得进去要：方块不是 LiquidBlockContainer（SimpleWaterloggedBlock 的方块是含水，流水不冲它），
也不 blocksMotion——BlockBehaviour.calculateSolid（:639-658）：forceSolidOn 的算实心；没有碰撞箱的不算；碰撞箱的外接盒三边平均
≥ 0.7291666 或者高满一格的算。FD 1.3.4 里被冲掉的：照抄小麦的作物和地上的番茄藤、挂绳番茄、稻穗（noCollission）、沙生灌木和六种
野生作物（照抄高草）、两种菌落（照抄蘑菇）、帆布地毯（1 像素高）、长短榻榻米垫（2 像素高：(1 + 0.125 + 1) / 3 = 0.708）；
沃土耕地上的原版作物同原版作物。冲不掉的：会含水的（厨锅、煎锅、砧板、两种篮子、安全网、绳子、绳栅栏、稻苗（LiquidBlockContainer）、
野生稻）、forceSolidOn 的（四种派照抄蛋糕、六种盛宴 feastProperties、绳栅栏门照抄橡木栅栏）、整格的和 15 像素高的沃土耕地。
VANILLA_* 是原版 1.20.1 源码里用到的几条（行号在注释里）；旁边有 JE 的源码（.refs/FarmersDelight）时从 ModBlocks 和方块类再推一遍对账。

网易：自定义方块不写这个组件时流水冲不掉、也不进它的液体层（2026-12-07 实机：卷心菜、洋葱、番茄苗、番茄藤、野生胡萝卜、菌落、帆布地毯、
短垫都不动；对照的原版小麦、地毯被冲掉并掉落）。官方文档：写 true 的方块"无法摆放在水源和流水方块中，会被流水摧毁；可以在方块的
loottable 中设置被水流摧毁后的掉落物"。2026-12-09 实机（Server/Debug/McdkBlockPropsTest 的 water、may_place 两项）：写了的被冲掉、照战利品表
掉东西；MayPlace 说放不进水源格（JE 能放，见 docs/ARCHITECTURE.md「和 JE 的出入」）。
稻苗、野生稻本来就长在水里（JE 也是含水的方块），不写。
"""
from __future__ import print_function

import os
import re

import blockkit
import fdtest

DESTROYED = {"value": True}
# JE 里被流水冲掉的（JE 注册名）
JE_WASHED = frozenset(("cabbages", "onions", "budding_tomatoes", "tomatoes", "tomatoes_on_rope", "rice_panicles", "sandy_shrub",
                       "brown_mushroom_colony", "red_mushroom_colony", "canvas_rug", "full_tatami_mat", "half_tatami_mat") + blockkit.WILD_CROPS)
# 沃土耕地上的原版作物：原版小麦 / 胡萝卜 / 土豆 / 甜菜根 / 火把花苗（Blocks.java 242、480、481、702、699）和火把花（195）都 noCollission
VANILLA_WASHED = frozenset(blockkit.VANILLA_CROPS)
# 原版 1.20.1：FD copy 的方块里 forceSolidOn 的、noCollission 的；会含水的方块类；FD 的类直接继承的原版类的形状
VANILLA_FORCE_SOLID = ("CAKE", "OAK_FENCE")                                        # Blocks.java 340、317
VANILLA_NO_COLLISION = ("WHEAT", "TALL_GRASS", "BROWN_MUSHROOM", "RED_MUSHROOM")   # Blocks.java 242、600、208、211
VANILLA_WATERLOGGED = ("CrossCollisionBlock", "IronBarsBlock")                     # CrossCollisionBlock.java:21 implements SimpleWaterloggedBlock
VANILLA_SHAPES = {"FarmBlock": (0.0, 0.0, 0.0, 16.0, 15.0, 16.0)}                  # FarmBlock.java:32（getShape 就是碰撞）
FULL = (0.0, 0.0, 0.0, 16.0, 16.0, 16.0)


def _washed(javaName):
    return javaName in (VANILLA_WASHED if javaName in blockkit.VANILLA_CROPS else JE_WASHED)


def testBlocksFlowingWaterWashesAwayInJavaHaveWaterDestoryAndNoOthers():
    javaOf, wrong = blockkit.javaOf(), []
    for identifier, block in sorted(blockkit.blocks().items()):
        component = block["components"].get("netease:water_destory")
        if component != (DESTROYED if _washed(javaOf[identifier]) else None):
            wrong.append("%s（JE %s %s）：%r" % (str(identifier), javaOf[identifier], "被冲掉" if _washed(javaOf[identifier]) else "冲不掉",
                                               component))
    assert not wrong, "被流水冲掉和 JE 对不上：\n" + "\n".join(wrong)


def testRiceGrowsInWaterAndKeepsItsWater():
    for identifier in blockkit.oursOf("rice") + blockkit.oursOf("wild_rice"):
        components = blockkit.components(identifier)
        assert "netease:water_destory" not in components, identifier
        assert components["netease:water_only"] == {"value": True} and components["netease:water_source"] == {"value": True}, identifier


def _solid(box):
    """原版 BlockBehaviour.calculateSolid 对一个碰撞箱（像素）的判法：外接盒三边平均 ≥ 0.7291666666666666 格，或者高满一格。"""
    sizes = [(box[axis + 3] - box[axis]) / 16.0 for axis in range(3)]
    return sum(sizes) / 3.0 >= 0.7291666666666666 or sizes[1] >= 1.0


def _classFacts(className):
    """(会不会含水, 碰撞箱)：顺着 FD 的方块类往父类找，implements SimpleWaterloggedBlock / LiquidBlockContainer 的含水；
    自己改了形状（getShape / getCollisionShape）的取它的 SHAPE = Block.box(…)（写成数组、拼起来的给 None：用到它时再说）；
    走到原版的类为止（VANILLA_WATERLOGGED 含水，VANILLA_SHAPES 有形状，别的是整格）。"""
    box = False
    while True:
        path = os.path.join(blockkit.JE_SOURCE, "block", className + ".java")
        if not os.path.isfile(path):
            return className in VANILLA_WATERLOGGED, (VANILLA_SHAPES.get(className, FULL) if box is False else box)
        text = blockkit.readJava("block", className + ".java")
        declaration = re.search(r"class\s+%s\s+extends\s+(\w+)([^{]*)\{" % className, text)
        if re.search(r"\b(SimpleWaterloggedBlock|LiquidBlockContainer)\b", declaration.group(2)):
            return True, None
        if box is False and re.search(r"VoxelShape\s+(getShape|getCollisionShape)\(", text):
            shape = re.search(r"VoxelShape\s+SHAPE\s*=\s*Block\.box\(([^)]*)\)", text)
            box = tuple(float(value.strip().rstrip("D")) for value in shape.group(1).split(",")) if shape else None
        className = declaration.group(1)


def _javaWashed():
    """{JE 注册名}：从 ModBlocks（属性：forceSolidOn、noCollission、copy 的原版方块）和方块类（含水、形状）推出来被流水冲掉的。"""
    source = blockkit.readJava("registry", "ModBlocks.java")
    feast = re.search(r"Properties feastProperties\(\)\s*\{(.*?)\}", source, re.S).group(1)
    constants = dict(re.findall(r"(\w+)\s*=\s*BLOCKS\.register\(\s*\"(\w+)\"", source))
    facts, washed = {}, set()
    for name, chunk in blockkit.javaRegistrations().items():
        props = chunk + (feast if "feastProperties()" in chunk else "")
        copied = re.search(r"copy\(Blocks\.(\w+)\)", chunk)
        own = re.search(r"copy\(ModBlocks\.(\w+)\.get\(\)\)", chunk)
        parent = facts[constants[own.group(1)]] if own else (False, False)
        forceSolid = "forceSolidOn()" in props or bool(copied and copied.group(1) in VANILLA_FORCE_SOLID) or parent[0]
        noCollision = "noCollission()" in props or bool(copied and copied.group(1) in VANILLA_NO_COLLISION) or parent[1]
        facts[name] = (forceSolid, noCollision)
        waterlogged, box = _classFacts(re.search(r"new\s+(\w+)\(", chunk).group(1))
        if waterlogged or forceSolid:
            continue
        if noCollision:
            washed.add(name)
            continue
        assert box is not None, "%s 的碰撞箱推不出来（类里的形状不是单个 Block.box）" % name
        if not _solid(box):
            washed.add(name)
    return washed


def testTheTableIsJavasOwn():
    if not os.path.isdir(blockkit.JE_SOURCE):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    derived = _javaWashed()
    assert derived == JE_WASHED, "多出来的：%r；少了的：%r" % (sorted(derived - JE_WASHED), sorted(JE_WASHED - derived))
    # 几个边界：稻苗是 LiquidBlockContainer、野生稻含水、派 / 盛宴 / 绳栅栏门 forceSolidOn、沃土耕地 15 像素高算实心
    assert not derived & set(["rice", "wild_rice", "apple_pie", "roast_chicken_block", "rope_fence_gate", "rich_soil_farmland", "safety_net"])


# JE 里会含水的方块：玩家放进水源格时水留着（SimpleWaterloggedBlock 的 getStateForPlacement：WATERLOGGED = 那一格的流体是水源 Fluids.WATER，
# 流水不算），拆掉以后那一格还是水源。网易：netease:water_source（官方文档《自定义含水方块》："是否在水源方块中表现为含水"；
# 水稻、野生稻就是靠它，2026-12-07 实机：水里的稻苗拆掉以后那一格是水源）。这一波照 JE 补了篮子、木篮、绳子、安全网、煎锅（对照表 A-188、A-208、A-225、B-108），
# 后来又补了厨锅（CookingPotBlock）、砧板（CuttingBoardBlock）、绳栅栏（RopeFenceBlock extends 原版 CrossCollisionBlock）（对照表 B-053、B-158、A-232）。
# 绳栅栏门是原版 FenceGateBlock（1.20.1 不含水），不写。不写 netease:water_flow_source（JE 流水里放下去不含水）。
KEEPS_WATER = ("arris:basket", "arris:wooden_basket", "arris:rope", "arris:safety_net", "arris:skillet",
               "arris:cooking_pot", "arris:cutting_board", "arris:rope_fence")


def testWaterloggableBlocksKeepTheWaterTheyArePlacedIn():
    javaOf, registrations = blockkit.javaOf(), (blockkit.javaRegistrations() if os.path.isdir(blockkit.JE_SOURCE) else None)
    for identifier, block in sorted(blockkit.blocks().items()):
        components = block["components"]
        if identifier in KEEPS_WATER:
            assert components.get("netease:water_source") == {"value": True}, identifier
            assert not set(("netease:water_destory", "netease:water_only", "netease:water_flow_source")) & set(components), identifier
            if registrations is not None:
                className = re.search(r"new\s+(\w+)\(", registrations[javaOf[identifier]]).group(1)
                assert _classFacts(className)[0], "%s 在 JE 里（%s）不含水" % (identifier, className)
        elif "netease:water_source" in components:
            assert identifier.startswith(("arris:rice_stage", "arris:rice_supporting", "arris:wild_rice")), "%s 写了 water_source" % identifier


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
