# -*- coding: utf-8 -*-
"""ModServer - 服务端入口：导入各玩法模块（导入即登记），每个引擎事件只在这里挂一次监听（服务端）

处理函数在各玩法模块里用 EventRegistry.registerHandler 登记；这里只把事件转给注册表，
并给出按方块 / 物品 / 实体分派用的匹配键：_EVENTS 一行一个事件（事件名，匹配键从参数里怎么取），下面的循环给每一行挂一个监听。
加事件就加一行（tests/test_mod_server_events.py 把每个事件和它的匹配键钉着，那边也加一行）。

ServerItemUseOnEvent 是唯一靠执行顺序区分处理者的事件（同一次点击可能同时满足几个模块的条件，
由共用的交互冷却决定谁认领）。各处理函数的 priority 按旧版模块加载顺序给出：
    100 放下的煎锅 / 砧板 / 成熟作物取消物品使用（砧板不潜行时、煎锅把东西放进去了时：JE 的 use 吃掉这一下）、堆肥桶收能堆肥的东西（不潜行）    99 野生作物放置检查    98.5 煎锅物品（只有潜行才放，ItemToBlock 看不到它）
     98 物品放成方块（派）、拿绳子点绳子往下接、长 / 短榻榻米垫    60 拿刀雕南瓜、潜行拿刀切蛋糕
     50 种水稻 / 骨粉 / 蘑菇菌落        11 炉灶点火 / 灭火（用上了认领，不再往下走）    10 炉灶放食物
DamageEvent 同理：100 展示实体删除器、60 爬绳免摔、0 背刺魔咒加伤害 / 烂番茄打中玩家不击退（不认领，后面的照常）。
"""
from ..QuModLibs.Server import Listen
from .EventRegistry import dispatch

# 导入即登记（顺序不影响执行顺序，执行顺序只看 priority）
from .Helpers import Tags  # noqa: F401  标签的引擎口最先装上（Shared/Rules/ItemTags）：后面的模块导入时按标签建东西也问得到引擎
from . import LegacyApi  # noqa: F401
from . import ExtensionReady  # noqa: F401
from . import PlayerSession  # noqa: F401
from . import TableSync  # noqa: F401
from . import CraftReturns  # noqa: F401
from . import CookingPot  # noqa: F401
from . import CookingPotHost  # noqa: F401
from . import Skillet  # noqa: F401
from . import HeatConduct  # noqa: F401
from . import SkilletHold  # noqa: F401
from . import Stove  # noqa: F401
from . import StoveFire  # noqa: F401
from . import CuttingBoard  # noqa: F401
from . import ItemToBlock  # noqa: F401
from . import Crops  # noqa: F401
from . import ExtensionCrops  # noqa: F401  新联动接口 ext.crops 的种下 / 收获：导入时就交给门面（不等 LoadServerAddonScriptsAfter）
from . import BoneMeal  # noqa: F401
from . import RichSoil  # noqa: F401
from . import WildCrops  # noqa: F401
from . import MinedBlocks  # noqa: F401
from . import FortuneDrops  # noqa: F401
from . import FoodBlocks  # noqa: F401
from . import Storage  # noqa: F401
from . import CabinetStates  # noqa: F401
from . import CabinetDoors  # noqa: F401
from . import RopeAndNet  # noqa: F401
from . import TatamiMats  # noqa: F401
from . import TatamiPairs  # noqa: F401
from . import RopeFences  # noqa: F401
from . import FoodEffects  # noqa: F401
from . import Livestock, AnimalFood  # noqa: F401
from . import Tools  # noqa: F401
from . import Backstabbing  # noqa: F401
from . import KnifeSlicing  # noqa: F401
from . import PumpkinCarving  # noqa: F401
from . import ChestLoot  # noqa: F401
from . import DisplayGuard  # noqa: F401
from . import Pistons  # noqa: F401
from . import MovedBlocks  # noqa: F401
from . import DeviceApi  # noqa: F401  新联动接口 ext.devices 的服务端：导入时就把实现交进门面（不等 LoadServerAddonScriptsAfter）


def _itemName(args):
    itemDict = args.get("itemDict") or {}
    return itemDict.get("newItemName")


# 方块名在参数里的键：有的事件给 blockName，有的给 fullName（逐个见下表）
BLOCK, FULL_NAME = "blockName", "fullName"

# (事件名, 匹配键)：匹配键写参数里的键名（取 args.get(键名)），写函数是从参数算，None 是没有匹配键（处理函数自己看参数）
_EVENTS = (
    # ---- 方块：匹配键是方块名 ----
    ("ServerBlockUseEvent", BLOCK),
    ("ServerItemUseOnEvent", BLOCK),
    ("ItemUseOnAfterServerEvent", BLOCK),
    ("BlockNeighborChangedServerEvent", BLOCK),
    ("BlockRandomTickServerEvent", FULL_NAME),
    ("ServerBlockEntityTickEvent", BLOCK),
    ("ServerPlaceBlockEntityEvent", BLOCK),
    ("BlockRemoveServerEvent", FULL_NAME),
    ("DestroyBlockEvent", FULL_NAME),
    ("ServerEntityTryPlaceBlockEvent", FULL_NAME),
    ("EntityPlaceBlockAfterServerEvent", FULL_NAME),
    ("ServerPlayerTryDestroyBlockEvent", FULL_NAME),
    ("OnEntityInsideBlockServerEvent", BLOCK),
    ("OnBeforeFallOnBlockServerEvent", BLOCK),
    ("OnStandOnBlockServerEvent", BLOCK),
    ("MobGriefingBlockServerEvent", BLOCK),
    ("PistonActionServerEvent", None),                       # 活塞推 / 拉之前（读回 cancel 可取消）；要挪的方块在 blockList 里，没有匹配键
    ("FarmBlockToDirtBlockServerEvent", None),               # 原版耕地退成泥土之后（setBlockType：0 玩家踩坏，1 自然干掉和生物踩坏）；只有坐标，没有匹配键
    # ---- 物品：匹配键是物品名 ----
    ("ItemUseAfterServerEvent", _itemName),
    ("PlayerEatFoodServerEvent", _itemName),
    ("ItemDurabilityChangedServerEvent", _itemName),
    ("CraftItemOutputChangeServerEvent", _itemName),
    # ---- 实体 / 玩家 ----
    ("AddEntityServerEvent", "engineTypeStr"),
    ("EntityDefinitionsEventServerEvent", "eventName"),      # 实体定义里的事件执行了（出生、长大、驯服……）：匹配键是事件名
    ("EntityDieLoottableServerEvent", None),
    ("OnContainerFillLoottableServerEvent", None),           # 战利品箱第一次被打开、按战利品表生成物品时；匹配键由处理函数从 args["loottable"] 里取
    ("PlayerAttackEntityEvent", None),
    ("ProjectileDoHitEffectEvent", None),                    # 抛射物砸中东西；处理函数自己看 args["id"] 是什么抛射物
    ("PlayerDoInteractServerEvent", None),                   # 玩家真点了生物、它的 minecraft:interact 有一条对上了以后（不能取消）；处理函数自己读手里的东西
    ("DamageEvent", None),
    ("HealthChangeBeforeServerEvent", None),
    ("WillTeleportToServerEvent", None),
    ("WillAddEffectServerEvent", None),
    ("AddEffectServerEvent", None),
    ("PlayerHungerChangeServerEvent", None),
    ("PlayerDieEvent", None),
    ("ClientLoadAddonsFinishServerEvent", None),
    ("DelServerPlayerEvent", None),
    ("EntityRemoveEvent", None),                             # 实体被删掉（死亡、清除、玩家下线；随区块卸载的不来）：参数只有 id
)


def _forward(event, key):
    """event 的监听：引擎给的参数字典原样交给注册表（处理函数写进去的 cancel / ret 引擎读得到），连同匹配键。"""
    if key is None:
        def forward(args):
            dispatch(event, args)
    elif callable(key):
        def forward(args):
            dispatch(event, args, key(args))
    else:
        def forward(args):
            dispatch(event, args, args.get(key))
    forward.__name__ = "_on" + event        # QuModLibs 的 Listen 按"模块.函数名"去重：重名的只挂第一个
    return forward


for _event, _key in _EVENTS:
    Listen(_event)(_forward(_event, _key))


@Listen("LoadServerAddonScriptsAfter")            # 全部 Addon 脚本加载完：新联动接口的服务端 ready 事件（ExtensionReady）；引擎可能不给参数
def _onLoadServerAddonScriptsAfter(args=None):
    dispatch("LoadServerAddonScriptsAfter", args or {})
