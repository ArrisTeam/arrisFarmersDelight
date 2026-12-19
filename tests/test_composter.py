# -*- coding: utf-8 -*-
# runner: both
"""原版堆肥桶收本包的物品（Server/Storage.OnUseComposter + Shared/Rules/Composter.py）对照 JE 的 ComposterBlock，
基岩原版 2026-11-26 实测一样（INGAME-FACTS-1 §3，小麦种子 30%）：空桶第一件 60 次里 60 次成功；7 层不收、不扣、层数不变。
每收一件冒 JE handleFill 的 10 颗堆肥粒子（arris:composter_fill，对照表 C-121）。漏斗往里送（C-122）：有物品 JSON 的可堆肥物品
都写了 netease:compostable（引擎自己的堆肥桶认它），值是 Composter.engineChance。
"""
from __future__ import print_function

import io
import json
import os
import sys
import tempfile
import zipfile

import fakeengine
import fdtest
import molangkit
import pngkit

world = fakeengine.install()
sys.modules[fakeengine.ENGINE_MODULE].GetLoadedEntities = lambda: {}        # Storage 导入篮子（篮子的轮询要它，这里用不到）
world.sneaking = set()
_basePlayer = world._Player


def _player(target):
    methods = _basePlayer(target)
    methods["isSneaking"] = lambda: target in world.sneaking
    return methods


world._Player = _player

Registry = fdtest.load("Server.EventRegistry")
Storage = fdtest.load("Server.Storage")
Composter = fdtest.load("Shared.Rules.Composter")
UseBursts = fdtest.load("Shared.Rules.UseBursts")
Farming = fdtest.load("Shared.Data.Farming")

POS = (3, 64, 3)
SEEDS = {"newItemName": "arris:tomato_seeds", "newAuxValue": 0, "count": 10}          # 30%


def testRules():
    assert [Composter.accepts(level) for level in range(9)] == [True] * 7 + [False, False]
    assert Composter.nextLevel(0, False) == 1                              # 空桶第一件必成
    assert Composter.nextLevel(3, False) == 3 and Composter.nextLevel(3, True) == 4
    assert Composter.nextLevel(6, True) == Composter.READY == 7 and Composter.FULL == 8 and Composter.READY_SECONDS == 1.0


def _setUp(level, hand=SEEDS):
    for table in (world.players, world.entities, world.blocks, world.modAttr):
        table.clear()
    world.timers = []
    world.sounds[:] = []
    world.sneaking.clear()
    world.addPlayer("p1", hand=dict(hand) if hand else None)
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:composter", states={"composter_fill_level": level})


def _use(lucky):
    Storage.probability = lambda percent: lucky
    args = {"x": POS[0], "y": POS[1], "z": POS[2], "dimensionId": 0, "playerId": "p1", "blockName": "minecraft:composter", "cancel": False}
    Registry.dispatch("ServerBlockUseEvent", args, "minecraft:composter")
    return args


placed = []
# 物品放成方块（ItemToBlock，优先级 98）的替身：堆肥桶那一下认领了，它就不该被调到
Registry.registerHandler("ServerItemUseOnEvent", priority=98)(lambda args: placed.append(args["itemDict"]["newItemName"]))


def _useOn(lucky):
    Storage.probability = lambda percent: lucky
    hand = world.players["p1"]["hand"]
    args = {"x": POS[0], "y": POS[1], "z": POS[2], "face": 1, "dimensionId": 0, "entityId": "p1", "blockName": "minecraft:composter",
            "itemDict": world.readItem("p1", hand, True), "ret": False}
    claimed = Registry.dispatch("ServerItemUseOnEvent", args, "minecraft:composter")
    return args, claimed


def _level():
    return world.blocks[(0,) + POS]["states"]["composter_fill_level"]


def testTheFirstItemAlwaysCounts():
    _setUp(0)
    _use(False)
    assert _level() == 1 and world.players["p1"]["hand"]["count"] == 9


def testLaterItemsRollAndAreUsedEitherWay():
    _setUp(3)
    _use(False)
    assert _level() == 3 and world.players["p1"]["hand"]["count"] == 9
    world.runTimers()                                                       # 冷却过了
    _use(True)
    assert _level() == 4 and world.players["p1"]["hand"]["count"] == 8


def testLevelSevenTakesNothingAndRipensAfterASecond():
    _setUp(6)
    _use(True)
    assert _level() == 7
    ripen = [entry for entry in world.timers if entry[1] is Storage._ripen]
    assert [entry[0] for entry in ripen] == [1.0]
    _use(True)                                                              # 7 层：不收、不扣
    assert _level() == 7 and world.players["p1"]["hand"]["count"] == 9
    ripen[0][1](*ripen[0][2])
    assert _level() == 8 and world.sounds[-1][0] == "block.composter.ready"
    _setUp(8)
    _use(True)
    assert _level() == 8 and world.players["p1"]["hand"]["count"] == 10    # 8 层是取骨粉，交给原版


def testHoldingTheButtonUsesOneItemPerCooldown():
    _setUp(2)
    _use(True)
    _use(True)                                                              # 冷却没过（计时器还没跑）
    assert _level() == 3 and world.players["p1"]["hand"]["count"] == 9


PIE = {"newItemName": "arris:apple_pie_item", "newAuxValue": 0, "count": 2}          # 能堆肥（100%）又能放成方块


def testACompostablePlaceableItemIsCompostedNotPlaced():
    # JE：不潜行时堆肥桶的 use 在先——派点堆肥桶是堆肥，不是把派放在桶上
    _setUp(2, hand=PIE)
    placed[:] = []
    args, claimed = _useOn(True)
    assert claimed is True and args["ret"] is True and placed == []
    assert _level() == 3 and world.players["p1"]["hand"]["count"] == 1
    blockUse = _use(True)                                                   # 同一下的方块事件：冷却挡住，不再扣第二个
    assert blockUse["cancel"] is True and _level() == 3 and world.players["p1"]["hand"]["count"] == 1


def testLevelSevenClaimsTheClickWithoutTakingAnything():
    _setUp(7, hand=PIE)
    placed[:] = []
    args, claimed = _useOn(True)
    assert claimed is True and args["ret"] is True and placed == [] and world.players["p1"]["hand"]["count"] == 2
    assert _use(True)["cancel"] is True and _level() == 7


def testSneakingOrAFullComposterLeavesTheClickAlone():
    _setUp(2, hand=PIE)
    world.sneaking.add("p1")
    placed[:] = []
    args, claimed = _useOn(True)                                            # 潜行：照常放方块
    assert claimed is False and args["ret"] is False and placed == ["arris:apple_pie_item"] and _level() == 2
    _setUp(8, hand=PIE)
    placed[:] = []
    args, claimed = _useOn(True)                                            # 8 层：JE / 原版是取骨粉——认领、不放派，但不置 ret
    assert claimed is True and args["ret"] is False and placed == [] and world.players["p1"]["hand"]["count"] == 2
    assert _use(True)["cancel"] is False and _level() == 8                  # 方块那条也不拦：交给原版把骨粉取出来


def testEachItemMakesOneSound():
    # JE / 原版：涨了一层只响 fill_success，没涨只响 fill（以前每次 fill + 骨粉声，涨了再加一声）
    assert Composter.fillSound(True) == "block.composter.fill_success" and Composter.fillSound(False) == "block.composter.fill"
    _setUp(3)
    _use(False)
    assert [name for name, _pos in world.sounds] == ["block.composter.fill"]
    world.runTimers()
    world.sounds[:] = []
    _use(True)
    assert [name for name, _pos in world.sounds] == ["block.composter.fill_success"]


def testOtherItemsAreIgnored():
    _setUp(2, hand={"newItemName": "minecraft:stone", "newAuxValue": 0, "count": 1})
    _use(True)
    assert _level() == 2 and world.players["p1"]["hand"]["count"] == 1




# ---- 粒子（对照表 C-121）：JE handleFill 的 10 颗堆肥粒子，不是骨粉的 ----

def testEachItemMakesTenComposterSpecksAboveTheNewSurface():
    _setUp(3)
    world.calls[:] = []
    _use(True)                                                              # 3 → 4 层
    bursts = [data for target, endpoint, data in world.calls if endpoint == "PlayUseBurst"]
    assert len(bursts) == 1 and bursts[0]["particle"] == UseBursts.COMPOSTER == "arris:composter_fill" and bursts[0]["dimensionId"] == 0
    assert not [call for call in world.calls if call[1] == "PlayParticle"], "原来放的是骨粉的绿色粒子"
    positions = bursts[0]["positions"]
    low = POS[1] + 9 / 16.0 + 1 / 32.0                                     # 4 层：堆肥面 max(2, 1 + 2 × 4) / 16，再往上 1/32
    assert len(positions) == 10
    for x, y, z in positions:
        assert POS[0] + 0.13125 <= x <= POS[0] + 0.86875 and POS[2] + 0.13125 <= z <= POS[2] + 0.86875
        assert low <= y <= POS[1] + 1.0
    world.runTimers()
    world.calls[:] = []
    _use(False)                                                             # 没涨也冒（JE handleFill 不看成没成）
    assert [endpoint for target, endpoint, data in world.calls if endpoint == "PlayUseBurst"] == ["PlayUseBurst"]


def testTheCompostSurfaceIsJavasShape():
    assert [UseBursts.compostSurface(level) * 16 for level in range(9)] == [2, 3, 5, 7, 9, 11, 13, 15, 15]


CLIENT_JAR = os.path.expanduser(os.path.join("~", ".gradle", "caches", "fabric-loom", "1.20.1", "minecraft-client.jar"))


def _speck():
    with io.open(os.path.join(fdtest.ROOT, "rp", "particles", "arris_composter_fill.json"), encoding="utf-8-sig") as handle:
        return json.load(handle)["particle_effect"]


def testTheSpeckIsJavasComposterParticle():
    """JE SuspendedTownParticle.ComposterFillProvider：glint 那张图、白色、lifetime 3 + nextInt(5)（最后那一刻也画，看得见 4 ~ 8 刻）、
    quadSize 0.1 ~ 0.2 再 × (0.5 ~ 1.1)、不透明（PARTICLE_SHEET_OPAQUE）、跟着光照；初速乘了 0.02，一生走不到 0.04 格，不做。"""
    effect = _speck()
    assert effect["description"]["identifier"] == UseBursts.COMPOSTER
    assert effect["description"]["basic_render_parameters"] == {"material": "particles_alpha", "texture": "textures/particle/particles"}
    parts = effect["components"]
    life = parts["minecraft:particle_lifetime_expression"]["max_lifetime"]
    assert [round(molangkit.value(life, particle_random_3=r) * 20, 6) for r in (0.0, 0.199, 0.2, 0.999)] == [4, 4, 5, 8]
    size = parts["minecraft:particle_appearance_billboard"]["size"]
    assert size[0] == size[1]
    assert abs(molangkit.value(size[0], particle_random_1=0.0, particle_random_2=0.0) - 0.05) < 1e-9
    assert abs(molangkit.value(size[0], particle_random_1=1.0, particle_random_2=1.0) - 0.22) < 1e-9
    uv = parts["minecraft:particle_appearance_billboard"]["uv"]
    assert uv == {"texture_width": 128, "texture_height": 128, "uv": [16, 40], "uv_size": [8, 8]}
    assert parts["minecraft:particle_appearance_lighting"] == {} and "minecraft:particle_initial_speed" not in parts
    assert parts["minecraft:emitter_rate_instant"]["num_particles"] == 1, "一处一颗：位置由服务端算好"


def testTheSpeckPictureIsJavasGlint():
    """JE 的 composter.json 用 glint.png（和快乐村民同一张）：就是基岩原版 particles.png 的 (16, 40) 那一格，取原版的、不重画。"""
    rp = fdtest.vanilla()
    if rp is None or not os.path.isfile(CLIENT_JAR):
        print("跳过：本机没有游戏目录或 JE 的客户端 jar")
        return
    with zipfile.ZipFile(CLIENT_JAR) as archive:
        data = archive.read("assets/minecraft/textures/particle/glint.png")
        assert json.loads(archive.read("assets/minecraft/particles/composter.json").decode("utf-8")) == {"textures": ["minecraft:glint"]}
    handle, path = tempfile.mkstemp(suffix=".png")
    try:
        os.write(handle, data)
    finally:
        os.close(handle)
    try:
        width, height, glint = pngkit.read(path)
    finally:
        os.remove(path)
    _w, _h, atlas = pngkit.read(rp + "/textures/particle/particles.png")
    assert (width, height) == (8, 8)
    for y in range(8):
        for x in range(8):
            ours, java = atlas[40 + y][16 + x], glint[y][x]
            assert ours == java or (ours[3] == 0 and java[3] == 0), (x, y, ours, java)



# ---- 漏斗往里送（对照表 C-122）：物品 JSON 写 netease:compostable，引擎的堆肥桶自己认 ----

def _itemJson(name):
    path = os.path.join(fdtest.BP, "netease_items_beh", "arris_%s.json" % name.split(":")[1])
    if not os.path.isfile(path):
        return None
    with io.open(path, encoding="utf-8") as handle:
        return json.load(handle)["minecraft:item"]["components"]


def testCompostableItemsCarryTheEngineChanceSoHoppersCanFillTheComposter():
    assert Composter.engineChance(30) == 29 and Composter.engineChance(85) == 84 and Composter.engineChance(100) == 100, \
        "引擎拿 nextInt(100) <= 数 判，真实概率 (数 + 1)%"
    blocks = []
    for (name, aux), percent in sorted(Farming.ComposterItemDict.items()):
        components = _itemJson(name)
        if components is None:
            blocks.append(name)
            continue
        assert components.get("netease:compostable") == Composter.engineChance(percent), name
    assert len(blocks) == 12 and all(name in BLOCK_ITEMS for name in blocks), "没有物品 JSON 的是方块物品（写不了这个键）：%s" % blocks


BLOCK_ITEMS = ("arris:sandy_shrub", "arris:wild_cabbages", "arris:wild_onions", "arris:wild_tomatoes", "arris:wild_carrots",
               "arris:wild_potatoes", "arris:wild_beetroots", "arris:wild_rice", "arris:rice_bale", "arris:stuffed_pumpkin_block_stage0",
               "arris:brown_mushroom_colony", "arris:red_mushroom_colony")


def testTheComposterSelfTestLoadsAndGivesUpCleanlyWhenTheSceneIsNotThere():
    """游戏内自检 Server/Debug/McdkComposterTest 至少导得进来、场景摆不上时还原并直接返回（假引擎读不到层数）。"""
    T = fdtest.load("Server.Debug.McdkComposterTest")
    world.players.clear()
    world.addPlayer("p1")
    world.setBlock(3, 94, 0, "minecraft:dirt")
    baseBlockInfo = world._BlockInfo

    def _BlockInfo(target):
        methods = dict(baseBlockInfo(target))
        methods["SetBlockNew"] = lambda pos, blockDict, handling=0, dim=0, *rest: True     # 区块没好：写方块悄悄失败
        return methods

    world._BlockInfo = _BlockInfo
    try:
        result = T.mcdk_test_composter_click()
    finally:
        world._BlockInfo = baseBlockInfo
    assert result["ok"] is False and result["not_placed"] == [(3, 94, 0)] and world.blockName(3, 94, 0) == "minecraft:dirt"
    assert result["not_restored"] == [], result


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
