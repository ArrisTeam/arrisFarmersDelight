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
    ext.registerKnife(物品名) / registerHeatSource(方块名, states=None) / registerCompostable(物品名, 概率, aux=0)
    ext.registerVillagerFood(物品名)
                             村民把它当吃的（照胡萝卜进村民的 shareables，能力 villager_food）
    ext.registerBeeFlower(方块名, 物品名=None)
                             蜜蜂把它当花（照虞美人进蜜蜂找花、吸引、繁殖、喂小蜜蜂的四处，能力 bee_flowers；物品名给 False 只进找花的那一处）
    ext.registerFlatDisplay(物品名, 显示用的物品名=None)
                             JE 里是一张平面图的方块物品：砧板上平躺、拿在手上照平面物品画（两端，能力 flat_displays）
    ext.registerStove(方块名, unlit=None, coverCheck=False, flame=True, unlitTicks=True)
                             炉灶（Registries.py）：熄灭版、盖住判定、火口自己画、熄着时走不走一步（能力 stove_twins）
                             配方以外的登记口（Registries.py；刀、热源优先用标签；热源可以带状态条件 states）
    ext.isKnife(物品)        这件东西算不算刀（两端，能力 knife_query）：和砧板、刀切蛋糕、刀收稻草……问的同一条规则（Shared/Rules/Knives.isKnife）
    ext.knifeDrops(生物, burning=False, looting=0)
                             这种生物被刀打死多掉什么（服务端，能力 knife_drops）：照农夫乐事自己的表掷一次（Shared/Rules/MobLoot.knifeDrops）
    ext.registerRemainder(物品名, 剩下的) / remainderOf(物品, pot=False)
                             合成剩余物（Shared/Data/Remainders）：登记只在服务端（能力 remainders），查两端都能（能力 remainder_queries）
    ext.tags                 标签的只读查询和词表的名字（Registries.TagView）
    ext.devices              设备：厨锅 / 砧板 / 煎锅 / 炉灶的状态（blocks / view）、某一格下面热不热（isHeated）和替非玩家执行者放料、
                             取东西、切菜（insert / extract / operate），把一座炉灶换成另一座（replaceStove），只在服务端（Devices.py；客户端答 server_only）
    ext.crops                作物：熟没熟、种子怎么种、照玩家的规矩种下和收获，下游能登记自己的作物，下游的土催熟农夫乐事自己的植物（boost）
                             （Crops.py；只在服务端，能力 crop_farming、crop_handlers、crop_boost）
"""
from . import Events
from .Crops import Crops
from .Devices import Devices
from .Recipes import Recipes, asTool
from .Registries import Registries, TagView
from .Version import HOST_VERSION
from ...Shared.Data import Remainders
from ...Shared.Rules import Knives, MobLoot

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

    def registerStove(self, blockName, unlit=None, coverCheck=False, flame=True, unlitTicks=True):
        return self._registries.registerStove(blockName, unlit, coverCheck, flame, unlitTicks)

    def registerCompostable(self, itemName, chance, aux=0):
        return self._registries.registerCompostable(itemName, chance, aux)

    def registerVillagerFood(self, itemName):
        return self._registries.registerVillagerFood(itemName)

    def registerBeeFlower(self, blockName, itemName=None):
        return self._registries.registerBeeFlower(blockName, itemName)

    def registerRemainder(self, itemName, remainderName):
        return self._registries.registerRemainder(itemName, remainderName)

    def registerFlatDisplay(self, itemName, shownItemName=None):
        return self._registries.registerFlatDisplay(itemName, shownItemName)

    def remainderOf(self, item, pot=False):
        """这件东西（物品字典、(物品名, aux) 或物品名）用掉以后剩下什么（物品名）：工作台、砧板摆盘按的那张（Remainders.craftRemainderOf）；
        pot 为真时按厨锅的（再加 JE 厨锅另认的鱼桶、原版的汤、药水……，Remainders.potRemainderOf）。没有、不是一件物品是 None，不抛。
        比物品名，不看 aux（药水的种类在 aux 里，都剩玻璃瓶）。两端都能问（客户端的表是表同步过来的）。"""
        held = asTool(item)
        if held is None:
            return None
        return Remainders.potRemainderOf(held[0]) if pot else Remainders.craftRemainderOf(held[0])

    def isKnife(self, item):
        """这件东西（物品字典、(物品名, aux) 或物品名）算不算刀：knifeList（registerKnife 登记的也在里面）、带 arris:knife / common:knife 标签的
        （Shared/Rules/Knives.isKnife，砧板的刀切配方、刀切蛋糕、刀收稻草、炉灶站点开不开问的都是它；toolFits 对刀切配方认的刀也是它）。
        物品字典照 ext.devices 的 item 查（count 0、aux 不是整数……都不算一件物品）；不是一件物品是 False，不抛。两端都能问（客户端的刀表是表同步过来的）。"""
        held = asTool(item)
        return held is not None and bool(Knives.isKnife(held[0]))

    def knifeDrops(self, entityName, burning=False, looting=0):
        """这种生物（"minecraft:cow"）被刀打死多掉什么：[(物品名, 个数)]，照农夫乐事自己用的那张表、那套概率掷一次（Shared/Rules/MobLoot.knifeDrops），
        不碰世界、不看是谁拿什么打的。burning：死的时候着着火（火腿换成烟熏火腿）；looting：抢夺等级。没有的生物、参数不对、客户端都是 []，不抛。
        幼年的动物不掉（JE 不掷战利品表），问之前自己判。"""
        if self._side != "server" or not isinstance(entityName, _STRING_TYPES) or isinstance(looting, bool) or not isinstance(looting, int):
            return []
        return [tuple(drop) for drop in MobLoot.knifeDrops(str(entityName), bool(burning), max(0, looting))]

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
