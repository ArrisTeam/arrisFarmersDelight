# -*- coding: utf-8 -*-
# runner: py3
"""全包放声音的地方守着 SoundMix 的规矩（Shared/Rules/SoundMix.py；对照表 8.12 第 2 条、C-233 / C-239 / C-245 / C-250 / C-251）。

本包自己的声音定义里自带音量 / 音调（煎锅嗞嗞 20、厨锅沸腾 20、煎锅打人 2.0 / 1.6、砧板刀声 1.5……，SoundMix.BUILT_IN），
放的时候要经 SoundMix.engineArgs 把那一份除掉，听到的才是 JE 的数。服务端的 Server/Helpers/Fx 只在调用方给了音量或音调时才除：
不给就按定义的原值放（原来手持煎锅的嗞嗞、煎锅打人、刀切派和蛋糕都是这样）。这里把脚本里放声音的地方一处一处找出来：
1. Fx 的 ToAllPlayerPlaySound / ToPlayerPlaySound 没给音量音调的：声音名静态认得出来就不能是自带音量的（BUILT_IN）、JE 采样自带数的
   （SoundMix.JAVA_SAMPLES：不经 engineArgs 补不上那一份），也不能是只给模型动画用的（SoundMix.MODEL_ONLY）；认不出来的写进 FX_WITHOUT_VOLUME，带理由；
2. 发 OnPlaySound 只经 Fx（原来手持煎锅的嗞嗞绕过它直接 Call）；
3. 客户端的 PlayCustomMusic：所在的函数经了 SoundMix.engineArgs 的自动认，别的写进 PLAY_SITES，带理由；厨锅站点的通用放声函数
   （PotFx.sound / PotFx.Loop）只许经了 engineArgs 的、或是按自己的倍数表除的 PotSceneFx 调，那张倍数表要和 BUILT_IN 一致（站点听到的不变）；
4. 方块实体模型的动画（rp/entity 的 sound_effects）放的本包定义都在 MODEL_ONLY 里：动画传不了音量音调，JE 的数直接写在定义里。
认声音名只认字符串字面量、模块级的字符串 / 元组常量（含 from ... import 进来的、模块.常量）和两头都认得出的条件表达式；元组常量按 (声音名, 音量, 音调) 读，
星号展开的参数（*SOUND、*规则(...)）按 (声音名, 音量, 音调) 算给了音量音调。
QuModLibs、dolorContainer（拷入件）和 Debug/（游戏内自检）不查。
"""
from __future__ import print_function

import ast
import io
import json
import os

import fdtest

SCRIPTS = os.path.join(fdtest.BP, fdtest.SCRIPTS)
RP = os.path.join(fdtest.ROOT, "rp")
Mix = fdtest.load("Shared.Rules.SoundMix")
MODEL_ONLY = getattr(Mix, "MODEL_ONLY", {})
FX_FUNCS = ("ToAllPlayerPlaySound", "ToPlayerPlaySound")
FX_FILE = "Server/Helpers/Fx.py"
STATION_FACTORS = ("Compat/Diegesis/PotSceneFx.py", "SOUNDS")

# Fx 的调用没给音量音调、声音名又认不出来的地方：(相对脚本根的路径, 所在函数) -> 理由
FX_WITHOUT_VOLUME = {
    ("Server/Storage.py", "_compost"): "原版堆肥桶的两声（Shared/Rules/Composter.fillSound：block.composter.fill / fill_success），不是本包自带音量的定义",
}
# 客户端 PlayCustomMusic 所在的函数没经 SoundMix.engineArgs 的：(路径, 函数) -> 理由
PLAY_SITES = {
    ("Client/Endpoints.py", "OnPlaySound"): "放服务端 Fx 发来的那一声：音量音调在 Fx 里已经经过 SoundMix",
    ("Client/StoveFlame.py", "OnStoveAnimateTick"): "原版营火噼啪声 1.0 / 1.0（JE StoveBlock.java:44），原版定义不自带数",
    ("Client/Input.py", "OnClientItemTryUse"): "打开指南书的翻页声（原版 item.book.page_turn），本包自己的界面声，不对 JE",
    ("Compat/Diegesis/PotFx.py", "sound"): "站点通用的放一声：调用的人给交给引擎的数（见 GENERIC 和下面的倍数表用例）",
    ("Compat/Diegesis/PotFx.py", "Loop.play"): "站点通用的循环声：同上",
}
# 站点通用的放声函数（模块名.函数名）：调它的函数要么经 SoundMix.engineArgs，要么在这里写明按什么除
GENERIC = ("PotFx.sound", "PotFx.Loop")
GENERIC_CALLERS = {
    ("Compat/Diegesis/PotSceneFx.py", "play"): "按 PotSceneFx.SOUNDS 里写死的倍数除（testTheStationsOwnFactorTableMatchesTheBuiltInVolumes 核对）",
    ("Compat/Diegesis/PotSceneFx.py", "SceneFx._sounds"): "循环声，倍数同上",
}


def _modules():
    """{点分模块名: (相对路径, 语法树)}，脚本根下全部（拷入件、Debug 不要）。"""
    found = {}
    for folder, _dirs, files in os.walk(SCRIPTS):
        relative = os.path.relpath(folder, SCRIPTS).replace(os.sep, "/")
        parts = [] if relative == "." else relative.split("/")
        if parts and parts[0] in ("QuModLibs", "dolorContainer") or "Debug" in parts:
            continue
        for name in files:
            if name.endswith(".py"):
                dotted = ".".join(parts + ([] if name == "__init__.py" else [name[:-3]]))
                path = "/".join(parts + [name])
                found[dotted] = (path, ast.parse(io.open(os.path.join(folder, name), encoding="utf-8").read()))
    return found


MODULES = _modules()


def _constants(tree):
    """模块级的 名字 = 字符串 / 元组常量。"""
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                value = ast.literal_eval(node.value)
            except ValueError:
                continue
            if isinstance(value, (str, tuple)):
                found[node.targets[0].id] = value
    return found


CONSTANTS = dict((dotted, _constants(tree)) for dotted, (_path, tree) in MODULES.items())


def _imports(dotted, tree):
    """模块里 from ... import 进来的名字 -> ("module", 点分名) 或 ("attr", 点分名, 属性)。"""
    package = dotted.split(".")[:-1] if not MODULES[dotted][0].endswith("__init__.py") else dotted.split(".")
    found = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        if node.level:
            base = package[:len(package) - (node.level - 1)] if node.level > 1 else list(package)
        else:
            continue                                    # 绝对导入只有引擎（mod.*），和声音名无关
        source = ".".join(base + (node.module.split(".") if node.module else []))
        for alias in node.names:
            target = (source + "." + alias.name).lstrip(".")
            local = alias.asname or alias.name
            found[local] = ("module", target) if target in MODULES else ("attr", source.lstrip("."), alias.name)
    return found


IMPORTS = dict((dotted, _imports(dotted, tree)) for dotted, (_path, tree) in MODULES.items())


def _value(dotted, node):
    """表达式的常量值（字符串或元组）；认不出是 None。条件表达式两头都认得出时给 ("|", 值, 值)。"""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.IfExp):
        body, other = _value(dotted, node.body), _value(dotted, node.orelse)
        return ("|", body, other) if body is not None and other is not None else None
    if isinstance(node, ast.Name):
        if node.id in CONSTANTS[dotted]:
            return CONSTANTS[dotted][node.id]
        imported = IMPORTS[dotted].get(node.id)
        if imported and imported[0] == "attr":
            return CONSTANTS.get(imported[1], {}).get(imported[2])
        return None
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        imported = IMPORTS[dotted].get(node.value.id)
        if imported and imported[0] == "module":
            return CONSTANTS.get(imported[1], {}).get(node.attr)
    return None


def _names(value):
    """常量值里的声音名：字符串本身、(声音名, 音量, 音调) 元组的第一项、条件表达式的两头。"""
    if isinstance(value, str):
        return [value]
    if isinstance(value, tuple) and value and value[0] == "|":
        return _names(value[1]) + _names(value[2])
    if isinstance(value, tuple) and value and isinstance(value[0], str):
        return [value[0]]
    return []


class _Calls(ast.NodeVisitor):
    """逐个调用记下 (所在函数的名字, 所在函数的节点, 调用节点)；函数名带上类名（Loop.play）。"""

    def __init__(self):
        self.scope, self.found = [], []

    def _enter(self, node):
        self.scope.append(node)
        self.generic_visit(node)
        self.scope.pop()

    visit_FunctionDef = visit_ClassDef = _enter

    def visit_Call(self, node):
        functions = [item for item in self.scope if isinstance(item, ast.FunctionDef)]
        name = ".".join(item.name for item in self.scope) if self.scope else "<module>"
        self.found.append((name, functions[-1] if functions else None, node))
        self.generic_visit(node)


def _calls():
    for dotted, (path, tree) in sorted(MODULES.items()):
        visitor = _Calls()
        visitor.visit(tree)
        for scope, function, node in visitor.found:
            yield dotted, path, scope, function, node


def _callee(node):
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _qualified(node):
    func = node.func
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        return func.value.id + "." + func.attr
    return _callee(node)


def _mixes(function):
    """这个函数里有没有调 SoundMix.engineArgs（经了 SoundMix）。"""
    return function is not None and any(isinstance(node, ast.Call) and _callee(node) == "engineArgs" for node in ast.walk(function))


def _fxCalls():
    """Fx 的放声调用：[(路径, 函数, 给没给音量音调, 认出的声音名或 None)]。"""
    found = []
    for dotted, path, scope, _function, node in _calls():
        if _callee(node) not in FX_FUNCS or path == FX_FILE:
            continue
        nameAt = 3 if _callee(node) == "ToPlayerPlaySound" else 2
        starred = [arg for arg in node.args if isinstance(arg, ast.Starred)]
        keywords = set(keyword.arg for keyword in node.keywords)
        if starred:                                     # *(声音名, 音量, 音调)：常量或规则算出来的，音量音调都给了
            value = _value(dotted, starred[0].value)
            given = True
            names = _names(value) if value is not None else None
        else:
            given = len(node.args) > nameAt + 1 or bool(keywords & set(("volume", "pitch")))
            value = _value(dotted, node.args[nameAt]) if len(node.args) > nameAt else None
            names = _names(value) if value is not None else None
        found.append((path, scope, given, names))
    return found


def testEveryFxCallWithoutVolumeAndPitchPlaysASoundThatCarriesNothingOfItsOwn():
    """不给音量音调就按定义的原值放：声音名得是定义里什么都不自带的（原版的大多是），本包自带音量的（BUILT_IN）一律要给 JE 的数；
    认不出名字的要写明理由。"""
    wrong, unknown = [], []
    for path, scope, given, names in _fxCalls():
        if given:
            continue
        if names is None:
            if (path, scope) not in FX_WITHOUT_VOLUME:
                unknown.append((path, scope))
            continue
        wrong.extend((path, scope, name) for name in names if name in Mix.BUILT_IN or name in MODEL_ONLY or name in Mix.JAVA_SAMPLES)
    assert not wrong and not unknown, ("放本包自带音量 / 音调的声音没给 JE 的数（Fx 不会除，听到的是定义的原值）：%r；"
                                       "没给音量音调、声音名也认不出来的（给上 JE 的数，或者写进 FX_WITHOUT_VOLUME 并注明理由）：%r") % (wrong, unknown)
    listed = set((path, scope) for path, scope, given, names in _fxCalls() if not given and names is None)
    assert not (set(FX_WITHOUT_VOLUME) - listed), "FX_WITHOUT_VOLUME 里有已经不存在的：%r" % sorted(set(FX_WITHOUT_VOLUME) - listed)


def testNoScriptPlaysAModelOnlyDefinition():
    """MODEL_ONLY 的定义里写死了 JE 的音量（和几档音调），脚本再放就是双倍除不回去：只许模型的动画放。"""
    played = []
    for path, scope, _given, names in _fxCalls():
        played.extend((path, scope, name) for name in names or () if name in MODEL_ONLY)
    for dotted, path, scope, _function, node in _calls():
        if _callee(node) == "PlayCustomMusic" and node.args:
            value = _value(dotted, node.args[0])
            played.extend((path, scope, name) for name in _names(value) if name in MODEL_ONLY)
    assert not played, played


def testOnPlaySoundIsOnlySentThroughFx():
    """发给客户端的 OnPlaySound 只经 Fx：别处直接 Call 就绕过了 SoundMix（原来手持煎锅的嗞嗞就是这样，定义的 20 倍原样放）。"""
    found = []
    for _dotted, path, scope, _function, node in _calls():
        if _callee(node) == "Call" and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) and node.args[1].value == "OnPlaySound":
            if path != FX_FILE:
                found.append((path, scope))
    assert not found, found


def testEveryPlayCustomMusicEitherMixesOrIsListedWithAReason():
    found, sites = [], set()
    for _dotted, path, scope, function, node in _calls():
        if _callee(node) != "PlayCustomMusic":
            continue
        sites.add((path, scope))
        if not _mixes(function) and (path, scope) not in PLAY_SITES:
            found.append((path, scope))
    assert not found, "PlayCustomMusic 所在的函数没经 SoundMix.engineArgs，也没写进 PLAY_SITES：%r" % found
    assert not (set(PLAY_SITES) - sites), "PLAY_SITES 里有已经不存在的：%r" % sorted(set(PLAY_SITES) - sites)


def testTheStationsGenericSoundHelpersAreOnlyCalledWithMixedNumbers():
    found, callers = [], set()
    for _dotted, path, scope, function, node in _calls():
        if _qualified(node) not in GENERIC:
            continue
        callers.add((path, scope))
        if not _mixes(function) and (path, scope) not in GENERIC_CALLERS:
            found.append((path, scope))
    assert not found, found
    assert not (set(GENERIC_CALLERS) - callers), sorted(set(GENERIC_CALLERS) - callers)


def testTheStationsOwnFactorTableMatchesTheBuiltInVolumes():
    """厨锅站点（Compat/Diegesis/PotSceneFx.SOUNDS）按 HoD 的声音名查本包 / 原版的声音和一个倍数，不经 SoundMix：
    倍数得正好是 1 / 定义自带的音量（沸腾、嗞嗞 1/20，下料 1/2），定义改了它没跟着改，站点听到的就变了。"""
    path, name = STATION_FACTORS
    tree = MODULES[path[:-3].replace("/", ".")][1]
    table = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == name for target in node.targets):
            table = ast.literal_eval(node.value)
    assert table, "PotSceneFx.SOUNDS 没找到"
    for hod, (sound, factor) in sorted(table.items()):
        volume, pitch = Mix.BUILT_IN.get(sound, (1.0, 1.0))
        assert sound not in MODEL_ONLY, (hod, sound)
        assert abs(factor * volume - 1.0) < 1.0e-9 and pitch == 1.0, (hod, sound, factor, volume, pitch)


def _definitions():
    data = json.load(io.open(os.path.join(RP, "sounds", "sound_definitions.json"), encoding="utf-8"))
    return data.get("sound_definitions", data)


def testTheBlockEntityModelsOnlyPlayModelOnlyDefinitions():
    """方块实体模型的动画放声音（rp/entity 的 sound_effects）传不了音量音调：放的本包定义都得是 MODEL_ONLY 的（JE 的数写在定义里）。"""
    own, wrong = _definitions(), []
    folder = os.path.join(RP, "entity")
    for name in sorted(os.listdir(folder)):
        entity = json.load(io.open(os.path.join(folder, name), encoding="utf-8-sig"))["minecraft:client_entity"]["description"]
        for effect, sound in sorted((entity.get("sound_effects") or {}).items()):
            if sound in own and sound not in MODEL_ONLY:
                wrong.append((name, effect, sound))
    assert not wrong, wrong


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
