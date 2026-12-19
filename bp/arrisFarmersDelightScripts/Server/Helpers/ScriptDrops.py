# -*- coding: utf-8 -*-
"""ScriptDrops - 战利品表是空的、东西由脚本在方块没了的时候掉的方块（厨锅、煎锅）：精准采集时别让引擎再掉一份（服务端）

精准采集不查战利品表，空表拦不住：引擎照样掉方块自己一个，和脚本掉的那一份加起来，一口锅挖出两口（2026-12-19 第十九轮实机）。要留的是脚本那一份（带着锅里的菜、
耐久和魔咒、改过的名字），引擎那一份在 DestroyBlockEvent 里拿走。引擎的先后：ServerPlayerTryDestroyBlockEvent -> 方块没了、BlockRemoveServerEvent（脚本掉）
-> 引擎掉 -> DestroyBlockEvent。三处各调一下：
    _drops = ScriptDrops("厨锅")
    _drops.aim(args)                                # 动手挖：手里还是那件工具（最后一下把它挖坏了的话，挖掉以后手上是空的）
    _drops.made(dimensionId, blockPos, entityId)    # 脚本把那一份掉出来了
    _drops.settle(args)                             # 挖掉了：拿走引擎那一份
脚本那一份没掉出来（造不出来、创造模式不掉）就不动引擎的：宁可留着空的那一份，不让东西凭空没了。
爆炸、活塞、水冲、命令拆的不来 DestroyBlockEvent，引擎照空表掉、本来就没有第二份：原来怎么样还怎么样。
"""
from .Engine import compFactory, levelId
from .MinedDrops import ReplaceDrops, SilkTouch


def _key(args):
    return args["dimensionId"], args["x"], args["y"], args["z"]


def _item(entityId):
    return compFactory.CreateItem(levelId).GetDroppedItem(entityId, True) or {}


def _carries(entityId, blockName, playerId):
    """这一个是带着东西的同名物品（锅的格子里放着的一口带菜的锅、改过名的锅）：引擎照方块掉的是光的，不是它。"""
    item = _item(entityId)
    return item.get("newItemName") == blockName and bool(item.get("extraId") or compFactory.CreateItem(playerId).GetCustomName(item))


class ScriptDrops(object):
    LIMIT = 16                      # 不是玩家挖掉的不来 DestroyBlockEvent，记着的没人取走：攒够这么多清一次

    def __init__(self, what):
        self.what, self._silk, self._made = what, {}, {}

    def aim(self, args):
        """ServerPlayerTryDestroyBlockEvent：记下这个玩家是不是拿着精准采集在挖这一格。"""
        playerId = args.get("playerId")
        self._silk.pop(playerId, None)
        if SilkTouch(playerId, args["dimensionId"]):
            self._silk[playerId] = _key(args)

    def made(self, dimensionId, blockPos, entityId):
        """脚本替 blockPos 掉出来的那一份是 entityId。"""
        if len(self._made) >= self.LIMIT:
            self._made.clear()
        self._made[(dimensionId,) + tuple(blockPos)] = (entityId, _item(entityId).get("count") or 0) if entityId else None

    def settle(self, args):
        """DestroyBlockEvent：精准采集挖的、脚本那一份掉出来了，就把引擎那一份拿走。"""
        playerId, key = args.get("playerId"), _key(args)
        made, silk = self._made.pop(key, None), self._silk.pop(playerId, None) == key
        if not made or not (silk or SilkTouch(playerId, args["dimensionId"])):
            return
        mine, count = made
        merged = (_item(mine).get("count") or 0) > count        # 引擎那一份并进了脚本那一叠（实机当场不并，并了也对）：从它里面拿走一个
        others = [entityId for entityId in args.get("dropEntityIds") or ()
                  if (merged or entityId != mine) and not _carries(entityId, args["fullName"], playerId)]
        ReplaceDrops(dict(args, dropEntityIds=others), [], self.what)
