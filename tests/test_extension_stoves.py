# -*- coding: utf-8 -*-
# runner: both
"""下游炉灶（能力 stove_twins）：ext.registerStove(方块名, unlit=None, coverCheck=False, flame=True, unlitTicks=True)。

- 熄灭版写进 Shared/Data/Cooking.StoveUnlitDict（不在联动契约里，随表同步）：GrillBlocks 认它是熄着的炉灶（isUnlit / isGrill / twinOf / GRILL_BLOCKS），
  StoveList 照旧只放点着的；和已有的炉灶对不上是 invalid_twin（带 message），写法不对是 invalid_name，客户端 server_only，都什么也不改；
- 盖住判定照 JE（AbstractStoveBlock.isStoveTopCovered 开头是 instanceof StoveBlock）：只有 StoveCoverList 里的炉灶判（GrillBlocks.checksCover：
  农夫乐事自己的、coverCheck=True 登记的，熄着的跟着点着的），只能打开、不能关掉；
- 火口的火、烟、噼啪声（Shared/Rules/StoveFlame.fireMouth）：StoveList 里点着的都有，熄着的没有，flame=False 登记的火口自己画（StoveOwnFlameList）；
  灶上东西的烟（StoveFlame.flames）只看点没点着；
- 熄着时走不走一步（GrillBlocks.ticksWhenUnlit）：unlitTicks=False 登记的熄着时不冷却、不掉东西（StoveStillList，只有服务端读、不同步）；
- coverCheck / flame / unlitTicks 只能从缺省改过去、不能改回来。
点火 / 灭火换方块带东西在 test_stove_fire.py，设备接口的 covered 在 test_devices_stove.py，表同步在 test_table_sync.py。
"""
from __future__ import print_function

import fdtest

Facade = fdtest.load("Api.ExtensionApi.Facade")
Events = fdtest.load("Api.ExtensionApi.Events")
Cooking = fdtest.load("Shared.Data.Cooking")
Blocks = fdtest.load("Shared.Rules.GrillBlocks")
Flame = fdtest.load("Shared.Rules.StoveFlame")
SyncTables = fdtest.load("Shared.Rules.SyncTables")
SERVER, CLIENT = Facade.getExtensionApi("server"), Facade.getExtensionApi("client")
LIT, UNLIT = "ends_delight:end_stove", "ends_delight:end_stove_extinguish"


class Saved(object):
    """进去时记下三张炉灶表，出来时原样放回（就地改，对象不换）。"""

    def __enter__(self):
        self.saved = (list(Cooking.StoveList), dict(Cooking.StoveUnlitDict), list(Cooking.StoveCoverList), list(Cooking.StoveOwnFlameList),
                      list(Cooking.StoveStillList))
        return self

    def __exit__(self, *exc):
        Cooking.StoveList[:], Cooking.StoveCoverList[:] = self.saved[0], self.saved[2]
        Cooking.StoveOwnFlameList[:], Cooking.StoveStillList[:] = self.saved[3], self.saved[4]
        Cooking.StoveUnlitDict.clear()
        Cooking.StoveUnlitDict.update(self.saved[1])
        return False


def testTheCapabilityIsOnTheServer():
    assert "stove_twins" in Events.SERVER_CAPABILITIES and "stove_twins" not in Events.CLIENT_CAPABILITIES
    assert Cooking.StoveUnlitDict == {"arris:stove": "arris:stove_extinguish"} and Cooking.StoveCoverList == ["arris:stove"]
    assert Cooking.StoveOwnFlameList == [] and Cooking.StoveStillList == []
    assert Blocks.UNLIT_OF is Cooking.StoveUnlitDict, "GrillBlocks 读的就是那张表（新接口登记的、表同步并进来的都在里面）"


def testARegisteredTwinIsAStoveOfItsOwn():
    with Saved():
        answer = SERVER.registerStove(LIT, unlit=UNLIT)
        assert answer == {"ok": True, "error": None, "id": LIT}, answer
        assert Cooking.StoveList[-1] == LIT and UNLIT not in Cooking.StoveList, "StoveList 照旧只放点着的"
        assert Cooking.StoveUnlitDict[LIT] == UNLIT and UNLIT not in Cooking.CanProvideHeatBlockList
        assert Blocks.isLit(LIT) and Blocks.isUnlit(UNLIT) and not Blocks.isLit(UNLIT) and Blocks.isGrill(UNLIT)
        assert Blocks.twinOf(LIT) == UNLIT and Blocks.twinOf(UNLIT) == LIT and Blocks.litOf(UNLIT) == LIT
        grill = Blocks.GRILL_BLOCKS
        assert UNLIT in grill and list(grill) == ["arris:stove", LIT, "arris:stove_extinguish", UNLIT] and len(grill) == 4 and grill[3] == UNLIT
        assert SERVER.registerStove(LIT, unlit=UNLIT)["ok"] and Cooking.StoveList.count(LIT) == 1, "同一对再登记：照样 ok，不重复加"
        assert SERVER.registerStove(LIT)["ok"] and Cooking.StoveUnlitDict[LIT] == UNLIT, "再登记不带 unlit 不把熄灭版去掉"


def testOnlyStovesThatCheckForACoverAreCoveredLikeJava():
    with Saved():
        assert Blocks.checksCover("arris:stove") and Blocks.checksCover("arris:stove_extinguish"), "农夫乐事自己的：点着的、熄着的都判"
        assert SERVER.registerStove(LIT, unlit=UNLIT)["ok"]
        assert not Blocks.checksCover(LIT) and not Blocks.checksCover(UNLIT), "JE 的 isStoveTopCovered 只判 StoveBlock：下游的不判"
        Cooking.StoveList.append("oldmod:stove")
        assert not Blocks.checksCover("oldmod:stove"), "旧接口追加的也不判"
        assert SERVER.registerStove(LIT, coverCheck=True)["ok"] and Blocks.checksCover(LIT) and Blocks.checksCover(UNLIT), "coverCheck：熄着的跟着点着的"
        assert SERVER.registerStove(LIT, coverCheck=False)["ok"] and Blocks.checksCover(LIT), "只能打开、不能关掉"
        assert not Blocks.checksCover(None) and not Blocks.checksCover("minecraft:stone")


def testTwinsThatDoNotFitAreRefusedAndNothingChanges():
    with Saved():
        before = (list(Cooking.StoveList), dict(Cooking.StoveUnlitDict), list(Cooking.StoveCoverList))
        cases = ((LIT, LIT, "同一个方块"), (LIT, "arris:stove", "点着的炉灶"), (LIT, "arris:stove_extinguish", "已经是"),
                 ("arris:stove", UNLIT, "已经有熄灭版"), ("arris:stove_extinguish", UNLIT, "的熄灭版"))
        for lit, unlit, words in cases:
            answer = SERVER.registerStove(lit, unlit=unlit, coverCheck=True)
            assert answer["ok"] is False and answer["error"] == "invalid_twin" and answer["id"] == lit and words in answer["message"], (lit, unlit, answer)
        for lit, unlit in (("bad name", UNLIT), (LIT, "bad"), (LIT, 3), (None, UNLIT), (LIT, "#mymod:tag")):
            assert SERVER.registerStove(lit, unlit=unlit)["error"] == "invalid_name", (lit, unlit)
        assert CLIENT.registerStove(LIT, unlit=UNLIT) == {"ok": False, "error": "server_only", "id": LIT}
        assert (list(Cooking.StoveList), dict(Cooking.StoveUnlitDict), list(Cooking.StoveCoverList)) == before, "不对的一次什么也不改"


def testEveryLitStoveHasItsFlameAndTheUnlitOnesHaveNone():
    with Saved():
        assert Flame.fireMouth("arris:stove") and Flame.flames("arris:stove")
        for name in ("arris:stove_extinguish", "othermod:stove", None):
            assert not Flame.fireMouth(name) and not Flame.flames(name), name
        assert SERVER.registerStove(LIT, unlit=UNLIT)["ok"]
        assert Flame.fireMouth(LIT) and Flame.flames(LIT) and not Flame.fireMouth(UNLIT) and not Flame.flames(UNLIT)


def testAStoveThatDrawsItsOwnFlameKeepsTheSmokeOfItsPieces():
    """flame=False（末影乐事的末地石炉灶：火口是它自己的 END_FLAME）：农夫乐事不放火口的烟、火、噼啪声，灶上东西的烟照旧；只能关、不能再开。"""
    with Saved():
        assert SERVER.registerStove(LIT, unlit=UNLIT, flame=False)["ok"] and Cooking.StoveOwnFlameList == [LIT]
        assert not Flame.fireMouth(LIT) and Flame.flames(LIT)
        assert SERVER.registerStove(LIT)["ok"] and not Flame.fireMouth(LIT), "再登记不带 flame：不改回来"
        assert Flame.fireMouth("arris:stove"), "别的炉灶不受影响"


def testAStoveRegisteredWithUnlitTicksOffStandsStillWhileOut():
    """unlitTicks=False（JE 末影乐事的 EndstoneStoveBlock.getTicker 熄着时是 null）：熄着的那个方块不走一步，点着的、别的炉灶照常；只能关、不能再开。"""
    with Saved():
        assert Blocks.ticksWhenUnlit("arris:stove_extinguish") and Blocks.ticksWhenUnlit("arris:stove")
        assert SERVER.registerStove(LIT, unlit=UNLIT, unlitTicks=False)["ok"] and Cooking.StoveStillList == [LIT]
        assert not Blocks.ticksWhenUnlit(UNLIT) and Blocks.ticksWhenUnlit(LIT) and Blocks.ticksWhenUnlit("arris:stove_extinguish")
        assert SERVER.registerStove(LIT)["ok"] and not Blocks.ticksWhenUnlit(UNLIT), "再登记不带 unlitTicks：不改回来"
        assert "StoveStillList" not in SyncTables.BY_NAME, "只有服务端读：不同步"


def testBothTablesAreSyncedOutsideTheContract():
    assert SyncTables.BY_NAME["StoveUnlitDict"] == (SyncTables.MAP, Cooking.StoveUnlitDict)
    assert SyncTables.BY_NAME["StoveCoverList"] == (SyncTables.ITEMS, Cooking.StoveCoverList)
    assert SyncTables.BY_NAME["StoveOwnFlameList"] == (SyncTables.ITEMS, Cooking.StoveOwnFlameList)
    assert all(SyncTables.OUTSIDE_CONTRACT[name] for name in ("StoveUnlitDict", "StoveCoverList", "StoveOwnFlameList"))


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
