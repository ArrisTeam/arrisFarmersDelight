# -*- coding: utf-8 -*-
# runner: both
"""炉灶站点开不开的服务端复查（Compat/Diegesis/GrillOpen.py，站点登记时的 canOpen）。

客户端那一遍（GrillView.opensStation）只是预判：上面盖着锅 / 煎锅、手里拿着炉灶自己用得上的东西时不开，方块原本的用法照常走。
改过的客户端可以不管它直接发开站请求，所以服务端也照同一份纯规则（Shared/Rules/GrillStation.opens）再问一遍，读的是服务端的引擎。
"""
from __future__ import print_function

import facingkit as T
import potfake
import stovekit as K

fake = K.fake
Rules = K.Rules
Protocol = K.Protocol
Api = K.Api
GrillOpen = potfake.load("Compat.Diegesis.GrillOpen")

# 引擎给的物品类型（假引擎对什么都答 food，这里换成一张表；表里没有的物品引擎不认识，答 None）
TYPES = {"minecraft:beef": "food", "minecraft:bread": "food", "minecraft:flint_and_steel": "item", "minecraft:iron_shovel": "shovel",
         "minecraft:water_bucket": "bucket", "minecraft:oak_planks": "block", "arris:iron_knife": "sword",
         "minecraft:iron_axe": "axe", "minecraft:bowl": "item", "minecraft:glass_bottle": "item", "minecraft:stick": "item",
         "minecraft:shears": "item"}


def _basicInfo(self, name, aux=0):
    return {"itemType": TYPES[name], "maxStackSize": 64, "itemName": "name:" + name} if name in TYPES else None


potfake.Comp.GetItemBasicInfo = _basicInfo


def _tryOpen(held=None, covered=None):
    """一位玩家手里拿着 held（None 空手）、炉灶上面是 covered（None 是空气）开站；返回 (开成没有, Denied 的原因或 None, Manager)。"""
    manager, data = K.setup(covered=covered)
    if held is not None:
        fake.give("a", 0, held, 1)
    fake.world.take()
    opened = manager.open("a", list(K.STOVE))
    denied = fake.world.take("a", Protocol.EP_DENIED)
    return opened, (denied[0][2]["reason"] if denied else None), manager


def testAnEmptyHandOpensAnUncoveredStove():
    opened, reason, manager = _tryOpen()
    assert opened and reason is None and "a" in manager.sessions


def testAPotOrASkilletOnTopRefusesTheOpenOnTheServer():
    for cover in ("arris:cooking_pot", "arris:skillet", "minecraft:stone"):
        opened, reason, manager = _tryOpen(covered=cover)
        assert not opened and reason == "not allowed", cover
        assert not manager.stations and not manager.sessions, "被拒的开站不留站点实例"


def testADownstreamStoveIsNotCoveredLikeJava():
    """JE 的 isStoveTopCovered（HoD 的 StoveCooking.isCovered 问的就是它）只判农夫乐事自己的 StoveBlock：下游的炉灶上面放着锅也开站；
    registerStove(..., coverCheck=True) 登记过的照农夫乐事自己的判。"""
    Cooking = K.fdtest.load("Shared.Data.Cooking")
    Cooking.StoveList.append("addon:big_stove")
    try:
        manager, data = K.setup(covered="arris:cooking_pot")
        fake.world.blocks[(0, K.STOVE)] = "addon:big_stove"
        assert GrillOpen.isCovered(0, K.STOVE) is False and manager.open("a", list(K.STOVE)), "下游的炉灶不判盖住"
        Cooking.StoveCoverList.append("addon:big_stove")
        manager, data = K.setup(covered="arris:cooking_pot")
        fake.world.blocks[(0, K.STOVE)] = "addon:big_stove"
        assert GrillOpen.isCovered(0, K.STOVE) is True and not manager.open("a", list(K.STOVE)), "coverCheck 登记过的照农夫乐事自己的判"
    finally:
        Cooking.StoveList.remove("addon:big_stove")
        if "addon:big_stove" in Cooking.StoveCoverList:
            Cooking.StoveCoverList.remove("addon:big_stove")


def testWhatTheClientRuleRefusesInTheHandIsRefusedOnTheServerToo():
    for held in ("minecraft:flint_and_steel", "minecraft:iron_shovel", "minecraft:water_bucket", "minecraft:oak_planks",
                 "minecraft:stick"):
        opened, reason, _ = _tryOpen(held=held)
        assert not opened and reason == "not allowed", held


def testFoodKnivesToolsBowlsAndBottlesOpenIt():
    for held in ("minecraft:beef", "minecraft:bread", "arris:iron_knife", "minecraft:iron_axe", "minecraft:bowl",
                 "minecraft:glass_bottle"):
        opened, reason, _ = _tryOpen(held=held)
        assert opened and reason is None, held


def testTheServerAnswersWhatTheSharedRuleSaysForEveryHeldItemAndCover():
    for held, kind in sorted(TYPES.items()):
        for covered in (None, "arris:cooking_pot"):
            opened, _, _ = _tryOpen(held=held, covered=covered)
            assert opened == Rules.opens(held, kind, covered is not None), (held, covered)
    assert _tryOpen()[0] == Rules.opens(None, "", False)


def testAnItemTheEngineDoesNotKnowIsJudgedByItsNameAndItsRecipeOnly():
    """GetItemBasicInfo 答 None（拆掉的附属包留下的物品）：没有类型，不抛；有营火配方的照样开，别的不开。"""
    opened, reason, _ = _tryOpen(held="gone:addon_item")
    assert not opened and reason == "not allowed"
    TYPES.pop("minecraft:beef")
    try:
        assert _tryOpen(held="minecraft:beef")[0], "牛肉有营火配方：不看类型也开"
    finally:
        TYPES["minecraft:beef"] = "food"


def testTheStoveOpensOnceTheCoverIsGone():
    manager, data = K.setup(covered="arris:cooking_pot")
    assert not manager.open("a", list(K.STOVE))
    del fake.world.blocks[(0, (K.STOVE[0], K.STOVE[1] + 1, K.STOVE[2]))]
    assert manager.open("a", list(K.STOVE)) and "a" in manager.sessions


def testReopeningTheStationTheCookAlreadyUsesAsksNothingAgain():
    manager, data = K.setup()
    assert manager.open("a", list(K.STOVE))
    fake.give("a", 0, "minecraft:flint_and_steel", 1)       # 开着站点的人手里换成了打火石：再发一次开站只是重发整份状态
    assert manager.open("a", list(K.STOVE)) and "a" in manager.sessions


def testTheHookIsTheSameFunctionTheStoveIsRegisteredWith():
    manager, data = K.setup()
    stationType = Api.getStationType(Rules.STATION_ID)
    assert stationType.canOpen is GrillOpen.opensStation


def testALogicThatCoversIsTheSameAnswerAsTheHook():
    manager, data = K.setup(covered="arris:cooking_pot")
    assert GrillOpen.isCovered(0, K.STOVE) is True
    assert GrillOpen.isCovered(0, (K.STOVE[0] + 5, K.STOVE[1], K.STOVE[2])) is False


# ---------------------------------------------------------------- 站点朝哪（JE 的 Orientation.BLOCK）

YAW_OF_AUX = T.YAW      # aux -> 站点朝向：direction 状态 0 南 1 西 2 北 3 东（假日创造者实验玩法是 0 / 4 / 8 / 12），站点的北面转到炉灶的正面那一侧


def testTheStationIsRegisteredWithTheBlockFacingHook():
    K.setup()
    assert Api.getStationType(Rules.STATION_ID).facing is GrillOpen.facingOf


def testTheStationFacesTheStovesFrontWhicheverSideTheCookOpensFrom():
    """Opened 里的 yaw 就是炉灶朝哪：厨师 a 在炉灶北面、b 在东面，炉灶朝哪都是同一个答案（站点的北面是方块的正面）。"""
    for aux, yaw in sorted(YAW_OF_AUX.items()):
        manager, data = K.setup()
        fake.blockAux[(0, K.STOVE)] = aux
        assert [K.opened(manager, player)["yaw"] for player in ("a", "b")] == [yaw, yaw], aux
        assert manager.sessions["a"].yaw == manager.sessions["b"].yaw == yaw
        assert GrillOpen.facingOf(0, K.STOVE) == yaw


def testTheServerHookPinsTheSameAuxToYawTableAsTheClientHookAndTheScenes():
    """具体值写死（facingkit：和客户端的钩子、场景、世界里的展示的测试 test_facing_of_aux.py 同一张表，不由被测的函数自己算）：aux 0..3、
    假日创造者实验玩法的 4 / 8 / 12、读不到的值。这里读的是假引擎的 GetBlockAux（一个 lambda）；真的 GetBlockAux 辅助函数连同这个钩子
    在 test_block_aux_helper.py 里对着假的 compFactory 跑。"""
    manager, data = K.setup()
    for aux, yaw in sorted(T.YAW.items()):
        fake.blockAux[(0, K.STOVE)] = aux
        assert GrillOpen.facingOf(0, K.STOVE) == yaw, aux
    for aux in T.UNKNOWN:
        fake.blockAux[(0, K.STOVE)] = aux
        assert GrillOpen.facingOf(0, K.STOVE) == T.UNKNOWN_YAW, aux
    del fake.blockAux[(0, K.STOVE)]
    assert GrillOpen.facingOf(0, K.STOVE) == T.UNKNOWN_YAW == 180, "读不到 aux 按 0：引擎的缺省状态朝南；永远给一个朝向，不返回 None（None 站点就朝着玩家了）"


def testAnOlderKernelWhoseStationTypeKnowsNoCanOpenStillGetsTheStove():
    """前置包的 StationType 没有 canOpen、facing 这两个构造参数（也不读 canOpen）、但认朝向钩子（FACING_HOOK）：登记照常成功，
    两个钩子都是事后设的属性；炉灶照旧只靠客户端预判开不开。"""
    registered = []

    class OldStationType(object):
        def __init__(self, stationId, blocks, logicFactory=None, schema=None, reach=6.0, exclusive=False):
            self.stationId = stationId

    class OldApi(object):
        API_VERSION = 3
        FACING_HOOK = True
        StationLogic = Api.StationLogic
        SlotRules = Api.SlotRules
        StationSchema = Api.StationSchema
        StationType = OldStationType
        registerStation = staticmethod(registered.append)

    logicClass = K.GrillLogic.register(OldApi)
    assert logicClass is not None and len(registered) == 1 and registered[0].stationId == Rules.STATION_ID
    assert registered[0].canOpen is GrillOpen.opensStation and registered[0].facing is GrillOpen.facingOf


def testAKernelWithoutTheFacingHookGetsNoStoveSoTheStoveStaysClassicOnBothEnds():
    """站点的几何都按"站点的北面是炉灶的正面"写：前置包没有朝向钩子（FACING_HOOK，老版本）时服务端也不登记，和客户端的 GrillView.register
    同一个条件，两端一起没有，炉灶照旧走经典玩法（Server/Stove.py）。"""
    registered = []

    class OldApi(object):
        API_VERSION = 3
        StationLogic = Api.StationLogic
        SlotRules = Api.SlotRules
        StationSchema = Api.StationSchema
        StationType = Api.StationType
        registerStation = staticmethod(registered.append)

    assert K.GrillLogic.register(OldApi) is None and registered == []
    OldApi.API_VERSION = 1
    OldApi.FACING_HOOK = True
    assert K.GrillLogic.register(OldApi) is None and registered == [], "API 太旧也不登记（原来就是这样）"


if __name__ == "__main__":
    import fdtest
    raise SystemExit(fdtest.run(globals()))
