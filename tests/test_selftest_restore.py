# -*- coding: utf-8 -*-
# runner: py3
"""游戏内自检（Server/Debug）收场时放回原来的方块，一律经 Server/Debug/SceneUndo：记方块名 + 方块状态、按方块状态放回、读回核对。

不能再按 (名字, aux) 或者只按名字（aux 0）放回：树叶被邻格变动置了 update_bit 以后 GetBlockNew 读回 aux 1，照它写回去成了深色橡木树叶
（2026-12-17 核对员实测），只按名字放回又丢了朝向、层数这些方块状态。这里扫 Server/Debug 的源码，认出原来那几种写法（记原样、按它放回），
有就报出来：新写的自检照 SceneUndo 的用法写（snapshot / restore / place）。没有离线跑一遍的自检（BaleFall、Bale、Rope、Waterlog、UseBursts……）
靠这一条守着。
没放回去的格子要交出来（2026-12-17 起每个自检的返回里都有 not_restored）：放回方块的调用不许单独成一句、把结果扔掉。
"""
from __future__ import print_function

import ast
import io
import os
import re

import fdtest

DEBUG = os.path.join(fdtest.BP, fdtest.SCRIPTS, "Server", "Debug")
HELPER_MODULES = ("SceneUndo.py", "GrowthScene.py", "CabinetScene.py", "MinedScene.py")     # 放回方块的那几个公共件本身
SCENES = ("SceneUndo", "Scene", "GrowthScene", "CabinetScene", "MinedScene")                # 自检里引它们用的名字（后三个常 as Scene）
# 原来的写法：按记下的 aux 放回、记下 (名字, aux) 或只记名字当"原来的方块"
OLD_WAYS = (
    (re.compile(r'"aux":\s*block\["aux"\]'), "按记下的 aux 放回"),
    (re.compile(r'original\["aux"\]'), "按记下的 aux 放回"),
    (re.compile(r'for pos, name, aux in .*(original|saved)'), "按记下的 (名字, aux) 放回"),
    (re.compile(r'for pos, name in (run\["original"\]|original)\b'), "只按记下的名字放回（aux 0，方块状态丢了）"),
    (re.compile(r'(original|saved).*\.get\("aux"\) or 0'), "记下 (名字, aux) 当原来的方块"),
    (re.compile(r'"name":\s*run\["original"\]'), "只按记下的名字放回（aux 0，方块状态丢了）"),
)


def testNoSelfTestPutsBlocksBackByNameAndAux():
    found = []
    for name in sorted(os.listdir(DEBUG)):
        if not name.endswith(".py") or name == "SceneUndo.py":
            continue
        with io.open(os.path.join(DEBUG, name), encoding="utf-8") as handle:
            for number, line in enumerate(handle, 1):
                for pattern, why in OLD_WAYS:
                    if pattern.search(line):
                        found.append("%s:%d %s：%s" % (name, number, why, line.strip()))
    assert not found, "\n".join(found)


def testTheScenesThatRememberBlocksUseSceneUndo():
    """记原样的自检都导入了 SceneUndo（GrowthScene / CabinetScene 的用户经它们间接用）。"""
    missing = []
    for name in sorted(os.listdir(DEBUG)):
        if not name.endswith(".py") or name == "SceneUndo.py":
            continue
        with io.open(os.path.join(DEBUG, name), encoding="utf-8") as handle:
            text = handle.read()
        remembers = re.search(r'\b(original|saved)\b', text) and "SetBlockNew" in text
        if remembers and "SceneUndo" not in text and "GrowthScene" not in text and "CabinetScene" not in text:
            missing.append(name)
    assert not missing, missing


def _putsBack(call):
    """SceneUndo.restore / place、GrowthScene / CabinetScene 的 restore、MinedScene 的 restoreScene 这一类放回方块的调用。"""
    func = call.func
    return isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id in SCENES \
        and func.attr in ("restore", "place", "restoreScene")


def _calledName(call):
    func = call.func
    return func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else None


def _restorers(functions):
    """本模块里放回方块的函数（直接调了上面那一类，或者调了本模块里这样的函数；方法按名字认）。"""
    names = set()
    while True:
        more = set(fn.name for fn in functions if fn.name not in names and any(
            isinstance(node, ast.Call) and (_putsBack(node) or _calledName(node) in names) for node in ast.walk(fn)))
        if not more:
            return names
        names |= more


def _returnsSomething(fn):
    return any(isinstance(node, ast.Return) and node.value is not None for node in ast.walk(fn))


def testNoSelfTestThrowsAwayWhatItCouldNotPutBack():
    """放回方块的调用（上面那一类、本模块里包着它们的 _restore / _undo、调另一个会收场的测试函数）不许单独成一句、把结果扔掉：
    要么放进返回的 not_restored，要么先记下（failed、run["not_restored"]）再交。什么都不返回的（定时器里收场的那几个）得自己记下
    not_restored，单独调它们不算扔掉；放回方块的模块里得有 not_restored。"""
    found = []
    for name in sorted(os.listdir(DEBUG)):
        if not name.endswith(".py") or name in HELPER_MODULES:
            continue
        with io.open(os.path.join(DEBUG, name), encoding="utf-8") as handle:
            source = handle.read()
        tree = ast.parse(source)
        functions = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]
        restorers = _restorers(functions)
        keepers = set(fn.name for fn in functions if fn.name in restorers and not _returnsSomething(fn))
        for fn in functions:
            if fn.name in keepers and "not_restored" not in ast.get_source_segment(source, fn):
                found.append("%s:%d %s 放回方块、什么都不返回，可没记下 not_restored" % (name, fn.lineno, fn.name))
        for node in ast.walk(tree):
            call = node.value if isinstance(node, ast.Expr) else None
            if isinstance(call, ast.Call) and (_putsBack(call) or _calledName(call) in restorers - keepers):
                found.append("%s:%d 放回方块的结果扔掉了：%s" % (name, node.lineno, ast.get_source_segment(source, node)))
        if restorers and "not_restored" not in source:
            found.append("%s 放回方块，可返回里没有 not_restored" % name)
    assert not found, "\n".join(found)


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
