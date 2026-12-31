# -*- coding: utf-8 -*-
# runner: py3
"""架构守卫：分层与导入方向、机审禁用写法、相对导入可解析、RPC 端点身份注入、文件与函数长度。

查的是农夫乐事行为包（bp/arrisFarmersDelightScripts）。沉浸式交互前置是独立工程 arrisDiegesis：它带一份同样的检查（tests/dgguard.py，从这里拷过去的）、
它的规则表（tests/dgarch.py）和它自己多出来的几条（tests/test_diegesis_architecture.py）；这里加了通用的检查，那边也照加。
规则（违反即失败；确需例外写进 PACKS 里的 allowLong 并注明理由）：
1. Shared/ 不导入引擎（mod.*）、QuModLibs、Server、Client、Compat、Api；Server/ 与 Client/ 互不导入，也不导入 Compat/。
   Api/ 只导入 Shared/
2. 脚本（QuModLibs、dolorContainer 等拷入件除外）不出现 import sys、__import__、namedtuple、eval / exec、pickle / marshal 反序列化
   （网易机审与安全规则）；不用星号导入（modMain.py 的 QuMod 模板除外）
3. 每个相对导入都要解析到真实存在的模块 / 包（层级写错只有引擎加载时才炸，且会连累整条导入链）
4. 服务端的 @AllowCall 端点必须同时 @InjectHttpPlayerId：玩家身份只认引擎注入的；端点名在同一端唯一
5. 模块名不与 py2 会被隐式相对导入劫持的标准库 / 引擎顶层名同名（random.py、time.py、common.py……）
6. 代码文件 ≤ 250 行（Shared/Data/ 纯数据表除外）、函数 ≤ 120 行
7. 规则表里带 "only" 的文件只许导入那几个前缀（任何位置的相对导入都算）：沉浸式交互前置的联动入口（ServerBoot / ClientBoot）、判定（Presence、Steps）和两张步骤表
   只导入它们自己这一组、Shared 的 HandsOnMode、QuModLibs 和客户端入口要的 Client/Engine——站点模块在步骤里才导入，没装前置包时它们连同它们的 @Listen / @AllowCall 一个也不会被导入
8. 绝对导入只许引擎（mod.*）、本包自己（脚本根的包名）和在游戏里导入过的标准库模块（ENGINE_STDLIB）：引擎的 Python 是删减过的（没有 numbers 这些），
   离线的 CPython 什么都有，用了没有的模块测试照样过、进游戏整条导入链就断。这一条连拷入的 dolorContainer、生成的 dolorLayouts.py 一起查（它们也在游戏里跑），只有 QuModLibs 不查
9. 取别的模组的模块经 Compat/OtherMods（find / call）：脚本里不直接调 ImportModule（引擎的、QuModLibs 的都算；当参数交出去不算），游戏内自检（Debug/）不查
"""
from __future__ import print_function

import ast
import io
import os

import fdtest

MAX_FILE_LINES = 250
MAX_FUNCTION_LINES = 120
# 只读的拷入件，不进下面的任何规则：QuModLibs 由 kit 拷入；dolorContainer 与 dolorLayouts.py（布局编译产物）由 dolorContainer
# 仓库的 tools/vendor.py 生成，改动与完整性由 tests/test_dolor_vendor.py 守着（行数、模块命名、导入写法都不归本文件管）
VENDORED_DIRS = ("QuModLibs", "dolorContainer")
GENERATED_FILES = ("dolorLayouts.py",)
SHADOW_NAMES = {"random", "time", "math", "copy", "json", "string", "types", "traceback", "common", "mod",
                "collections", "re", "os", "uuid", "weakref", "functools", "itertools"}
# 规则 8：引擎（网易 3.10）的 Python 标准库是删减过的。2026-11-21 在游戏里两端逐个 import 过，下面这些有（导入得了；机审许不许用另说，见规则 2），
# ENGINE_MISSING 那些没有——离线的 CPython 都有，测试照样过，进游戏整条导入链就断（前置包的 TouchKeep 写过 import numbers：内核的客户端一个模块都没起来、站点一个都开不了）。
# 要用这里没有的模块，先在游戏里两端 import 一下（d:/tmp/mcdk-multi/checks/s_stdlib_probe.py 那样）再加进来。前置包工程的规则表（它的 tests/dgarch.py）里有一样的一份，
# 两份要一样（tests/test_prereq_constants.py，找得到前置包工程才跑）：加一个模块两份都加。
ENGINE_STDLIB = {"__future__", "abc", "array", "ast", "base64", "binascii", "bisect", "calendar", "codecs", "collections", "colorsys", "contextlib",
                 "copy", "cPickle", "cStringIO", "datetime", "functools", "glob", "hashlib", "heapq", "inspect", "io", "itertools", "json", "keyword",
                 "marshal", "math", "operator", "os", "pickle", "random", "re", "string", "StringIO", "struct", "textwrap", "threading", "time",
                 "traceback", "types", "uuid", "warnings", "weakref", "zlib"}
ENGINE_MISSING = {"numbers", "fractions", "decimal", "unicodedata", "cmath", "sets"}
_SHARED_RULE = {"forbid": {"Server", "Client", "Compat", "Api", "QuModLibs"}, "engine": False}
# 联动入口、判定、步骤表只许导入这些（点分路径的前缀）：站点模块在步骤里才导入，没装前置包时它们连同 @Listen / @AllowCall 一个也不会被导入（规则 7）。
# Compat.OtherMods（取别的模组的模块，Presence 用它找前置包的接口）自己什么都不导入（它的规则 only 是空的），放进来不会带进站点模块
ENTRY_ONLY = ("QuModLibs", "Shared.Rules.HandsOnMode", "Client.Engine", "Compat.Diegesis.ServerBoot", "Compat.Diegesis.ClientBoot",
              "Compat.Diegesis.Presence", "Compat.Diegesis.Steps", "Compat.Diegesis.ServerSteps", "Compat.Diegesis.ClientSteps",
              "Compat.OtherMods")
PACKS = {
    "fd": {
        "dir": os.path.join(fdtest.BP, fdtest.SCRIPTS),
        "rules": {
            "Shared": _SHARED_RULE,
            "Api": {"forbid": {"Server", "Client", "Compat", "QuModLibs"}, "engine": False},
            "Server": {"forbid": {"Client", "Compat"}, "engine": True},
            "Client": {"forbid": {"Server", "Compat"}, "engine": True},
            # 联动模块按端分：服务端的不碰 Client/，客户端的不碰 Server/
            "Compat/Diegesis/BoardLogic.py": {"forbid": {"Client"}, "engine": True},
            "Compat/Diegesis/PotLogic.py": {"forbid": {"Client"}, "engine": True},
            "Compat/Diegesis/PotSync.py": {"forbid": {"Client"}, "engine": True},
            "Compat/Diegesis/PotScoop.py": {"forbid": {"Client"}, "engine": True},
            "Compat/Diegesis/BookFill.py": {"forbid": {"Client"}, "engine": True},
            "Compat/Diegesis/PanLogic.py": {"forbid": {"Client"}, "engine": True},
            "Compat/Diegesis/GrillLogic.py": {"forbid": {"Client"}, "engine": True},
            "Compat/Diegesis/GrillOpen.py": {"forbid": {"Client"}, "engine": True},
            "Compat/Diegesis/Arrival.py": {"forbid": {"Server", "Client"}, "engine": False},     # 两端都用：不碰任何一端、不碰引擎
            "Compat/Diegesis/BoardTools.py": {"forbid": {"Client"}, "engine": True},
            "Compat/Diegesis/BoardSlots.py": {"forbid": {"Client"}, "engine": True},
            "Compat/Diegesis/BoardGive.py": {"forbid": {"Client"}, "engine": True},
            "Compat/Diegesis/BoardChop.py": {"forbid": {"Client"}, "engine": True},
            "Compat/Diegesis/BoardAssemble.py": {"forbid": {"Client"}, "engine": True},
            "Compat/Diegesis/BoardEmit.py": {"forbid": {"Client"}, "engine": True},
            "Compat/Diegesis/DishCrafts.py": {"forbid": {"Client"}, "engine": True},
            "Compat/Diegesis/ServerBoot.py": {"forbid": {"Client"}, "engine": True, "only": ENTRY_ONLY},
            # 联动判定和步骤表：两端都用，不碰任何一端、不碰引擎（引擎的东西由两个入口交进来）；步骤模块按端分，自己也不碰引擎
            "Compat/Diegesis/Presence.py": {"forbid": {"Server", "Client"}, "engine": False, "only": ENTRY_ONLY},
            "Compat/Diegesis/Steps.py": {"forbid": {"Server", "Client"}, "engine": False, "only": ENTRY_ONLY},
            "Compat/Diegesis/ServerSteps.py": {"forbid": {"Server", "Client"}, "engine": False, "only": ENTRY_ONLY},
            "Compat/Diegesis/ClientSteps.py": {"forbid": {"Server", "Client"}, "engine": False, "only": ENTRY_ONLY},
            "Compat/Diegesis/BoardServerLink.py": {"forbid": {"Client"}, "engine": False},
            "Compat/Diegesis/PotServerLink.py": {"forbid": {"Client"}, "engine": False},
            "Compat/Diegesis/PanServerLink.py": {"forbid": {"Client"}, "engine": False},
            "Compat/Diegesis/GrillServerLink.py": {"forbid": {"Client"}, "engine": False},
            "Compat/Diegesis/BoardClientLink.py": {"forbid": {"Server"}, "engine": False},
            "Compat/Diegesis/PotClientLink.py": {"forbid": {"Server"}, "engine": False},
            "Compat/Diegesis/PanClientLink.py": {"forbid": {"Server"}, "engine": False},
            "Compat/Diegesis/GrillClientLink.py": {"forbid": {"Server"}, "engine": False},
            # 前置包格子里砧板的摆法（drops 步骤）：只有几个数，本包的模块一个也不导入
            "Compat/Diegesis/DropPoseClientLink.py": {"forbid": {"Server", "Client"}, "engine": False, "only": ()},
            "Compat/Diegesis/BoardView.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/BoardDraw.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/BoardDrawEvents.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/BoardThing.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/BoardHandDraw.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/BoardFinishPlay.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/BoardCutter.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/BoardFx.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/BoardMarkLine.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/BoardStand.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/BoardEffects.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/BoardWatch.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/BoardInv.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/TouchFeel.py": {"forbid": {"Server", "Client"}, "engine": False},     # 只问前置包的视图：不碰任何一端、不碰引擎
            "Compat/Diegesis/HoldMenu.py": {"forbid": {"Server", "Client"}, "engine": False},      # 触屏长按菜单的条目和返回值：纯逻辑
            "Compat/Diegesis/FlatSprites.py": {"forbid": {"Server", "Client"}, "engine": False},   # 前置包 flatSprite 钩子的答案：查 Shared/Data/FlatBlockItems，纯逻辑
            "Compat/Diegesis/PotHold.py": {"forbid": {"Server"}, "engine": False},                 # 四个站点的 onHold：问视图和规则，引擎的事经 PotOffer
            "Compat/Diegesis/BoardHold.py": {"forbid": {"Server"}, "engine": False},
            "Compat/Diegesis/PanHold.py": {"forbid": {"Server"}, "engine": False},
            "Compat/Diegesis/GrillHold.py": {"forbid": {"Server"}, "engine": False},
            "Compat/Diegesis/PotView.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/SchemaKit.py": {"forbid": {"Server"}, "engine": True},    # 四个站点的表现登记时取前置包的声明模块
            "Compat/Diegesis/PotPick.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/PotHud.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/PotScene.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/PotSceneFx.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/PotProps.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/PotScenes.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/PotModel.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/PotBiome.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/PotHands.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/PotOffer.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/BoardGlow.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/PotFx.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/PanView.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/PanScene.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/PanScenes.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/PanModel.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/PanFx.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/GrillView.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/GrillPieces.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/GrillGhosts.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/GrillSpace.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/GrillFx.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/StoveWorld.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/StoveScene.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/StoveScenes.py": {"forbid": {"Server"}, "engine": True},
            "Compat/Diegesis/FryTints.py": {"forbid": {"Server"}, "engine": True},      # 煎锅 / 炉灶场景里朝上那面的熟色粒子
            "Compat/Diegesis/ClientBoot.py": {"forbid": {"Server"}, "engine": True, "only": ENTRY_ONLY},
            # 取别的模组的模块（各处联动都用，联动的判定 Presence 也用）：不碰任何一端、不碰引擎，本包的模块一个也不导入（only 是空的）
            "Compat/OtherMods.py": {"forbid": {"Server", "Client"}, "engine": False, "only": ()},
            # 成就系统联动（服务端）：入口碰引擎；接上以后挂监听的那一层和算推进的那一层不碰引擎（离线拿假接口测）
            "Compat/Advancements/AdvBoot.py": {"forbid": {"Client"}, "engine": True},
            "Compat/Advancements/AdvBridge.py": {"forbid": {"Client"}, "engine": False},
            "Compat/Advancements/AdvTriggers.py": {"forbid": {"Server", "Client"}, "engine": False},
        },
        "allowLong": {"Client/Ui/CookingPotProxy.py": "历史界面代理，后续由站点界面替换"},
        "endpoints": [("server", "CookingPotAddFood"), ("client", "OnPlaySound")],
    },
}


def _sources(pack):
    scriptsDir = PACKS[pack]["dir"]
    for root, dirs, files in os.walk(scriptsDir):
        rel = os.path.relpath(root, scriptsDir).replace("\\", "/")
        if rel.split("/", 1)[0] in VENDORED_DIRS:
            continue
        for name in files:
            if name.endswith(".py") and not (rel == "." and name in GENERATED_FILES):
                relPath = (name if rel == "." else rel + "/" + name)
                path = os.path.join(root, name)
                yield relPath, path, io.open(path, encoding="utf-8").read()


def _allSources():
    for pack in sorted(PACKS):
        for relPath, path, source in _sources(pack):
            yield pack, relPath, path, source


def _layer(relPath):
    return relPath.split("/", 1)[0] if "/" in relPath else ""


def _resolveRelative(relPath, node):
    """from ..X import y → 目标模块的点分路径（相对脚本根），以及 names。"""
    pkgParts = relPath.split("/")[:-1]
    if node.level - 1 > len(pkgParts):
        return None
    base = pkgParts[:len(pkgParts) - (node.level - 1)]
    if node.module:
        base = base + node.module.split(".")
    return base


def _exists(pack, parts):
    scriptsDir = PACKS[pack]["dir"]
    path = os.path.join(scriptsDir, *parts) if parts else scriptsDir
    return os.path.isfile(path + ".py") or os.path.isfile(os.path.join(path, "__init__.py"))


def _importTargets(relPath, tree):
    """(种类, 目标路径, 节点) 列表：只看本脚本根内的相对导入与 mod.* 绝对导入。"""
    targets = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level:
                targets.append(("rel", _resolveRelative(relPath, node), node))
            elif node.module and node.module.split(".")[0] == "mod":
                targets.append(("engine", None, node))
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] == "mod":
                    targets.append(("engine", None, node))
    return targets


def _imported(pack, parts, node):
    """一条相对导入真正导入的模块（点分路径的各段）：from . import X / from ...Shared.Rules import X 的 X 是子模块时是那个子模块，是名字时是 parts 这个模块。"""
    return [parts + [alias.name] if _exists(pack, parts + [alias.name]) else parts for alias in node.names]


def testLayering():
    problems = []
    for pack, relPath, path, source in _allSources():
        rules = PACKS[pack]["rules"]
        rule = rules.get(relPath) or rules.get(_layer(relPath))
        if rule is None:
            continue
        for kind, parts, node in _importTargets(relPath, ast.parse(source)):
            if kind == "engine" and not rule["engine"]:
                problems.append("%s/%s:%d 导入了引擎模块" % (pack, relPath, node.lineno))
            elif kind == "rel" and parts and parts[0] in rule["forbid"]:
                problems.append("%s/%s:%d 不允许导入 %s" % (pack, relPath, node.lineno, ".".join(parts)))
            if kind == "rel" and parts and "only" in rule:
                for target in _imported(pack, parts, node):
                    dotted = ".".join(target)
                    if not any(dotted == allowed or dotted.startswith(allowed + ".") for allowed in rule["only"]):
                        problems.append("%s/%s:%d 只许导入 %s，这里导入了 %s" % (pack, relPath, node.lineno, "、".join(rule["only"]), dotted))
    assert not problems, "\n".join(problems)


def testBannedConstructsAndStarImports():
    problems = []
    for pack, relPath, path, source in _allSources():
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import) and any(a.name == "sys" for a in node.names):
                problems.append("%s/%s:%d import sys（机审不允许，用 traceback.sys）" % (pack, relPath, node.lineno))
            if isinstance(node, ast.ImportFrom) and any(a.name == "*" for a in node.names) and relPath != "modMain.py":
                problems.append("%s/%s:%d 星号导入" % (pack, relPath, node.lineno))
            if isinstance(node, ast.Name) and node.id in ("__import__", "namedtuple", "eval", "exec"):
                problems.append("%s/%s:%d 使用了 %s" % (pack, relPath, node.lineno, node.id))
            if isinstance(node, ast.Attribute) and node.attr == "loads" and isinstance(node.value, ast.Name) \
                    and node.value.id in ("pickle", "cPickle", "marshal", "_pickle"):
                problems.append("%s/%s:%d 反序列化 %s.loads" % (pack, relPath, node.lineno, node.value.id))
    assert not problems, "\n".join(problems)


def testRelativeImportsResolve():
    problems = []
    for pack, relPath, path, source in _allSources():
        for kind, parts, node in _importTargets(relPath, ast.parse(source)):
            if kind != "rel":
                continue
            if parts is None or not _exists(pack, parts):
                problems.append("%s/%s:%d 相对导入解析不到: %s" % (pack, relPath, node.lineno, "." * node.level + (node.module or "")))
                continue
            for alias in node.names:
                # from . import X：X 是子模块时要存在
                if node.module is None and alias.name != "*" and not _exists(pack, parts + [alias.name]):
                    problems.append("%s/%s:%d 找不到子模块 %s" % (pack, relPath, node.lineno, alias.name))
    assert not problems, "\n".join(problems)


def _targetNames(target):
    if isinstance(target, ast.Name):
        return {target.id}
    if isinstance(target, (ast.Tuple, ast.List)):
        return set().union(*[_targetNames(elt) for elt in target.elts]) if target.elts else set()
    return set()


def _definedNames(body):
    """模块顶层定义的名字（函数、类、赋值、导入；也看 if / try 里的）。"""
    names = set()
    for node in body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                names |= _targetNames(target)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names |= {(alias.asname or alias.name).split(".")[0] for alias in node.names}
        elif isinstance(node, ast.If):
            names |= _definedNames(node.body) | _definedNames(node.orelse)
        elif isinstance(node, ast.Try):
            names |= _definedNames(node.body) | _definedNames(node.orelse) | _definedNames(node.finalbody)
            for handler in node.handlers:
                names |= _definedNames(handler.body)
    return names


def testImportedNamesExist():
    """from .X import name：name 要在 X 里定义（或是 X 包的子模块）。实机：删掉的常量还被别处导入，整条导入链在游戏里才炸。"""
    problems = []
    cache = {}
    for pack, relPath, path, source in _allSources():
        for kind, parts, node in _importTargets(relPath, ast.parse(source)):
            if kind != "rel" or not parts or node.module is None or parts[0] == "QuModLibs":
                continue
            scriptsDir = PACKS[pack]["dir"]
            modulePath = os.path.join(scriptsDir, *parts) + ".py"
            packagePath = os.path.join(scriptsDir, *parts)
            target = modulePath if os.path.isfile(modulePath) else os.path.join(packagePath, "__init__.py")
            if not os.path.isfile(target):
                continue
            if target not in cache:
                cache[target] = _definedNames(ast.parse(io.open(target, encoding="utf-8").read()).body)
            for alias in node.names:
                if alias.name == "*" or alias.name in cache[target]:
                    continue
                if target.endswith("__init__.py") and _exists(pack, parts + [alias.name]):
                    continue
                problems.append("%s/%s:%d %s 里没有 %s" % (pack, relPath, node.lineno, ".".join(parts), alias.name))
    assert not problems, "\n".join(problems)


def _decoratorNames(func):
    names = []
    for deco in func.decorator_list:
        target = deco.func if isinstance(deco, ast.Call) else deco
        if isinstance(target, ast.Name):
            names.append(target.id)
        elif isinstance(target, ast.Attribute):
            names.append(target.attr)
    return names


def _endpoints(pack):
    """{(端, 函数名): 文件}；重复与缺身份注入记进 problems。"""
    seen, problems = {}, []
    for relPath, path, source in _sources(pack):
        layer = _layer(relPath)
        side = "server" if layer == "Server" else ("client" if layer in ("Client", "Compat") else None)
        for node in ast.walk(ast.parse(source)):
            if not isinstance(node, ast.FunctionDef) or "AllowCall" not in _decoratorNames(node):
                continue
            key = (side, node.name)
            if key in seen:
                problems.append("%s/%s:%d 端点名 %s 与 %s 重复（后登记的会静默顶掉先登记的）" % (pack, relPath, node.lineno, node.name, seen[key]))
            seen[key] = relPath
            if side == "server" and "InjectHttpPlayerId" not in _decoratorNames(node):
                problems.append("%s/%s:%d 服务端端点 %s 没有 @InjectHttpPlayerId" % (pack, relPath, node.lineno, node.name))
    return seen, problems


def testRpcEndpoints():
    problems = []
    for pack in sorted(PACKS):
        seen, found = _endpoints(pack)
        problems += found
        for key in PACKS[pack]["endpoints"]:
            if key not in seen:
                problems.append("%s 缺少端点 %s" % (pack, key))
    assert not problems, "\n".join(problems)


def testEveryFarmersDelightBroadcastHasItsClientEndpoint():
    """服务端的每个广播（模块里的 ENDPOINT = "OnXxx"：世界外观、方块上的展示、表同步）在客户端都有同名的 @AllowCall 函数。
    名字对不上时服务端照发、客户端查不到这个端点，只在客户端日志里报一行，画面就是"服务端认、客户端不认"。"""
    seen, _ = _endpoints("fd")
    names = []
    for relPath, path, source in _sources("fd"):
        if relPath.startswith("QuModLibs") or relPath.startswith("dolorContainer"):
            continue
        for node in ast.parse(source).body:
            if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "ENDPOINT" for target in node.targets):
                names.append((relPath, ast.literal_eval(node.value)))
    assert len(names) >= 6, "至少有这几个：OnPotLook、OnPanLook、OnStoveLook、OnBoardLook、OnBlockItems、OnTableSync；找到 %r" % (names,)
    missing = ["%s 的 %s" % found for found in names if ("client", found[1]) not in seen]
    assert not missing, "客户端没有同名的 @AllowCall 函数: %s" % missing


def _shipped(pack):
    """进游戏的每个脚本（规则 8 用）：拷入的 dolorContainer、生成的 dolorLayouts.py 也算（它们一样在游戏里跑），只有 QuModLibs 不算（kit 拷入的框架，不改）。"""
    scriptsDir = PACKS[pack]["dir"]
    for root, dirs, files in os.walk(scriptsDir):
        rel = os.path.relpath(root, scriptsDir).replace("\\", "/")
        if rel.split("/", 1)[0] == "QuModLibs":
            continue
        for name in files:
            if name.endswith(".py"):
                yield (name if rel == "." else rel + "/" + name), io.open(os.path.join(root, name), encoding="utf-8").read()


def testImportsOnlyModulesTheEnginesPythonHas():
    """规则 8：绝对导入只许引擎（mod.*）、本包自己和在游戏里导入过的标准库模块（ENGINE_STDLIB）。前置包工程有它自己同名的那一条
    （它的 tests/test_diegesis_architecture.py，表在它的 tests/dgarch.py，和这里的一样）。"""
    assert not ENGINE_STDLIB & ENGINE_MISSING
    problems = []
    for pack in sorted(PACKS):
        own = os.path.basename(PACKS[pack]["dir"])
        for relPath, source in _shipped(pack):
            for node in ast.walk(ast.parse(source)):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and not node.level:
                    names = [node.module or ""]
                else:
                    continue
                for name in names:
                    top = name.split(".")[0]
                    if top not in ("mod", own) and top not in ENGINE_STDLIB:
                        problems.append("%s/%s:%d 导入了 %s：引擎的 Python 里%s（ENGINE_STDLIB）" % (
                            pack, relPath, node.lineno, name, "没有这个模块" if top in ENGINE_MISSING else "没验过有没有"))
    assert not problems, "\n".join(problems)


def testOtherModsModulesAreTakenThroughOtherMods():
    """规则 9：引擎的 ImportModule 在对方的模块导入出错时不给 None，而是把异常原样抛给调用的人（3.10 实机），直接调它，别的模组的错就带倒本包
    （docs/ARCHITECTURE.md「引擎坑」）。所以脚本里不直接调名叫 ImportModule 的东西（serverApi.ImportModule(...)、api.ImportModule(...)、
    QuModLibs 的 ImportModule(...)），一律交给 Compat/OtherMods.find；把它当参数交出去（OtherMods.find、Presence 的 find / load）不算。"""
    problems = []
    for pack, relPath, path, source in _allSources():
        if "/Debug/" in "/" + relPath:
            continue
        for node in ast.walk(ast.parse(source)):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
            if name == "ImportModule":
                problems.append("%s/%s:%d 直接调了 ImportModule：经 Compat/OtherMods.find 取" % (pack, relPath, node.lineno))
    assert not problems, "\n".join(problems)


def testModuleNamesDoNotShadow():
    problems = ["%s/%s" % (pack, relPath) for pack, relPath, path, source in _allSources()
                if os.path.splitext(os.path.basename(relPath))[0].lower() in SHADOW_NAMES]
    assert not problems, "会被 py2 隐式相对导入劫持的模块名: %s" % problems


def testFileAndFunctionLength():
    problems = []
    for pack, relPath, path, source in _allSources():
        lines = source.count("\n") + 1
        if lines > MAX_FILE_LINES and not relPath.startswith("Shared/Data/") and relPath not in PACKS[pack]["allowLong"]:
            problems.append("%s/%s 有 %d 行（上限 %d）" % (pack, relPath, lines, MAX_FILE_LINES))
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.FunctionDef):
                length = node.body[-1].lineno - node.lineno + 1
                if length > MAX_FUNCTION_LINES:
                    problems.append("%s/%s:%d 函数 %s 有 %d 行" % (pack, relPath, node.lineno, node.name, length))
    assert not problems, "\n".join(problems)


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
