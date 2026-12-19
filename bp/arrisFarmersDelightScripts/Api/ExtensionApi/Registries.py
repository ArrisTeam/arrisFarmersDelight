# -*- coding: utf-8 -*-
"""Registries - 门面上配方以外的登记口（刀、热源方块、炉灶方块、可堆肥的物品、合成剩余物、村民的食物、蜜蜂的花、画成平面图的方块物品）和标签的只读查询 ext.tags（双端，不碰引擎）

刀、热源优先用标签：把自己的刀登记进 common:knife、热源方块登记进 farmersdelight:heat_sources（docs/TAGS.md），
这几个登记口是给没法用标签的情况。登记就是往旧接口的那几张表里追加（knifeList、CanProvideHeatBlockList、StoveList、ComposterItemDict），
表同步照旧发给客户端；已经在表里的不重复加，照样返回 ok。只在服务端（客户端返回 server_only，不抛）；registerFlatDisplay 例外，画的是客户端，两端都能登。
热源带状态条件（registerHeatSource 的 states）时写的是状态条件表 HeatSourceStateDict，不进名单（见那个方法）。
炉灶登记点着的那个方块（进 StoveList）；给了熄灭版（unlit）农夫乐事替它点火 / 灭火、换方块带东西（StoveUnlitDict），coverCheck 照 JE 判盖住（StoveCoverList），
flame=False 火口自己画（StoveOwnFlameList），unlitTicks=False 熄着时不走一步（StoveStillList）。
返回 {"ok", "error", "id"}（"id" 是登记的名字；states 写错时另带 "message"）。
"""
from ...Shared.Data import Tags as Vocabulary
from ...Shared.Data.Cooking import (CanProvideHeatBlockList, HeatSourceStateDict, StoveCoverList, StoveList, StoveOwnFlameList,
                                    StoveStillList, StoveUnlitDict)
from ...Shared.Data.Cutting import knifeList
from ...Shared.Data.Farming import ComposterItemDict
from ...Shared.Data.FlatBlockItems import ShownAs
from ...Shared.Data.Mobs import (ANIMAL_FOOD, BEE, BEE_BLOCK_ROWS, BEE_FLOWER_LIKE, BEE_ITEM_ROWS, SHAREABLES, VILLAGER,
                                 VILLAGER_FOOD_LIKE)
from ...Shared.Data.Remainders import CRAFT
from ...Shared.Rules import BoardStation, GrillBlocks, HeatStates, ItemIds, ItemTags
from ...Shared.Rules.TableWire import INT_TYPES, isInt

try:
    _TEXT = (str, unicode)  # noqa: F821 - py2
except NameError:
    _TEXT = (str,)


def _withLike(entityType, component, field, template, name):
    """ANIMAL_FOOD 里这只生物那一行（component 的 field 列表）接上一条照 template 写的 name（{"like": template, "item": name}）：整行换成新的元组
    （Server/AnimalFood 认行换了就重算补丁）；已经有它的什么也不动。没有那一行就加一行。"""
    rows, entry = list(ANIMAL_FOOD.get(entityType) or ()), {"like": template, "item": name}
    for index, (rowComponent, rowField, entries) in enumerate(rows):
        if (rowComponent, rowField) == (component, field):
            if any((one.get("item") if isinstance(one, dict) else one) == name for one in entries):
                return
            rows[index] = (rowComponent, rowField, tuple(entries) + (entry,))
            break
    else:
        rows.append((component, field, (entry,)))
    ANIMAL_FOOD[entityType] = tuple(rows)


def _answer(ok, error, name):
    return {"ok": ok, "error": error, "id": name}


def _name(value):
    """"ns:name" 的物品 / 方块名（py2 的 unicode 换成 str）；写法不对是 None。末尾的空格原样留着（Shared/Rules/ItemIds：有的 ID 引擎里注册的
    就是末尾带空格的，农夫暇事的 "arris:tea_seeds "），开头、中间有空格的照旧不认。"""
    if isinstance(value, _TEXT) and not isinstance(value, str):
        value = value.encode("utf-8")
    if not ItemIds.wellFormed(value) or value.startswith("#"):
        return None
    return value


class Registries(object):
    """一端的配方以外的登记口（ext.registerKnife……）。"""

    def __init__(self, side):
        self._side = side

    def _append(self, name, container):
        if self._side != "server":
            return _answer(False, "server_only", name)
        found = _name(name)
        if found is None:
            return _answer(False, "invalid_name", name)
        if found not in container:
            container.append(found)
        return _answer(True, None, found)

    def registerKnife(self, itemName):
        """这件物品算刀（砧板上切东西、刀杀生物多掉东西、刀切蛋糕……）：追加进 knifeList（所有刀切配方的工具表就是它）。"""
        answer = self._append(itemName, knifeList)
        if answer["ok"]:
            BoardStation.invalidate()
        return answer

    def registerHeatSource(self, blockName, states=None):
        """这个方块给厨锅、煎锅加热。
        不给 states：不看方块状态（要看点燃状态的方块用标签 farmersdelight:heat_sources），追加进 CanProvideHeatBlockList（旧接口的名单）。
        给了 states（{状态名: 条件}，条件写一个值、一组值或 {"min": n, "max": n}，Shared/Rules/HeatStates）：只写进状态条件表
        HeatSourceStateDict（同一个方块再登记就换成新的条件），不进名单——名单是旧接口"不看状态的热源"，读它的下游会以为一直热；
        条件表里的方块满足条件就是热源，不用再进名单或标签，已经在名单、标签里的写了条件也按条件判（锅下面、手持煎锅身边都判）。
        客户端按服务端照条件算好的 aux 判（Server/HeatAux，下一次表同步时算好、一起发过去）。"""
        if states is None:
            return self._append(blockName, CanProvideHeatBlockList)
        if self._side != "server":
            return _answer(False, "server_only", blockName)
        found = _name(blockName)
        if found is None:
            return _answer(False, "invalid_name", blockName)
        conditions, problem = HeatStates.normalize(states)
        if conditions is None:
            answer = _answer(False, "invalid_states", found)
            answer["message"] = problem
            return answer
        HeatSourceStateDict[found] = conditions
        return _answer(True, None, found)

    def registerStove(self, blockName, unlit=None, coverCheck=False, flame=True, unlitTicks=True):
        """这个方块是点着的炉灶（会烤上面的东西、站上去烫脚、炉灶站点认它）：追加进 StoveList。方块要像农夫乐事的炉灶一样带方块实体（六个烤位存在里面）。
        unlit（熄着的那个方块，可以不给）：写进 StoveUnlitDict，农夫乐事替它点火 / 灭火（打火石、火焰弹点着熄着的，铲子、水桶熄灭点着的，Server/StoveFire），
        换方块时六个烤位、烤到哪、手放的进度和朝向原样带过去（Server/StoveSwap）；熄着的也收食物、开站点、拆了掉东西，只是不烤、不烫脚、不给热。
        写法不对是 invalid_name；和已有的炉灶对不上（同一个方块、熄灭版是点着的炉灶、已经是别的炉灶的熄灭版、这座炉灶已经有别的熄灭版）是 invalid_twin，
        带 message。coverCheck 为真：上面盖住了照农夫乐事自己的炉灶处理（放不上、烤架上的东西掉出来、站点不开，StoveCoverList）；JE 里只有农夫乐事
        自己的 StoveBlock 判，继承 AbstractStoveBlock 的下游炉灶不判，所以缺省不判；只能打开、不能关掉（再登记一次不带它不会把已经打开的关掉）。
        flame=False：农夫乐事不在它的火口放烟、火、噼啪声（火口自己画：末影乐事的末地石炉灶是 END_FLAME），灶上东西的烟照旧（StoveOwnFlameList）。
        unlitTicks=False：熄着时整个不走一步，照原样烤的那件进度停住、盖住了也不掉东西（StoveStillList；JE 里熄着时没有 ticker 的炉灶）。
        这两个也只能关、不能再开。"""
        if self._side != "server":
            return _answer(False, "server_only", blockName)
        found = _name(blockName)
        twin = _name(unlit) if unlit is not None else None
        if found is None or (unlit is not None and twin is None):
            return _answer(False, "invalid_name", blockName if found is None else found)
        problem = GrillBlocks.twinProblem(found, twin) if twin is not None else None
        if problem is not None:
            answer = _answer(False, "invalid_twin", found)
            answer["message"] = problem
            return answer
        if found not in StoveList:
            StoveList.append(found)
        if twin is not None:
            StoveUnlitDict[found] = twin
        for wanted, names in ((coverCheck, StoveCoverList), (not flame, StoveOwnFlameList), (not unlitTicks, StoveStillList)):
            if wanted and found not in names:
                names.append(found)
        return _answer(True, None, found)

    def registerRemainder(self, itemName, remainderName):
        """itemName 用掉以后剩下 remainderName（JE 的物品属性 getCraftingRemainingItem：紫颂酱剩碗、奶瓶剩玻璃瓶）：写进 Shared/Data/Remainders.CRAFT
        （同一件物品再登记换成新的）。厨锅用掉它时从锅边吐出这件容器、砧板摆盘还它、农夫乐事自己的无序工作台配方还它、沉浸式交互前置的
        工作台站点上任何无序配方用到它也还（Compat/Diegesis/TableHooksLink）、之后登记的厨锅配方成品是它时缺省要它当容器。客户端随表同步拿到。
        只在服务端（客户端 server_only）；两个名字写法不对是 invalid_name。"""
        if self._side != "server":
            return _answer(False, "server_only", itemName)
        found, left = _name(itemName), _name(remainderName)
        if found is None or left is None:
            return _answer(False, "invalid_name", itemName if found is None else found)
        CRAFT[found] = left
        return _answer(True, None, found)

    def registerVillagerFood(self, itemName):
        """村民把这件东西当吃的（JE 的 Villager.WANTED_ITEMS + FOOD_POINTS；JE 的附属包用 mmlib 的 VillagerUtils.addFoodToVillage）：照胡萝卜那一项的写法
        进村民的 minecraft:shareables（务农的、不务农的、农民上班的三处，数量照每一处的胡萝卜：会捡、多了分给别的村民），Server/AnimalFood 读现值合并后下发
        （新出现的、换了日程的村民）。繁殖意愿的食物点数、农民种什么在引擎里没有物品字段，管不到。只在服务端；写法不对是 invalid_name；再登记不重复加。"""
        if self._side != "server":
            return _answer(False, "server_only", itemName)
        found = _name(itemName)
        if found is None:
            return _answer(False, "invalid_name", itemName)
        _withLike(VILLAGER, SHAREABLES, "items", VILLAGER_FOOD_LIKE, found)
        return _answer(True, None, found)

    def registerBeeFlower(self, blockName, itemName=None):
        """蜜蜂把这种方块当花（JE 的方块 / 物品标签 minecraft:small_flowers、tall_flowers：蜜蜂找它采蜜、吃它的物品）：照虞美人那一项的写法进蜜蜂的
        四处——找花的 behavior.move_to_block 的 target_blocks 加 blockName，吸引（behavior.tempt）、繁殖（breedable）、喂小蜜蜂（ageable）加 itemName
        （不给就和方块同名；给 False 只登记方块——JE 里只在方块标签里、物品不在花的物品标签里的，比如玉米乐事的野生玉米：蜜蜂去采，物品不吸引、
        不能拿来繁殖），Server/AnimalFood 读现值合并后下发（新出现的、换了组件组的蜜蜂）。只在服务端；写法不对是 invalid_name；再登记不重复加。"""
        if self._side != "server":
            return _answer(False, "server_only", blockName)
        block = _name(blockName)
        item = block if itemName is None else (None if itemName is False else _name(itemName))
        if block is None or (item is None and itemName is not False):
            return _answer(False, "invalid_name", blockName if block is None else block)
        rows = ([(row, item) for row in BEE_ITEM_ROWS] if item is not None else []) + [(row, block) for row in BEE_BLOCK_ROWS]
        for (component, field), name in rows:
            _withLike(BEE, component, field, BEE_FLOWER_LIKE, name)
        return _answer(True, None, block)

    def registerCompostable(self, itemName, chance, aux=0):
        """这件物品能放进原版堆肥桶，chance 是让桶升一层的概率（百分数，大于 0、不超过 100）：写进 ComposterItemDict。"""
        if self._side != "server":
            return _answer(False, "server_only", itemName)
        found = _name(itemName)
        if found is None or not isInt(aux) or aux < 0:
            return _answer(False, "invalid_name", itemName)
        if isinstance(chance, bool) or not isinstance(chance, INT_TYPES + (float,)) or not 0 < chance <= 100:
            return _answer(False, "invalid_chance", found)
        ComposterItemDict[(found, aux)] = chance
        return _answer(True, None, found)

    def registerFlatDisplay(self, itemName, shownItemName=None):
        """这件方块物品在 JE 里是一张平面图（物品模型是 item/generated：菌落、野生作物……）：砧板上平躺着画，站点里拿在手上照平面物品画，不当方块立着。
        引擎把它自己画成立体模型或一张薄片的，给 shownItemName——一件只用来显示的平面物品，画成那一件；不给是引擎已经把它画成一张平面图的
        （网易方块模型写了 item_texture），画的还是它自己，扣掉引擎给方块物品抬高的那段。只换画出来的样子，存的、掉的、取回的都是它自己；比物品名，不看 aux。
        写进 Shared/Data/FlatBlockItems.ShownAs（同一件再登记换成新的）：两端都能登，只在服务端登的随表同步到客户端。名字写法不对是 invalid_name。"""
        found = _name(itemName)
        shown = found if shownItemName is None else _name(shownItemName)
        if found is None or shown is None:
            return _answer(False, "invalid_name", itemName if found is None else found)
        ShownAs[found] = shown
        return _answer(True, None, found)


class TagView(object):
    """ext.tags：标签查询的只读包装（Shared/Rules/ItemTags），外加词表里每个标签的名字常量（ext.tags.RAW_BEEF == "common:raw_beef"……）。
    引擎没准备好（远端客户端进世界之前）时按农夫乐事的静态词表答；generation() 变了说明答案可能变了。"""

    def __init__(self):
        for key, value in vars(Vocabulary).items():
            if key.isupper() and isinstance(value, str):
                setattr(self, key, value)

    def has(self, itemName, tag):
        return ItemTags.has(itemName, tag)

    def itemsOf(self, tag):
        return ItemTags.itemsOf(tag)

    def tagsOf(self, itemName, aux=0):
        return ItemTags.tagsOf(itemName, aux)

    def blockHas(self, blockName, tag):
        return ItemTags.blockHas(blockName, tag)

    def blocksOf(self, tag):
        return ItemTags.blocksOf(tag)

    def generation(self):
        return ItemTags.generation()

    def names(self):
        """词表里的物品标签名（农夫乐事登记的，加上没有成员、只在文档里的那几个），排好序。"""
        return sorted(set(Vocabulary.ITEM_TAGS) | set(Vocabulary.VANILLA_TAGS) | set(Vocabulary.WITHOUT_MEMBERS))
