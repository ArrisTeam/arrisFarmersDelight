# -*- coding: utf-8 -*-
"""MovesServer - 机械动力的动态结构搬走农夫乐事的方块：把它的服务端门面交给 Server/MovedBlocks（服务端）

门面怎么拿和 PotatoCannonAmmo 一样：听它的 ready 事件，已经广播过就取它的 ExtensionApi 模块晚接一次（这一对回调冻结之后登记照样生效）。
没装机械动力、或者它没有这项能力：什么都不登记，方块照旧。它那边出错只打日志，不漏出入口。
"""
from ...QuModLibs.Server import serverApi
from ...QuModLibs.Systems.Loader.Server import LoaderSystem
from ...Server import MovedBlocks
from .. import OtherMods

NAMESPACE, SYSTEM_NAME, READY_EVENT = "arrisCreate", "ExtensionApi", "ServerExtensionApiReady"
FACADE_MODULE = "arrisCreateScripts.Api.ExtensionApi"
READY_METHOD = "arrisFarmersDelightMovesReady"     # 挂在本包加载器系统上的监听方法名（同一个系统上只挂一次）


def attach(facade):
    refused = OtherMods.call(MovedBlocks.attach, facade) if facade is not None else None
    if refused:
        print("[arrisFarmersDelight] 机械动力没收下这几种方块的搬运回调（被结构搬走时会多掉一份）：%r" % (refused,))


def hook(system, api):
    if getattr(system, READY_METHOD, None) is None:
        def onReady(args):
            attach((args or {}).get("extension"))
        onReady.__name__ = READY_METHOD
        setattr(system, READY_METHOD, onReady)
        system.ListenForEvent(NAMESPACE, SYSTEM_NAME, READY_EVENT, system, onReady)
    if not api.GetSystem(NAMESPACE, SYSTEM_NAME):
        return
    getter = getattr(OtherMods.find(api.ImportModule, FACADE_MODULE), "getExtensionApi", None)
    if getter is not None:
        attach(OtherMods.call(getter, "server"))


hook(LoaderSystem.getSystem(), serverApi)
