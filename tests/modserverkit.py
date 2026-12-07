# -*- coding: utf-8 -*-
"""modserverkit - 把服务端入口 Server/ModServer.py 照着跑一遍（不是测试本身，跑器只收 test_*.py）

入口模块在顶层导入几十个玩法模块（它们要引擎，离线导入不了）、给每个引擎事件挂一个监听。这里把它的代码原样执行一遍，
相对导入全换成假的：QuModLibs 的 Listen 记下 (事件名, 监听函数)，EventRegistry 的 dispatch 记下 (事件名, 参数, 匹配键)，
别的 from . import X 拿到一个空壳（记下导入了谁）。不碰 sys.modules，同一个进程里别的测试不受影响。
    wiring = modserverkit.run()
    wiring.events()                          # 挂了监听的事件名，按挂的先后
    wiring.listener("DamageEvent")(args)     # 调那个监听；wiring.dispatched 里多一条 (事件名, 参数, 匹配键)
"""
from __future__ import print_function

import io
import os

import fdtest

PATH = os.path.join(fdtest.BP, fdtest.SCRIPTS, "Server", "ModServer.py")
NAME = fdtest.SCRIPTS + ".Server.ModServer"

try:
    import __builtin__ as _builtins          # py2
except ImportError:
    import builtins as _builtins             # py3


class _Shell(object):
    """相对导入拿到的空壳：取什么名字都给一个空壳，并记下全名（"LegacyApi"、"Helpers.Tags"……）。"""

    def __init__(self, name, imported):
        self._name = name
        self._imported = imported

    def __getattr__(self, attr):
        if attr.startswith("__"):
            raise AttributeError(attr)
        full = self._name + "." + attr if self._name else attr
        self._imported.append(full)
        return _Shell(full, self._imported)


class _Names(object):
    def __init__(self, **names):
        self.__dict__.update(names)


class Wiring(object):
    """跑一遍记下来的：listened [(事件名, 监听函数)]、dispatched [(事件名, 参数, 匹配键)]、imported 相对导入的名字（按先后）。"""

    def __init__(self):
        self.listened = []
        self.dispatched = []
        self.imported = []

    def events(self):
        return [event for event, _func in self.listened]

    def listener(self, event):
        found = [func for name, func in self.listened if name == event]
        assert len(found) == 1, "%s 挂了 %d 个监听" % (event, len(found))
        return found[0]

    def listen(self, event):
        def decorate(func):
            self.listened.append((event, func))
            return func
        return decorate

    def dispatch(self, event, args, key=None):
        self.dispatched.append((event, args, key))
        return False


def _importer(wiring, real):
    def fakeImport(name, globals=None, locals=None, fromlist=(), level=0):
        if level <= 0:                       # 绝对导入照常（py2 没写 absolute_import 时是 -1）
            return real(name, globals, locals, fromlist, level)
        if name == "QuModLibs.Server":
            return _Names(Listen=wiring.listen)
        if name == "EventRegistry":
            return _Names(dispatch=wiring.dispatch)
        return _Shell(name or "", wiring.imported)
    return fakeImport


def run():
    """执行一遍 ModServer.py（按字节交给 compile：py2 不收带编码声明的 unicode 源码），返回 Wiring。
    假的 __import__ 是临时换到真的内建模块上的，不另给一份内建字典：py2 见到不是解释器自己的那份内建字典就进"受限模式"，
    给函数的 __name__ 赋值都不让（引擎里不是这样：QuModLibs 自己就给函数改名）。"""
    with io.open(PATH, "rb") as handle:
        code = compile(handle.read(), PATH, "exec")
    wiring = Wiring()
    namespace = {"__name__": NAME, "__package__": fdtest.SCRIPTS + ".Server", "__file__": PATH}
    real = _builtins.__import__
    _builtins.__import__ = _importer(wiring, real)
    try:
        exec(code, namespace)
    finally:
        _builtins.__import__ = real
    return wiring
