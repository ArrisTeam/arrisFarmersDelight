# -*- coding: utf-8 -*-
"""CropBoost - 农夫乐事的沃土催熟下游的作物、树苗：问 ext.crops 处理者可选的第五个方法 boneMeal（双端，不碰引擎）

JE 的沃土对任何 BonemealableBlock 都 performBonemeal（RichSoilBlock.boostPlant），基岩版各模组的作物是各自的脚本，农夫乐事没法替它们长：
Server/BoneMeal.BoostPlant、Server/RichSoil._boostHanging 碰到农夫乐事的骨粉不认的方块就问这里（能力 rich_soil_boost，docs/EXTENSION-API.md §12.2）。
处理者是 Crops.py 那一条分发登记的（同一张处理者表），参数规整、调用、出错只打一次也用那里的。
反过来"下游的土催熟农夫乐事自己的植物"是门面上的 ext.crops.boost（Crops.Crops.boost，能力 crop_boost），不在这里。
"""
from . import Crops as Dispatch
from ...Shared.Rules.TableWire import isInt

METHOD = "boneMeal"            # 处理者可选的方法：沃土催熟（JE RichSoilBlock.boostPlant 对 BonemealableBlock 的 performBonemeal）


def askHandlers(blockName, pos, dimensionId):
    """沃土 / 沃土耕地催熟那一格的下游作物、树苗（JE RichSoilBlock.boostPlant 对 BonemealableBlock 的 isValidBonemealTarget + performBonemeal）：
    按登记先后问带 boneMeal 方法的下游处理者（可选的方法，没有的跳过）——答 True（催熟了）或 False（认这个方块、这一下没长：熟透了这类）
    就到此为止，None（不认识）问下一个；别的写法打一次、当它不认识；抛了异常接住、只打一次、当它不认识。返回催熟了没有（只有 True 算）。
    概率、湿度、不受影响的植物由调用方先判，农夫乐事自己的植物不走这里。"""
    name, at = Dispatch._name(blockName), Dispatch._pos(pos)
    if name is None or at is None or not isInt(dimensionId):
        return False
    for handler in list(Dispatch._handlers):
        if not callable(getattr(handler, METHOD, None)):
            continue
        answer = Dispatch._ask(handler, METHOD, name, at, dimensionId)
        if answer is True or answer is False:
            return answer
        if answer is not None:
            Dispatch._report(handler, METHOD, "bad", "答的不是 True / False / None：%r" % (answer,))
    return False
