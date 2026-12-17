# -*- coding: utf-8 -*-
# runner: both
"""设备接口的门面 ext.devices（Api/ExtensionApi/Devices.py、DeviceCalls.py；不碰引擎、不导入服务端）：

- 客户端：view / blocks 是 None、isHeated 是 False、动作回 server_only；服务端还没交进实现：view / blocks 是 None、isHeated 是 False、动作回 unavailable；都不抛；
- 第一道门 bad_args：坐标、维度、执行者、action、item（连耐久、附魔的写法、嵌套深度）、count、slot 不对；没过门的不交给实现；
- 查入参、拷贝也在异常边界里：嵌套很深 / 自己套自己的 userData 回 bad_args，拷不了的对象回 internal，都不抛；
- 交给实现的请求是规整过的（坐标元组、字换成 str、item 是拷贝），调用方的那件物品谁也不改；回答也是拷贝；
- 实现抛了异常：打一条带调用栈的日志（前缀 [arrisFarmersDelight]），动作回 internal，view / blocks 回 None，isHeated 回 False；
- 回答的九个键总是都在，原因码都在 ERRORS 里。
- 文档（EXTENSION-API.md §11）的原因码表、动作表和这里一样，四个能力名只在服务端、toolFits 的两端都有。
- 换炉灶 replaceStove（不是执行者的动作）：回答两个键，客户端、没交进来、bad_args（坐标、维度、方块名）、出错同上；服务端的换法在 test_stove_replace.py。
服务端的实现（门、四种设备）在 test_devices_*.py。
"""
from __future__ import print_function

import io
import os
import re
import sys

import fdtest

Calls = fdtest.load("Api.ExtensionApi.DeviceCalls")
Devices = fdtest.load("Api.ExtensionApi.Devices")
Events = fdtest.load("Api.ExtensionApi.Events")
Facade = fdtest.load("Api.ExtensionApi.Facade")

POS = (1, 64, 2)
TOMATO = {"newItemName": "arris:tomato", "newAuxValue": 0, "count": 3}


class _Capture(object):
    def __init__(self):
        self.parts = []
        self.saved = None

    def write(self, text):
        self.parts.append(text if isinstance(text, str) else text.encode("utf-8"))

    def flush(self):
        pass

    def __enter__(self):
        self.saved = (sys.stdout, sys.stderr)
        sys.stdout = sys.stderr = self
        return self

    def __exit__(self, *exc):
        sys.stdout, sys.stderr = self.saved
        return False

    def text(self):
        return "".join(self.parts)


class _Impl(object):
    """服务端实现的替身：记下交进来的请求，答 answer（是异常就抛）。"""

    def __init__(self, answer=None):
        self.requests = []
        self.answer = answer if answer is not None else Calls.reply(True, moved=1, items=[{"newItemName": "x", "count": 1}])

    def act(self, request):
        self.requests.append(request)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer

    def provide(self):
        Devices.withdraw()
        Devices.provide(blocks=lambda: {"stove": ["arris:stove"]}, view=lambda pos, dim: {"pos": pos, "nested": {"a": [1]}},
                        heated=lambda pos, dim: pos == POS, act=self.act)
        return self


def _server():
    return Facade.getExtensionApi("server").devices


def _calls(devices):
    return (devices.insert("maid", POS, 0, "pot.ingredient", item=TOMATO), devices.extract("maid", POS, 0, "pot.output"),
            devices.operate("maid", POS, 0, "board.cut", item=TOMATO))


def testTheFacadeHasADevicesEndOnEachSide():
    for side in ("server", "client"):
        ext = Facade.getExtensionApi(side)
        assert isinstance(ext.devices, Devices.Devices) and ext.devices is ext.devices
        try:
            ext.devices = None
        except AttributeError:
            pass
        else:
            raise AssertionError("devices 是只读的")


def testTheClientAnswersServerOnlyAndNothingElse():
    _Impl().provide()
    client = Facade.getExtensionApi("client").devices
    assert client.view(POS, 0) is None and client.blocks() is None and client.isHeated(POS, 0) is False
    for answer in _calls(client):
        assert answer["ok"] is False and answer["error"] == "server_only" and sorted(answer) == sorted(Calls.KEYS), answer


def testBeforeTheServerProvidesTheImplementationEverythingIsUnavailable():
    Devices.withdraw()
    server = _server()
    assert server.view(POS, 0) is None and server.blocks() is None and server.isHeated(POS, 0) is False
    for answer in _calls(server):
        assert answer["error"] == "unavailable" and answer["ok"] is False, answer


def testEveryAnswerHasTheNineKeys():
    answer = Calls.reply(True)
    assert sorted(answer) == sorted(["ok", "moved", "items", "result", "error", "said", "swing", "toolDamage", "experience"])
    assert answer == {"ok": True, "moved": 0, "items": [], "result": None, "error": None, "said": [], "swing": True,
                      "toolDamage": 0, "experience": 0.0}
    assert Calls.refused(Calls.FULL)["swing"] is False and isinstance(Calls.reply(True, experience=3)["experience"], float)
    assert Calls.saying(("k", "还剩%d个……"), 3) == u"还剩3个……" and isinstance(Calls.saying(("k", "x")), type(u""))
    assert len(set(Calls.ERRORS)) == len(Calls.ERRORS) == 18


def testBadArgumentsNeverReachTheImplementation():
    impl = _Impl().provide()
    server = _server()
    bad = [
        dict(actorId=None), dict(actorId=""), dict(actorId=3), dict(blockPos=(1, 2)), dict(blockPos=(1.5, 2, 3)), dict(blockPos=(True, 2, 3)),
        dict(blockPos="1,2,3"), dict(dimensionId="0"), dict(dimensionId=None), dict(dimensionId=False), dict(action=None), dict(action=3),
        dict(item=None), dict(item="arris:tomato"), dict(item={"count": 1}), dict(item=dict(TOMATO, count=0)), dict(item=dict(TOMATO, count=1.0)),
        dict(item=dict(TOMATO, newAuxValue="0")), dict(count=0), dict(count=-1), dict(count=1.5), dict(count=True), dict(count=None),
        dict(slot=6), dict(slot=-1), dict(slot="0"), dict(slot=True),
    ]
    for change in bad:
        given = dict(actorId="maid", blockPos=POS, dimensionId=0, action="pot.ingredient", item=TOMATO, count=1, slot=None)
        given.update(change)
        answer = server.insert(**given)
        assert answer["error"] == "bad_args" and answer["ok"] is False, (change, answer)
    assert server.extract("maid", POS, 0, "pot.output", count=0)["error"] == "bad_args"
    assert server.extract("maid", POS, 0, "pot.output", slot=0)["error"] == "bad_args", "只有 pot.ingredient 收 slot"
    assert server.insert("maid", POS, 0, "board.item", item=TOMATO, slot=0)["error"] == "bad_args"
    assert server.operate("maid", POS, 0, "board.cut", item="arris:iron_knife")["error"] == "bad_args"
    assert impl.requests == [], "没过第一道门的不交给实现"


def testTheDataACutWorksWithIsCheckedAtTheDoor():
    """审计 2026-12-16 第 6 条：耐久、附魔写错的工具在第一道门就是 bad_args（原来进得去，切完算耐久时 int() 抛错，板上少一件、回 internal）。"""
    impl = _Impl().provide()
    server = _server()
    bad = [dict(TOMATO, durability="?"), dict(TOMATO, durability=1.5), dict(TOMATO, durability=True), dict(TOMATO, enchantData=[(17, "3")]),
           dict(TOMATO, enchantData=[17, 3]), dict(TOMATO, enchantData=[(17,)]), dict(TOMATO, enchantData="x"),
           dict(TOMATO, modEnchantData=[(5, 1)]), dict(TOMATO, modEnchantData=[("mod:x", "1")])]
    for item in bad:
        assert server.operate("maid", POS, 0, "board.cut", item=item)["error"] == "bad_args", item
        assert server.insert("maid", POS, 0, "pot.ingredient", item=item)["error"] == "bad_args", item
    good = [dict(TOMATO, durability=0), dict(TOMATO, durability=None), dict(TOMATO, enchantData=[(17, 3), [18, 1]]), dict(TOMATO, enchantData=None),
            dict(TOMATO, modEnchantData=[("mod:x", 1)]), dict(TOMATO, newAuxValue=None)]
    for item in good:
        assert server.insert("maid", POS, 0, "pot.ingredient", item=item)["ok"], item
    assert len(impl.requests) == len(good)


class _BadPos(list):
    def __len__(self):
        raise RuntimeError("坐标量不出长度")


class _Uncopyable(object):
    def __deepcopy__(self, memo):
        raise RuntimeError("拷不了")


def testWhatTheCallerHandsInCannotThrowOutOfTheFacade():
    """审计 2026-12-16 第 13 条：嵌套很深的 userData 原来在门外 deepcopy 时递归出错、异常逃出接口。现在先数嵌套（DeviceCalls.MAX_DEPTH、
    MAX_NODES，不递归地数）回 bad_args；查入参、拷贝也在异常边界里，真出了错回 internal（view 回 None），不抛。"""
    _Impl().provide()
    server = _server()
    deep, looped = 0, {}
    for _ in range(800):
        deep = [deep]
    looped["self"] = looped
    for data in (deep, looped, {"k": dict(("n%d" % index, index) for index in range(Calls.MAX_NODES + 1))}):
        answer = server.insert("maid", POS, 0, "pot.ingredient", item=dict(TOMATO, userData=data))
        assert answer["error"] == "bad_args" and answer["ok"] is False, answer
    nested = 0
    for _ in range(Calls.MAX_DEPTH - 2):
        nested = [nested]
    assert server.insert("maid", POS, 0, "pot.ingredient", item=dict(TOMATO, userData={"x": nested}))["ok"], "不过 MAX_DEPTH 层的照收"
    with _Capture() as out:
        answer = server.insert("maid", POS, 0, "pot.ingredient", item=dict(TOMATO, userData={"x": _Uncopyable()}))
        view, heated = server.view(_BadPos([1, 2, 3]), 0), server.isHeated(_BadPos([1, 2, 3]), 0)
    assert answer["error"] == "internal" and (view, heated) == (None, False)
    assert out.text().count("Traceback") == 3 and "[arrisFarmersDelight] ext.devices.insert" in out.text(), out.text()


def testAnUnknownActionIsLeftToTheServerAndASlotWithItToo():
    impl = _Impl().provide()
    _server().insert("maid", POS, 0, "no.such", item=TOMATO, slot=9)
    assert [request.action for request in impl.requests] == ["no.such"], "认不出的 action 是 bad_action，排在 not_a_device 后面，由服务端判"


def testTheRequestIsTidiedAndTheCallersItemIsNeverTouched():
    impl = _Impl().provide()
    given = dict(TOMATO, userData={"k": [1, 2]})
    actor = u"maid" if str is bytes else "maid"
    _server().insert(actor, [1, 64, 2], 0, u"pot.ingredient", item=given, count=2, simulate=1, slot=3)
    request = impl.requests[0]
    assert (request.verb, request.actor, request.pos, request.dimensionId, request.action) == ("insert", "maid", POS, 0, "pot.ingredient")
    assert type(request.actor) is str and type(request.action) is str
    assert (request.count, request.simulate, request.slot, request.wanted()) == (2, True, 3, 2)
    request.item["userData"]["k"].append(3)
    request.item["count"] = 0
    assert given == dict(TOMATO, userData={"k": [1, 2]}), "实现拿到的是拷贝"
    _server().extract("maid", POS, 0, "pot.output")
    assert impl.requests[1].count is None and impl.requests[1].item is None, "extract 缺省取全部"
    _server().operate("maid", POS, 0, "board.cut")
    assert impl.requests[2].item is None, "operate 可以不给工具（服务端答 need_tool）"


def testWhatComesBackIsACopy():
    impl = _Impl().provide()
    server = _server()
    first = server.insert("maid", POS, 0, "pot.ingredient", item=TOMATO)
    first["items"][0]["count"] = 99
    assert impl.answer["items"][0]["count"] == 1
    view = server.view(POS, 0)
    view["nested"]["a"].append(2)
    assert server.view(POS, 0)["nested"] == {"a": [1]} and server.blocks() == {"stove": ["arris:stove"]}
    assert server.isHeated(POS, 0) is True and server.isHeated((9, 9, 9), 0) is False


def testAnExceptionInsideIsLoggedAndAnsweredNotRaised():
    _Impl(ValueError("boom")).provide()
    Devices.provide(view=_raise, blocks=_raise, heated=_raise)
    server = _server()
    with _Capture() as out:
        answers = _calls(server)
        view, blocks, heated = server.view(POS, 0), server.blocks(), server.isHeated(POS, 0)
    for answer in answers:
        assert answer["error"] == "internal" and answer["ok"] is False and sorted(answer) == sorted(Calls.KEYS)
    assert (view, blocks, heated) == (None, None, False)
    text = out.text()
    assert text.count("[arrisFarmersDelight] ext.devices.") == 6 and text.count("Traceback") == 6 and "boom" in text, text


def testReplaceStoveChecksItsArgumentsAtTheDoorAndAnswersOkAndError():
    """ext.devices.replaceStove（能力 stove_replace，只在服务端）：回答 {"ok", "error"}；客户端 server_only、没交进实现 unavailable；
    坐标、维度、方块名（"命名空间:名字"，末尾的空格原样）写法不对是 bad_args、不交给实现；交下去的是规整过的（坐标元组、名字是 str）；
    实现抛了异常打一条带调用栈的日志、回 internal；回答是拷贝。服务端的换法（东西、朝向带过去，几个原因码）在 test_stove_replace.py。"""
    Devices.withdraw()
    server, client = _server(), Facade.getExtensionApi("client").devices
    assert server.replaceStove(POS, 0, "x:stove") == {"ok": False, "error": "unavailable"}
    seen, answer = [], {"ok": True, "error": None}
    Devices.provide(replaceStove=lambda pos, dim, name: seen.append((pos, dim, name)) or answer)
    assert client.replaceStove(POS, 0, "x:stove") == {"ok": False, "error": "server_only"}
    for args in (((1, 2), 0, "x:stove"), ((1.5, 64, 2), 0, "x:stove"), ("1,64,2", 0, "x:stove"), (POS, "0", "x:stove"), (POS, None, "x:stove"),
                 (POS, True, "x:stove"), (POS, 0, None), (POS, 0, 3), (POS, 0, ""), (POS, 0, "stove"), (POS, 0, "a:b:c"), (POS, 0, "#x:stoves"),
                 (POS, 0, "x: stove"), (POS, 0, ["x:stove"])):
        assert server.replaceStove(*args) == {"ok": False, "error": "bad_args"}, args
    assert seen == [], "没过门的不交给实现"
    got = server.replaceStove([1, 64, 2], 0, u"x:stove ")
    assert got == {"ok": True, "error": None} and seen == [((1, 64, 2), 0, "x:stove ")] and type(seen[0][2]) is str, (got, seen)
    got["ok"] = False
    assert answer["ok"] is True, "回答是拷贝"

    def boom(pos, dim, name):
        raise ValueError("replace boom")

    Devices.provide(replaceStove=boom)
    with _Capture() as captured:
        assert server.replaceStove(POS, 0, "x:stove") == {"ok": False, "error": "internal"}
    assert "ValueError: replace boom" in captured.text() and "[arrisFarmersDelight] ext.devices.replaceStove" in captured.text(), captured.text()
    Devices.withdraw()


def _raise(*args):
    raise RuntimeError("inside")


def _doc():
    with io.open(os.path.join(fdtest.ROOT, "docs", "EXTENSION-API.md"), encoding="utf-8") as handle:
        return handle.read()


def _between(text, start, end):
    """text 里从 start 起、到下一个 end 之前（没有就到末尾）。"""
    begin = text.index(start)
    stop = text.find(end, begin + len(start))
    return text[begin:stop] if stop >= 0 else text[begin:]


def testTheDocsListEveryReasonCodeEveryActionAndTheCapabilities():
    """EXTENSION-API.md §11：原因码表 = DeviceCalls.ERRORS，动作表 = DeviceCalls.ACTIONS（每个动词各一行），三个能力名只在服务端登记；
    toolFits 的 cutting_tool_check 两端都有（文档 §5.10）。能力名表本身和文档 §3 一致由 test_extension_docs 管。"""
    section = _between(_doc(), u"## 11. ", u"\n## ")
    codes = _between(section, u"### 11.6", u"### 11.7")
    assert set(re.findall(u"^\\| `([a-z_]+)` \\|", codes, re.M)) == set(Calls.ERRORS)
    actions = _between(section, u"**动作表**", u"### 11.6")
    rows = re.findall(u"^\\| `([a-z.]+)` \\| (insert|extract|operate) \\|", actions, re.M)
    assert sorted(rows) == sorted((action, verb) for verb, table in Calls.ACTIONS.items() for action in table), rows
    for name in ("device_state_query", "device_intents", "heat_query", "stove_replace"):
        assert name in Events.SERVER_CAPABILITIES and name not in Events.CLIENT_CAPABILITIES and u"`%s`" % name in section, name
        assert Facade.getExtensionApi("server").hasCapability(name) and not Facade.getExtensionApi("client").hasCapability(name)
    assert "cutting_tool_check" in Events.SERVER_CAPABILITIES and "cutting_tool_check" in Events.CLIENT_CAPABILITIES
    assert u"### 5.10 toolFits" in _doc() and u"SERVER_CAPABILITIES" in _between(_doc(), u"## 2. ", u"## 3. "), "能力名表是公开的常量（§2）"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
