# -*- coding: utf-8 -*-
# runner: both
"""新联动接口的作物 ext.crops（Api/ExtensionApi/Crops.py；服务端实现 Server/ExtensionCrops.py；表在 Shared/Rules/CropPlanting、CropHarvest）。

- 表：熟了该收的是哪几阶、怎么收、种回 / 退回哪一阶（对着 CropGrowth 的阶段表和方块定义）；种子种在什么地上、种成什么、介质；
  玩家种（Server/Crops、RichSoil）读的就是这几张表（同一个对象）；
- 门面：服务端有 ext.crops 和能力 crop_farming；客户端、实现还没交进来时四个方法都答 None / False、不抛；参数写法不对也是；
  实现出错接住、只打一次调用栈；答案写法不对（matureState 的 {} / 缺键、plant / harvest 答 "false" 这类）当不认识 / 没成、只打一次；
  看方块状态的作物现读状态 ≥ 最小值才交给 harvest；
- 假引擎（tests/farmengine.py）里真跑一遍：照玩家的规矩种（土壤、介质、亮度、模拟不动世界）、收（打掉 + 种回、右键摘番茄连同头顶的藤、
  熟稻穗打掉以后下半回到成熟的稻苗、拿刀收的稻米和稻草、没熟的不动）；摘番茄（和玩家右键共用一步）现读那一格核对：玩家的点击事件
  在接口摘过以后才处理到不再掉一次；写方块没成（注入 SetBlockNew 答 False）的种、收、摘都不结算（FarmWorld.apply 停在没写上的那一条）；
- 接线：ModServer 导入 ExtensionCrops，它导入时就把实现交给门面（不等 LoadServerAddonScriptsAfter）。
- 下游的土催熟农夫乐事自己的植物（ext.crops.boost，能力 crop_boost）：和沃土对它做的一样（骨粉规矩长一下、冒粒子），不掷概率、不问下游的处理者；
  不受沃土影响的（菌落、野生作物、沙地灌木）、熟透了的、不是农夫乐事的、写方块没写上、参数不对、客户端、没交进来都是 False；出错只打一次。
"""
from __future__ import print_function

import io
import os
import random
import re
import sys

import blockkit
import fdtest
import farmengine
import modserverkit
from farmkit import ScriptRng

LEVEL = farmengine.Level()
farmengine.install(LEVEL)

Crops = fdtest.load("Server.Crops")
RichSoil = fdtest.load("Server.RichSoil")
ExtensionCrops = fdtest.load("Server.ExtensionCrops")
CropsApi = fdtest.load("Api.ExtensionApi.Crops")
CropBoost = fdtest.load("Api.ExtensionApi.CropBoost")
Events = fdtest.load("Api.ExtensionApi.Events")
Facade = fdtest.load("Api.ExtensionApi.Facade")
CropHarvest = fdtest.load("Shared.Rules.CropHarvest")
CropPlanting = fdtest.load("Shared.Rules.CropPlanting")
CropGrowth = fdtest.load("Shared.Rules.CropGrowth")
SERVER, CLIENT = Facade.getExtensionApi("server"), Facade.getExtensionApi("client")
CROPS = SERVER.crops
FARMLAND, RICH, RICH_MOIST = "minecraft:farmland", "arris:rich_soil_farmland", "arris:rich_soil_farmland_moist"
MIDNIGHT = 18000
SCRIPTS = os.path.join(fdtest.BP, fdtest.SCRIPTS)

try:
    _UNICODE = unicode  # noqa: F821 - py2
except NameError:
    _UNICODE = str


class _Capture(object):
    """临时顶替 sys.stdout / sys.stderr，收下打印的东西。"""

    def __init__(self):
        self.parts = []
        self.saved = None

    def write(self, value):
        if str is bytes and isinstance(value, _UNICODE):
            value = value.encode("utf-8")
        self.parts.append(value)

    def flush(self):
        pass

    def __enter__(self):
        self.saved = (sys.stdout, sys.stderr)
        sys.stdout = sys.stderr = self
        return self

    def __exit__(self, *exc):
        sys.stdout, sys.stderr = self.saved
        return False

    def text(self):
        return "".join(self.parts)


class _Refused(object):
    """with 块里假引擎的 SetBlockNew 对 refuse(坐标, 方块名, 旧方块处理) 为真的那几下答 False、世界不动（实机：区块没加载、离玩家太远、
    进世界头几秒）。tries 记下被拒的 (坐标, 方块名, 旧方块处理)。"""

    def __init__(self, refuse):
        self.refuse, self.tries, self.saved = refuse, [], None

    def __enter__(self):
        self.saved = original = vars(farmengine._BlockInfo)["SetBlockNew"]
        refuse, tries = self.refuse, self.tries

        def setBlockNew(info, pos, blockDict, handling=0, *rest):
            if refuse(tuple(pos), blockDict["name"], handling):
                tries.append((tuple(pos), blockDict["name"], handling))
                return False
            return original(info, pos, blockDict, handling, *rest)

        farmengine._BlockInfo.SetBlockNew = setBlockNew
        return self

    def __exit__(self, *exc):
        farmengine._BlockInfo.SetBlockNew = self.saved
        return False


def _cells(*cells):
    """_Refused 用：这几格怎么写都写不上。"""
    refused = set(tuple(cell) for cell in cells)
    return lambda pos, name, handling: pos in refused


def _harvestedDeeds():
    """订阅玩家摘了作物那件事（Server/Helpers/Deeds.HARVESTED，成就联动用）：返回 (记下的 [(玩家, 方块名)], 退订)。"""
    Deeds = fdtest.load("Server.Helpers.Deeds")
    seen = []

    def heard(playerId, detail):
        seen.append((playerId, detail))

    Deeds.subscribe(Deeds.HARVESTED, heard)
    return seen, lambda: Deeds.unsubscribe(Deeds.HARVESTED, heard)


def _fresh():
    LEVEL.__init__()
    return LEVEL


def _source(*parts):
    with io.open(os.path.join(SCRIPTS, *parts), encoding="utf-8") as handle:
        return handle.read()


# ---------------- 表 ----------------

def testTheHarvestTable():
    expected = {
        "arris:cabbages_stage7": ("break", "arris:cabbages_stage0"),
        "arris:onions_stage3": ("break", "arris:onions_stage0"),
        "arris:rich_soil_wheat7": ("break", "arris:rich_soil_wheat0"),
        "arris:rich_soil_beetroot3": ("break", "arris:rich_soil_beetroot0"),
        "arris:rich_soil_carrots3": ("break", "arris:rich_soil_carrots0"),
        "arris:rich_soil_potatoes3": ("break", "arris:rich_soil_potatoes0"),
        "arris:budding_tomatoes_stage6": ("pick", "arris:budding_tomatoes_stage3"),
        "arris:tomatoes_vine_stage3": ("pick", "arris:tomatoes_vine_stage0"),
        "arris:rice_upper_crop_stage3": ("panicle", None),
    }
    assert CropHarvest.HARVESTS == expected, CropHarvest.HARVESTS
    defined = blockkit.blockDefinitions()
    for name, (kind, after) in expected.items():
        prefix, stage = CropGrowth.splitStage(name)
        assert stage == CropGrowth.lastStage(prefix), "熟的是这一族的最后一阶：%s" % name
        assert name in defined and (after is None or after in defined), name
        if kind == "break":
            assert CropGrowth.splitStage(after) == (prefix, 0), "种回这一族的第 0 阶：%s" % name
    assert CropHarvest.PANICLE_BASE == ("arris:rice_supporting", "arris:rice_stage3")
    for name in ("arris:cabbages_stage6", "arris:rich_soil_torchflower2", "arris:rich_soil_pumpkin_stem7", "arris:rich_soil_attached_melon_stem_east",
                 "arris:rice_stage3", "arris:rice_supporting", "arris:brown_mushroom_colony", "arris:wild_cabbages", "arris:tomatoes_vine_stage2",
                 "arris:budding_tomatoes_stage5", "minecraft:wheat", "minecraft:air"):
        assert CropHarvest.harvestOf(name) is None, name


def testThePlantingTableIsWhatPlayersPlantBy():
    assert Crops.SEED_CROPS is CropPlanting.SEED_CROPS and Crops.SEED_GROUND is CropPlanting.FARMLANDS, "玩家拿种子种（引擎）读同一张表"
    assert Crops._RICE_GROUND is CropPlanting.RICE_GROUND and RichSoil.SEEDS is CropPlanting.RICH_SOIL_SEEDS, "种稻、沃土耕地上种原版种子也是"
    assert CropPlanting.plantingOf("arris:cabbage_seeds") == ("arris:cabbages_stage0", CropPlanting.FARMLANDS, "air")
    assert CropPlanting.plantingOf("arris:rice") == ("arris:rice_stage0", CropPlanting.RICE_GROUND, "water")
    assert CropPlanting.plantingOf("minecraft:wheat_seeds") == ("arris:rich_soil_wheat0", (RICH, RICH_MOIST), "air")
    assert CropPlanting.plantingOf("minecraft:diamond") is None and CropPlanting.plantingOf("arris:cabbage") is None
    assert CropPlanting.cropAt("minecraft:wheat_seeds", FARMLAND) is None, "原版耕地上的原版作物不归农夫乐事"
    assert CropPlanting.cropAt("arris:tomato_seeds", RICH) == "arris:budding_tomatoes_stage0"
    defined = blockkit.blockDefinitions()
    seeds = list(CropPlanting.SEED_CROPS) + [CropPlanting.RICE_SEED] + list(CropPlanting.RICH_SOIL_SEEDS)
    assert all(CropPlanting.plantingOf(seed)[0] in defined for seed in seeds), "种成的都是农夫乐事的方块"
    source = {"liquid_depth": 0}
    assert CropPlanting.holds("air", "minecraft:air") and CropPlanting.holds("water", "minecraft:water", source)
    assert CropPlanting.holds("water", "minecraft:flowing_water", source), "liquid_depth 0 的 flowing_water 也是满格水源（JE 不分静水 / 流水）"
    assert not CropPlanting.holds("air", "minecraft:water") and not CropPlanting.holds("water", "minecraft:air", source)
    for name, states in (("minecraft:water", {"liquid_depth": 3}), ("minecraft:water", {"liquid_depth": 8}), ("minecraft:water", {}),
                         ("minecraft:water", None), ("minecraft:flowing_water", {"liquid_depth": 2}), ("minecraft:flowing_water", None),
                         ("minecraft:lava", source)):
        assert not CropPlanting.holds("water", name, states), "稻米只种水源（水 / flowing_water、liquid_depth 0；读不到状态不算）：%r" % ((name, states),)


# ---------------- 门面 ----------------

def testOnlyTheServerHasItAndTheCapabilityIsServerOnly():
    assert "crop_farming" in Events.SERVER_CAPABILITIES and "crop_farming" not in Events.CLIENT_CAPABILITIES
    assert SERVER.hasCapability("crop_farming") and not CLIENT.hasCapability("crop_farming")
    assert SERVER.crops is CROPS and CLIENT.crops is not CROPS
    level = _fresh().put((0, 0, 0), FARMLAND).put((0, 1, 0), "arris:cabbages_stage7")
    client = CLIENT.crops
    assert client.matureState("arris:cabbages_stage7") is None and client.seedPlanting("arris:cabbage_seeds") is None
    assert client.plant("arris:cabbage_seeds", (0, 2, 0), 0) is False and client.harvest((0, 1, 0), 0) is False
    assert level.setCalls == [] and level.entities == []


def testNothingAnswersBeforeTheServerHandsItsImplementationIn():
    saved = dict(CropsApi._services)
    CropsApi._services.clear()
    try:
        _fresh().put((0, 0, 0), FARMLAND).put((0, 1, 0), "arris:cabbages_stage7")
        assert CROPS.matureState("arris:cabbages_stage7") is None and CROPS.seedPlanting("arris:cabbage_seeds") is None
        assert CROPS.plant("arris:cabbage_seeds", (0, 1, 0), 0) is False and CROPS.harvest((0, 1, 0), 0) is False
        assert LEVEL.setCalls == []
    finally:
        CropsApi._services.update(saved)


def testTheAnswersAreFreshDictsAndTakeUnicode():
    ripe = CROPS.matureState(u"arris:cabbages_stage7")
    assert ripe == {"state": None, "value": None}
    ripe["state"] = "x"
    assert CROPS.matureState("arris:cabbages_stage7") == {"state": None, "value": None}, "每次给一个新字典"
    for name in ("arris:cabbages_stage6", "minecraft:wheat", None, 3, "", "arris", "a:b:c", ["arris:cabbages_stage7"]):
        assert CROPS.matureState(name) is None, name
    rice = CROPS.seedPlanting(u"arris:rice")
    assert rice == {"crop": "arris:rice_stage0", "soils": list(CropPlanting.RICE_GROUND), "medium": "water"}
    rice["soils"].append("minecraft:stone")
    assert "minecraft:stone" not in CROPS.seedPlanting("arris:rice")["soils"]
    assert CROPS.seedPlanting("arris:onion") == {"crop": "arris:onions_stage0", "soils": list(CropPlanting.FARMLANDS), "medium": "air"}
    assert CROPS.seedPlanting("minecraft:carrot") == {"crop": "arris:rich_soil_carrots0", "soils": [RICH, RICH_MOIST], "medium": "air"}
    for name in ("minecraft:diamond", None, {"a": 1}):
        assert CROPS.seedPlanting(name) is None, name


def testBadArgumentsAreRefusedWithoutTouchingTheWorld():
    level = _fresh().put((0, 0, 0), FARMLAND)
    for args in ((None, (0, 1, 0), 0), ("arris:cabbage_seeds", (0, 1), 0), ("arris:cabbage_seeds", "0,1,0", 0),
                 ("arris:cabbage_seeds", (0, True, 0), 0), ("arris:cabbage_seeds", (0, 1, 0), "0"), ("arris:cabbage_seeds", (0, float("nan"), 0), 0)):
        assert CROPS.plant(*args) is False, args
    assert level.nameAt((0, 1, 0)) == "minecraft:air" and level.setCalls == []
    level.put((0, 1, 0), "arris:cabbages_stage7")
    assert CROPS.harvest([0, 1], 0) is False and CROPS.harvest((0, 1, 0), None) is False and level.setCalls == []
    assert CROPS.plant("arris:cabbage_seeds", [0.5, 2.9, 0.5], 0) is False, "小数往下取整：(0, 2, 0) 下面不是耕地"


def testFarmersDelightsOwnErrorIsCaughtAndReportedOnce():
    own = CropsApi._services["own"]

    def broken(*args):
        raise RuntimeError("boom")

    own.harvest = broken                                         # 实例上的属性盖住类上的方法
    try:
        _fresh().put((0, 0, 0), FARMLAND).put((0, 1, 0), "arris:cabbages_stage7")
        with _Capture() as captured:
            assert CROPS.harvest((0, 1, 0), 0) is False
            assert CROPS.harvest((0, 1, 0), 0) is False
        assert captured.text().count("RuntimeError: boom") == 1, captured.text()
        assert LEVEL.nameAt((0, 1, 0)) == "arris:cabbages_stage7"
    finally:
        del own.harvest


# ---------------- 下游登记的处理者 ----------------

CORN_SEED, CORN_LOWER, CORN_UPPER, CORN_RIPE = "corn:seeds", "corn:lower", "corn:upper", "corn:upper_ripe"


class _Corn(object):
    """下游的两格高作物（像玉米乐事的玉米）：熟了的是上半那一格，收的时候上下两格一起处理；种的时候下半种在耕地上、上面一格要空着。"""

    def __init__(self):
        self.calls = []

    def matureState(self, blockName):
        return {"state": None, "value": None} if blockName == CORN_RIPE else None

    def seedPlanting(self, seedName):
        return {"crop": CORN_LOWER, "soils": [FARMLAND], "medium": "air"} if seedName == CORN_SEED else None

    def plant(self, seedName, pos, dimensionId, simulate=False):
        self.calls.append(("plant", seedName, pos, dimensionId, simulate))
        above = (pos[0], pos[1] + 1, pos[2])
        if LEVEL.nameAt((pos[0], pos[1] - 1, pos[2])) != FARMLAND or LEVEL.nameAt(pos) != "minecraft:air" or LEVEL.nameAt(above) != "minecraft:air":
            return False
        if not simulate:
            LEVEL.put(pos, CORN_LOWER).put(above, CORN_UPPER)
        return True

    def harvest(self, pos, dimensionId, actorId=None, replant=True):
        self.calls.append(("harvest", pos, dimensionId, actorId, replant))
        if LEVEL.nameAt(pos) != CORN_RIPE:
            return False
        LEVEL.put(pos, CORN_UPPER if replant else "minecraft:air")
        if not replant:
            LEVEL.put((pos[0], pos[1] - 1, pos[2]), "minecraft:air")
        return True


class _Registered(object):
    """with 块里登记的下游处理者，出来时去掉（_handlers 原地改回去）。"""

    def __init__(self, *handlers):
        self.handlers = handlers

    def __enter__(self):
        self.saved = list(CropsApi._handlers)
        for handler in self.handlers:
            assert CROPS.registerHandler(handler) == {"ok": True, "error": None}
        return self

    def __exit__(self, *exc):
        CropsApi._handlers[:] = self.saved
        return False


BERRY_PLANTING = {"crop": "x:berry0", "soils": [FARMLAND], "medium": "air"}


class _Claims(object):
    """认几个名字的处理者：names 里的方块 matureState 答 mature、种子 seedPlanting 答 planting（给 None 就是不认），
    plant / harvest 记下被调、答 result。"""

    def __init__(self, names, mature=None, planting=None, result=True):
        self.names, self.mature, self.planting, self.result, self.calls = names, mature, planting, result, []

    def matureState(self, blockName):
        return dict(self.mature) if blockName in self.names and self.mature is not None else None

    def seedPlanting(self, seedName):
        return dict(self.planting) if seedName in self.names and self.planting is not None else None

    def plant(self, *args):
        self.calls.append(("plant",) + args)
        return self.result

    def harvest(self, *args):
        self.calls.append(("harvest",) + args)
        return self.result


def testADownstreamCropIsAskedAfterFarmersDelightAndHarvestedByItsOwnHandler():
    corn = _Corn()
    level = _fresh().put((0, 0, 0), FARMLAND).put((2, 0, 0), FARMLAND).put((2, 1, 0), CORN_LOWER).put((2, 2, 0), CORN_RIPE)
    assert CROPS.matureState(CORN_RIPE) is None and CROPS.seedPlanting(CORN_SEED) is None, "登记之前没人认"
    with _Registered(corn):
        assert CROPS.matureState(CORN_RIPE) == {"state": None, "value": None} and CROPS.matureState(CORN_UPPER) is None
        assert CROPS.seedPlanting(CORN_SEED) == {"crop": CORN_LOWER, "soils": [FARMLAND], "medium": "air"}
        assert CROPS.matureState("arris:cabbages_stage7") == {"state": None, "value": None}, "农夫乐事的照旧"
        assert CROPS.plant(CORN_SEED, (0, 1, 0), 0, simulate=True) is True and level.nameAt((0, 1, 0)) == "minecraft:air"
        assert CROPS.plant(CORN_SEED, (0, 1, 0), 0) is True and (level.nameAt((0, 1, 0)), level.nameAt((0, 2, 0))) == (CORN_LOWER, CORN_UPPER)
        assert CROPS.harvest((2, 2, 0), 0, "maid") is True and level.nameAt((2, 2, 0)) == CORN_UPPER
        assert corn.calls[-1] == ("harvest", (2, 2, 0), 0, "maid", True), corn.calls
        assert CROPS.harvest((2, 2, 0), 0) is False, "没熟（上半不是熟的那一格）：没人认，不交给它"
        assert [call[0] for call in corn.calls] == ["plant", "plant", "harvest"], corn.calls
        assert CROPS.plant("arris:onion", (0, 1, 0), 0) is False and corn.calls[-1][0] == "harvest", "农夫乐事认的种子不问下游"
    assert CROPS.matureState(CORN_RIPE) is None, "去掉以后不再认"


def testTheFirstHandlerThatKnowsANameDecidesAndFarmersDelightComesFirst():
    stale = _Claims(("arris:cabbages_stage7", "arris:cabbage_seeds"), {"state": "x:age", "value": 3}, BERRY_PLANTING)
    first = _Claims(("x:berry", "x:berry_seed"), {"state": "x:age", "value": 3}, BERRY_PLANTING, result=False)
    second = _Claims(("x:berry", "x:berry_seed"), {"state": None, "value": None}, dict(BERRY_PLANTING, crop="x:other0"))
    level = _fresh().put((0, 0, 0), FARMLAND).put((0, 1, 0), "arris:cabbages_stage7").put((2, 1, 0), "x:berry", **{"x:age": 3})
    with _Registered(stale, first, second):
        assert CROPS.matureState("arris:cabbages_stage7") == {"state": None, "value": None}, "农夫乐事自己的先"
        assert CROPS.seedPlanting("arris:cabbage_seeds")["crop"] == "arris:cabbages_stage0"
        assert CROPS.harvest((0, 1, 0), 0) is True and stale.calls == []
        assert CROPS.matureState("x:berry") == {"state": "x:age", "value": 3}, "下游的按登记先后"
        assert CROPS.seedPlanting("x:berry_seed") == BERRY_PLANTING
        assert CROPS.harvest((2, 1, 0), 0, None, False) is False, "第一个认的说没成就是没成，不再往后问"
        assert first.calls == [("harvest", (2, 1, 0), 0, None, False)] and second.calls == []
        assert CROPS.plant("x:berry_seed", (2, 2, 0), 0, True) is False and first.calls[-1] == ("plant", "x:berry_seed", (2, 2, 0), 0, True)
        assert second.calls == [] and level.nameAt((2, 1, 0)) == "x:berry"


def testANameWithTrailingSpacesIsKeptAsItIsAndHandedOn():
    """农夫暇事的茶籽引擎里注册的就是 "arris:tea_seeds "（末尾一个空格，老存档里也是）：门面放行末尾的空格、原样交给处理者（不 strip，
    strip 了对不上引擎的 ID）；读到的方块名、处理者答的作物名 / 土壤名也一样。开头、中间有空格的照旧不认、不交给处理者。"""
    asked = []

    class _Tea(_Claims):
        def matureState(self, blockName):
            asked.append(("matureState", blockName))
            return _Claims.matureState(self, blockName)

        def seedPlanting(self, seedName):
            asked.append(("seedPlanting", seedName))
            return _Claims.seedPlanting(self, seedName)

    seed, ripe = "arris:tea_seeds ", "arris:tea_bush_ripe "
    planting = {"crop": "arris:tea_bush0 ", "soils": [FARMLAND, "x:tea_soil  "], "medium": "air"}
    tea = _Tea((seed, ripe), {"state": None, "value": None}, planting)
    _fresh().put((0, 0, 0), FARMLAND).put((2, 1, 0), ripe)
    with _Registered(tea):
        assert CROPS.seedPlanting(seed) == planting and CROPS.seedPlanting(u"arris:tea_seeds ") == planting
        assert CROPS.matureState(ripe) == {"state": None, "value": None}
        assert CROPS.plant(seed, (0, 1, 0), 0) is True and tea.calls[-1] == ("plant", seed, (0, 1, 0), 0, False)
        assert CROPS.harvest((2, 1, 0), 0) is True and tea.calls[-1] == ("harvest", (2, 1, 0), 0, None, True), "世界里读到的方块名也原样交过去"
        assert ("seedPlanting", seed) in asked and ("matureState", ripe) in asked and set(name for _m, name in asked) == set([seed, ripe]), asked
        del asked[:]
        for bad in (" arris:tea_seeds", "arris: tea_seeds", "arris:tea seeds ", " ", "arris: ", " arris:tea_seeds "):
            assert CROPS.seedPlanting(bad) is None and CROPS.matureState(bad) is None and CROPS.plant(bad, (0, 1, 0), 0) is False, repr(bad)
        assert asked == [], "开头、中间有空格的不交给处理者：%r" % asked


def testRegisteringNeedsTheFourMethodsHappensOnceAndOnlyOnTheServer():
    corn = _Corn()

    class _NoHarvest(object):
        matureState = seedPlanting = plant = staticmethod(lambda *args: None)

    class _NotCallable(_NoHarvest):
        harvest = "harvest"

    with _Registered(corn):
        assert CROPS.registerHandler(corn) == {"ok": True, "error": None} and CropsApi._handlers.count(corn) == 1, "同一个对象不重复加"
        assert CROPS.registerHandler(CropsApi._services["own"])["ok"] and CropsApi._services["own"] not in CropsApi._handlers
        for bad in (None, 3, "corn", _NoHarvest(), _NotCallable(), {"matureState": len}):
            assert CROPS.registerHandler(bad) == {"ok": False, "error": "invalid_handler"}, bad
        assert CLIENT.crops.registerHandler(_Corn()) == {"ok": False, "error": "server_only"}
        assert [handler for handler in CropsApi._handlers if handler is not corn] == [], "拒掉的、客户端的都没进表"
    assert corn not in CropsApi._handlers


def testAHandlerThatRaisesOrAnswersBadlyIsSkippedAndReportedOnce():
    class _Raising(_Claims):
        def matureState(self, blockName):
            raise ValueError("bad handler")

        def seedPlanting(self, seedName):
            return ["x:berry"]                                    # 写法不对：不是 {"crop", "soils", "medium"}

    raising = _Raising(("x:berry",))
    honest = _Claims(("x:berry", "x:berry_seed"), {"state": None, "value": None}, BERRY_PLANTING)
    wrong = _Claims(("x:melon", "x:melon_seed"), {"state": "x:age"}, {"crop": "x:melon0", "soils": [], "medium": "air"})   # 缺最小值；没有土壤
    _fresh().put((2, 1, 0), "x:berry")
    with _Registered(raising, honest, wrong):
        with _Capture() as captured:
            assert CROPS.matureState("x:berry") == {"state": None, "value": None}, "抛了异常的当它不认识，问下一个"
            assert CROPS.matureState("x:berry") == {"state": None, "value": None}
            assert CROPS.seedPlanting("x:berry_seed") == BERRY_PLANTING, "答得不对的当它不认识，问下一个"
            assert CROPS.matureState("x:melon") is None and CROPS.seedPlanting("x:melon_seed") is None
            assert CROPS.harvest((2, 1, 0), 0) is True and honest.calls == [("harvest", (2, 1, 0), 0, None, True)]
        text = captured.text()
        assert text.count("ValueError: bad handler") == 1 and text.count("Traceback") == 1, text
        assert text.count("的 matureState 出错") == 1 and text.count("的 matureState 答的不是") == 1, text
        assert text.count("的 seedPlanting 答的不是") == 2, "两个答错的处理者各打一次：%s" % text

    class _PlantRaises(_Claims):
        def plant(self, *args):
            raise RuntimeError("plant boom")

    with _Registered(_PlantRaises(("x:seed",), None, {"crop": "x:crop", "soils": [FARMLAND], "medium": "air"})):
        with _Capture() as captured:
            assert CROPS.plant("x:seed", (0, 1, 0), 0) is False
        assert "RuntimeError: plant boom" in captured.text()


def testAMaturityAnswerMissingAKeyIsABadAnswerNotRipeForEverything():
    """matureState 答 {}（缺 state / value 键也一样）：写法不对，打一次、当它不认识、问下一个。原来 {} 被规整成 {"state": None, "value": None}
    ——无条件熟了：抢走后面认这种方块的处理者，什么时候都交给它收。最小值是 NaN、无穷的也算写法不对。"""
    CropsApi._reported.clear()
    empties = [_Claims(("x:berry",), answer) for answer in ({}, {"state": None}, {"value": None}, {"state": "x:age", "value": float("nan")})]
    honest = _Claims(("x:berry",), {"state": None, "value": None})
    _fresh().put((2, 1, 0), "x:berry")
    with _Registered(*(empties + [honest])):
        with _Capture() as captured:
            assert CROPS.matureState("x:berry") == {"state": None, "value": None} and CROPS.matureState("x:berry") == {"state": None, "value": None}
            assert CROPS.harvest((2, 1, 0), 0) is True
        assert [empty.calls for empty in empties] == [[], [], [], []] and honest.calls == [("harvest", (2, 1, 0), 0, None, True)]
        assert captured.text().count("的 matureState 答的不是") == 4, "四个答错的各打一次：%s" % captured.text()
    with _Registered(_Claims(("x:berry",), {})):
        with _Capture():
            assert CROPS.matureState("x:berry") is None and CROPS.harvest((2, 1, 0), 0) is False, "只有它认：没人认"


def testAStateBasedCropIsHandedToHarvestOnlyOnceItsStateReachesTheValue():
    """matureState 答 {"state": "x:age", "value": 3}：harvest 交给它之前门面现读那一格的方块状态，≥ 3 才交（原来年龄 0 也交：没熟的被收了）。
    没有这个状态、读不到、状态值不是数都当没熟，答 False、不调处理者（也不往后问：这种方块归它）；布尔的状态按 0 / 1 比。"""
    CropsApi._reported.clear()
    berry = _Claims(("x:berry",), {"state": "x:age", "value": 3})
    bush = _Claims(("x:bush",), {"state": "x:ripe", "value": 1})
    later = _Claims(("x:berry", "x:bush"), {"state": None, "value": None})
    level = _fresh()
    ages = [0, 2, 3, 5, None, "3", 3.5]
    for index, age in enumerate(ages):
        level.put((2 * index, 1, 0), "x:berry", **({} if age is None else {"x:age": age}))
    level.put((20, 1, 0), "x:berry", **{"x:other": 9}).put((22, 1, 0), "x:bush", **{"x:ripe": True}).put((24, 1, 0), "x:bush", **{"x:ripe": False})
    with _Registered(berry, bush, later):
        answers = [CROPS.harvest((2 * index, 1, 0), 0) for index in range(len(ages))] + [CROPS.harvest((20, 1, 0), 0)]
        assert answers == [False, False, True, True, False, False, True, False], answers
        assert [call[1] for call in berry.calls] == [(4, 1, 0), (6, 1, 0), (12, 1, 0)], "没熟的不交给它：%r" % berry.calls
        assert CROPS.harvest((22, 1, 0), 0) is True and CROPS.harvest((24, 1, 0), 0) is False and [call[1] for call in bush.calls] == [(22, 1, 0)]
        assert later.calls == [], "这种方块归第一个认的：没熟也不往后问"
        reader = CropsApi._services["statesAt"]

        def broken(pos, dimensionId):
            raise RuntimeError("states boom")

        CropsApi._services["statesAt"] = broken
        try:
            with _Capture() as captured:
                assert CROPS.harvest((4, 1, 0), 0) is False and CROPS.harvest((6, 1, 0), 0) is False, "读状态出错：当没熟"
            assert captured.text().count("RuntimeError: states boom") == 1 and len(berry.calls) == 3, captured.text()
        finally:
            CropsApi._services["statesAt"] = reader


def testACropWithSeveralRipeStatesIsRipeWhenAnyOfThemIsReached():
    """matureState 报几个成熟状态（农夫暇事的双果咖啡茎：第二个果位 arris:age1）：另带 "anyOf"，"state" / "value" 照旧是其中一条（老读者照它判）；
    门面的答案原样带上 anyOf（新字典、新列表），harvest 交出去之前任一条够了就交。anyOf 写错（空的、不是列表、里面有写错的、没有 "state" 那一条、
    熟不熟看方块名却带了 anyOf）是写法不对：打一次、当它不认识。"""
    CropsApi._reported.clear()
    both = [{"state": "arris:age", "value": 3}, {"state": u"arris:age1", "value": 3}]
    coffee = _Claims(("x:coffee",), {"state": "arris:age", "value": 3, "anyOf": both})
    level = _fresh()
    ages = ((0, 0), (3, 0), (0, 3), (2, 2), (3, 3), (None, 3))
    for index, (age, age1) in enumerate(ages):
        states = dict((name, value) for name, value in (("arris:age", age), ("arris:age1", age1)) if value is not None)
        level.put((2 * index, 1, 0), "x:coffee", **states)
    with _Registered(coffee):
        answer = CROPS.matureState("x:coffee")
        assert answer == {"state": "arris:age", "value": 3, "anyOf": [{"state": "arris:age", "value": 3}, {"state": "arris:age1", "value": 3}]}
        assert answer["anyOf"] is not both and [type(entry["state"]) for entry in answer["anyOf"]] == [str, str], "新列表、状态名是 str"
        answer["anyOf"].append({"state": "x:other", "value": 0})
        assert len(CROPS.matureState("x:coffee")["anyOf"]) == 2, "每次给新的"
        harvested = [CROPS.harvest((2 * index, 1, 0), 0) for index in range(len(ages))]
        assert harvested == [False, True, True, False, True, True], harvested
        assert [call[1] for call in coffee.calls] == [(2, 1, 0), (4, 1, 0), (8, 1, 0), (10, 1, 0)], coffee.calls
    for wrong in ({"state": "arris:age", "value": 3, "anyOf": []}, {"state": "arris:age", "value": 3, "anyOf": "arris:age1"},
                  {"state": "arris:age", "value": 3, "anyOf": [{"state": "arris:age1", "value": 3}]},
                  {"state": "arris:age", "value": 3, "anyOf": [{"state": "arris:age", "value": 3}, {"state": "arris:age1"}]},
                  {"state": "arris:age", "value": 3, "anyOf": [{"state": "arris:age", "value": 3}, {"state": "", "value": 3}]},
                  {"state": None, "value": None, "anyOf": both}):
        CropsApi._reported.clear()
        with _Registered(_Claims(("x:coffee",), wrong)):
            with _Capture() as captured:
                assert CROPS.matureState("x:coffee") is None and CROPS.harvest((4, 1, 0), 0) is False, wrong
            assert "的 matureState 答的不是" in captured.text(), wrong
    CropsApi._reported.clear()


class _Booster(_Claims):
    """带可选的第五个方法 boneMeal 的处理者（沃土催熟用）：names 里的方块答 answer，别的答 None（不认识）；每次被问都记下。"""

    def __init__(self, names, answer=True):
        _Claims.__init__(self, names)
        self.answer, self.boosts = answer, []

    def boneMeal(self, blockName, pos, dimensionId):
        self.boosts.append((blockName, pos, dimensionId))
        return self.answer if blockName in self.names else None


class _BlockTags(object):
    """引擎口：只答方块标签的反查（members = {标签: [方块名]}）：下游在自己的 netease_tags 里登记的。"""

    def __init__(self, members):
        self.members = members

    def ready(self):
        return True

    def blocksOf(self, tag):
        return self.members.get(tag)


def _tagged(members):
    ItemTags = fdtest.load("Shared.Rules.ItemTags")
    for side in ItemTags.SIDES:
        ItemTags.setPort(side, None)
    if members:
        ItemTags.setPort("server", _BlockTags(members))


def _richTick(soil, above=None, below=None, roll=0.0, water=True):
    """(0, 0, 0) 摆 soil、上面摆 above、下面摆 below（湿润要水：水平 3 格外一格水），随机数掷 roll，跑一次 soil 的随机刻。"""
    level = _fresh().put((0, 0, 0), soil)
    for pos, name in (((0, 1, 0), above), ((0, -1, 0), below)):
        if name:
            level.put(pos, name)
    level.water = set([(0, 3, 0, 0)]) if water else set()
    RichSoil.random = fdtest.load("Server.BoneMeal").random = ScriptRng(randoms=[roll], ints=[2])
    args = {"fullName": soil, "blockName": soil, "posX": 0, "posY": 0, "posZ": 0, "dimensionId": 0, "brightness": 15, "auxValue": 0}
    fdtest.load("Server.EventRegistry").dispatch("BlockRandomTickServerEvent", args, soil)
    return level


def testRichSoilBoostsADownstreamCropOrSaplingThroughItsHandlersBoneMeal():
    """JE 的沃土 / 湿的沃土耕地每次随机刻掷一次（0.2 × 3 / 2.35），对上面那一格的 BonemealableBlock 照骨粉催熟：下游的作物、树苗问它登记进
    ext.crops 的处理者可选的 boneMeal(方块名, 那一格, 维度)——没有这个方法的跳过、登记照旧；答 True 催熟了（农夫乐事冒骨粉的粒子，没有声音），
    False 认这个方块、这一下没长（不往后问），None 不认识（问下一个）。掷没中、干的沃土耕地、不受沃土影响的植物、农夫乐事自己的作物都不问它。"""
    random.seed(0)
    plain = _Claims(("x:corn0",))                                       # 没有 boneMeal：跳过，登记也照旧收
    corn, palm = _Booster(("x:corn0",)), _Booster(("x:palm_sapling",))
    nope = _Booster(("x:stalk",), answer=False)
    later = _Booster(("x:stalk",))
    Tags = fdtest.load("Shared.Data.Tags")
    try:
        with _Registered(plain, corn, palm, nope, later):
            level = _richTick(RICH_MOIST, "x:corn0")
            assert corn.boosts == [("x:corn0", (0, 1, 0), 0)] and palm.boosts == [], "认它的那个答了 True：后面的不再问"
            assert level.particles == [(0.5, 1.5, 0.5)] and level.sounds == [], "催熟了：只冒骨粉的粒子（JE 的 levelEvent 2005）"
            level = _richTick("arris:rich_soil", "x:palm_sapling")
            assert palm.boosts[-1] == ("x:palm_sapling", (0, 1, 0), 0) and level.particles == [(0.5, 1.5, 0.5)], "沃土上的树苗也催"
            level = _richTick(RICH_MOIST, "x:stalk")
            assert nope.boosts[-1][0] == "x:stalk" and later.boosts == [] and level.particles == [], "答 False：认它、没长，不往后问、不冒粒子"
            del corn.boosts[:]
            for kwargs in ({"roll": 0.9}, {"water": False}):
                _richTick(RICH_MOIST if "roll" in kwargs else RICH, "x:corn0", **kwargs)
            _tagged({Tags.UNAFFECTED_BY_RICH_SOIL: ["x:corn0"]})              # 下游登记进 farmersdelight:unaffected_by_rich_soil 的
            _richTick(RICH_MOIST, "x:corn0")
            _tagged(None)
            level = _richTick(RICH_MOIST, "arris:cabbages_stage0")
            assert corn.boosts == [] and level.nameAt((0, 1, 0)) == "arris:cabbages_stage2", "掷没中、干的、不受影响的不问；农夫乐事自己的作物照旧"
            assert all(call[0] != "arris:cabbages_stage0" for booster in (corn, palm, nope, later) for call in booster.boosts)
            level = _richTick(RICH_MOIST)
            assert all(call[0] != "minecraft:air" for booster in (corn, palm, nope, later) for call in booster.boosts), "上面是空气：不问"
            level = _fresh().put((0, 1, 0), "x:corn0")
            Crops.OnServerItemUse({"itemDict": {"newItemName": "minecraft:bone_meal", "newAuxValue": 0, "count": 1}, "blockName": "x:corn0",
                                   "x": 0, "y": 1, "z": 0, "face": 1, "dimensionId": 0, "entityId": "p1", "ret": False})
            assert corn.boosts == [], "玩家拿骨粉点下游的作物不走这里（归下游自己的骨粉处理）"
    finally:
        _tagged(None)
        RichSoil.random = fdtest.load("Server.BoneMeal").random = random


def testRichSoilAlsoAsksAboutADownstreamPlantHangingBelowIt():
    """JE 的 tryBoostingPlantsAboveAndBelow：上面那一格不是倒挂的、催不动，就看下面那一格在不在 planted_from_below 里：
    下游登记进这个标签（或名单）的倒挂植物也问它的 boneMeal，催熟了在那一格冒粒子。"""
    vine = _Booster(("x:hanging_vine",))
    _tagged({fdtest.load("Shared.Data.Tags").PLANTED_FROM_BELOW: ["x:hanging_vine"]})
    try:
        with _Registered(vine):
            level = _richTick("arris:rich_soil", below="x:hanging_vine")
            assert vine.boosts == [("x:hanging_vine", (0, -1, 0), 0)] and level.particles == [(0.5, -0.5, 0.5)], (vine.boosts, level.particles)
    finally:
        _tagged(None)
        RichSoil.random = fdtest.load("Server.BoneMeal").random = random


def testABoneMealHandlerThatRaisesOrAnswersBadlyIsReportedOnceAndTheNextOneIsAsked():
    CropsApi._reported.clear()

    class _Raising(_Booster):
        def boneMeal(self, blockName, pos, dimensionId):
            raise ValueError("boost boom")

    class _Odd(_Booster):
        def boneMeal(self, blockName, pos, dimensionId):
            return "yes"

    honest = _Booster(("x:corn0",))
    try:
        with _Registered(_Raising(("x:corn0",)), _Odd(("x:corn0",)), honest):
            with _Capture() as captured:
                _richTick(RICH_MOIST, "x:corn0")
                level = _richTick(RICH_MOIST, "x:corn0")
            assert len(honest.boosts) == 2 and level.particles == [(0.5, 1.5, 0.5)], "出错的、答错的当不认识，问下一个"
            text = captured.text()
            assert text.count("ValueError: boost boom") == 1 and text.count("的 boneMeal 答的不是") == 1, text
            assert CropBoost.askHandlers("not a name", (0, 1, 0), 0) is False and CropBoost.askHandlers("x:corn0", (0, 1), 0) is False
            assert CropBoost.askHandlers("x:corn0", (0, 1, 0), "0") is False and len(honest.boosts) == 2, "参数写法不对：不问"
    finally:
        RichSoil.random = fdtest.load("Server.BoneMeal").random = random


def testOnlyARealTrueFromPlantOrHarvestCountsAsDone():
    """处理者的 plant / harvest 答真正的 True 才算成。字符串 "false" / "true"、1、0 这些写法不对：打一次、当没成（原来 bool("false") 是真，
    调用方按种下了扣种子、按收了记活）；False、None 是没成，不打。"""
    CropsApi._reported.clear()
    _fresh().put((2, 1, 0), "x:berry")
    kept = []                                                       # 留着引用：id 不重用，每个处理者各打各的
    for answer, done, bad in (("false", False, True), ("true", False, True), (1, False, True), (0, False, True), ([True], False, True),
                              (None, False, False), (False, False, False), (True, True, False)):
        claims = _Claims(("x:berry", "x:berry_seed"), {"state": None, "value": None}, BERRY_PLANTING, result=answer)
        kept.append(claims)
        with _Registered(claims):
            with _Capture() as captured:
                assert [CROPS.plant("x:berry_seed", (2, 2, 0), 0), CROPS.harvest((2, 1, 0), 0)] == [done, done], answer
                assert [CROPS.plant("x:berry_seed", (2, 2, 0), 0, True), CROPS.harvest((2, 1, 0), 0)] == [done, done], answer
            text = captured.text()
            assert len(claims.calls) == 4, claims.calls
            assert (text.count("的 plant 答的不是 True / False"), text.count("的 harvest 答的不是 True / False")) == ((1, 1) if bad else (0, 0)), text


# ---------------- 下游的土催熟农夫乐事自己的植物 ----------------

def _boostScene():
    """(0, 0, 0) 起一排下游的土（复生土），上面各摆一样东西：农夫乐事的作物、熟透的作物、菌落、野生作物、沙地灌木、下游的作物、原版的作物、空气。"""
    level = _fresh()
    for x in range(0, 18, 2):
        level.put((x, 0, 0), "nethers:resurgent_soil")
    level.put((0, 1, 0), "arris:cabbages_stage0").put((2, 1, 0), "arris:cabbages_stage7")
    level.put((4, 1, 0), "arris:brown_mushroom_colony", **{"arris:growth": 2}).put((6, 1, 0), "arris:wild_cabbages")
    level.put((8, 1, 0), "arris:sandy_shrub").put((10, 1, 0), "x:corn0").put((12, 1, 0), "minecraft:wheat")
    level.put((16, 1, 0), "arris:rich_soil_wheat0")
    return level


def testBoostGrowsFarmersDelightsOwnPlantTheWayItsRichSoilDoes():
    """ext.crops.boost（能力 crop_boost，服务端）：下游的土（下界乐事的复生土）催熟那一格上农夫乐事自己的植物，和农夫乐事的沃土对它做的一样
    （Server/BoneMeal.BoostOwnPlant，沃土的 BoostPlant 里农夫乐事自己的那一支）：骨粉规矩长一下、冒骨粉的粒子、没有声音。
    不掷概率（随机数给 0.99：沃土那一掷是掷不中的），不问下游的处理者（下游的作物答 False，处理者的 boneMeal 一次也没被问）；
    不受沃土影响的（菌落、野生作物、沙地灌木）、熟透了的、不是农夫乐事的、空气答 False，世界不动、不冒粒子。"""
    assert "crop_boost" in Events.SERVER_CAPABILITIES and "crop_boost" not in Events.CLIENT_CAPABILITIES
    BoneMeal = fdtest.load("Server.BoneMeal")
    corn = _Booster(("x:corn0",))
    try:
        with _Registered(corn):
            level = _boostScene()
            BoneMeal.random = ScriptRng(randoms=[0.99], ints=[2])
            assert CROPS.boost((0, 1, 0), 0) is True and level.nameAt((0, 1, 0)) == "arris:cabbages_stage2", "卷心菜 +2 个年龄（骨粉的规矩）"
            assert level.particles == [(0.5, 1.5, 0.5)] and level.sounds == [], "只冒骨粉的粒子（JE 的 levelEvent 2005），没有声音"
            BoneMeal.random = ScriptRng(randoms=[0.99], ints=[2])
            assert CROPS.boost([16.5, 1.9, 0.2], 0) is True and level.nameAt((16, 1, 0)) == "arris:rich_soil_wheat2", "沃土耕地上的原版作物也是；坐标小数往下取整"
            del level.particles[:]
            calls = len(level.setCalls)
            for x, name in ((2, "arris:cabbages_stage7"), (4, "arris:brown_mushroom_colony"), (6, "arris:wild_cabbages"), (8, "arris:sandy_shrub"),
                            (10, "x:corn0"), (12, "minecraft:wheat"), (14, "minecraft:air")):
                assert CROPS.boost((x, 1, 0), 0) is False and level.nameAt((x, 1, 0)) == name, name
            assert level.statesAt((4, 1, 0)) == {"arris:growth": 2}, "菌落不受沃土影响：年龄不动（菌落在下游的土上长不长看 mushroom_colony_growable_on）"
            assert len(level.setCalls) == calls and level.particles == [] and corn.boosts == [], "世界不动、不冒粒子、不问下游的处理者"
    finally:
        BoneMeal.random = random


def testBoostRefusesWhereItCannotWriteAndOnBadArgumentsAndOffTheServer():
    """写方块没写上（引擎答 False）答 False、不冒粒子；坐标 / 维度写法不对、客户端、实现还没交进来都答 False，不动世界；
    农夫乐事那一半出错接住、只打一次调用栈。"""
    BoneMeal = fdtest.load("Server.BoneMeal")
    try:
        level = _boostScene()
        BoneMeal.random = ScriptRng(randoms=[0.99], ints=[2])
        with _Refused(_cells((0, 1, 0))):
            assert CROPS.boost((0, 1, 0), 0) is False
        assert level.nameAt((0, 1, 0)) == "arris:cabbages_stage0" and level.particles == []
        for args in (((0, 1), 0), ("0,1,0", 0), ((0, True, 0), 0), ((0, float("nan"), 0), 0), ((0, 1, 0), "0"), ((0, 1, 0), None)):
            assert CROPS.boost(*args) is False, args
        assert CLIENT.crops.boost((0, 1, 0), 0) is False
        saved = dict(CropsApi._services)
        CropsApi._services.clear()
        try:
            assert CROPS.boost((0, 1, 0), 0) is False, "实现还没交进来"
        finally:
            CropsApi._services.update(saved)
        assert level.nameAt((0, 1, 0)) == "arris:cabbages_stage0" and level.setCalls == [] and level.particles == []
        own = CropsApi._services["own"]

        def broken(pos, dimensionId):
            raise RuntimeError("boost inside")

        CropsApi._reported.clear()
        own.boost = broken                                       # 实例上的属性盖住类上的方法
        try:
            with _Capture() as captured:
                assert CROPS.boost((0, 1, 0), 0) is False and CROPS.boost((0, 1, 0), 0) is False
            assert captured.text().count("RuntimeError: boost inside") == 1, captured.text()
        finally:
            del own.boost
        assert CROPS.boost((0, 1, 0), 0) is True and level.nameAt((0, 1, 0)) == "arris:cabbages_stage2", "拿掉以后照常"
    finally:
        BoneMeal.random = random
        CropsApi._reported.clear()


# ---------------- 种 ----------------

def testSeedsArePlantedLikeAPlayerPlantsThem():
    level = _fresh().put((0, 0, 0), FARMLAND).put((2, 0, 0), RICH).put((4, 0, 0), "minecraft:dirt").put((4, 1, 0), "minecraft:water")
    level.put((6, 0, 0), RICH_MOIST).put((8, 0, 0), FARMLAND).put((8, 1, 0), "minecraft:stone")
    assert CROPS.plant("arris:cabbage_seeds", (0, 1, 0), 0, simulate=True) is True and level.setCalls == [], "模拟：种得下，世界不动"
    assert CROPS.plant("arris:cabbage_seeds", (0, 1, 0), 0) is True and level.nameAt((0, 1, 0)) == "arris:cabbages_stage0"
    assert level.setCalls[-1] == ((0, 1, 0), "arris:cabbages_stage0", 0, 0, False), "照脚本种的样子放：不通知邻居"
    assert level.sounds[-1] == (0, (0.5, 1, 0.5), "dig.grass")
    assert CROPS.plant("arris:tomato_seeds", (2, 1, 0), 0) is True and level.nameAt((2, 1, 0)) == "arris:budding_tomatoes_stage0"
    assert CROPS.plant("arris:rice", (4, 1, 0), 0) is True and level.nameAt((4, 1, 0)) == "arris:rice_stage0", "稻米种进水里"
    assert CROPS.plant("minecraft:wheat_seeds", (6, 1, 0), 0) is True and level.nameAt((6, 1, 0)) == "arris:rich_soil_wheat0"
    assert CROPS.plant("minecraft:wheat_seeds", (0, 1, 0), 0) is False, "那一格已经种上了"
    assert CROPS.plant("arris:onion", (8, 1, 0), 0) is False, "上面压着石头"
    assert len(level.setCalls) == 4


def testWrongGroundWrongMediumAndDarknessAreRefused():
    level = _fresh().put((0, 0, 0), "minecraft:dirt").put((2, 0, 0), FARMLAND).put((4, 0, 0), "minecraft:sand").put((4, 1, 0), "minecraft:water")
    level.put((6, 0, 0), FARMLAND).put((6, 1, 0), "minecraft:water").put((8, 0, 0), FARMLAND).put((10, 0, 0), RICH)
    assert CROPS.plant("arris:cabbage_seeds", (0, 1, 0), 0) is False, "泥土上种不了卷心菜"
    assert CROPS.plant("arris:rice", (2, 1, 0), 0) is False, "上面是空气：稻米种不了"
    assert CROPS.plant("arris:rice", (4, 1, 0), 0) is False, "沙子不是稻米的地"
    assert CROPS.plant("arris:cabbage_seeds", (6, 1, 0), 0) is False, "水里种不了卷心菜"
    assert CROPS.plant("arris:rice", (6, 1, 0), 0) is True and level.nameAt((6, 1, 0)) == "arris:rice_stage0", "水下的耕地能种稻"
    assert CROPS.plant("minecraft:wheat_seeds", (8, 1, 0), 0) is False, "原版耕地上的原版种子不归农夫乐事种"
    level.light[(0, 8, 1, 0)] = level.light[(0, 10, 1, 0)] = 0                  # 正午读到 0：原始亮度确定不到 8
    assert CROPS.plant("arris:onion", (8, 1, 0), 0) is False and CROPS.plant("minecraft:carrot", (10, 1, 0), 0) is False
    level.time = MIDNIGHT                                                        # 夜里估成 11（RawLight 只估高）：放行
    assert CROPS.plant("arris:onion", (8, 1, 0), 0, simulate=True) is True
    level.time = 6000
    level.put((0, 0, 0), "minecraft:mud").put((0, 1, 0), "minecraft:water")
    level.light[(0, 0, 1, 0)] = 0
    assert CROPS.plant("arris:rice", (0, 1, 0), 0) is True, "稻苗不看光（RiceBlock.canSurvive）"


def _riceScene():
    """泥土上一排水：水源、流水（liquid_depth 3）、往下落的水（8）、叫 flowing_water 的水源（liquid_depth 0，算水源）和流水（2，不算）、
    读不到状态的水。"""
    level = _fresh()
    cells = {"source": ((0, 1, 0), "minecraft:water", {"liquid_depth": 0}), "flowing": ((2, 1, 0), "minecraft:water", {"liquid_depth": 3}),
             "falling": ((4, 1, 0), "minecraft:water", {"liquid_depth": 8}),
             "flowing_block": ((6, 1, 0), "minecraft:flowing_water", {"liquid_depth": 0}), "unread": ((8, 1, 0), "minecraft:water", None),
             "flowing_block_deep": ((10, 1, 0), "minecraft:flowing_water", {"liquid_depth": 2})}
    for pos, name, states in cells.values():
        level.put((pos[0], 0, pos[2]), "minecraft:dirt").put(pos, name, **(states or {}))
        if states is None:
            level.states.pop((0,) + pos, None)                                   # GetBlockStates 读不到
    return level, dict((key, value[0]) for key, value in cells.items())


def testRiceIsPlantedOnlyInAWaterSourceThroughTheInterface():
    level, cells = _riceScene()
    for key in ("flowing", "falling", "flowing_block_deep", "unread"):
        assert CROPS.plant("arris:rice", cells[key], 0, simulate=True) is False and CROPS.plant("arris:rice", cells[key], 0) is False, key
    assert level.setCalls == [] and level.sounds == [], "不是水源：不种、不响"
    for key in ("source", "flowing_block"):
        assert CROPS.plant("arris:rice", cells[key], 0) is True and level.nameAt(cells[key]) == "arris:rice_stage0", "水源照种：" + key


def testRiceAndWildRiceShareOneWaterSourceRule():
    """种稻（玩家、接口）和放野生稻判水源是同一个函数 CropPlanting.waterSource（JE 的 RiceBlock、WildRiceBlock 都只看流体是水、amount 8）"""
    WildCrops = fdtest.load("Server.WildCrops")
    _level, cells = _riceScene()
    asked = []
    original = CropPlanting.waterSource
    CropPlanting.waterSource = lambda cellName, states: asked.append(cellName) or original(cellName, states)
    try:
        wild = dict((key, WildCrops._fullWaterSource(pos, 0)) for key, pos in cells.items())
        planted = dict((key, CROPS.plant("arris:rice", pos, 0, simulate=True)) for key, pos in cells.items())
    finally:
        CropPlanting.waterSource = original
    expected = dict((key, key in ("source", "flowing_block")) for key in cells)
    assert wild == planted == expected, (wild, planted)
    assert len(asked) == 2 * len(cells), asked


def testAPlayerPlantsRiceOnlyInAWaterSourceToo():
    """玩家拿稻米点水下泥土的顶面（Crops._plantRice）：同一条规矩，不是水源时提示「得种在水里」、不扣稻米（JE：getStateForPlacement 给 null）。"""
    Tips = fdtest.load("Shared.Data.Tips")
    Registry = fdtest.load("Server.EventRegistry")
    level, cells = _riceScene()
    results = {}
    for key, pos in sorted(cells.items()):
        item = {"newItemName": "arris:rice", "newAuxValue": 0, "count": 3}
        args = {"itemDict": item, "blockName": "minecraft:dirt", "x": pos[0], "y": 0, "z": pos[2], "face": 1, "dimensionId": 0,
                "entityId": "p1", "ret": False}
        del level.tips[:]
        Registry.dispatch("ServerItemUseOnEvent", args, "minecraft:dirt")
        results[key] = (level.nameAt(pos) == "arris:rice_stage0", item["count"], [text for _player, text in level.tips])
    tip = [fdtest.tipText(Tips.RICE_INVALID_PLACEMENT)]
    for key in ("source", "flowing_block"):
        assert results[key] == (True, 2, []), (key, results[key])
    for key in ("flowing", "falling", "flowing_block_deep", "unread"):
        assert results[key] == (False, 3, tip), (key, results[key])


def testAPlantingThatIsNotWrittenIsNotPlanted():
    """种下那一下没写进世界（注入 SetBlockNew 答 False：区块没加载、离玩家太远……）：答 False、不响声（原来答 True，地上还是空气，
    调用方先扣的种子白扣了）；simulate 不写世界，照样答种得下。"""
    level = _fresh().put((0, 0, 0), FARMLAND).put((2, 0, 0), "minecraft:dirt").put((2, 1, 0), "minecraft:water")
    with _Refused(_cells((0, 1, 0), (2, 1, 0))) as refused:
        assert CROPS.plant("arris:cabbage_seeds", (0, 1, 0), 0, simulate=True) is True
        assert CROPS.plant("arris:cabbage_seeds", (0, 1, 0), 0) is False and CROPS.plant("arris:rice", (2, 1, 0), 0) is False
    assert refused.tries == [((0, 1, 0), "arris:cabbages_stage0", 0), ((2, 1, 0), "arris:rice_stage0", 0)], refused.tries
    assert level.nameAt((0, 1, 0)) == "minecraft:air" and level.nameAt((2, 1, 0)) == "minecraft:water" and level.sounds == []
    assert CROPS.plant("arris:cabbage_seeds", (0, 1, 0), 0) is True and level.sounds == [(0, (0.5, 1, 0.5), "dig.grass")], "写得上就照常"


# ---------------- 收 ----------------

def testBrokenCropsDropTheirLootAndAreReplanted():
    level = _fresh().put((0, 0, 0), FARMLAND).put((0, 1, 0), "arris:cabbages_stage7").put((2, 0, 0), RICH).put((2, 1, 0), "arris:rich_soil_carrots3")
    level.put((4, 0, 0), FARMLAND).put((4, 1, 0), "arris:onions_stage3").put((6, 0, 0), FARMLAND).put((6, 1, 0), "arris:cabbages_stage6")
    assert CROPS.harvest((0, 1, 0), 0) is True and level.nameAt((0, 1, 0)) == "arris:cabbages_stage0"
    assert level.setCalls == [((0, 1, 0), "minecraft:air", 0, 1, True), ((0, 1, 0), "arris:cabbages_stage0", 0, 0, False)], \
        "照战利品表打掉（旧方块处理 1、通知邻居），再种回第 0 阶"
    assert CROPS.harvest((2, 1, 0), 0, "maid", True) is True and level.nameAt((2, 1, 0)) == "arris:rich_soil_carrots0"
    assert CROPS.harvest((4, 1, 0), 0, replant=False) is True and level.nameAt((4, 1, 0)) == "minecraft:air", "不种回"
    del level.setCalls[:]
    assert CROPS.harvest((6, 1, 0), 0) is False and CROPS.harvest((8, 1, 0), 0) is False and level.setCalls == [], "没熟的、空地不动"
    assert level.entities == [], "掉落是引擎照战利品表掉的，接口自己不另掉东西"


def testTomatoesArePickedLikeARightClickWithTheVineOverhead():
    level = _fresh().put((0, 0, 0), FARMLAND).put((0, 1, 0), "arris:budding_tomatoes_stage6")
    level.put((0, 2, 0), "arris:tomatoes_vine_stage1").put((0, 3, 0), "arris:tomatoes_vine_stage3").put((0, 4, 0), "arris:rope")
    Crops.random = ScriptRng(randoms=[0.5], ints=[2])
    Crops.probability = lambda percent: percent == Crops.ROTTEN_TOMATO_PERCENT
    try:
        assert CROPS.harvest((0, 3, 0), 0, "maid", replant=False) is True, "头顶绳上的熟藤照摘"
        assert level.nameAt((0, 3, 0)) == "arris:tomatoes_vine_stage0" and level.nameAt((0, 4, 0)) == "arris:rope"
        assert [(item["itemName"], item["count"], pos) for item, _dim, pos in level.entities] == \
            [("arris:tomato", 2, (0.5, 3, 0.5)), ("arris:rotten_tomato", 1, (0.5, 3, 0.5))]
        assert level.sounds == [(0, (0.5, 3.5, 0.5), "block.sweet_berry_bush.pick")]
        Crops.probability = lambda percent: False
        assert CROPS.harvest((0, 1, 0), 0) is True and level.nameAt((0, 1, 0)) == "arris:budding_tomatoes_stage3", "地上那株退回番茄第 0 龄"
        assert level.nameAt((0, 2, 0)) == "arris:tomatoes_vine_stage1" and len(level.entities) == 3
        assert CROPS.harvest((0, 2, 0), 0) is False, "没熟的藤不摘"
        assert all(handling == 0 and not notify for _pos, _name, _dim, handling, notify in level.setCalls), "摘不是打掉：不掉战利品、不通知邻居"
    finally:
        Crops.random, Crops.probability = random, fdtest.load("Shared.Rules.Ticks").probability


def testAPlayersClickHandledAfterTheInterfacePickedTheTomatoPicksNothing():
    """同一下点击：别的模组先经 ext.crops 摘了这株番茄，玩家这次点击的事件才处理到，事件里带的还是熟番茄的名字。共用的 PickTomato 现读
    那一格，已经退阶了：不再掉番茄、不响、不记成就（原来照事件里的名字又摘一次：刷番茄），这一下照样拦下。"""
    ripe, picked = "arris:budding_tomatoes_stage6", "arris:budding_tomatoes_stage3"
    level = _fresh().put((0, 0, 0), FARMLAND).put((0, 1, 0), ripe)
    seen, unsubscribe = _harvestedDeeds()
    Crops.random = ScriptRng(randoms=[0.5], ints=[1, 1])
    Crops.probability = lambda percent: False
    try:
        assert CROPS.harvest((0, 1, 0), 0, "maid") is True and level.nameAt((0, 1, 0)) == picked
        assert len(level.entities) == 1 and len(level.sounds) == 1 and seen == [], "接口收的不记玩家的成就"
        args = {"blockName": ripe, "playerId": "p1", "x": 0, "y": 1, "z": 0, "dimensionId": 0}
        Crops.OnTomatoUse(args)
        assert len(level.entities) == 1 and len(level.sounds) == 1, "过期的事件不再掉番茄：%r" % (level.entities,)
        assert level.nameAt((0, 1, 0)) == picked and seen == [] and args["cancel"] is True
        level.put((0, 1, 0), "arris:tomatoes_vine_stage3")
        assert Crops.PickTomato(ripe, (0, 1, 0), 0) is False, "那一格现在是另一种熟番茄：也不是调用方以为的那一株，不摘"
        assert level.nameAt((0, 1, 0)) == "arris:tomatoes_vine_stage3" and len(level.entities) == 1
        level.put((0, 1, 0), ripe)
        Crops.OnTomatoUse(args)
        assert level.nameAt((0, 1, 0)) == picked and len(level.entities) == 2 and seen == [("p1", ripe)], "平常玩家摘照旧：掉番茄、记成就"
    finally:
        unsubscribe()
        Crops.random, Crops.probability = random, fdtest.load("Shared.Rules.Ticks").probability


def testATomatoWhoseSwapIsNotWrittenGivesNothing():
    """退阶没写进世界（SetBlockNew 答 False：区块没加载、离玩家太远……）：接口收、玩家右键（共用 PickTomato）都不掉番茄、不响、不记成就，
    株子还是熟的（原来先掉番茄、后换方块，没换上照样掉：能一直摘）。"""
    level = _fresh().put((0, 0, 0), FARMLAND).put((0, 1, 0), "arris:budding_tomatoes_stage6").put((2, 1, 0), "arris:tomatoes_vine_stage3")
    seen, unsubscribe = _harvestedDeeds()
    try:
        with _Refused(_cells((0, 1, 0), (2, 1, 0))) as refused:
            assert CROPS.harvest((0, 1, 0), 0, "maid") is False and CROPS.harvest((2, 1, 0), 0) is False
            args = {"blockName": "arris:tomatoes_vine_stage3", "playerId": "p1", "x": 2, "y": 1, "z": 0, "dimensionId": 0}
            Crops.OnTomatoUse(args)
        assert [name for _pos, name, _handling in refused.tries] == \
            ["arris:budding_tomatoes_stage3", "arris:tomatoes_vine_stage0", "arris:tomatoes_vine_stage0"], "试过退阶，没写上"
        assert level.entities == [] and level.sounds == [] and seen == [] and args["cancel"] is True
        assert level.nameAt((0, 1, 0)) == "arris:budding_tomatoes_stage6" and level.nameAt((2, 1, 0)) == "arris:tomatoes_vine_stage3"
    finally:
        unsubscribe()


def testARipePanicleIsCutAndTheLowerHalfGoesBackToRipeRice():
    level = _fresh().put((0, 0, 0), "minecraft:dirt").put((0, 1, 0), "arris:rice_supporting").put((0, 2, 0), "arris:rice_upper_crop_stage3")
    assert CROPS.harvest((0, 2, 0), 0) is True
    assert level.nameAt((0, 2, 0)) == "minecraft:air" and level.nameAt((0, 1, 0)) == "arris:rice_stage3", "不用补种：下半再长穗"
    assert level.setCalls == [((0, 2, 0), "minecraft:air", 0, 1, True), ((0, 1, 0), "arris:rice_stage3", 0, 0, False)]
    assert level.entities == []
    level.put((0, 1, 0), "arris:rice_supporting").put((0, 2, 0), "arris:rice_upper_crop_stage2")
    assert CROPS.harvest((0, 2, 0), 0) is False and level.nameAt((0, 1, 0)) == "arris:rice_supporting", "没熟的稻穗不收"


def testAKnifeInTheHarvestersHandGivesRiceAndStrawLikeAPlayersKnife():
    level = _fresh().put((0, 0, 0), "minecraft:dirt").put((0, 1, 0), "arris:rice_supporting").put((0, 2, 0), "arris:rice_upper_crop_stage3")
    level.put((2, 0, 0), RICH).put((2, 1, 0), "arris:rich_soil_wheat7").put((4, 0, 0), FARMLAND).put((4, 1, 0), "arris:cabbages_stage7")
    level.hands["maid"] = {"newItemName": "arris:iron_knife", "newAuxValue": 0, "count": 1}
    assert CROPS.harvest((0, 2, 0), 0, "maid") is True
    assert level.setCalls[:2] == [((0, 2, 0), "minecraft:air", 0, 0, False), ((0, 1, 0), "arris:rice_stage3", 0, 0, False)], "不照战利品表掉稻穗"
    assert [item["itemName"] for item, _dim, _pos in level.entities] == ["arris:rice", "arris:straw"], "稻米、稻草（成熟稻穗 100%）"
    del level.entities[:]
    assert CROPS.harvest((2, 1, 0), 0, u"maid") is True and [item["itemName"] for item, _dim, _pos in level.entities] == ["arris:straw"]
    del level.entities[:]
    assert CROPS.harvest((4, 1, 0), 0, "maid") is True and level.entities == [], "卷心菜不出稻草"
    level.put((4, 1, 0), "arris:cabbages_stage7")
    level.hands["maid"] = {"newItemName": "minecraft:iron_hoe", "newAuxValue": 0, "count": 1}
    level.put((0, 1, 0), "arris:rice_supporting").put((0, 2, 0), "arris:rice_upper_crop_stage3")
    assert CROPS.harvest((0, 2, 0), 0, "maid") is True and level.entities == [], "拿锄头：照战利品表掉稻穗"


def testACropThatIsNotBrokenIsNotReplantedAndGivesNothing():
    """打掉那一下没写上（注入 SetBlockNew 答 False）：答 False、什么都不动。原来接着补种（熟卷心菜没掉东西就换成了苗：吞了收成），
    拿刀照掉稻草、稻穗照掉稻米（株子还在：能一直收）。"""
    level = _fresh().put((0, 0, 0), FARMLAND).put((0, 1, 0), "arris:cabbages_stage7").put((2, 0, 0), RICH).put((2, 1, 0), "arris:rich_soil_wheat7")
    level.put((4, 0, 0), "minecraft:dirt").put((4, 1, 0), "arris:rice_supporting").put((4, 2, 0), "arris:rice_upper_crop_stage3")
    level.hands["maid"] = {"newItemName": "arris:iron_knife", "newAuxValue": 0, "count": 1}
    with _Refused(_cells((0, 1, 0), (2, 1, 0), (4, 2, 0))) as refused:
        assert CROPS.harvest((0, 1, 0), 0) is False and CROPS.harvest((2, 1, 0), 0, "maid") is False
        assert CROPS.harvest((4, 2, 0), 0, "maid") is False, "拿刀：稻穗换空气没写上"
        assert CROPS.harvest((4, 2, 0), 0) is False, "不拿刀：照战利品表打掉没写上"
    assert refused.tries == [((0, 1, 0), "minecraft:air", 1), ((2, 1, 0), "minecraft:air", 1), ((4, 2, 0), "minecraft:air", 0),
                             ((4, 2, 0), "minecraft:air", 1)], "每一下都只试了打掉：没有接着补种、下半没动"
    assert level.setCalls == [] and level.entities == [], "不出稻草、稻米"
    assert [level.nameAt(pos) for pos in ((0, 1, 0), (2, 1, 0), (4, 1, 0), (4, 2, 0))] == \
        ["arris:cabbages_stage7", "arris:rich_soil_wheat7", "arris:rice_supporting", "arris:rice_upper_crop_stage3"]


def testWhatComesAfterTheBreakDoesNotChangeTheAnswer():
    """打掉写上了就是收了：补种、稻穗下半回到稻苗没写上，答案照样是 True，刀收的稻米、稻草照掉（东西已经从株子上收下来了）。"""
    level = _fresh().put((0, 0, 0), FARMLAND).put((0, 1, 0), "arris:cabbages_stage7")
    level.put((2, 0, 0), "minecraft:dirt").put((2, 1, 0), "arris:rice_supporting").put((2, 2, 0), "arris:rice_upper_crop_stage3")
    level.hands["maid"] = {"newItemName": "arris:iron_knife", "newAuxValue": 0, "count": 1}
    with _Refused(lambda pos, name, handling: name in ("arris:cabbages_stage0", "arris:rice_stage3")) as refused:
        assert CROPS.harvest((0, 1, 0), 0) is True and level.nameAt((0, 1, 0)) == "minecraft:air"
        assert CROPS.harvest((2, 2, 0), 0, "maid") is True and level.nameAt((2, 2, 0)) == "minecraft:air"
    assert [name for _pos, name, _handling in refused.tries] == ["arris:cabbages_stage0", "arris:rice_stage3"]
    assert [item["itemName"] for item, _dim, _pos in level.entities] == ["arris:rice", "arris:straw"]


def testFarmWorldStopsAtTheFirstWriteThatIsNotWritten():
    """FarmWorld.apply：都写上了答 True；换方块、改状态、打掉有一条没写上就停下、答 False，后面的不写、不掉（掉落不看回答）。"""
    FarmEdits = fdtest.load("Shared.Rules.FarmEdits")
    world = fdtest.load("Server.FarmWorld").FarmWorld(0)
    level = _fresh()
    assert world.apply([]) is True
    assert world.apply([FarmEdits.block((0, 1, 0), "x:a"), FarmEdits.drop((0, 1, 0), "x:item")]) is True and len(level.entities) == 1
    with _Refused(_cells((1, 1, 0))):
        assert world.apply([FarmEdits.block((0, 1, 0), "x:b"), FarmEdits.destroy((1, 1, 0)), FarmEdits.block((2, 1, 0), "x:c"),
                            FarmEdits.drop((2, 1, 0), "x:item")]) is False
    assert (level.nameAt((0, 1, 0)), level.nameAt((2, 1, 0)), len(level.entities)) == ("x:b", "minecraft:air", 1), "停在没写上的那一条"
    states = vars(farmengine._BlockState)["SetBlockStates"]
    farmengine._BlockState.SetBlockStates = lambda self, pos, value, dim: False
    try:
        assert world.apply([FarmEdits.states((0, 1, 0), {"arris:growth": 3}), FarmEdits.drop((0, 1, 0), "x:item")]) is False
    finally:
        farmengine._BlockState.SetBlockStates = states
    assert level.statesAt((0, 1, 0)) is None and len(level.entities) == 1, "改状态没写上：不掉东西（剪菌落那种先改状态再掉的）"


# ---------------- 接线 ----------------

def testModServerImportsItAndItHandsTheImplementationInAtImport():
    assert re.search(r"^from \. import ExtensionCrops\b", _source("Server", "ModServer.py"), re.M), "ModServer 导入它（导入即交）"
    assert "ExtensionCrops" in modserverkit.run().imported
    source = _source("Server", "ExtensionCrops.py")
    assert not re.search(r"^\s*@(registerHandler|Listen)\b", source, re.M), "不挂任何事件：导入时就交"
    CropsApi._services.clear()
    del sys.modules[fdtest.SCRIPTS + ".Server.ExtensionCrops"]
    fresh = fdtest.load("Server.ExtensionCrops")                                  # 再导入一次（同 ModServer 导入它）：导入完就交好了
    assert CropsApi._services == {"own": fresh.OWN, "nameAt": fresh._nameAt, "statesAt": fresh._statesAt}
    assert sorted(CropsApi._services) == sorted(CropsApi.SERVICES), "门面要的几样一样不少"
    assert all(callable(getattr(fresh.OWN, method)) for method in CropsApi.METHODS), "农夫乐事自己的也是一个处理者：四个方法一个不少"
    LEVEL.__init__()
    LEVEL.put((0, 1, 0), "arris:cabbages_stage7", **{"x:age": 4})
    assert fresh._statesAt((0, 1, 0), 0) == {"x:age": 4} and fresh._statesAt((2, 1, 0), 0) == {}, "读方块状态：读不到是空字典"
    del CropsApi._services["statesAt"]
    try:
        assert CROPS.matureState("arris:cabbages_stage7") is None, "少交一样也当还没交进来"
    finally:
        CropsApi._services["statesAt"] = fresh._statesAt


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
