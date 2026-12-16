# -*- coding: utf-8 -*-
# runner: both
"""设备接口的游戏内自检（Server/Debug/McdkDevicesTest）离线跑一遍 start 和 clean：不是测设备接口本身（那在 test_devices_*.py），是保证自检
摆的场景、逐项的判据和接口真的对得上（配方、产物、原因码、空格的位置），进游戏时不因为自检自己写错而判不过；clean 把摆过的方块放回去、
删掉执行者。collect 要锅真的煮（时间在游戏里走），这里只看它没开始时答"没开始"。
假引擎是 deviceskit 的，再补自检要的：SetBlockNew 摆出设备时建方块实体数据（厨锅带预览槽、炉灶补六个烤位）、生成盔甲架当执行者、挪执行者、
按范围找掉落物。
"""
from __future__ import print_function

import deviceskit as K
import fdtest
import undokit
from deviceskit import world

Stove = fdtest.load("Server.Stove")
_engine = K.sys.modules[K.fakeengine.ENGINE_MODULE]
_baseBlockInfo, _baseGame, _basePos = world._BlockInfo, world._Game, world._Pos
DEVICES = ("arris:cooking_pot", "arris:cutting_board", "arris:skillet", "arris:stove")


def _blockInfo(target):
    methods = dict(_baseBlockInfo(target))

    def setBlockNew(pos, blockDict, handling=0, dim=0, *rest):
        name = blockDict["name"]
        data = K.skilletkit.EngineData() if name in DEVICES else None
        if name == "arris:cooking_pot":
            data["previewItemSlot"] = [{}]
            world.containers[(dim,) + tuple(pos)] = [None] * 9
        elif name == "arris:stove":
            Stove.InitStoveData(data)
        world.blocks[(dim,) + tuple(pos)] = {"name": name, "states": None, "data": data, "aux": blockDict.get("aux", 0)}
        return True

    methods["SetBlockNew"] = setBlockNew
    return methods


def _game(target):
    methods = dict(_baseGame(target))
    methods["GetEntitiesInSquareArea"] = lambda entityId, start, end, dim=0: [key for key in world.itemEntities]
    return methods


def _pos(target):
    methods = dict(_basePos(target))
    methods["SetFootPos"] = lambda pos: world.entities[target].__setitem__("pos", tuple(pos)) or True
    return methods


def _spawn(typeName, pos, rot, dim):
    entityId = "stand%d" % len(world.entities)
    world.addEntity(entityId, typeName, pos=tuple(pos), dim=dim)
    return entityId


world._BlockInfo, world._Game, world._Pos = _blockInfo, _game, _pos
_engine.System.CreateEngineEntityByTypeStr = _spawn
T = fdtest.load("Server.Debug.McdkDevicesTest")


def testStartBuildsTheRowAndEveryCheckAgreesWithTheInterface():
    K.reset()
    world.addPlayer("p1", pos=(0.5, 64.0, 0.5))
    T._run.clear()
    result = T.mcdk_test_devices_start()
    failed = dict((name, check) for name, check in result.get("checks", {}).items() if not check["ok"])
    assert result["ok"] is True and not failed, (result.get("error"), failed)
    assert sorted(result["checks"]) == ["blocks", "board", "board_recipes", "capabilities", "gates", "is_heated", "pot_insert", "pot_simulate",
                                        "skillet", "stove"]
    recipes = result["checks"]["board_recipes"]
    assert recipes["ids"][1] == T.PICKAXE_ID and recipes["after"] == recipes["ids"][:1], "现场登记的第二条列出来了，读完删掉了"
    assert fdtest.load("Api.ExtensionApi.Facade").getExtensionApi("server").recipes.getRecipeById(T.PICKAXE_ID) is None, "不留在配方表里"
    maid = T._run["devices"]["maid"]
    assert world.entities[maid]["type"] == "minecraft:armor_stand" and world.entities[maid]["pos"] == (7.0, 64.0, 4.5), "挪开再挪回来"
    assert T.mcdk_test_devices_start()["error"] == "already running"
    cleaned = T.mcdk_test_devices_clean()
    assert cleaned["ok"] and cleaned["restored"] == 12 and maid in world.destroyed
    assert all(world.blocks[key]["name"] == "minecraft:air" for key in world.blocks), "原来的方块（空气）放回去了"
    assert T.mcdk_test_devices_collect()["error"] == "not started" and T.mcdk_test_devices_clean()["error"] == "not started"


def testWithoutAPlayerNothingStarts():
    K.reset()
    T._run.clear()
    assert T.mcdk_test_devices_start() == {"case": "devices_start", "ok": False, "error": "no player"}


def testTheSceneComesBackByBlockStates():
    """场地里每一格原来是置了 update_bit 的橡木树叶（undokit.Watch 在自检记下它之前换上）：收场以后按方块状态放回（SceneUndo），
    名字、方块状态都一样——按 (名字, aux) 放回会写成别的树叶。"""
    watch = undokit.Watch(fdtest.load("Server.Debug.SceneUndo"), undokit.fakeWorld(world))
    try:
        K.reset()
        world.addPlayer("p1", pos=(0.5, 64.0, 0.5))
        T._run.clear()
        assert T.mcdk_test_devices_start()["ok"] is True
        assert T.mcdk_test_devices_clean()["not_restored"] == []
    finally:
        watch.close()
    assert watch.cells and not watch.wrong(), watch.wrong()[:5]


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
