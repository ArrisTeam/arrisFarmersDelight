# -*- coding: utf-8 -*-
# runner: py3
"""游戏内自检（Server/Debug）收场时放回原来的方块，一律经 Server/Debug/SceneUndo：记方块名 + 方块状态、按方块状态放回、读回核对。

不能再按 (名字, aux) 或者只按名字（aux 0）放回：树叶被邻格变动置了 update_bit 以后 GetBlockNew 读回 aux 1，照它写回去成了深色橡木树叶
（2026-12-17 核对员实测），只按名字放回又丢了朝向、层数这些方块状态。这里扫 Server/Debug 的源码，认出原来那几种写法（记原样、按它放回），
有就报出来：新写的自检照 SceneUndo 的用法写（snapshot / restore / place）。没有离线跑一遍的自检（BaleFall、Bale、Rope、Waterlog、UseBursts……）
靠这一条守着。
"""
from __future__ import print_function

import io
import os
import re

import fdtest

DEBUG = os.path.join(fdtest.BP, fdtest.SCRIPTS, "Server", "Debug")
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


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
