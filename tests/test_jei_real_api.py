# -*- coding: utf-8 -*-
# runner: both
"""农夫乐事用到的 arrisJei 接口，真的 arrisJei 上都有：方法在它的 JeiRecipeRegistry（api/jei.py）上，能力标志是那个类的属性。

真的 arrisJei 照 FD_JEI_DIR 找，没给就找旁边的 ../arrisJei；都找不到时这一项只打印跳过（其余的测试用 tests/jeikit.py 的假注册表）。
用到的照代码找：Compat/Jei 和 Client/Debug/McdkJeiTest 里写的 registry.方法名(、getattr(registry, "标志", False)，再加 Registry.py 取单例的 getInstance。
"""
from __future__ import print_function

import ast
import io
import os
import re

import fdtest

SCRIPTS = os.path.join(fdtest.ROOT, "bp", fdtest.SCRIPTS)
SOURCES = [os.path.join(SCRIPTS, "Compat", "Jei", name) for name in sorted(os.listdir(os.path.join(SCRIPTS, "Compat", "Jei")))
           if name.endswith(".py")] + [os.path.join(SCRIPTS, "Client", "Debug", "McdkJeiTest.py")]
CALL = re.compile(r"\bregistry\.(\w+)\(")
FLAG = re.compile(r"getattr\(registry, \"([A-Z_]+)\", False\)")


def _used():
    """(用到的方法名, 用到的能力标志)。"""
    methods, flags = set(["getInstance"]), set()
    for path in SOURCES:
        text = io.open(path, encoding="utf-8").read()
        methods.update(CALL.findall(text))
        flags.update(FLAG.findall(text))
    return methods, flags


def _jeiClass(path):
    """真的 arrisJei 的 JeiRecipeRegistry：(方法名, 类属性名)。"""
    tree = ast.parse(io.open(path, "rb").read())        # 字节：py2 的 ast 不收带编码声明的 unicode
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "JeiRecipeRegistry":
            methods = set(item.name for item in node.body if isinstance(item, ast.FunctionDef))
            names = set(target.id for item in node.body if isinstance(item, ast.Assign) for target in item.targets
                        if isinstance(target, ast.Name))
            return methods, names
    return set(), set()


def testWhatWeCallIsOnTheRealArrisJei():
    methods, flags = _used()
    assert "registerRecipeType" in methods and "RECIPE_CATALYSTS" in flags, "照代码找用到的接口：找不到说明正则跟不上写法了"
    home = os.environ.get("FD_JEI_DIR") or os.path.join(os.path.dirname(fdtest.ROOT), "arrisJei")
    api = os.path.join(home, "bp", "arrisJeiScripts", "api", "jei.py")
    if not os.path.isfile(api):
        print("跳过对真的 arrisJei 的核对：找不到它的工程（FD_JEI_DIR 或旁边的 ../arrisJei）")
        return
    real, names = _jeiClass(api)
    assert not methods - real, "arrisJei 的 JeiRecipeRegistry 上没有 %s" % sorted(methods - real)
    assert not flags - names, "arrisJei 的 JeiRecipeRegistry 上没有能力标志 %s" % sorted(flags - names)


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
