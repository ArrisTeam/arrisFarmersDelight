# -*- coding: utf-8 -*-
# runner: both
"""下游的方块物品照 JE 画成平面图（能力 flat_displays）：ext.registerFlatDisplay(物品名, 显示用的物品名=None)。

JE 里物品模型是 item/generated 的方块物品（椰子、菌落、野生玉米）在砧板上平躺、拿在手上是一张图；基岩版的物品类型都是 block，没登记的照旧当方块立着。
- 给了显示用的物品：板上、手上画成那一件（引擎把它自己画成立体模型、薄片的），和农夫乐事的蘑菇菌落一样；
- 不给：引擎自己已经画成一张平面图的（原版的花、写了 item_texture 的网易方块模型），画它自己、扣掉抬高的那段，和花、野生作物一样；
- 写进 Shared/Data/FlatBlockItems.ShownAs，两端都能登；服务端登的随表同步到客户端（test_table_sync），已经画着的砧板重画（test_block_items_exdata）；
- 再登记换成新的；名字写法不对是 invalid_name、表不动；
- 刀口线的图标掩码下游登不进来：按整格实心算。
"""
from __future__ import print_function

import fdtest

Facade = fdtest.load("Api.ExtensionApi.Facade")
Events = fdtest.load("Api.ExtensionApi.Events")
Data = fdtest.load("Shared.Data.FlatBlockItems")
Station = fdtest.load("Shared.Rules.BoardStation")
BD = fdtest.load("Shared.Rules.BlockDisplay")
Icon = fdtest.load("Shared.Rules.HandsOn.BoardIcon")
FlatSprites = fdtest.load("Compat.Diegesis.FlatSprites")
SyncTables = fdtest.load("Shared.Rules.SyncTables")
SERVER, CLIENT = Facade.getExtensionApi("server"), Facade.getExtensionApi("client")

COCONUT, LOOK, WILD = "crabbers:coconut", "crabbers:coconut_look", "corn_delight:wild_corn"
LOG, POPPY, COLONY = "minecraft:oak_log", "minecraft:poppy", "arris:red_mushroom_colony"
OWN = {"arris:brown_mushroom_colony": "arris:brown_mushroom_colony_look", "arris:red_mushroom_colony": "arris:red_mushroom_colony_look"}


def _type(item):
    """引擎的物品类型：方块物品都是 block，只用来显示的平面物品不是。"""
    return "block" if item["newItemName"] in (COCONUT, WILD, LOG, POPPY, COLONY) else ""


ENV = Station.Env(lambda name: False, _type)


class Kept(object):
    """出来时把对照表原样放回（就地改，对象不换）。"""

    def __enter__(self):
        self.saved = dict(Data.ShownAs)
        return self

    def __exit__(self, *exc):
        Data.ShownAs.clear()
        Data.ShownAs.update(self.saved)
        return False


def _item(name, count=1):
    return {"newItemName": name, "newAuxValue": 0, "count": count}


def _drawn(name, count=1):
    """没开站时板上怎么摆（先换成画的那一件，Client/BlockItems 就是这样）：砧板站点在场的、农夫乐事自己的渲染器的各一份，不带物品名。"""
    item = Station.shownItem(_item(name, count))
    found = BD.boardLayout(item, _type(item), lambda _item: False, ENV.isBlock) + BD.fdBoardLayout(item, _type(item), lambda _item: False, ENV.isBlock)
    return [(placed.center, placed.flat, placed.direction, placed.roll, placed.scale) for placed in found]


def testNothingChangesForWhatNobodyRegistered():
    assert Data.ShownAs == OWN
    for name in (COCONUT, WILD):
        assert ENV.isBlock(_item(name)) and not ENV.isRaised(_item(name)) and _drawn(name) == _drawn(LOG), "没登记：照旧当方块立着（%s）" % name
        item = _item(name)
        assert Station.shownItem(item) is item and FlatSprites.flatSprite(None, item) is False and FlatSprites.shownAs(None, item) is None
    assert not ENV.isBlock(_item(POPPY)) and ENV.isRaised(_item(POPPY)) and not ENV.isBlock(_item(COLONY)) and not ENV.isRaised(_item(COLONY))


def testSomethingDrawnAsAnotherItemLiesLikeTheMushroomColonies():
    with Kept():
        assert SERVER.registerFlatDisplay(COCONUT, LOOK) == {"ok": True, "error": None, "id": COCONUT}
        assert not ENV.isBlock(_item(COCONUT)) and not ENV.isRaised(_item(COCONUT)), "平躺；画的是另一件平面物品，没有抬高要扣"
        assert Station.shownItem(_item(COCONUT, 3)) == {"newItemName": LOOK, "newAuxValue": 0, "count": 3}
        assert _drawn(COCONUT) == _drawn(COLONY) and all(flat for _center, flat, _along, _roll, _scale in _drawn(COCONUT, 5))
        assert FlatSprites.shownAs(None, _item(COCONUT, 2)) == {"newItemName": LOOK, "newAuxValue": 0, "count": 2}, "站点里拿在手上的也换"
        assert FlatSprites.flatSprite(None, _item(COCONUT)) is False
    assert Data.ShownAs == OWN and ENV.isBlock(_item(COCONUT)), "放回原样"


def testSomethingTheEngineAlreadyDrawsFlatLiesLikeTheFlowers():
    with Kept():
        assert CLIENT.registerFlatDisplay(WILD) == {"ok": True, "error": None, "id": WILD}
        assert not ENV.isBlock(_item(WILD)) and ENV.isRaised(_item(WILD)), "平躺，扣掉引擎给方块物品抬高的那段"
        item = dict(_item(WILD, 2), newAuxValue=3)
        assert Station.shownItem(item) is item, "画的还是它自己"
        assert _drawn(WILD) == _drawn(POPPY)
        assert FlatSprites.flatSprite(None, item) is True and FlatSprites.shownAs(None, item) is None, "手上的也当贴图物品画"


def testEitherSideMayRegisterAndAgainChangesNothing():
    assert "flat_displays" in Events.SERVER_CAPABILITIES and "flat_displays" in Events.CLIENT_CAPABILITIES
    assert SERVER.hasCapability("flat_displays") and CLIENT.hasCapability("flat_displays")
    with Kept():
        table = Data.ShownAs
        for ext in (SERVER, CLIENT, SERVER):
            assert ext.registerFlatDisplay(COCONUT, LOOK)["ok"] and ext.registerFlatDisplay(WILD)["ok"]
            assert dict(table) == dict(OWN, **{COCONUT: LOOK, WILD: WILD}) and Data.ShownAs is table, "还是那一张表：单机时两端共用，各登一次没有关系"
        assert SERVER.registerFlatDisplay(u"crabbers:coconut", u"crabbers:coconut_look")["ok"] and all(type(value) is str for value in table.values()), "py2 的 unicode 也收"
        assert SERVER.registerFlatDisplay(COCONUT)["ok"] and table[COCONUT] == COCONUT and ENV.isRaised(_item(COCONUT)), "再登记换成新的"
        assert SERVER.registerFlatDisplay(COCONUT, LOOK)["ok"] and not ENV.isRaised(_item(COCONUT))


def testWrongNamesAreRefusedAndChangeNothing():
    with Kept():
        for bad in ("coconut", "", None, 3, "#common:coconut", "x: y", ("x:y", 0)):
            assert SERVER.registerFlatDisplay(bad) == {"ok": False, "error": "invalid_name", "id": bad}, bad
            if bad is not None:
                assert SERVER.registerFlatDisplay(COCONUT, bad) == {"ok": False, "error": "invalid_name", "id": COCONUT}, bad
            assert CLIENT.registerFlatDisplay(bad, LOOK)["error"] == "invalid_name", bad
        assert Data.ShownAs == OWN


def testTheTableIsSyncedToTheClients():
    assert SyncTables.BY_NAME["ShownAs"] == (SyncTables.MAP, Data.ShownAs) and SyncTables.OUTSIDE_CONTRACT["ShownAs"]


def testTheKnifeLinesFallBackToTheWholeSquare():
    """下游的东西没有图标掩码（Shared/Data/ItemMasks 只有自己的、原版的）：刀口线按整格实心算，比 JE 沿轮廓走的长一点，不会不画。"""
    icon = Icon.iconOf(COCONUT)
    assert icon.solid(0, 0) and icon.solid(15, 15) and icon.axis(Icon.ITEM_SIZE) is not None
    assert not Icon.iconOf(COLONY).solid(0, 0), "自己的照图标的轮廓"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
