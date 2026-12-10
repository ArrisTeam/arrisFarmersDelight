# -*- coding: utf-8 -*-
"""CabinetDoors - 橱柜开 / 关：箱子界面开、关的客户端事件报给服务端数人头（客户端）

JE 的橱柜第一个人打开响开门声、换成开着门的样子，最后一个人离开响关门声、换回来（Server/CabinetDoors.py 数人头、放声音、改方块态）。服务端没有容器开 / 关的事件；
客户端的 ClientChestOpenEvent / ClientChestCloseEvent 对橱柜、篮子（netease:block_chest）都来（2026-12-09 实机：载荷 playerId、x、y、z、fullName、dimensionId）。
是橱柜（名单 ∪ 方块标签 farmersdelight:cabinets）就报开和坐标；关的时候报"关了"，不带坐标（一个玩家同一时间只开着一个界面，服务端记着他开着哪个；
官方文档说关的事件里参数可能是空的）。篮子 JE 没有开 / 关声，不报。
"""
from ..QuModLibs.Client import Listen, Call
from ..Shared.Data import Tags
from ..Shared.Data.Blocks import cabinetList
from ..Shared.Rules import ItemTags

_opened = {"cabinet": False}


@Listen("ClientChestOpenEvent")
def OnCabinetOpened(args):
    _opened["cabinet"] = ItemTags.blockListed(args.get("fullName"), cabinetList, Tags.CABINETS)
    if _opened["cabinet"]:
        Call("CabinetDoorReport", {"open": True, "pos": [int(args["x"]), int(args["y"]), int(args["z"])]})


@Listen("ClientChestCloseEvent")
def OnCabinetClosed(args):
    if _opened["cabinet"]:
        _opened["cabinet"] = False
        Call("CabinetDoorReport", {"open": False})
