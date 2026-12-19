# -*- coding: utf-8 -*-
"""McdkMinedBlocksTest - 精准采集挖掉的方块照战利品表掉的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点，不进发布包。2026-12-19 第十九轮实机扫出 112 个方块拿精准采集能挖出藏着的阶段 / 样子；现在照它们自己的战利品表掉
（Server/MinedBlocks，熟的稻穗在 Server/Straw）。玩家站在平地上，东边第 3 格（脚下那层和上面一格）空着，一次调用里做完，不用等：
    from arrisFarmersDelightScripts.Server.Debug import McdkMinedBlocksTest as T
    return T.mcdk_test_mined_blocks()
该掉什么、各几个到几个在 MinedCases（生成的）。每一次：摆好方块（只能待在水里的稻苗、野生稻先放一格水），手里换成那件工具，替玩家挖掉，当场数、收走（MinedScene）：
- silk（精准采集的铁镐）：133 种各一次；其中带朝向、方块态的 44 种换成 aux 1 再一次（橱柜是 16、17：引擎给的朝向另占几位，不给它打一行 Invalid CardinalDirection）；
  掉的都该是 aux 0；
- shears / silk_shears（剪刀 / 精准采集的剪刀）：沙地灌木和七种野生作物各一次，该是它自己一个；
- last（精准采集的铁镐只剩最后一下，挖掉这一块就坏了）：aux 17 的橡木橱柜、有机肥第二级。
返回：ok（wrong、not_placed、not_restored、left 都空着）；mined 挖了几次，该是 195；wrong 是不对的 [{block, aux, tool, drops 掉的 [[物品, aux, 个数]], wanted 该掉的
{物品: [最少, 最多]}, rest 挖完那一格是什么}]；not_placed 没摆上的 [方块, aux]；not_restored 没放回去的格子；left 玩家身上没放回去的；last 是那两次的
[换上去以后读回的耐久, 挖完手上空了没有]（该是 [0, true]，不是的话这次没量到镐坏掉的情形，不算错）。
"""
from . import MinedScene as Scene
from .MinedCases import CASES, TURNED
from .MinedScene import AIR
from ..Helpers.Engine import serverApi, GetBlockName
from ...Shared.Data.Blocks import cabinetList
from ...Shared.Data.MinedDrops import SHEARED

WATER, CHEST_NORTH = "minecraft:water", 16             # 橱柜的 facing_direction 是 2（北）时 aux 里的那几位
LAST = (("arris:oak_cabinet", CHEST_NORTH + 1), ("arris:organic_compost_stage1", 0))


def _cases():
    """[(方块, aux, 工具, 该掉的 {物品: (最少, 最多)})]"""
    found = [(block, aux + (CHEST_NORTH if block in cabinetList else 0), "silk", CASES[block]) for aux, names in ((0, sorted(CASES)), (1, TURNED)) for block in names]
    found += [(block, 0, tool, {block: (1, 1)}) for block in SHEARED for tool in ("shears", "silk_shears")]
    return found + [(block, aux, "last", CASES[block]) for block, aux in LAST]


def _place(run, block, aux):
    """摆好这一块，返回摆上没有：只能待在水里的放不进空气，先放一格水。"""
    Scene.put(run, block, aux)
    if GetBlockName(run["pos"], run["dim"]) != block:
        Scene.put(run, WATER)
        Scene.put(run, block, aux)
    return GetBlockName(run["pos"], run["dim"]) == block


def _clear(run):
    """这一格清成空气：泡在水里的先冒上来的是水，再写一遍。"""
    for _again in range(2):
        if GetBlockName(run["pos"], run["dim"]) != AIR:
            Scene.put(run, AIR)
    Scene.sweep(run)


def _fits(drops, wanted):
    got = dict((name, count) for name, aux, count in drops if aux == 0)
    return len(got) == len(drops) and set(got) <= set(wanted) and all(low <= got.get(name, 0) <= high for name, (low, high) in wanted.items())


def mcdk_test_mined_blocks():
    """测试函数：精准采集、剪刀把这一百多种方块各挖一遍，数掉的；一次调完。"""
    players = serverApi.GetPlayerList()
    if not players:
        return {"case": "mined_blocks", "ok": False, "error": "no player"}
    mined, wrong, notPlaced, run = 0, [], [], Scene.begin(players[0])
    try:
        for block, aux, tool, wanted in _cases():
            if _place(run, block, aux):
                drops, mined = Scene.counted(Scene.dig(run, tool)), mined + 1
                rest = GetBlockName(run["pos"], run["dim"])
                if rest not in (AIR, WATER) or not _fits(drops, wanted):
                    wrong.append({"block": block, "aux": aux, "tool": tool, "drops": drops, "wanted": wanted, "rest": rest})
            else:
                notPlaced.append([block, aux])
            _clear(run)
    finally:
        failed, left = Scene.restoreScene(run), Scene.restorePlayer(run)
    return {"case": "mined_blocks", "ok": not (wrong or notPlaced or failed or left), "mined": mined, "wrong": wrong, "not_placed": notPlaced,
            "not_restored": failed, "left": left, "last": run["last"]}
