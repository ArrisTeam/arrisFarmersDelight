# -*- coding: utf-8 -*-
"""McdkKnifeTest - 五把刀（组件式物品）和拿刀雕南瓜的游戏内自检（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。tests/test_knife_items.py、test_knife_wear.py、
test_pumpkin_carving.py 管 JSON 和规则写了什么，这里看引擎拿它们做了什么。三个都是一次调完，不用等：
    from arrisFarmersDelightScripts.Server.Debug import McdkKnifeTest as T
    return T.mcdk_test_knife_info()      # 物品信息、标签、挖掘时间、魔咒（只动第一个玩家背包第 0 格，量完清掉）
    return T.mcdk_test_knife_wear()      # 生存模式下打猪、挖方块各掉几点耐久（量完改回创造、清掉刷的猪和掉落物）
    return T.mcdk_test_knife_carve()     # 拿刀点南瓜的四个侧面和顶面（量完放回空气、清掉掉落物）
返回里各项（ok 只算标了"算进 ok"的）：
- info.basic：每把刀 GetItemBasicInfo 的 itemName、itemType、maxDurability、maxStackSize、itemCategory、itemTierLevel、weaponDamage、
  enchant_slot_type、customItemType 照实列出；算进 ok：maxDurability = JE 的耐久、maxStackSize 1（整件物品解析失败时是 64、0）、
  itemName 是名字、不以 "item." 开头（没写 minecraft:display_name 时读出来是 item.arris:diamond_knife 这样的键，2026-12-09 实机；
  中文客户端里该是"钻石刀"这些。en_US.lang 没有物品名，英文客户端读出来是键本身，旧格式的物品也一样）。legacy_control 是旧格式的卷心菜
  读出来的名字，对照用、不算进 ok。客户端那一端的名字在 Client/Debug/McdkKnifeTest.mcdk_test_knife_names()（单机时 GetItemBasicInfo
  只在自己那一端的线程里答得出，两端各问各的）。itemCategory 只记下来：创造栏在哪一页、图标对不对要人看（旧格式的刀读出来是 custom；
  这次写的是 equipment + 刀的分组，实机读出来是 equipment）。
- info.knife：物品标签里有没有 arris:knife / common:knife、Knives.isKnife（算进 ok）。
- info.block_tags：几个成员 GetBlockTags 里有没有 farmersdelight:mineable/knife（算进 ok：方块标签带 / 引擎认）。
- info.dig：GetDestroyTotalTime（引擎按公式算的秒数，不是真挖）：标签里的方块 = 硬度 × 1.5 / 刀的速度（差 0.011 以内），标签外的 = 空手，
  竹子、竹笋 ≤ 0.05（一刻）；算进 ok。hardness 是这几块方块 GetBlockBasicInfo 的 destroyTime（刀挖方块扣不扣耐久看它）。
- info.enchants：SpawnItemToPlayerInv 发带锋利 / 抢夺 / 耐久 / 背刺的刀，发得出来、读回一样（算进 ok）；效率 / 精准采集 / 时运只记下来
  （2026-12-09 实机：组件式的刀也发不出来）。
- wear：每把刀（燧石刀 1.20.50、下界合金刀 1.21.90 两种格式各一把）：打猪一下掉几点耐久（该是 1：引擎扣 2、Tools.OnKnifeDurability 退回）、
  掉几点血（燧石 3、下界合金 6）、挖羊毛掉几点（该是 1：Tools.OnKnifeMinesBlock，DestroyBlockEvent 要是不是同步来的这里读到 0）、
  挖虞美人（硬度 0）掉 0、挖蜘蛛网掉 1 且掉线（drops）；算进 ok。
- carve：PlayerUseItemToPos 拿铁刀点南瓜：via 是 "event"（ServerItemUseOnEvent 来了）或 "handler"（没来，直接调处理函数核剩下的）；
  侧面的脸朝点到的那面、顶面朝着玩家（玩家先转成朝南看，该是 north），cardinal_direction 读回、各掉 4 颗种子、刀各磨 1 点；算进 ok。
"""
import time

from ..Helpers.Engine import compFactory, levelId, serverApi, DestroyEntity, GetEngineTypeStr
from ...Shared.Data import Tags
from ...Shared.Rules import Knives, PumpkinCarve

KNIVES = {"arris:flint_knife": (131, 4), "arris:iron_knife": (250, 6), "arris:golden_knife": (32, 12), "arris:diamond_knife": (1561, 8),
          "arris:netherite_knife": (2031, 9)}
IN_TAG = ("minecraft:white_wool", "minecraft:white_carpet", "minecraft:cake", "minecraft:cactus", "minecraft:melon_block", "minecraft:pumpkin",
          "minecraft:web", "minecraft:candle_cake", "arris:rice_bag", "arris:tatami", "arris:apple_pie", "arris:canvas_rug", "arris:rope")
OUT_OF_TAG = ("minecraft:oak_leaves", "minecraft:stone", "minecraft:hay_block", "arris:straw_bale")
BAMBOO = ("minecraft:bamboo", "minecraft:bamboo_sapling")
HARDNESS = ("minecraft:white_wool", "minecraft:poppy", "minecraft:stone", "minecraft:short_grass")
ENCHANTS = (("sharpness", [(9, 2)], None, True), ("looting", [(14, 1)], None, True), ("unbreaking", [(17, 3)], None, True),
            ("backstab", None, [("arris:backstabbing", 2)], True), ("efficiency", [(15, 1)], None, False), ("silk", [(16, 1)], None, False),
            ("fortune", [(18, 1)], None, False))
WEAR_KNIVES = (("arris:flint_knife", 3.0), ("arris:netherite_knife", 6.0))
LEGACY_CONTROL = "arris:cabbage"     # 旧格式的物品：itemName 是中文名（2026-12-09 实机），对照用，不算进 ok
AIR = "minecraft:air"
CD_ATTR = "arrisUsedCD"         # Server/Helpers/Player 的交互冷却


def _player():
    players = serverApi.GetPlayerList()
    return players[0] if players else None


def _enum():
    return serverApi.GetMinecraftEnum()


def _carried(playerId):
    item = compFactory.CreateItem(playerId).GetPlayerItem(_enum().ItemPosType.CARRIED, 0, True) or {}
    return item.get("newItemName"), item.get("durability")


def _carry(playerId, name):
    comp = compFactory.CreateItem(playerId)
    comp.SetEntityItem(_enum().ItemPosType.CARRIED, {"newItemName": name, "newAuxValue": 0, "count": 1}, 0)
    return _carried(playerId)


def _put(pos, name, dim):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": 0}, 0, dim)


def _drops(pos, dim):
    """pos 周围 2 格里的掉落物：[(物品名, 个数)]，读完删掉。"""
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, (pos[0] - 2, pos[1] - 2, pos[2] - 2),
                                                                     (pos[0] + 3, pos[1] + 3, pos[2] + 3), dim) or []
    items = []
    for entityId in [e for e in found if GetEngineTypeStr(e) == "minecraft:item"]:
        dropped = compFactory.CreateItem(levelId).GetDroppedItem(entityId) or {}
        items.append((dropped.get("newItemName"), dropped.get("count")))
        DestroyEntity(entityId)
    return items


def _named(name):
    """GetItemBasicInfo 的 itemName 是不是真的名字：组件式物品不写 minecraft:display_name 时读出来是缺省的键 item.<identifier>
    （2026-12-09 实机），语言文件里没有的键读出来是键本身（item.<identifier>.name）。"""
    return bool(name) and not name.startswith("item.")


def mcdk_test_knife_info():
    playerId = _player()
    item, info = compFactory.CreateItem(levelId), compFactory.CreateBlockInfo(levelId)
    keys = ("itemName", "itemType", "maxDurability", "maxStackSize", "itemCategory", "itemTierLevel", "weaponDamage", "enchant_slot_type",
            "customItemType")
    basic, knife, dig, ok = {}, {}, {}, True
    hardness = dict((block, (info.GetBlockBasicInfo(block) or {}).get("destroyTime")) for block in HARDNESS + IN_TAG)
    empty = dict((block, info.GetDestroyTotalTime(block, None, None)) for block in IN_TAG + OUT_OF_TAG + BAMBOO)
    for name, (uses, speed) in sorted(KNIVES.items()):
        found = item.GetItemBasicInfo(name, 0) or {}
        basic[name] = dict((key, found.get(key)) for key in keys)
        ok = ok and found.get("maxDurability") == uses and found.get("maxStackSize") == 1 and _named(found.get("itemName"))
        tags = item.GetItemTags(name) or []
        knife[name] = {"tags": sorted(tags), "isKnife": Knives.isKnife(name)}
        ok = ok and Tags.KNIFE in tags and Tags.LEGACY_KNIFE in tags and knife[name]["isKnife"]
        times = dict((block, info.GetDestroyTotalTime(block, name, None)) for block in IN_TAG + OUT_OF_TAG + BAMBOO)
        dig[name] = times
        ok = ok and all(abs(times[block] - (hardness[block] or 0) * 1.5 / speed) <= 0.011 for block in IN_TAG)
        ok = ok and all(abs(times[block] - empty[block]) <= 0.011 for block in OUT_OF_TAG) and all(times[block] <= 0.05 for block in BAMBOO)
    blockTags = dict((block, sorted(info.GetBlockTags(block) or [])) for block in ("minecraft:white_wool", "minecraft:web", "arris:rice_bag",
                                                                                   "arris:tatami_full_mat_head", "minecraft:stone"))
    ok = ok and all((Tags.MINEABLE_KNIFE in tags) == (block != "minecraft:stone") for block, tags in blockTags.items())
    enchants = {}
    comp = compFactory.CreateItem(playerId)
    for name in sorted(KNIVES):
        row = {}
        for label, vanilla, modded, expected in ENCHANTS:
            made = dict({"newItemName": name, "newAuxValue": 0, "count": 1}, **dict((key, value) for key, value in
                                                                                   (("enchantData", vanilla), ("modEnchantData", modded)) if value))
            comp.SetInvItemNum(0, 0)
            spawned = comp.SpawnItemToPlayerInv(made, playerId, 0)
            got = comp.GetPlayerItem(_enum().ItemPosType.INVENTORY, 0, True) or {}
            back = [list(entry) for entry in (got.get("enchantData") or got.get("modEnchantData") or [])]
            row[label] = {"spawned": spawned, "read_back": back}
            if expected:
                ok = ok and spawned is True and back == [list(entry) for entry in (vanilla or modded)]
            comp.SetInvItemNum(0, 0)
        enchants[name] = row
    control = (item.GetItemBasicInfo(LEGACY_CONTROL, 0) or {}).get("itemName")
    return {"case": "knife_info", "ok": bool(ok), "basic": basic, "knife": knife, "block_tags": blockTags, "hardness": hardness,
            "empty_hand": empty, "dig": dig, "enchants": enchants, "legacy_control": {LEGACY_CONTROL: control}}


def _wearRow(playerId, name, hurt, base, dim, system):
    row = {"item": name, "carried": _carry(playerId, name)}
    pig = system.CreateEngineEntityByTypeStr("minecraft:pig", (base[0] + 0.5, base[1], base[2] + 0.5), (0, 0), dim)
    if pig:
        attr = compFactory.CreateAttr(pig)
        before = attr.GetAttrValue(_enum().AttrType.HEALTH)
        compFactory.CreatePlayer(playerId).PlayerAttackEntity(pig)
        row["damage"] = round(before - attr.GetAttrValue(_enum().AttrType.HEALTH), 3)
        row["hit_wear"] = row["carried"][1] - _carried(playerId)[1]
        DestroyEntity(pig)
    for label, block in (("wool", "minecraft:white_wool"), ("poppy", "minecraft:poppy"), ("web", "minecraft:web")):
        cell = (base[0] - 2, base[1], base[2])
        if label == "poppy":
            _put((cell[0], cell[1] - 1, cell[2]), "minecraft:grass_block", dim)
        placed = _put(cell, block, dim)
        before = _carried(playerId)[1]
        broke = compFactory.CreateBlockInfo(playerId).PlayerDestoryBlock(cell, 0, False)
        row[label] = {"placed": placed, "broke": broke, "wear": before - _carried(playerId)[1], "drops": _drops(cell, dim)}
        _put(cell, AIR, dim)
    row["ok"] = (row.get("hit_wear") == 1 and row.get("damage") == hurt and row["wool"]["wear"] == 1 and row["poppy"]["wear"] == 0
                 and row["web"]["wear"] == 1 and ("minecraft:string", 1) in row["web"]["drops"] and row["wool"]["placed"])
    return row


def mcdk_test_knife_wear():
    started = time.time()
    playerId = _player()
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    x, y, z = [int(value) for value in compFactory.CreatePos(playerId).GetFootPos()]
    system = serverApi.GetSystem("Minecraft", "game")
    compFactory.CreatePlayer(playerId).SetPlayerGameType(0)
    try:
        rows = [_wearRow(playerId, name, hurt, (x + 3, y, z - 4 + 4 * k), dim, system) for k, (name, hurt) in enumerate(WEAR_KNIVES)]
    finally:
        compFactory.CreatePlayer(playerId).SetPlayerGameType(1)
        compFactory.CreateItem(playerId).SetEntityItem(_enum().ItemPosType.CARRIED, None, 0)
    return {"case": "knife_wear", "ok": all(row["ok"] for row in rows), "rows": rows,
            "mode": compFactory.CreateGame(levelId).GetPlayerGameType(playerId), "duration_ms": int((time.time() - started) * 1000)}


def mcdk_test_knife_carve():
    playerId = _player()
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    x, y, z = [int(value) for value in compFactory.CreatePos(playerId).GetFootPos()]
    compFactory.CreateRot(playerId).SetRot((0.0, 0.0))                   # 朝南看：点顶面雕出来的脸该朝北
    compFactory.CreatePlayer(playerId).SetPlayerGameType(0)               # 生存模式：创造模式刀不磨
    faces = ((2, "north"), (3, "south"), (4, "west"), (5, "east"), (1, "north"))
    try:
        rows = [_carveRow(playerId, face, facing, (x + 3, y, z - 4 + 2 * k), dim) for k, (face, facing) in enumerate(faces)]
    finally:
        compFactory.CreatePlayer(playerId).SetPlayerGameType(1)
        compFactory.CreateItem(playerId).SetEntityItem(_enum().ItemPosType.CARRIED, None, 0)
    return {"case": "knife_carve", "ok": all(row["ok"] for row in rows), "rows": rows}


def _carveRow(playerId, face, facing, pos, dim):
    from .. import PumpkinCarving
    placed = _put(pos, PumpkinCarve.PUMPKIN, dim)
    before = _carry(playerId, "arris:iron_knife")[1]
    compFactory.CreateBlockInfo(playerId).PlayerUseItemToPos(pos, _enum().ItemPosType.CARRIED, 0, face)
    via = "event"
    if (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}).get("name") != PumpkinCarve.CARVED:
        via = "handler"                                                    # PlayerUseItemToPos 没发 ServerItemUseOnEvent：直接调，核剩下的
        compFactory.CreateModAttr(playerId).SetAttr(CD_ATTR, False)
        PumpkinCarving.OnCarvePumpkin({"entityId": playerId, "itemDict": {"newItemName": "arris:iron_knife", "newAuxValue": 0, "count": 1},
                                       "blockName": PumpkinCarve.PUMPKIN, "x": pos[0], "y": pos[1], "z": pos[2], "face": face,
                                       "dimensionId": dim, "ret": False})
    block = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    states = compFactory.CreateBlockState(levelId).GetBlockStates(pos, dim) or {}
    row = {"face": face, "placed": placed, "via": via, "block": block.get("name"), "facing": states.get(PumpkinCarve.FACING_STATE),
           "expected": facing, "wear": before - _carried(playerId)[1], "drops": _drops(pos, dim)}
    row["ok"] = (row["block"] == PumpkinCarve.CARVED and row["facing"] == facing and row["wear"] == 1
                 and (PumpkinCarve.SEEDS, PumpkinCarve.SEED_COUNT) in row["drops"])
    _put(pos, AIR, dim)
    compFactory.CreateModAttr(playerId).SetAttr(CD_ATTR, False)           # 交互冷却：下一面接着点
    return row
