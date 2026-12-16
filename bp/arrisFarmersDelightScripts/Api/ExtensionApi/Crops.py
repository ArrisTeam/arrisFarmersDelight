# -*- coding: utf-8 -*-
"""Crops - 门面上的作物接口 ext.crops：作物熟没熟、种子怎么种、照玩家的规矩种下和收获；下游模组能登记自己的作物（双端，不碰引擎）

给替玩家种地的模组用（车万女仆的种田模式……；docs/EXTENSION-API.md「作物：ext.crops」）：
    matureState(方块名)                                  熟了、该收的作物：{"state": None 或状态名, "value": None 或最小值}，几个成熟状态的
                                                         另带 "anyOf"（CropMaturity）；别的是 None
    seedPlanting(种子名)                                 {"crop": 种成的方块, "soils": [能种的土壤方块名], "medium": "air" 或 "water"}；没人种的是 None
    plant(种子名, 作物那一格, 维度, simulate=False)       照玩家种的规矩种下，不扣种子；种下了（simulate：种得下）是 True
    harvest(作物那一格, 维度, actorId=None, replant=True)  照玩家收的规矩收，掉落物掉在世界里；收了是 True
    registerHandler(处理者)                               下游登记自己的作物（能力 crop_handlers）：{"ok", "error"}
四个方法是一条分发：处理者是带上面同样四个方法（签名、返回值、语义都一样，不认识的答 None / False）的对象。农夫乐事自己的作物是第一个处理者
（服务端模块 Server/ExtensionCrops 被 ModServer 导入时交进来：provide(own=…, nameAt=…, statesAt=…)，不等 LoadServerAddonScriptsAfter），
下游登记的按登记先后排在后面。matureState / seedPlanting 按这个顺序问、第一个不是 None 的算数；plant 交给第一个认这颗种子的
（它的 seedPlanting 不是 None）、harvest 交给第一个认那一格方块的（它的 matureState 不是 None），由它说成没成，不再往后问。
matureState 写了状态名的（{"state": 状态名, "value": 最小值}），harvest 交给它之前现读那一格的方块状态（交进来的 statesAt）核对 ≥ 最小值
（带 "anyOf" 的任一条够了就行，CropMaturity.reached）：读不到、没有这个状态、状态值不是数都当没熟，不调它。plant / harvest 只认处理者答的 True。
沃土催熟（boost，Server/BoneMeal、RichSoil 调）问下游处理者可选的第五个方法 boneMeal(方块名, 那一格, 维度)：没有这个方法的照旧，登记不要求它。
处理者抛了异常、答案写法不对（matureState 缺键、{}；plant / harvest 答的不是 True / False / None）：接住、只打一次、当它不认识 / 没成。
只在服务端（能力 crop_farming）：客户端一律 None / False、登记答 server_only，不抛；农夫乐事那一半交进来之前四个方法也答 None / False。
参数写法不对（名字不是 "ns:name"、坐标不是三个数、维度不是整数）同样。
"""
import math
import traceback

from . import CropMaturity
from ...Shared.Rules.RecipeJson import text
from ...Shared.Rules.TableWire import TEXT, isInt

METHODS = ("matureState", "seedPlanting", "plant", "harvest")
BOOST = "boneMeal"             # 处理者可选的方法：沃土催熟（JE RichSoilBlock.boostPlant 对 BonemealableBlock 的 performBonemeal）
MEDIA = ("air", "water")
SERVICES = ("own", "nameAt", "statesAt")
# 服务端入口交进来的：{"own": 农夫乐事自己的处理者, "nameAt": nameAt(坐标, 维度) -> 方块名, "statesAt": statesAt(坐标, 维度) -> 方块状态字典}
_services = {}
_handlers = []                 # registerHandler 登记的下游处理者（按登记的先后，同一个对象不重复）
_reported = set()              # 出过错的 (处理者, 方法, 哪种错)：同一个只打一次


def provide(**services):
    """服务端模块（Server/ExtensionCrops.py）被导入时交进来：own=农夫乐事自己的处理者、nameAt=读方块名的函数、statesAt=读方块状态的函数。"""
    _services.update(services)


def _answer(ok, error):
    return {"ok": ok, "error": error}


def _name(value):
    """"ns:name" 的方块 / 物品名（py2 的 unicode 换成 str）；写法不对是 None。末尾的空格放行、原样保留（不 strip）：有的 ID 引擎里注册的就是
    末尾带空格的（农夫暇事的茶籽 "arris:tea_seeds "，老存档里也是这个），去掉了就对不上；开头、中间有空格的照旧不认。"""
    value = text(value)
    if not isinstance(value, str):
        return None
    core = value.rstrip(" ")
    if core.count(":") != 1 or " " in core or not all(core.split(":")):
        return None
    return value


def _pos(value):
    """三个数的坐标 → 整数元组（小数往下取整，同方块坐标）；写法不对是 None。"""
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        return None
    cells = []
    for part in value:
        if isInt(part):
            cells.append(int(part))
        elif isinstance(part, float) and not (math.isnan(part) or math.isinf(part)):
            cells.append(int(math.floor(part)))
        else:
            return None
    return tuple(cells)


def _report(owner, method, kind, message, outcome="当它不认识"):
    """同一个处理者的同一个方法、同一种错只打一次（kind 是 "raised" 时带调用栈）；outcome 写这一次门面怎么办。"""
    key = (id(owner), method, kind)
    if key in _reported:
        return
    _reported.add(key)
    print("[arrisFarmersDelight] 新联动接口：ext.crops 里 %r 的 %s %s（%s，之后再这样不再打印）" % (owner, method, message, outcome))
    if kind == "raised":
        traceback.print_exc()


def _ask(handler, method, *args):
    """调一个处理者的方法；抛了异常接住、只打一次调用栈，当它不认识 / 没成（None）：下游的错不连累农夫乐事和调用的模组。"""
    try:
        return getattr(handler, method)(*args)
    except Exception:  # noqa: BLE001 - 处理者（多半是别的模组的）出错不能拖垮分发
        _report(handler, method, "raised", "出错", "当没成" if method in ("plant", "harvest") else "当它不认识")
        return None


def _blockAt(pos, dimensionId):
    """那一格的方块名（农夫乐事交进来的 nameAt 读）；读出错打一次调用栈、当读不到（None）。"""
    reader = _services["nameAt"]
    try:
        return _name(reader(pos, dimensionId))
    except Exception:  # noqa: BLE001 - 读世界出错：这一次当作没有作物
        _report(reader, "nameAt", "raised", "出错", "当读不到")
        return None


def _mature(handler, answer):
    """matureState 的答案规整成新字典（CropMaturity.normalized：{"state", "value"}，报了几个成熟状态的另带 "anyOf"）。
    不认识（None）是 None；写法不对（{}、缺键、状态名不是字符串、最小值不是数、anyOf 写错）打一次、当它不认识——{} 不能当"无条件熟了"抢走后面的处理者。"""
    if answer is None:
        return None
    found = CropMaturity.normalized(answer)
    if found is None:
        _report(handler, "matureState", "bad", "答的不是 {\"state\", \"value\"}（几个成熟状态另带 \"anyOf\"）：%r" % (answer,))
    return found


def _ripe(mature, pos, dimensionId):
    """harvest 交出去之前按 matureState 的答案核对那一格：熟不熟看方块名的（state 是 None）认了就是熟；写了状态名的现读方块状态
    （交进来的 statesAt），状态值 ≥ 最小值（带 anyOf 的任一条）才算熟（CropMaturity.reached）。读不到、读出错（打一次调用栈）、
    没有这个状态、状态值不是数（布尔按 0 / 1）都当没熟。"""
    if mature["state"] is None:
        return True
    reader = _services["statesAt"]
    try:
        states = reader(pos, dimensionId)
    except Exception:  # noqa: BLE001 - 读世界出错：这一次当作没熟
        _report(reader, "statesAt", "raised", "出错", "当没熟")
        return False
    return CropMaturity.reached(mature, states)


def boost(blockName, pos, dimensionId):
    """沃土 / 沃土耕地催熟那一格的下游作物、树苗（Server/BoneMeal.BoostPlant、RichSoil 下面倒挂的那一支调；JE RichSoilBlock.boostPlant 对
    BonemealableBlock 的 isValidBonemealTarget + performBonemeal）：按登记先后问带 boneMeal 方法的下游处理者（可选的方法，没有的跳过）——
    答 True（催熟了）或 False（认这个方块、这一下没长：熟透了这类）就到此为止，None（不认识）问下一个；别的写法打一次、当它不认识；
    抛了异常接住、只打一次、当它不认识。返回催熟了没有（只有 True 算）。概率、湿度、不受影响的植物由调用方先判，农夫乐事自己的植物不走这里。"""
    name, at = _name(blockName), _pos(pos)
    if name is None or at is None or not isInt(dimensionId):
        return False
    for handler in list(_handlers):
        if not callable(getattr(handler, BOOST, None)):
            continue
        answer = _ask(handler, BOOST, name, at, dimensionId)
        if answer is True or answer is False:
            return answer
        if answer is not None:
            _report(handler, BOOST, "bad", "答的不是 True / False / None：%r" % (answer,))
    return False


def _done(handler, method, answer):
    """plant / harvest 的答案：只有 True 算成了。False、None（不认识；抛了异常的已经打过）是没成；别的写法（字符串 "false"、1……）
    打一次、当没成——bool("false") 是真，不能拿它当成了（调用方会按种下了扣种子、按收了记活）。"""
    if answer is True:
        return True
    if answer is not False and answer is not None:
        _report(handler, method, "bad", "答的不是 True / False：%r" % (answer,), "当没成")
    return False


def _planting(handler, answer):
    """seedPlanting 的答案规整成新字典 {"crop", "soils": [...], "medium"}。不认识、写法不对是 None。"""
    if answer is None:
        return None
    if isinstance(answer, dict):
        crop, soils, medium = _name(answer.get("crop")), answer.get("soils"), text(answer.get("medium"))
        if isinstance(soils, (set, frozenset)):
            soils = sorted(soils)
        names = [_name(soil) for soil in soils] if isinstance(soils, (list, tuple)) else []
        if crop is not None and medium in MEDIA and names and None not in names:
            return {"crop": crop, "soils": names, "medium": medium}
    _report(handler, "seedPlanting", "bad", "答的不是 {\"crop\", \"soils\", \"medium\"}：%r" % (answer,))
    return None


class Crops(object):
    """一端的 ext.crops。"""

    def __init__(self, side):
        self._side = side

    def _live(self):
        """在服务端、农夫乐事那一半已经交进来了。"""
        return self._side == "server" and all(key in _services for key in SERVICES)

    @staticmethod
    def _chain():
        """问的顺序：农夫乐事自己的处理者，再是下游按登记先后的。"""
        return [_services["own"]] + list(_handlers)

    def _owner(self, method, normalize, name):
        """第一个对 name 给出（写法对的）答案的处理者和它的答案；都不认识是 (None, None)。"""
        for handler in self._chain():
            found = normalize(handler, _ask(handler, method, name))
            if found is not None:
                return handler, found
        return None, None

    def matureState(self, blockName):
        """熟了、该收的作物：{"state": None, "value": None}——熟不熟写在方块名里（农夫乐事的作物都是：每一阶是一个方块）；下游的作物要看
        方块状态时 state 写状态名、value 写最小值（状态 ≥ value 算熟；harvest 交出去之前门面现读核对）；一种方块有几个成熟状态的
        另带 "anyOf": [{"state", "value"}, ...]（任一条够了就算熟，"state" / "value" 是其中一条）。没熟、没人收、写法不对是 None。
        每次给一个新字典。"""
        name = _name(blockName) if self._live() else None
        return self._owner("matureState", _mature, name)[1] if name is not None else None

    def seedPlanting(self, seedName):
        """这颗种子怎么种：{"crop": 缺省种成的方块, "soils": [能种的土壤方块名], "medium": "air" 或 "water"}（稻米种在水里）；
        农夫乐事答原版种子时只答沃土耕地上的种法（原版耕地上的原版作物不归它）；没人种的是 None。每次给新的字典、列表。"""
        name = _name(seedName) if self._live() else None
        return self._owner("seedPlanting", _planting, name)[1] if name is not None else None

    def plant(self, seedName, blockPos, dimensionId, simulate=False):
        """在 blockPos（作物那一格）照玩家种的规矩种下：交给第一个认这颗种子的处理者，由它判土壤、介质、亮度、种成什么。
        不扣种子、不发成就，扣种子是调用方的事。simulate 为真时只看种不种得下、不动世界。"""
        name, pos = _name(seedName), _pos(blockPos)
        if not self._live() or name is None or pos is None or not isInt(dimensionId):
            return False
        handler = self._owner("seedPlanting", _planting, name)[0]
        return handler is not None and _done(handler, "plant", _ask(handler, "plant", name, pos, dimensionId, bool(simulate)))

    def harvest(self, blockPos, dimensionId, actorId=None, replant=True):
        """收 blockPos 那一株熟作物：交给第一个认那一格方块的处理者（它的 matureState 不是 None；写了状态名的还要现读状态 ≥ 最小值），
        照玩家收的规矩收。农夫乐事自己的：番茄照右键摘、稻穗照打掉上半（下半回到成熟的稻苗）、卷心菜 / 洋葱 / 沃土上的原版作物照打掉的掉落，
        replant 为真时原地种回第 0 阶；actorId（谁收的，可以不给）主手拿着刀时照玩家拿刀收。没熟、没人认的返回 False、什么都不动。
        不查领地，不发成就。"""
        pos = _pos(blockPos)
        if not self._live() or pos is None or not isInt(dimensionId):
            return False
        name = _blockAt(pos, dimensionId)
        handler, mature = self._owner("matureState", _mature, name) if name is not None else (None, None)
        if handler is None or not _ripe(mature, pos, dimensionId):
            return False
        actor = text(actorId) if isinstance(actorId, TEXT) else None
        return _done(handler, "harvest", _ask(handler, "harvest", pos, dimensionId, actor, bool(replant)))

    def registerHandler(self, handler):
        """登记下游的处理者（能力 crop_handlers）：带 matureState / seedPlanting / plant / harvest 四个方法的对象，排在农夫乐事自己的和先登记的
        后面；同一个对象再登记不重复加，照样 ok。可选的第五个方法 boneMeal 给沃土催熟用（boost），有没有都收。
        返回 {"ok", "error"}：缺方法 invalid_handler，客户端 server_only。"""
        if self._side != "server":
            return _answer(False, "server_only")
        if not all(callable(getattr(handler, method, None)) for method in METHODS):
            return _answer(False, "invalid_handler")
        if handler is not _services.get("own") and not any(handler is known for known in _handlers):
            _handlers.append(handler)
        return _answer(True, None)
