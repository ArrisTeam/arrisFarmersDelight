# -*- coding: utf-8 -*-
# runner: both
"""玩家挖掉一块方块以后地上有什么：真的处理函数、真的注册表在假引擎上走，掉落物照引擎当场合堆、精准采集不查战利品表（tests/dropkit.py）

2026-12-19 第十九轮实机：精准采集一口厨锅挖出两口、一个煎锅挖出两样（空战利品表拦不住精准采集，引擎照样掉方块自己，脚本又掉一份）；拿刀拆南瓜、收稻穗时把
dropEntityIds 整单删掉，刚并进去的、地上原有的那一叠一起没了（原因见 Shared/Rules/MinedDrops 的头）。
- 厨锅（空的、带着菜、改过名）、煎锅（附魔、磨损、改过名的）：四个朝向，空手、镐、精准采集各挖一次，正好掉一份、数据都在；最后一下把精准采集的镐挖坏了也一样；
  锅里的食材、经验照掉；锅里放着一口带菜的锅不会被当成引擎掉的；创造模式不掉；脚本那一份造不出来时留着引擎的；
- 四种派：精准采集不再把吃过几口的挖回一整个；拿刀拆照掉剩下的切片；
- 爬绳番茄藤：精准采集照战利品表掉（没熟的什么都不掉），绳子照放回来，不再多给一节藤——藤放下再挖，绳子能一直刷；
- 蘑菇菌落：精准采集照年龄掉蘑菇、不掉菌落自己（菌落放下就是满龄：一个蘑菇种下、挖起来、再放下就是五个，能一直刷）；剪刀剪满龄的照样掉菌落；
- 刀拆南瓜、刀收稻穗：地上原有的同样的一叠一个不少，多的正好是该多的；
- 游戏内自检 Server/Debug/McdkMinedTest 在这里先跑一遍：全过、场地和玩家身上的放回了；这几处改回老样子它报得出来。
"""
from __future__ import print_function

import itertools
import sys
import types

import dropkit
import fakeengine
import fdtest
import skilletkit
import undokit

world = skilletkit.extend(fakeengine.install())
_qu = fdtest.SCRIPTS + ".QuModLibs"
_package, _server = types.ModuleType(str(_qu)), types.ModuleType(str(_qu + ".Server"))
_package.__path__ = []
_server.AllowCall = _server.InjectHttpPlayerId = lambda func: func             # Server/CookingPot 的端点装饰器
_server.MultiClientsCall = lambda *args, **kwargs: None
sys.modules[_qu], sys.modules[_qu + ".Server"] = _package, _server
sys.modules[fakeengine.ENGINE_MODULE].IsLiving = lambda entityId: False        # Server/FarmlandKeep（Crops 导入它）要的；这里没有生物
Registry = fdtest.load("Server.EventRegistry")
CookingPot = fdtest.load("Server.CookingPot")
CookingPotItem = fdtest.load("Server.CookingPotItem")
Skillet = fdtest.load("Server.Skillet")
fdtest.load("Server.KnifeSlicing")
fdtest.load("Server.Straw")
fdtest.load("Server.Crops")
TomatoVine = fdtest.load("Shared.Rules.TomatoVine")
ColonyRules = fdtest.load("Shared.Rules.ColonyRules")
PotContainer = fdtest.load("Server.Helpers.PotContainer")
PotItem = fdtest.load("Shared.Rules.PotItem")
Slicing = fdtest.load("Shared.Data.Slicing")
dropkit.extend(world, Registry.dispatch)

POS, POT, PAN, PAN_ITEM = (3, 64, 5), "arris:cooking_pot", "arris:skillet", "arris:skillet_item"
BARE = None
PICKAXE = {"newItemName": "minecraft:iron_pickaxe", "newAuxValue": 0, "count": 1}
SILK = dict(PICKAXE, enchantData=[(16, 1)])
KNIFE = {"newItemName": "arris:iron_knife", "newAuxValue": 0, "count": 1}
SHEARS = {"newItemName": "minecraft:shears", "newAuxValue": 0, "count": 1}
TOOLS = (BARE, PICKAXE, SILK)
SAUCE = {"newItemName": "arris:tomato_sauce", "newAuxValue": 0, "count": 3}
NAME = "我的锅"
WORN = {"newItemName": PAN_ITEM, "newAuxValue": 0, "count": 1, "durability": 77, "enchantData": [(13, 2), (17, 1)],
        "userData": {"display": {"Name": {"__type__": 8, "__value__": "我的煎锅"}}}}


class _Raising(object):
    """处理函数出错：分发器打印堆栈的地方直接抛出去。"""
    @staticmethod
    def print_exc():
        raise sys.exc_info()[1]


Registry.traceback = _Raising
for _colony in ColonyRules.COLONY_BLOCKS:
    world.auxStates[_colony] = lambda aux: {ColonyRules.GROWTH_STATE: aux}                    # 只有这一个方块态：aux 就是它


def _scene(block, aux, data, hand, creative=False, breaks=False, lying=(), contents=()):
    """摆好一块方块、地上先躺着 lying = [(物品, aux, 个数)]，玩家拿着 hand；返回挖之前的。"""
    world.reset()
    CookingPotItem._creativeBreaks._marks.clear()
    Skillet.SkilletItem._creativeBreaks._marks.clear()
    world.addPlayer("p1", hand=dict(hand) if hand else None, creative=creative)
    world.setBlock(POS[0], POS[1], POS[2], block, data=data, aux=aux)
    world.contents = {(0,) + POS: list(contents)}
    for item, itemAux, count in lying:
        world.drop({"newItemName": item, "newAuxValue": itemAux, "count": count}, 0, dropkit.center(POS))
    world.toolBreaks = breaks


def _mine():
    assert world.mine("p1", POS) is True and world.blockName(*POS) == "minecraft:air"
    return dropkit.ground(world)


def _lying(name):
    """地上叫 name 的每一叠。"""
    return [item for item in world.itemEntities.values() if item["newItemName"] == name]


def _pot(meal=None, name=None):
    data = skilletkit.EngineData(previewItemSlot=[dict(meal)] if meal else [{}])
    if name:
        data["customName"] = name
    return data


def _nameOf(item):
    return world.comp("Item", "p1").GetCustomName(item) or None


def testAPotGivesExactlyOnePotWithEverythingOnIt():
    for aux, tool, meal, name, breaks in itertools.product(range(4), TOOLS, (None, SAUCE), (None, NAME), (False, True)):
        _scene(POT, aux, _pot(meal, name), tool, breaks=breaks)
        case = (aux, tool, meal, name, breaks, _mine())
        (pot,) = _lying(POT) if len(_lying(POT)) == 1 else [None]
        assert pot is not None and case[-1] == [(POT, 0, 1)], ("正好一口", case)
        assert PotItem.mealOf(pot.get("extraId") or "") == meal and _nameOf(pot) == name, ("菜和名字都在", case, pot)


def testWhatIsInThePotStillFallsOut():
    carrots, bowls = {"newItemName": "minecraft:carrot", "newAuxValue": 0, "count": 2}, {"newItemName": "minecraft:bowl", "newAuxValue": 0, "count": 3}
    inside = PotItem.itemOf(SAUCE, "番茄酱")
    for tool in TOOLS:
        _scene(POT, 0, _pot(), tool, contents=(carrots, bowls, inside))
        assert _mine() == [(POT, 0, 2), ("minecraft:bowl", 0, 3), ("minecraft:carrot", 0, 2)], (tool, dropkit.ground(world))
        meals = sorted(str(PotItem.mealOf(pot.get("extraId") or "")) for pot in _lying(POT))
        assert meals == sorted(["None", str(PotItem.mealOf(inside["extraId"]))]), "格子里放着的那口带菜的锅还在，拿走的是引擎掉的空锅"


def testTheTwoAreToldApartEvenWhenTheyStack():
    """厨锅一叠 1 个，引擎那一份并不进脚本那一份。能叠的方块也用 ScriptDrops 的话会当场并成一叠 2 个（返回的是同一个 ID）：拿走的也正好是一个。"""
    dropkit.stackOf(POT)
    dropkit._stacks[POT] = 64
    try:
        for aux, lying, name in itertools.product(range(4), (0, 5), (None, NAME)):
            _scene(POT, aux, _pot(name=name), SILK, lying=[(POT, 0, lying)] if lying else ())
            assert _mine() == [(POT, 0, lying + 1)], (aux, lying, name, dropkit.ground(world))
            assert sorted(_nameOf(pot) or "" for pot in _lying(POT) if _nameOf(pot)) == ([name] if name else []), (aux, lying, name)
    finally:
        dropkit._stacks[POT] = 1


def testThePotsExperienceStillPops():
    awarded, real = [], PotContainer.awardExperience
    CookingPot.PotContainer.awardExperience = lambda data, pos, dim: awarded.append((pos, dim))
    try:
        for tool in TOOLS:
            del awarded[:]
            _scene(POT, 2, _pot(SAUCE), tool)
            _mine()
            assert awarded == [((POS[0] + 0.5, POS[1] + 0.5, POS[2] + 0.5), 0)], tool
    finally:
        CookingPot.PotContainer.awardExperience = real


def testASkilletGivesBackTheVeryOneThatWasPutDown():
    stored = Skillet.SkilletItem.Rules.storeItem(WORN)
    for aux, tool, kept, breaks in itertools.product(range(4), TOOLS, (None, stored), (False, True)):
        _scene(PAN, aux, skilletkit.EngineData(skilletItem=kept), tool, breaks=breaks)
        assert _mine() == [(PAN_ITEM, 0, 1)], ("正好一把，没有方块物品", aux, tool, dropkit.ground(world))
        (pan,) = _lying(PAN_ITEM)
        assert (pan.get("durability"), pan.get("enchantData")) == ((77, [(13, 2), (17, 1)]) if kept else (None, None)), pan
        assert _nameOf(pan) == ("我的煎锅" if kept else None)


def testHiddenSkilletsLyingThereAreNotMultiplied():
    """地上先躺着煎锅的方块物品（以前精准采集挖出来的）：引擎掉的并了进去，拿走的正好是它那一个，原有的一个不多一个不少。"""
    for aux, lying in itertools.product(range(4), (1, 5)):
        _scene(PAN, aux, skilletkit.EngineData(), SILK, lying=[(PAN, aux, lying)])
        assert _mine() == sorted([(PAN, aux, lying), (PAN_ITEM, 0, 1)]), (aux, lying, dropkit.ground(world))


def testCreativeDropsNeither():
    for aux, tool in itertools.product(range(4), TOOLS):
        _scene(POT, aux, _pot(SAUCE, NAME), tool, creative=True)
        assert _mine() == [], (aux, tool)
        _scene(PAN, aux, skilletkit.EngineData(), tool, creative=True)
        assert _mine() == [], (aux, tool)


def testWhenTheScriptCannotDropTheEnginesOneStays():
    """脚本那一份没造出来：引擎掉的那一口空锅留着，不让东西凭空没了。"""
    class Refusing(object):
        @staticmethod
        def CreateEngineItemEntity(_item, _dimensionId, _pos):
            return None
    for module, block, data in ((CookingPotItem, POT, _pot(SAUCE)), (Skillet.SkilletItem, PAN, skilletkit.EngineData())):
        real, module.System = module.System, Refusing
        try:
            _scene(block, 1, data, SILK)
            assert _mine() == [(block, 1, 1)], (block, dropkit.ground(world))
        finally:
            module.System = real


def testAPieIsNotMadeWholeAgain():
    """JE 的派战利品表是空的、不看精准采集；拿刀拆掉剩下的切片。"""
    for pie, aux, bites in itertools.product(sorted(Slicing.pieSliceItems), range(4), (None, 1.0, 3.0)):
        for tool, breaks in itertools.product(TOOLS, (False, True)):
            _scene(pie, aux, skilletkit.EngineData(blockStatus=bites), tool, breaks=breaks)
            assert _mine() == [], (pie, aux, bites, tool, breaks, dropkit.ground(world))
        _scene(pie, aux, skilletkit.EngineData(blockStatus=bites), KNIFE)
        assert _mine() == [(Slicing.pieSliceItems[pie], 0, 4 - int(bites or 0))], (pie, bites)


def testAVineGivesWhatItsLootTableGivesAndTheRopeStays():
    tomato, rotten = "arris:tomato", "arris:rotten_tomato"
    dropkit.random.seed(19)                                  # 熟的那一节挖 400 次，四种结果都要见到：骰子定死，免得偶尔没掷到
    for vine, tool, breaks in itertools.product(TomatoVine.VINES, TOOLS, (False, True)):
        seen = set()
        for _again in range(400 if vine == TomatoVine.VINES[-1] else 2):
            _scene(vine, 0, None, tool, breaks=breaks)
            seen.add(tuple(_mine()))
            world.runTimers()
            assert world.blockName(*POS) == TomatoVine.ROPE, "JE HangingTomatoBlock：藤没了，绳子放回来"
        if vine != TomatoVine.VINES[-1]:
            assert seen == {()}, (vine, tool, breaks, seen)
        else:
            assert seen == {((tomato, 0, 1),), ((tomato, 0, 2),), ((rotten, 0, 1), (tomato, 0, 1)), ((rotten, 0, 1), (tomato, 0, 2))}, (tool, breaks, seen)


def testTheRipeVinesDropsAreItsLootTable():
    (first, second), chance = dropkit._json(dropkit.os.path.join(fdtest.BP, *"loot_tables/mature_tomato_vines.json".split("/")))["pools"], TomatoVine.ROTTEN_CHANCE
    assert first["entries"][0]["name"] == "arris:tomato" and first["entries"][0]["functions"] == [
        {"function": "set_count", "count": {"min": TomatoVine.TOMATOES[0], "max": TomatoVine.TOMATOES[1]}}]
    assert second["entries"][0]["name"] == "arris:rotten_tomato" and second["conditions"] == [{"condition": "random_chance", "chance": chance}]


def testAColonyGivesItsMushroomsNotItself():
    for colony, growth, lying in itertools.product(ColonyRules.COLONY_BLOCKS, range(8), (0, 6)):
        mushroom, ripe = ColonyRules.MUSHROOM_OF_COLONY[colony], growth == ColonyRules.PLACED_GROWTH
        before = [(mushroom, 0, lying), (colony, 0, lying)] if lying else [(mushroom, 0, 0), (colony, 0, 0)]
        for tool, breaks in itertools.product(TOOLS + (SHEARS, dict(SHEARS, enchantData=[(16, 1)])), (False, True)):
            if breaks and tool and tool["newItemName"] == SHEARS["newItemName"]:
                continue                                     # 剪刀正好用坏了：手上已经看不出是剪刀
            _scene(colony, growth, None, tool, breaks=breaks, lying=[row for row in before if row[2]])
            gives = (0, 1) if ripe and tool and tool["newItemName"] == SHEARS["newItemName"] else (ColonyRules.mushroomsOfGrowth(growth), 0)
            wanted = [(name, aux, count + more) for (name, aux, count), more in zip(before, gives)]
            assert _mine() == sorted(row for row in wanted if row[2]), (colony, growth, tool, breaks, lying, dropkit.ground(world))


def testAKnifeOnAPumpkinTakesOnlyThatPumpkin():
    pumpkin, slices = Slicing.PUMPKIN, (Slicing.PUMPKIN_SLICE, 0, Slicing.PUMPKIN_SLICES)
    for lying in (0, 1, 6, 63):
        before = [(pumpkin, 0, lying)] if lying else []
        _scene(pumpkin, 2, None, KNIFE, lying=before)
        assert _mine() == sorted(before + [slices]), ("地上原有的南瓜一个不少", lying, dropkit.ground(world))
        for tool in TOOLS:
            _scene(pumpkin, 0, None, tool, lying=before)
            assert _mine() == [(pumpkin, 0, lying + 1)], (lying, tool)
    _scene(pumpkin, 0, None, KNIFE, creative=True)
    assert _mine() == []


def testAKnifeOnARipePanicleTakesOnlyThatPanicle():
    block, panicle, rice = "arris:rice_upper_crop_stage3", "arris:rice_panicle", "arris:rice"
    for lying in (0, 1, 9):
        before = [(panicle, 0, lying)] if lying else []
        _scene(block, 0, None, KNIFE, lying=before)
        found = [row for row in _mine() if row[0] != "arris:straw"]                # 稻草是另一个处理函数掷的
        assert found == sorted(before + [(rice, 0, 1)]), ("地上原有的稻穗一个不少", lying, found)
        _scene(block, 0, None, BARE, lying=before)
        assert _mine() == [(panicle, 0, lying + 1)], lying


def _selfTest(creative=True):
    world.reset()
    world.contents.clear()
    dropkit.selftest(world, skilletkit.EngineData)
    held = {"newItemName": "minecraft:stick", "newAuxValue": 0, "count": 5}
    world.addPlayer("p1", hand=dict(held), creative=creative, pos=(0.5, 64.0, 5.5))
    world.flying.add("p1")
    world.drop({"newItemName": POT, "newAuxValue": 0, "count": 1}, 0, (2.5, 64.5, 4.5))             # 场地旁边玩家自己丢着的一口锅：不算、不动
    watch = undokit.Watch(fdtest.load("Server.Debug.SceneUndo"), undokit.fakeWorld(world))
    try:
        report = fdtest.load("Server.Debug.McdkMinedTest").mcdk_test_mined()
    finally:
        watch.close()
    assert watch.cells and not watch.wrong(), watch.wrong()
    player = world.players["p1"]
    assert player["hand"] == held and player["creative"] is creative and "p1" in world.flying, player
    assert dropkit.ground(world) == [(POT, 0, 1)], "场地上的收干净了，别人的没动"
    return report


def testTheInGameSelfTestRunsCleanHere():
    for creative in (True, False):
        report = _selfTest(creative)
        assert report["ok"] is True and report["wrong"] == [] and report["not_restored"] == [] and report["left"] == [], report
        assert (report["mined"], report["merged"], report["last"]) == (104, 2, [[0, True], [0, True]]), report


def testTheVineSelfTestRunsCleanHere():
    """爬绳番茄藤那两步：挖、放回绳子、还原；改回老样子（精准采集掉藤自己）报得出来。"""
    Crops = fdtest.load("Server.Crops")
    for old in (False, True):
        world.reset()
        dropkit.selftest(world, skilletkit.EngineData)
        world.addPlayer("p1", creative=True, pos=(0.5, 64.0, 5.5))
        watch, T = undokit.Watch(fdtest.load("Server.Debug.SceneUndo"), undokit.fakeWorld(world)), fdtest.load("Server.Debug.McdkMinedTest")
        real, Crops.ReplaceDrops = Crops.ReplaceDrops, (lambda *args: None) if old else Crops.ReplaceDrops
        try:
            started = T.mcdk_test_mined_vine()
            assert world.players["p1"]["creative"] is True and world.players["p1"]["hand"] is None
            world.runTimers()
            report = T.mcdk_test_mined_vine_collect()
        finally:
            watch.close()
            Crops.ReplaceDrops = real
        assert started["ok"] is (not old) and started["left"] == [], started
        assert report["ok"] is True and len(watch.cells) == 6 and not watch.wrong() and dropkit.ground(world) == [], (report, watch.wrong())


def testTheInGameSelfTestSeesTheOldWays():
    """挖掉以后什么都不做（改之前的厨锅、煎锅、派、菌落）、把名单上的全删掉（改之前的南瓜、稻穗）：自检报得出来。"""
    names = ("Server.Helpers.ScriptDrops", "Server.KnifeSlicing", "Server.Straw", "Server.MushroomColony")
    modules = [fdtest.load(name) for name in names]

    def everything(args, wanted, _what, given=None):
        if args["fullName"] in ColonyRules.COLONY_BLOCKS:
            return
        for entityId in (args.get("dropEntityIds") or ()) if given else ():
            world.removeDrop(entityId)
        for item, count in wanted:
            world.drop({"newItemName": item, "newAuxValue": 0, "count": count}, 0, dropkit.center((args["x"], args["y"], args["z"])))
    real = [module.ReplaceDrops for module in modules]
    for module in modules:
        module.ReplaceDrops = everything
    try:
        report = _selfTest()
    finally:
        for module, func in zip(modules, real):
            module.ReplaceDrops = func
    found = {}
    for row in report["wrong"]:
        found.setdefault(row["what"], []).append(row["tool"])
    silk = dict((what, ["silk"] * 4) for what in ("pot_empty", "pot_meal", "pot_renamed", "pan_new", "pan_worn"))
    silk.update(dict((what, ["silk"]) for what in ("pot_filled", "pan_cooking")), pot_last=["last"], pan_last=["last"], pumpkin=["knife"], panicle=["knife"])
    silk.update(dict(("pie_" + pie.split(":")[1], ["silk"]) for pie in Slicing.pieSliceItems))
    silk.update(dict(("colony_" + mushroom.split(":")[1], ["silk"] * 8 + ["silk_shears"]) for mushroom in ColonyRules.MUSHROOM_OF_COLONY.values()))
    assert report["ok"] is False and found == silk, found


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
