# -*- coding: utf-8 -*-
"""McdkPotBoilTest - 经典玩法的厨锅烧着时放哪一种沸腾声的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。JE CookingPotBlock.animateTick：受热时锅里有煮好的菜放 block.cooking_pot.boil_soup，没有放 block.cooking_pot.boil
（对照表 C-234）。这边模型按 variable.mod_meal 选（rp/entity/cooking_pot.json），服务端每一步看预览槽、变了才推（Server/CookingPot.syncMealFlag，
存在方块实体数据 mealEnable 里），客户端加载方块实体时补（Client/BlockEntityRestore）。在第一个玩家脚下往东 6 格摆两口锅，下面垫岩浆块（热源），
一口预览槽里放 2 份番茄酱、一口空着：
    from arrisFarmersDelightScripts.Server.Debug import McdkPotBoilTest as T
    return T.mcdk_test_pot_boil_start()          # 返回两口锅的坐标 soup / water
    # 约 1 秒后（锅的节拍 0.2 秒一步，热源刷新晚 0.1 秒）在客户端线程读模型的变量：
    #   from arrisFarmersDelightScripts.Client.Debug import McdkPotClientTest as C
    #   return C.mcdk_test_pot_model_flags(<soup 的坐标>)、C.mcdk_test_pot_model_flags(<water 的坐标>)
    return T.mcdk_test_pot_boil_collect()        # 读服务端存的旗，再把场景还原
collect 返回两口锅的 heatEnable / mealEnable（soup：True / 1.0，water：True / 0.0 算过）。客户端那一步：soup 的 mod_meal 1.0、mod_heat 1.0，
water 的 mod_meal 0.0。声音本身要人站在旁边听：soup 那口约 3 秒一声汤沸声（boil_soup1-3），water 那口水沸声（boil_water1-2）。
"""
import time

from ..Helpers import PotContainer
from ..Helpers.Engine import compFactory, levelId, serverApi, DestroyEntity, GetBlockEntityData, GetBlockName, GetEngineTypeStr

POT, MAGMA, AIR = "arris:cooking_pot", "minecraft:magma", "minecraft:air"
SAUCE = {"newItemName": "arris:tomato_sauce", "newAuxValue": 0, "count": 2}
_run = {}


def _put(pos, name, dim):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": 0}, 0, dim)


def mcdk_test_pot_boil_start():
    """测试函数：摆两口垫着岩浆块的锅，一口放菜。"""
    players = serverApi.GetPlayerList()
    if not players or "boil" in _run:
        return {"case": "pot_boil_start", "ok": False, "error": "no player" if not players else "already running"}
    playerId = players[0]
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    if not -64 <= y <= 280:
        return {"case": "pot_boil_start", "ok": False, "error": "玩家的高度读出来是 %r（区块还没加载好？）" % (y,)}
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    base = (int(x) + 6, int(y + 0.001), int(z))
    pots = {"soup": base, "water": (base[0], base[1], base[2] + 3)}
    run = {"dim": dim, "pots": pots, "original": [], "started": time.time()}
    for pos in pots.values():
        for cell in ((pos[0], pos[1] - 1, pos[2]), pos, (pos[0], pos[1] + 1, pos[2])):
            block = compFactory.CreateBlockInfo(levelId).GetBlockNew(cell, dim) or {}
            run["original"].append((cell, block.get("name") or AIR, block.get("aux") or 0))
        _put((pos[0], pos[1] - 1, pos[2]), MAGMA, dim)
        _put((pos[0], pos[1] + 1, pos[2]), AIR, dim)
        _put(pos, POT, dim)
    data = GetBlockEntityData(dim, pots["soup"])
    if data:
        PotContainer.setPreview(data, dict(SAUCE))
    _run["boil"] = run
    placed = all(GetBlockName(pos, dim) == POT for pos in pots.values())
    return {"case": "pot_boil_start", "ok": placed and bool(data), "soup": pots["soup"], "water": pots["water"], "dim": dim}


def mcdk_test_pot_boil_collect():
    """测试函数：读两口锅存的旗，清掉预览槽（不然拆的时候掉出一口带菜的锅），放回原来的方块。"""
    run = _run.get("boil")
    if run is None:
        return {"case": "pot_boil_collect", "ok": False, "error": "not started"}
    if time.time() - run["started"] < 1.0:
        return {"case": "pot_boil_collect", "ok": False, "error": "too early"}
    del _run["boil"]
    dim, rows = run["dim"], {}
    for label, pos in run["pots"].items():
        data = GetBlockEntityData(dim, pos)
        rows[label] = {"pos": pos, "heatEnable": data["heatEnable"] if data else None, "mealEnable": data["mealEnable"] if data else None}
        if data:
            PotContainer.setPreview(data, None)
    for pos, name, aux in sorted(run["original"], key=lambda entry: -entry[0][1]):
        compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": aux}, 0, dim)
    for pos in run["pots"].values():                 # 锅拆掉时脚本掉的那口锅（Server/CookingPotItem）删掉
        low, high = (pos[0] - 1, pos[1] - 1, pos[2] - 1), (pos[0] + 2, pos[1] + 2, pos[2] + 2)
        for entityId in compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, high, dim) or []:
            if GetEngineTypeStr(entityId) == "minecraft:item":
                DestroyEntity(entityId)
    ok = (rows["soup"]["heatEnable"], rows["soup"]["mealEnable"], rows["water"]["heatEnable"], rows["water"]["mealEnable"]) == (True, 1.0, True, 0.0)
    return {"case": "pot_boil_collect", "ok": ok, "pots": rows}
