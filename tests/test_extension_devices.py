# -*- coding: utf-8 -*-
# runner: both
"""设备接口的门面 ext.devices（Api/ExtensionApi/Devices.py、DeviceCalls.py；不碰引擎、不导入服务端）：

- 客户端：view / blocks 是 None、isHeated 是 False、动作回 server_only；服务端还没交进实现：view / blocks 是 None、isHeated 是 False、动作回 unavailable；都不抛；
- 第一道门 bad_args：坐标、维度、执行者、action、item、count、slot 不对；没过门的不交给实现；
- 交给实现的请求是规整过的（坐标元组、字换成 str、item 是拷贝），调用方的那件物品谁也不改；回答也是拷贝；
- 实现抛了异常：打一条带调用栈的日志（前缀 [arrisFarmersDelight]），动作回 internal，view / blocks 回 None，isHeated 回 False；
- 回答的九个键总是都在，原因码都在 ERRORS 里。
服务端的实现（门、四种设备）在 test_devices_*.py。
"""
from __future__ import print_function

import sys

import fdtest

Calls = fdtest.load("Api.ExtensionApi.DeviceCalls")
Devices = fdtest.load("Api.ExtensionApi.Devices")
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
    assert len(set(Calls.ERRORS)) == len(Calls.ERRORS) == 17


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


def _raise(*args):
    raise RuntimeError("inside")


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
