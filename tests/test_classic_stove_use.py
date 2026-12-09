# -*- coding: utf-8 -*-
# runner: both
"""经典玩法的炉灶（Server/Stove.py 右键放食物、烤好弹出、盖住 / 拆了丢东西）对 FD 的 AbstractStoveBlock / AbstractStoveBlockEntity，用假引擎驱动。

JE：放食物进 getNextEmptySlot（序号最小的空烤位），没有"下一个"的记号（AbstractStoveBlockEntity.java:157-162）；
放上去响 LANTERN_PLACE 0.5 / 1.0（AbstractStoveBlock.java:140）；烤好的从 y + 1.0 带一点随机的横向初速、往上 0.1 弹出（cookAndOutputItems:128-130）；
上面盖了东西、拆了炉灶都是 ItemUtils.dropItems：每一叠从方块里随机一点掉出来、带随机初速（Containers.dropItemStack）。
"""
from __future__ import print_function

import stovefirekit as F
import stovekit as K
from stovekit import BEEF, fake

EMPTY = {"itemDict": None, "cookTimer": 30}


def _stove(**kwargs):
    manager, data = F.setup(look=False, **kwargs)
    return data


# ---------------------------------------------------------------- 放进序号最小的空烤位

def testTheFoodGoesIntoTheLowestEmptySlotNotTheOneAfterTheLastPlaced():
    data = _stove()
    F.give("a", BEEF, 8)
    for _ in range(3):
        F.use()
    assert K.names(data) == [BEEF, BEEF, BEEF, None, None, None]
    data["1"] = EMPTY                                  # 中间那件被取走了（站点里取、手放的烤好取走……）
    F.use()
    assert K.names(data) == [BEEF, BEEF, BEEF, None, None, None], "先补 1 号，不是接着 3 号往后放"
    data["0"], data["2"] = EMPTY, EMPTY
    F.use()
    assert K.names(data) == [BEEF, BEEF, None, None, None, None], "0 号、2 号都空着：序号小的 0 号先"
    F.use()
    assert K.names(data) == [BEEF, BEEF, BEEF, None, None, None] and F.held()["count"] == 2, "放了 6 次，手里 8 -> 2"


def testWhenTheLowestSlotsAreFullTheNextOneIsTheFirstFreeAfterThem():
    data = _stove()
    for place in (0, 1, 3):
        F.lay(data, place)
    F.give("a", BEEF, 2)
    F.use()
    F.use()
    assert K.names(data) == [BEEF] * 5 + [None], "2 号、再 4 号"


# ---------------------------------------------------------------- 潜行拿着东西：方块的 use 不调（对照表 B-016）

def testSneakingWithFoodInHandPutsNothingOnTheStove():
    """原版 ServerPlayerGameMode.useItemOn（java:342-346）：潜行、手里有东西时不调方块的 use，物品自己的用法照走——生肉不放上去、不占交互冷却、不置 ret。"""
    data = _stove()
    F.give("a", BEEF, 3)
    fake.sneaking.add("a")
    args, handled = F.use()
    assert K.names(data) == [None] * 6 and F.held()["count"] == 3 and not args["ret"] and not handled
    assert not fake.attrs.get(("a", "arrisUsedCD")), "这一下不归炉灶"
    fake.sneaking.discard("a")
    F.use()
    assert K.names(data)[0] == BEEF and F.held()["count"] == 2, "不潜行照常放"


# ---------------------------------------------------------------- 烤好弹出、盖住 / 拆了丢出来

def testTheCookedFoodPopsOutOfTheGrillWithALittleSidewaysAndUpwardSpeed():
    _stove()
    F.give("a", BEEF, 1)
    F.use()
    K.step(31.0)
    assert F.groundItems() == ["minecraft:cooked_beef"]
    _item, _dim, pos = fake.spawned[0]
    assert pos == (K.STOVE[0] + 0.5, K.STOVE[1] + 1.0, K.STOVE[2] + 0.5), "FD 从 y + 1.0 弹出（原来是 y + 1.3、没有初速）"
    motion = fake.motions["item1"]
    assert motion[1] == 0.1 and abs(motion[0]) < 0.1 and abs(motion[2]) < 0.1, "往上 0.1、横向是高斯乘 0.01"


def testACoveredStoveScattersItsFoodInsideTheBlockEachWithItsOwnSpeed():
    data = _stove(covered="minecraft:stone")
    for place in range(6):
        F.lay(data, place)
    K.step(0.5)
    assert K.names(data) == [None] * 6 and len(fake.spawned) == 6
    assert all(K.droppedInside(entry) for entry in fake.spawned), "每件从方块里随机一点掉出来，不是都在方块中心"
    assert len(set(pos for _item, _dim, pos in fake.spawned)) == 6, "六件六个点"
    for number in range(6):
        motion = fake.motions["item%d" % (number + 1)]
        assert abs(motion[0]) <= 0.11485 and abs(motion[1] - 0.2) <= 0.11485 and abs(motion[2]) <= 0.11485, "三角分布：横向以 0 为中心，竖直以 0.2 为中心"


def testOnlyWhatReachesTheGrillingAreaCountsAsCoveringIt():
    """JE 的 isStoveTopCovered 看上面那格的形状和烤架区 box(3, 0, 3, 13, 1, 13) 有没有交集（对照表 B-024）：上半砖、开着的活板门碰不到——
    烤架上的东西留着、照样放得上去；下半砖、地毯碰得到。这边读引擎的选取框（GetBlockClip）。"""
    for above, box in (("t:top_slab", (0.0, 0.5, 0.0, 1.0, 1.0, 1.0)), ("t:open_trapdoor", (0.0, 0.0, 0.8125, 1.0, 1.0, 1.0))):
        data = _stove(covered=above)
        fake.clips[above] = box
        F.lay(data, 0)
        K.step(0.5)
        assert K.names(data)[0] == BEEF and fake.spawned == [], above
        F.give("a", BEEF, 1)
        F.use()
        assert K.names(data)[:2] == [BEEF, BEEF], "盖不住：照样放得上去（%s）" % above
    for above, box in (("t:bottom_slab", (0.0, 0.0, 0.0, 1.0, 0.5, 1.0)), ("t:carpet", (0.0, 0.0, 0.0, 1.0, 0.0625, 1.0))):
        data = _stove(covered=above)
        fake.clips[above] = box
        F.lay(data, 0)
        K.step(0.5)
        assert K.names(data) == [None] * 6 and len(fake.spawned) == 1, above
        F.give("a", BEEF, 1)
        F.use()
        assert K.names(data) == [None] * 6 and F.held()["count"] == 1, "盖住了：放不上去（%s）" % above


def testBreakingTheStoveScattersItsFoodTheSameWay():
    data = _stove()
    for place in (0, 3):
        F.lay(data, place)
    F.EventRegistry.dispatch("BlockRemoveServerEvent", {"x": K.STOVE[0], "y": K.STOVE[1], "z": K.STOVE[2], "fullName": "arris:stove", "auxValue": 0, "dimension": 0},
                             "arris:stove")
    assert len(fake.spawned) == 2 and all(K.droppedInside(entry) for entry in fake.spawned) and len(fake.motions) == 2


# ---------------------------------------------------------------- 放上去的声音

def _played():
    return [call[2][0] for call in fake.calls if call[1] == "OnPlaySound"]


def testPlacingPlaysTheLanternPlaceSoundAtHalfVolumeInTheMiddleOfTheBlock():
    _stove()
    F.give("a", BEEF, 2)
    F.use()
    call, = _played()
    assert call["soundName"] == "block.lantern.place" and call["volume"] == 0.5, "JE 的 LANTERN_PLACE 0.5"
    assert abs(call["pitch"] - 1.0) < 1.0e-12, "JE 音调 1.0；这条声音的采样 JE、基岩版都自带 1.1，原样给（SoundMix.JAVA_SAMPLES）"
    assert tuple(call["pos"]) == (K.STOVE[0] + 0.5, K.STOVE[1] + 0.5, K.STOVE[2] + 0.5)
    F.use()
    assert len(_played()) == 2, "每放一件响一声"


def testNothingPlaysWhenNothingWasPlaced():
    _stove()
    F.give("a", "minecraft:stick", 1)
    F.use()
    F.give("a", BEEF, 1)
    for place in range(6):
        F.lay(F.data(), place)
    F.use()
    assert _played() == [], "不能烤的东西、满了：不响"


if __name__ == "__main__":
    raise SystemExit(F.fdtest.run(globals()))
