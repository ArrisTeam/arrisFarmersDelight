# -*- coding: utf-8 -*-
# runner: both
"""把一座炉灶换成另一座（ext.devices.replaceStove，能力 stove_replace；服务端 Server/DeviceStove.replace，换方块走 Server/StoveSwap，和点火 / 灭火同一步）。

下界乐事的下界炉灶有普通火、灵魂火两种（各有熄灭版），换火就是换方块：六个烤位上的东西、烤到哪、手放的进度、朝向原样带过去，
换的那一下旧方块的移除不当拆炉灶、东西不掉出来，世界里的展示照常重发；不响声、不扣东西。点着 / 熄着之间、两座不同的炉灶之间都能换。
这一格不是认的炉灶（空气、别的方块、别的维度、读不到方块实体数据）是 not_a_device，要换成的不是认的炉灶是 not_a_stove，都什么也不改；
已经是它：ok、什么都不做；引擎没换成（SetBlockNew 答 False）：internal、打日志、什么都没变。引擎事件的先后照 stovefirekit 的几种都兜住
（同 test_stove_fire.py）；带过去的东西还没写进新方块实体时再换一次，接着带那一份。门面这一头（客户端、没交进来、bad_args、出错）在 test_extension_devices.py。
"""
from __future__ import print_function

import sys

import stovefirekit as F
import stovekit as K
from stovekit import BEEF, fake

DeviceStove = F.potfake.load("Server.DeviceStove")
Devices = K.fdtest.load("Api.ExtensionApi.Devices")
Cooking = K.fdtest.load("Shared.Data.Cooking")
EXT = K.fdtest.load("Api.ExtensionApi.Facade").getExtensionApi("server")
DEVICES = EXT.devices

LIT, UNLIT = F.LIT, F.UNLIT
FIRE, FIRE_OUT = "nethers:nether_stove", "nethers:nether_stove_extinguish"
SOUL, SOUL_OUT = "nethers:nether_bricks_soul_stove", "nethers:nether_bricks_soul_stove_extinguish"
CHICKEN, COOKED = "minecraft:chicken", "minecraft:cooked_beef"
SCENARIOS = (("sync", "now"), ("late", "now"), ("sync", "later"), ("late", "later"), ("silent", "now"))


class Registered(object):
    """进去时照下界乐事登记两座炉灶（普通火、灵魂火，各带熄灭版）、把服务端的实现交进门面；出来时炉灶表原样放回（就地改，对象不换）。"""

    def __enter__(self):
        self.saved = (list(Cooking.StoveList), dict(Cooking.StoveUnlitDict))
        for lit, unlit in ((FIRE, FIRE_OUT), (SOUL, SOUL_OUT)):
            assert EXT.registerStove(lit, unlit=unlit)["ok"]
        Devices.provide(replaceStove=DeviceStove.replace)
        return self

    def __exit__(self, *exc):
        Cooking.StoveList[:] = self.saved[0]
        Cooking.StoveUnlitDict.clear()
        Cooking.StoveUnlitDict.update(self.saved[1])
        return False


class _Capture(object):
    """临时顶替 sys.stdout / sys.stderr，收下打印的东西。"""

    def __init__(self):
        self.parts, self.saved = [], None

    def write(self, text):
        self.parts.append(text if isinstance(text, str) else text.encode("utf-8"))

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


def _seed(data):
    """一座有东西的炉灶：0 号 FD 原样烤了 17.5 秒、2 号手放的（贴灶面烤了一小半）、5 号烤好的成品。返回炉灶自己的键的快照。"""
    F.lay(data, 0, BEEF, timer=12.5)
    F.lay(data, 2, CHICKEN, timer=30)
    F.lay(data, 5, COOKED, timer=30)
    hand = K.hand_of()
    hand.grill.layByHand(2)
    hand.grill.grill(2, 0.4)
    K.HandGrill.save(hand, data)
    return F.kept(data)


def _sameFood(blockEntityData, before):
    """快照里的东西都在原来的烤位上（炉灶接着走了几步，计时和手放的进度已经变了一点，所以不逐个键比）。"""
    now = F.kept(blockEntityData)
    assert sorted(now) == sorted(before)
    for place in range(6):
        was, is_ = before.get(str(place)), now.get(str(place))
        assert (was["itemDict"] if was else None) == (is_["itemDict"] if is_ else None), place


def testTheCapabilityIsOnTheServerOnly():
    Events = K.fdtest.load("Api.ExtensionApi.Events")
    assert "stove_replace" in Events.SERVER_CAPABILITIES and "stove_replace" not in Events.CLIENT_CAPABILITIES
    assert EXT.hasCapability("stove_replace")


def testAStoveIsSwappedForAnotherOneAndEverythingOnItComesAlong():
    with Registered():
        manager, data = F.setup(look=False)
        F.setBlock(FIRE)
        F.facing(3)
        before = _seed(data)
        hand = K.hand_of()
        K.BlockItems.startRecording()
        answer = DEVICES.replaceStove(K.STOVE, 0, SOUL)
        published = K.BlockItems.stopRecording()
        assert answer == {"ok": True, "error": None}, answer
        assert F.blockName() == SOUL and F.kept(F.data()) == before, "换成灵魂火：六个烤位、烤到哪、手放的进度一样不少"
        assert fake.states[F.KEY]["direction"] == 3 and fake.blockAux[F.KEY] == 3, "朝向原样写回去"
        assert F.groundItems() == [] and K.HandGrill.peek(0, K.STOVE) is hand, "没掉东西（旧方块的移除不当拆炉灶），手放的进度对象还是原来那个"
        assert F.sounds() == [] and not fake.tips, "不响声、不提示：换火的声音是下游的事"
        assert published[-1]["kind"] == "stove" and published[-1]["items"]["0"]["newItemName"] == BEEF, "世界里的展示按带过来的东西重发"
        F.runTimers()
        assert F.groundItems() == [] and F.StoveSwap._swaps == {}, "到期收拾：记录没了，东西也没被丢出来"


def testLitUnlitAndAcrossStovesAreAllStoves():
    """点着 / 熄着之间、两座不同的炉灶之间（农夫乐事自己的也算）都能换。"""
    with Registered():
        for start, goal in ((FIRE, SOUL_OUT), (SOUL_OUT, FIRE), (FIRE_OUT, FIRE), (LIT, SOUL), (SOUL, UNLIT), (UNLIT, FIRE_OUT)):
            manager, data = F.setup(look=False)
            F.setBlock(start)
            F.facing(1)
            before = _seed(data)
            assert DEVICES.replaceStove(K.STOVE, 0, goal) == {"ok": True, "error": None}, (start, goal)
            assert F.blockName() == goal and F.kept(F.data()) == before and fake.states[F.KEY]["direction"] == 1, (start, goal)
            assert F.groundItems() == [], (start, goal)


def testWhatIsNotAStoveIsRefusedAndNothingChanges():
    with Registered():
        manager, data = F.setup(look=False)
        F.setBlock(FIRE)
        before = _seed(data)
        sets = fake.sets
        for goal in ("minecraft:stone", "nethers:unknown_stove", "arris:cooking_pot"):
            assert DEVICES.replaceStove(K.STOVE, 0, goal) == {"ok": False, "error": "not_a_stove"}, goal
        assert F.blockName() == FIRE and F.kept(F.data()) == before and fake.sets == sets and F.StoveSwap._swaps == {}, "要换成的不是炉灶：什么也不改"
        assert DEVICES.replaceStove(K.STOVE, 0, FIRE) == {"ok": True, "error": None} and fake.sets == sets, "已经是它：ok，什么都不做"
        other = (K.STOVE[0] + 3, K.STOVE[1], K.STOVE[2])
        assert DEVICES.replaceStove(other, 0, SOUL) == {"ok": False, "error": "not_a_device"}, "空气（区块没加载读到的也是它）"
        fake.world.blocks[(0, other)] = "minecraft:stone"
        assert DEVICES.replaceStove(other, 0, SOUL)["error"] == "not_a_device", "不是炉灶"
        fake.world.blocks[(0, other)] = SOUL
        assert DEVICES.replaceStove(other, 0, FIRE)["error"] == "not_a_device", "读不到方块实体数据：不换（东西会跟着旧的方块实体没了）"
        assert fake.world.blocks[(0, other)] == SOUL and fake.sets == sets
        assert DEVICES.replaceStove(K.STOVE, 1, SOUL)["error"] == "not_a_device", "别的维度"
        assert DEVICES.replaceStove(K.STOVE, 0, "not a name")["error"] == "bad_args"


def testWhenTheEngineDoesNotSwapTheBlockNothingChangesAndItIsLogged():
    with Registered():
        manager, data = F.setup(look=False)
        F.setBlock(FIRE)
        before = _seed(data)
        fake.failSet = True
        with _Capture() as captured:
            answer = DEVICES.replaceStove(K.STOVE, 0, SOUL)
        assert answer == {"ok": False, "error": "internal"}, answer
        assert F.blockName() == FIRE and F.kept(F.data()) == before and F.StoveSwap._swaps == {} and F.groundItems() == []
        assert "[arrisFarmersDelight] ext.devices" in captured.text() and "SetBlockNew" in captured.text(), captured.text()


def testEveryOrderOfTheEngineEventsKeepsTheFood():
    """sync / late / silent 的事件、方块实体 now / later：带过去的东西一份不少、不重复，旧方块的移除事件不把它们丢到地上。"""
    with Registered():
        for events, entity in SCENARIOS:
            manager, data = F.setup(events=events, entity=entity, look=False)
            F.setBlock(FIRE)
            F.facing(2)
            before = _seed(data)
            hand = K.hand_of()
            assert DEVICES.replaceStove(K.STOVE, 0, SOUL)["ok"], (events, entity)
            F.flush()
            where = (events, entity)
            assert F.blockName() == SOUL and F.kept(F.data()) == before, where
            assert F.groundItems() == [] and K.HandGrill.peek(0, K.STOVE) is hand and fake.blockAux[F.KEY] == 2, where
            F.runTimers()
            assert F.groundItems() == [] and F.StoveSwap._swaps == {}, where


def testASecondSwapBeforeTheFirstLandedCarriesTheSameFood():
    """新方块实体还没建出来（带过去的东西还没写进去）时再换一次：接着带那一份，不是拍一份空的；建出来以后炉灶的第一步写进去。"""
    with Registered():
        manager, data = F.setup(events="silent", entity="never", look=False)
        F.setBlock(FIRE)
        before = _seed(data)
        assert DEVICES.replaceStove(K.STOVE, 0, SOUL)["ok"] and F.data() is None and F.StoveSwap.pending(0, K.STOVE)
        assert DEVICES.replaceStove(K.STOVE, 0, SOUL_OUT) == {"ok": True, "error": None}, "快照还没写进新方块实体：照样能换"
        assert F.blockName() == SOUL_OUT and F.StoveSwap._swaps[F.KEY].data == before
        fake.blockEntities[F.KEY] = K.potfake.BEData()
        K.step(0.6)
        _sameFood(F.data(), before)
        F.runTimers()
        assert F.groundItems() == [] and F.StoveSwap._swaps == {}


def testIfTheNewBlockEntityNeverComesTheFoodIsDroppedNotLost():
    with Registered():
        manager, data = F.setup(events="silent", entity="never", look=False)
        F.setBlock(FIRE)
        _seed(data)
        assert DEVICES.replaceStove(K.STOVE, 0, SOUL)["ok"]
        F.runTimers()
        assert sorted(F.groundItems()) == sorted([BEEF, CHICKEN, COOKED]) and F.StoveSwap._swaps == {}, "到期：丢在炉灶位置，不让它们凭空没了"


if __name__ == "__main__":
    raise SystemExit(K.dgtest.run(globals()))
