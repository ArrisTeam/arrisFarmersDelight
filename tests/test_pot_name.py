# -*- coding: utf-8 -*-
# runner: both
"""改过名的厨锅放下再拆，掉出来的锅还叫这个名字（对照表 B-084，JE 的战利品表 copy_name + CookingPotBlock.setPlacedBy）：
Server/CookingPotItem 放置前从手里那口锅读名字（官方接口 GetCustomName），方块实体建好时记进 customName，拆的时候 SetCustomName 写回掉出来的锅。
界面标题读 customName 的那一半在 test_pot_in_menu.py（要库的宿主）。假引擎里的 GetCustomName / SetCustomName 照铁砧改名的写法读写 userData 的
display.Name（官方文档《自定义物品》的 netease:initial_user_data：display 里的 Name）；引擎真的怎么存、GetCustomName 没名字时给什么没量过，
游戏内自检 Server/Debug/McdkPotNameTest 量。
"""
from __future__ import print_function

import fakeengine
import fdtest

world = fakeengine.install()
Rules = fdtest.load("Shared.Rules.PotItem")
Registry = fdtest.load("Server.EventRegistry")
PotItem = fdtest.load("Server.CookingPotItem")

POS = (3, 64, 5)
NAME = "我的锅"
SAUCE = {"newItemName": "arris:tomato_sauce", "newAuxValue": 0, "count": 3}


class _Data(dict):
    """像引擎的方块实体数据：缺键读出来是 None。"""

    def __missing__(self, key):
        return None

    def __bool__(self):
        return True

    __nonzero__ = __bool__


def _named(name, meal=None):
    item = Rules.itemOf(meal, "番茄酱") if meal else {"newItemName": Rules.POT, "newAuxValue": 0, "count": 1}
    item["userData"] = {"display": {"Name": {"__type__": 8, "__value__": name}}}
    return item


def _place(hand):
    world.players.clear()
    world.blocks.clear()
    del world.spawned[:]
    world.addPlayer("p1", hand=hand)
    PotItem._pending._meals.clear()
    PotItem._creativeBreaks._marks.clear()
    args = {"entityId": "p1", "dimensionId": 0, "x": POS[0], "y": POS[1], "z": POS[2], "fullName": Rules.POT}
    Registry.dispatch("ServerEntityTryPlaceBlockEvent", args, Rules.POT)
    data = _Data()
    data["previewItemSlot"] = [{}]
    PotItem.attachPending(data, 0, POS)
    return data


def testARenamedPotRemembersItsNameWhenPlaced():
    data = _place(_named(NAME))
    assert data["customName"] == NAME and data["previewItemSlot"] == [{}]
    data = _place(_named(NAME, SAUCE))
    assert data["customName"] == NAME and data["previewItemSlot"] == [SAUCE], "名字和菜一起带回去"
    assert _place({"newItemName": Rules.POT, "newAuxValue": 0, "count": 1})["customName"] is None, "没改过名的不记"


def testTheNameIsStoredAsPlainTextForTheBlockEntityData():
    data = _place(_named(u"我的锅"))                    # py2：引擎读回来的名字可能是 unicode，写进方块实体数据前换成 str
    assert data["customName"] == NAME and type(data["customName"]) is str


def testBreakingARenamedPotDropsAPotWithTheSameName():
    data = _place(_named(NAME, SAUCE))
    PotItem.dropPot(data, 0, POS)
    assert len(world.spawned) == 1
    item = world.spawned[0][0]
    assert item["userData"]["display"]["Name"]["__value__"] == NAME and Rules.mealOf(item["extraId"]) == SAUCE, "名字和菜都在掉出来的锅上"
    del world.spawned[:]
    PotItem.dropPot(_place({"newItemName": Rules.POT, "newAuxValue": 0, "count": 1}), 0, POS)
    assert "userData" not in world.spawned[0][0], "没改过名的掉一口普通的锅"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
