# -*- coding: utf-8 -*-
"""gen_mined_drops - 精准采集挖掉也照战利品表掉的方块：从方块 JSON 和战利品表生成 Shared/Data/MinedDrops.py（开发工具，py -3 运行）

JE 农夫乐事的方块战利品表没有一张看精准采集：没熟的卷心菜、吃剩的大菜、湿的沃土耕地，拿什么工具挖掉的都一样。基岩版的精准采集不查战利品表、
掉方块自己（连着方块态的 aux）。收进表里的（服务端 Server/MinedBlocks 照它换）：
- 战利品表给的不是自己一个的；
- 给的是自己一个，可方块有自定义方块态的（橱柜、稻草捆、稻米捆、榻榻米）：带着状态的 aux，和合成的叠不到一起（2026-11-18 实机：榻榻米）。
不收的：没写战利品表的（没有方块态，掉的就是它自己）；给的是自己、只有朝向的（炉灶、砧板、篮子、米袋……：2026-12-07 实机捡起来和 aux 0 的
叠得到一起）；ELSEWHERE 里由自己的模块换的。战利品表里"剪刀剪的就是它自己"的另记在 SHEARED。
顺带生成游戏内自检用的 Server/Debug/MinedCases.py（不进发布包）：每个方块该掉什么、各几个到几个。
用法：py -3 tools/gen_mined_drops.py            生成 / 更新这两个文件
      py -3 tools/gen_mined_drops.py --check    只比较，不一致时退出码 1（tests/test_mined_blocks.py 也会比）
"""
import glob
import importlib
import io
import json
import os
import sys

import recipejson

BP = os.path.join(recipejson.ROOT, "bp")
OUT = os.path.join(recipejson.SCRIPTS, "Shared", "Data", "MinedDrops.py")
CASES = os.path.join(recipejson.SCRIPTS, "Server", "Debug", "MinedCases.py")
SHEARS = "minecraft:shears"

sys.path.insert(0, BP)
sys.dont_write_bytecode = True


def _shared(dotted):
    return importlib.import_module(os.path.basename(recipejson.SCRIPTS) + ".Shared." + dotted)


# 由自己的模块（Server 下）换的：厨锅、煎锅的东西是脚本掉的，派刀拆的是切片，藤没了要还绳子，菌落每个年龄一张表，稻穗刀收的是稻米
PANICLE = "arris:rice_upper_crop_stage3"
ELSEWHERE = {_shared("Rules.PotItem").POT: "CookingPotItem", _shared("Rules.SkilletRules").SKILLET_BLOCK: "SkilletItem", PANICLE: "Straw"}
ELSEWHERE.update((name, "KnifeSlicing") for name in _shared("Data.Slicing").pieSliceItems)
ELSEWHERE.update((name, "Crops") for name in _shared("Rules.TomatoVine").VINES)
ELSEWHERE.update((name, "MushroomColony") for name in _shared("Rules.ColonyRules").COLONY_BLOCKS)


def _json(path):
    return json.load(io.open(path, encoding="utf-8-sig"))


def blocks():
    """{方块: (战利品表路径或 None, 有没有自定义方块态, 有没有朝向)}：本包的全部方块。"""
    found = {}
    for path in glob.glob(os.path.join(BP, "netease_blocks", "**", "*.json"), recursive=True):
        block = _json(path)["minecraft:block"]
        description, components = block["description"], block["components"]
        loot = components.get("minecraft:loot")
        found[str(description["identifier"])] = (str(loot["table"] if isinstance(loot, dict) else loot) if loot else None,
                                                 bool(description.get("states") or description.get("properties")),
                                                 "netease:face_directional" in components or "netease:block_chest" in components)
    return found


def _holds(conditions, tool):
    """(成立不成立, 有没有掷骰子的)：手里拿着 tool（空手 None）。"""
    for condition in conditions:
        if condition["condition"] == "match_tool" and condition["item"] != tool:
            return False, False
        if condition["condition"] not in ("match_tool", "random_chance"):
            raise ValueError("不认识的条件 %r" % condition)
    return True, any(condition["condition"] == "random_chance" for condition in conditions)


def _counts(entry, tool):
    low = high = 1
    for function in entry.get("functions", ()):
        if not _holds(function.get("conditions", ()), tool)[0]:
            continue
        if function["function"] == "set_count":
            count = function["count"]
            low, high = (count["min"], count["max"]) if isinstance(count, dict) else (count, count)
        elif function["function"] != "set_data":
            raise ValueError("不认识的函数 %r" % function)
    return low, high


def ranges(path, tool=None):
    """拿着 tool 照这张战利品表掉什么：{物品: (最少, 最多)}，一个都不会掉的不写。"""
    found = {}
    for pool in _json(os.path.join(BP, path))["pools"]:
        holds, rolled = _holds(pool.get("conditions", ()), tool)
        entries = [entry for entry in pool["entries"] if _holds(entry.get("conditions", ()), tool)[0]]
        for entry in entries if holds else ():
            if entry["type"] == "item":
                low, high = _counts(entry, tool)
                before = found.get(entry["name"], (0, 0))
                certain = not rolled and len(entries) == 1
                found[entry["name"]] = (before[0] + (low * pool["rolls"] if certain else 0), before[1] + high * pool["rolls"])
    return dict((str(name), counts) for name, counts in found.items() if counts[1])


def rows():
    """收进表里的：{方块: 战利品表路径}。"""
    found = {}
    for name, (path, stated, _turned) in blocks().items():
        if path and name not in ELSEWHERE and (stated or ranges(path) != {name: (1, 1)}):
            found[name] = path
    return found


def render():
    tables = rows()
    lines = [
        "# -*- coding: utf-8 -*-",
        '"""MinedDrops - 精准采集挖掉也照战利品表掉的方块（双端，纯数据，由 tools/gen_mined_drops.py 从方块 JSON 和战利品表生成，别手改）',
        "",
        "TABLES 方块 -> 它的战利品表（方块 JSON 里写的同一张）；SHEARED 是其中剪刀剪的就是它自己的。哪些收、哪些不收见生成器的开头；",
        "Server/MinedBlocks 照它换。",
        '"""',
        "TABLES = {",
    ]
    lines += ["    %r: %r," % (name, tables[name]) for name in sorted(tables)]
    lines += ["}", "SHEARED = ("]
    lines += ["    %r," % name for name in sorted(tables) if ranges(tables[name], SHEARS) == {name: (1, 1)} != ranges(tables[name])]
    return "\n".join(lines + [")"]) + "\n"


def renderCases():
    found = blocks()
    tables = dict(rows(), **{PANICLE: found[PANICLE][0]})
    lines = [
        "# -*- coding: utf-8 -*-",
        '"""MinedCases - 精准采集挖掉该掉什么（服务端自检用，纯数据，由 tools/gen_mined_drops.py 生成，别手改；不进发布包）',
        "",
        "CASES 方块 -> {物品: (最少几个, 最多几个)}，空的是什么都不掉：Shared/Data/MinedDrops 里的全部，加上 Server/Straw 管的熟稻穗。",
        "TURNED 是其中带朝向、方块态的：Server/Debug/McdkMinedBlocksTest 换一个 aux 再挖一遍。",
        '"""',
        "CASES = {",
    ]
    lines += ["    %r: {%s}," % (name, ", ".join("%r: %r" % row for row in sorted(ranges(tables[name]).items()))) for name in sorted(tables)]
    lines += ["}", "TURNED = ("]
    lines += ["    %r," % name for name in sorted(tables) if any(found[name][1:])]
    return "\n".join(lines + [")"]) + "\n"


def main(argv):
    stale = [recipejson.write(path, text, "--check" in argv) for path, text in ((OUT, render()), (CASES, renderCases()))]
    return 1 if any(stale) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
