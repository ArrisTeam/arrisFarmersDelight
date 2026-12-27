# -*- coding: utf-8 -*-
# runner: both
"""ext.knifeDrops(生物, burning=False, looting=0)（能力 knife_drops，服务端）：这种生物被刀打死多掉什么，和农夫乐事自己用的同一张表、同一套概率
（Shared/Rules/MobLoot.knifeDrops），掷一次、只给答案。下界乐事的盗猎照"被拿着燧石刀的猪灵蛮兵打死"再掷一遍掉落，靠它不用抄表。
能力 knife_drops_any_killer 没有方法：农夫乐事自己加的那一份不看击杀者是不是玩家。
"""
from __future__ import print_function

import fdtest

Facade = fdtest.load("Api.ExtensionApi.Facade")
Events = fdtest.load("Api.ExtensionApi.Events")
Data = fdtest.load("Shared.Data.MobLoot")
SERVER, CLIENT = Facade.getExtensionApi("server"), Facade.getExtensionApi("client")


def testOnlyTheServerHasIt():
    assert "knife_drops" in Events.SERVER_CAPABILITIES and "knife_drops" not in Events.CLIENT_CAPABILITIES
    assert SERVER.hasCapability("knife_drops") and not CLIENT.hasCapability("knife_drops")
    assert CLIENT.knifeDrops("minecraft:cow") == [], "客户端给空的，不抛"
    assert SERVER.hasCapability("knife_drops_any_killer") and not CLIENT.hasCapability("knife_drops_any_killer"), \
        "农夫乐事自己加的那一份不限玩家（Server/Tools.OnMobLoot，test_tools_loot.py）：下游看这一项决定还要不要替非玩家补"


def testItIsFarmersDelightsOwnTable():
    for name, drop in Data.KNIFE_EXTRA_DROPS.items():
        assert SERVER.knifeDrops(name) == [drop], name
    assert SERVER.knifeDrops("minecraft:hoglin") == [("arris:ham", 1)], "疣猪兽必掉"
    assert SERVER.knifeDrops("minecraft:hoglin", burning=True) == [("arris:smoked_ham", 1)], "着火的掉烟熏火腿"
    assert SERVER.knifeDrops("minecraft:zombie") == [] and SERVER.knifeDrops("mymod:unknown") == []


def testTheHamOfAPigIsRolledWithLooting():
    """猪 50%，抢夺每级加 10%：掷很多次，比例落在那附近；抢夺 5 级以上封顶，必掉。"""
    hits = sum(bool(SERVER.knifeDrops("minecraft:pig")) for _ in range(4000))
    assert 1800 < hits < 2200, hits
    hits = sum(bool(SERVER.knifeDrops("minecraft:pig", looting=3)) for _ in range(4000))
    assert 3000 < hits < 3400, hits
    assert all(SERVER.knifeDrops("minecraft:pig", looting=5) for _ in range(200))


def testBadArgumentsAnswerNothingAndTheTableIsNotHandedOut():
    for bad in (None, 3, ["minecraft:cow"], {}):
        assert SERVER.knifeDrops(bad) == [], bad
    for bad in (None, "3", True, 2.5):
        assert SERVER.knifeDrops("minecraft:cow", looting=bad) == [], bad
    assert SERVER.knifeDrops("minecraft:cow", looting=-2) == [("minecraft:leather", 1)], "负的当 0"
    got = SERVER.knifeDrops("minecraft:cow")
    got.append(("mymod:x", 1))
    assert SERVER.knifeDrops("minecraft:cow") == [("minecraft:leather", 1)], "改了答案不影响表"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
