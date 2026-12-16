# -*- coding: utf-8 -*-
# runner: both
"""合成剩余物的登记和查询（能力 remainders / remainder_queries）：ext.registerRemainder(物品名, 剩下的)、ext.remainderOf(物品, pot=False)。

JE 里"用掉以后剩下什么"是物品自己的属性（getCraftingRemainingItem）；农夫乐事的表是 Shared/Data/Remainders.CRAFT（厨锅、工作台、砧板摆盘共用），
登记就是往里写（随表同步，同步名 RemainderDict）。末地乐事的紫颂酱在厨锅里用掉以后要还碗：登记了，锅出锅那一份吐出碗（matchCooking 的 pushItems），
之后登记、没写容器的厨锅配方，成品是它时缺省要碗（RecipeJson 推容器）；玉米乐事不再把奶瓶、番茄酱写死在自己的表里，问 remainderOf。
"""
from __future__ import print_function

import fdtest

Facade = fdtest.load("Api.ExtensionApi.Facade")
Events = fdtest.load("Api.ExtensionApi.Events")
Remainders = fdtest.load("Shared.Data.Remainders")
SyncTables = fdtest.load("Shared.Rules.SyncTables")
Pot = fdtest.load("Shared.Data.CookingPotRecipes")
CookingPot = fdtest.load("Shared.Rules.CookingPot")
SERVER, CLIENT = Facade.getExtensionApi("server"), Facade.getExtensionApi("client")
SAUCE, BOWL, BOTTLE = "ends_delight:chorus_sauce", "minecraft:bowl", "minecraft:glass_bottle"


class Saved(object):
    """进去时记下剩余物表和厨锅配方表，出来时原样放回。"""

    def __enter__(self):
        self.craft = dict(Remainders.CRAFT)
        self.rows = list(Pot.CookingPotRecipeList)
        return self

    def __exit__(self, *exc):
        Remainders.CRAFT.clear()
        Remainders.CRAFT.update(self.craft)
        Pot.CookingPotRecipeList[:] = self.rows
        CookingPot.rebuildIndex()
        return False


def testTheCapabilities():
    assert "remainders" in Events.SERVER_CAPABILITIES and "remainders" not in Events.CLIENT_CAPABILITIES
    assert "remainder_queries" in Events.SERVER_CAPABILITIES and "remainder_queries" in Events.CLIENT_CAPABILITIES


def testRemainderOfReadsFarmersDelightsOwnTable():
    for ext in (SERVER, CLIENT):
        assert ext.remainderOf("arris:milk_bottle") == BOTTLE and ext.remainderOf(("arris:tomato_sauce", 0)) == BOWL
        assert ext.remainderOf({"newItemName": "minecraft:milk_bucket", "newAuxValue": 0, "count": 1}) == "minecraft:bucket"
        assert ext.remainderOf("minecraft:cod_bucket") is None and ext.remainderOf("minecraft:cod_bucket", pot=True) == "minecraft:bucket", "厨锅另认的"
        assert ext.remainderOf(("minecraft:potion", 4), pot=True) == BOTTLE, "不看 aux"
        for bad in ("minecraft:stone", None, "", 3, {"newItemName": "arris:milk_bottle", "count": 0}):
            assert ext.remainderOf(bad) is None and ext.remainderOf(bad, pot=True) is None, bad


def testARegisteredRemainderIsWhatThePotThrowsOutAndTheDefaultContainer():
    with Saved():
        assert SERVER.remainderOf(SAUCE) is None
        assert SERVER.registerRemainder(SAUCE, BOWL) == {"ok": True, "error": None, "id": SAUCE}
        assert Remainders.CRAFT[SAUCE] == BOWL and SERVER.remainderOf(SAUCE) == BOWL and CLIENT.remainderOf(SAUCE, pot=True) == BOWL
        recipes = SERVER.recipes
        stew = recipes.createBuilder("ends_delight:cooking/chorus_stew", "cooking").ingredient(SAUCE).ingredient("minecraft:chorus_fruit") \
            .output("ends_delight:chorus_stew").container(BOWL).register()
        assert stew["ok"], stew
        match = recipes.matchCooking([SAUCE, "minecraft:chorus_fruit"])
        assert match["id"] == "ends_delight:cooking/chorus_stew" and (BOWL, 0) in [tuple(item) for item in match["pushItems"]], match
        assert SERVER.registerRemainder("ends_delight:chorus_soup", BOWL)["ok"]
        soup = recipes.createBuilder("ends_delight:cooking/chorus_soup", "cooking").ingredient("minecraft:chorus_fruit").ingredient("minecraft:carrot") \
            .output("ends_delight:chorus_soup").register()
        assert soup["ok"] and recipes.getRecipeById("ends_delight:cooking/chorus_soup")["container"] == {"item": BOWL}, "成品在表里：缺省要它当容器"
        assert SERVER.registerRemainder(SAUCE, BOTTLE)["ok"] and SERVER.remainderOf(SAUCE) == BOTTLE, "再登记换成新的"


def testBadNamesAndTheClientAreRefusedWithoutWriting():
    with Saved():
        before = dict(Remainders.CRAFT)
        for item, left in (("bad", BOWL), (SAUCE, "bowl"), (None, BOWL), (SAUCE, None), ("#common:sauce", BOWL), (SAUCE, 3)):
            answer = SERVER.registerRemainder(item, left)
            assert answer["ok"] is False and answer["error"] == "invalid_name", (item, left, answer)
        assert CLIENT.registerRemainder(SAUCE, BOWL) == {"ok": False, "error": "server_only", "id": SAUCE}
        assert Remainders.CRAFT == before


def testTheTableIsSyncedOutsideTheContract():
    assert Remainders.RemainderDict is Remainders.CRAFT
    assert SyncTables.BY_NAME["RemainderDict"] == (SyncTables.MAP, Remainders.CRAFT) and SyncTables.OUTSIDE_CONTRACT["RemainderDict"]


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
