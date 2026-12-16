# -*- coding: utf-8 -*-
"""Facade - 新联动接口的门面 ext：ready 事件把它交给别的模组（双端，不碰引擎）

每端一个，由 getExtensionApi(side) 建、缓存（单机时两端在同一个进程里，各拿各的）；别的模组从 ready 事件的载荷里拿（Events、Ready），不要自己构造。
标识（apiVersion 1 起就有）：
    ext.side                 "server" 或 "client"
    ext.apiVersion           公共接口的版本（Events.EXTENSION_API_VERSION），只有破坏性变更才加一
    ext.hostVersion          农夫乐事的版本号 (主, 次, 修订)，和 manifest 一样（Version.HOST_VERSION），每次发版都变
    ext.capabilities         这一端的全部能力名（frozenset）
    ext.hasCapability(name)  这一端有没有这项能力
以后门面上加的接口各自登记能力名（Events 的两张表），别的模组先 hasCapability 再调。
接口：
    ext.recipes              配方：厨锅、砧板、营火烹饪的登记 / 查询 / 删除（Recipes.py）
    ext.registerKnife(物品名) / registerHeatSource(方块名, states=None) / registerStove(方块名) / registerCompostable(物品名, 概率, aux=0)
                             配方以外的登记口（Registries.py；刀、热源优先用标签；热源可以带状态条件 states）
    ext.tags                 标签的只读查询和词表的名字（Registries.TagView）
    ext.devices              设备：厨锅 / 砧板 / 煎锅 / 炉灶的状态（blocks / view）、某一格下面热不热（isHeated）和替非玩家执行者放料、
                             取东西、切菜（insert / extract / operate），只在服务端（Devices.py；客户端答 server_only）
    ext.crops                作物：熟没熟、种子怎么种、照玩家的规矩种下和收获，下游能登记自己的作物（Crops.py；只在服务端，
                             能力 crop_farming、crop_handlers）
"""
from . import Events
from .Crops import Crops
from .Devices import Devices
from .Recipes import Recipes
from .Registries import Registries, TagView
from .Version import HOST_VERSION

try:
    _STRING_TYPES = (basestring,)  # noqa: F821 - py2
except NameError:
    _STRING_TYPES = (str,)


class ExtensionApiFacade(object):
    """一端的门面。"""

    def __init__(self, side):
        if side not in Events.SIDES:
            raise ValueError("side 只能是 'server' 或 'client'，收到 %r" % (side,))
        self._side = side
        self._recipes = Recipes(side)
        self._registries = Registries(side)
        self._tags = TagView()
        self._devices = Devices(side)
        self._crops = Crops(side)

    @property
    def side(self):
        return self._side

    @property
    def apiVersion(self):
        return Events.EXTENSION_API_VERSION

    @property
    def hostVersion(self):
        return HOST_VERSION

    @property
    def capabilities(self):
        return Events.SERVER_CAPABILITIES if self._side == "server" else Events.CLIENT_CAPABILITIES

    @property
    def recipes(self):
        return self._recipes

    @property
    def tags(self):
        return self._tags

    @property
    def devices(self):
        return self._devices

    @property
    def crops(self):
        return self._crops

    def registerKnife(self, itemName):
        return self._registries.registerKnife(itemName)

    def registerHeatSource(self, blockName, states=None):
        return self._registries.registerHeatSource(blockName, states)

    def registerStove(self, blockName):
        return self._registries.registerStove(blockName)

    def registerCompostable(self, itemName, chance, aux=0):
        return self._registries.registerCompostable(itemName, chance, aux)

    def hasCapability(self, name):
        """这一端有没有这项能力。名字不是字符串（None、列表……）就是没有，不抛。"""
        return isinstance(name, _STRING_TYPES) and name in self.capabilities

    def __repr__(self):
        return "<arrisFarmersDelight ExtensionApi %s api=%d host=%s>" % (
            self._side, self.apiVersion, ".".join(str(part) for part in self.hostVersion))


_facades = {}


def getExtensionApi(side):
    """这一端的门面，同一端总是同一个对象；side 不是 "server" / "client" 抛 ValueError。"""
    if side not in Events.SIDES:
        raise ValueError("side 只能是 'server' 或 'client'，收到 %r" % (side,))
    facade = _facades.get(side)
    if facade is None:
        facade = _facades[side] = ExtensionApiFacade(side)
    return facade
