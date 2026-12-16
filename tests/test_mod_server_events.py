# -*- coding: utf-8 -*-
# runner: both
"""服务端入口 Server/ModServer.py 的接线，照着跑一遍（tests/modserverkit.py：假的 Listen / dispatch）：
每个引擎事件只挂一个监听；喂一份参数，转给注册表的是同一个事件名、同一个参数字典（处理函数写进去的 cancel / ret 引擎读得到）、
该有的匹配键。EVENTS 是 2026-12-07 重排（一个事件一个 @Listen 换成一张表加一个循环）之前逐个抄下来的 37 个事件和各自的匹配键，
往后加事件也写进来。监听函数的名字各不相同：QuModLibs 的 Listen 按"模块.函数名"去重，重名的只挂第一个、后面的悄悄不挂。
"""
from __future__ import print_function

import fdtest
import modserverkit

BLOCK, FULL_NAME, ITEM, ENTITY_TYPE, EVENT_NAME = "blockName", "fullName", "itemDict", "engineTypeStr", "eventName"
NO_KEY = None
EVENTS = {
    # 方块：匹配键是方块名（这几个事件的参数叫 fullName，别的叫 blockName）
    "ServerBlockUseEvent": BLOCK,
    "ServerItemUseOnEvent": BLOCK,
    "ItemUseOnAfterServerEvent": BLOCK,
    "BlockNeighborChangedServerEvent": BLOCK,
    "BlockRandomTickServerEvent": FULL_NAME,
    "ServerBlockEntityTickEvent": BLOCK,
    "ServerPlaceBlockEntityEvent": BLOCK,
    "BlockRemoveServerEvent": FULL_NAME,
    "DestroyBlockEvent": FULL_NAME,
    "ServerEntityTryPlaceBlockEvent": FULL_NAME,
    "EntityPlaceBlockAfterServerEvent": FULL_NAME,
    "ServerPlayerTryDestroyBlockEvent": FULL_NAME,
    "OnEntityInsideBlockServerEvent": BLOCK,
    "OnBeforeFallOnBlockServerEvent": BLOCK,
    "OnStandOnBlockServerEvent": BLOCK,
    "MobGriefingBlockServerEvent": BLOCK,
    "PistonActionServerEvent": NO_KEY,             # 2026-12-07 加的（Server/Pistons.py）：要挪的方块在 blockList 里，没有匹配键
    "FarmBlockToDirtBlockServerEvent": NO_KEY,     # 2026-12-07 Q 波加的（Server/FarmlandKeep.py）：只有坐标和原因 setBlockType，没有匹配键
    # 物品：匹配键是 itemDict 的物品名
    "ItemUseAfterServerEvent": ITEM,
    "PlayerEatFoodServerEvent": ITEM,
    "ItemDurabilityChangedServerEvent": ITEM,
    "CraftItemOutputChangeServerEvent": ITEM,
    # 实体 / 玩家
    "AddEntityServerEvent": ENTITY_TYPE,
    "EntityDefinitionsEventServerEvent": EVENT_NAME,
    "EntityDieLoottableServerEvent": NO_KEY,
    "OnContainerFillLoottableServerEvent": NO_KEY,
    "PlayerAttackEntityEvent": NO_KEY,
    "ProjectileDoHitEffectEvent": NO_KEY,
    "PlayerDoInteractServerEvent": NO_KEY,         # 2026-12-10 T 波返修（Server/Livestock 喂食）：真点了生物才来；替掉了准星对上就来的 PlayerInteractServerEvent
    "DamageEvent": NO_KEY,
    "HealthChangeBeforeServerEvent": NO_KEY,
    "WillTeleportToServerEvent": NO_KEY,
    "WillAddEffectServerEvent": NO_KEY,
    "AddEffectServerEvent": NO_KEY,
    "PlayerHungerChangeServerEvent": NO_KEY,
    "PlayerDieEvent": NO_KEY,
    "ClientLoadAddonsFinishServerEvent": NO_KEY,
    "DelServerPlayerEvent": NO_KEY,
    "EntityRemoveEvent": NO_KEY,                   # 2026-12-17 第七轮返修（Server/Stove.py）：实体没了就丢掉它挨烫的记录；参数只有 id
    "LoadServerAddonScriptsAfter": NO_KEY,
}
# 喂给每个监听的参数：每种匹配键各有一个认得出的值
VALUES = {BLOCK: "test:block_name", FULL_NAME: "test:full_name", ITEM: "test:item_name", ENTITY_TYPE: "test:entity_type",
          EVENT_NAME: "test:event_name"}

WIRING = modserverkit.run()


def _args():
    return {"blockName": VALUES[BLOCK], "fullName": VALUES[FULL_NAME], "itemDict": {"newItemName": VALUES[ITEM], "count": 1},
            "engineTypeStr": VALUES[ENTITY_TYPE], "eventName": VALUES[EVENT_NAME], "cancel": False, "ret": False}


def _forward(event, *args):
    """调 event 的监听，返回它转给注册表的那一条 (事件名, 参数, 匹配键)；只能有一条。"""
    before = len(WIRING.dispatched)
    WIRING.listener(event)(*args)
    sent = WIRING.dispatched[before:]
    assert len(sent) == 1, (event, sent)
    return sent[0]


def testEveryEngineEventIsListenedExactlyOnce():
    events = WIRING.events()
    assert len(events) == len(set(events)), "有事件挂了不止一个监听：%r" % sorted(e for e in set(events) if events.count(e) > 1)
    assert set(events) == set(EVENTS), "多挂的：%r；少挂的：%r" % (sorted(set(events) - set(EVENTS)), sorted(set(EVENTS) - set(events)))


def testEachListenerForwardsTheSameArgumentsWithTheKeyItHadBefore():
    for event in sorted(EVENTS):
        args = _args()
        name, forwarded, key = _forward(event, args)
        assert name == event, (event, name)
        assert forwarded is args, "%s：交给注册表的要是引擎给的那个字典（处理函数写 cancel / ret，引擎读回）" % event
        assert key == (VALUES[EVENTS[event]] if EVENTS[event] else None), (event, key)


def testMissingFieldsGiveNoKey():
    for event in sorted(event for event, field in EVENTS.items() if field not in (ITEM, NO_KEY)):
        assert _forward(event, {})[2] is None, event
    for event in sorted(event for event, field in EVENTS.items() if field == ITEM):
        for args in ({}, {"itemDict": None}, {"itemDict": {}}, {"itemDict": {"newItemName": None}}):
            assert _forward(event, args)[2] is None, (event, args)


def testTheLoadedEventMayComeWithoutArguments():
    for call in ((), (None,), ({},)):
        name, forwarded, key = _forward("LoadServerAddonScriptsAfter", *call)
        assert (name, forwarded, key) == ("LoadServerAddonScriptsAfter", {}, None), (call, forwarded)


def testListenerNamesAreUniqueSoQuModLibsHooksEveryOne():
    paths = ["%s.%s" % (func.__module__, func.__name__) for _event, func in WIRING.listened]
    assert len(paths) == len(set(paths)), "重名的监听只挂得上第一个：%r" % sorted(p for p in set(paths) if paths.count(p) > 1)
    assert all(func.__module__ == modserverkit.NAME for _event, func in WIRING.listened)


def testTheGameplayModulesAreImportedWithTheTagPortFirst():
    assert WIRING.imported[0] == "Helpers.Tags", WIRING.imported[:3]
    assert len(WIRING.imported) >= 30 and "TatamiPairs" in WIRING.imported and "ExtensionReady" in WIRING.imported, WIRING.imported


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
