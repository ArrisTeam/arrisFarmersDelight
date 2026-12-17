# -*- coding: utf-8 -*-
"""Registry - JEI 联动的公共部分：取 arrisJei 的注册表、物品悬停文本（客户端）

未安装 arrisJei（或者它的接口模块导入时出错，经 Compat/OtherMods 打一次日志）时 GetJeiApiModule() 返回 None，各注册函数直接返回。
SetAllRecipes：懒加载的类别在新的 arrisJei（能力标志 ALL_RECIPES）上登一个交出全部配方的函数，旧版上什么都不做。
"""
from .. import OtherMods
from ...Client.Engine import clientApi, compFactory, levelId

JEI_MODULE = "arrisJeiScripts.api.jei"


def GetJeiApiModule():
    jeiApiModule = OtherMods.find(clientApi.ImportModule, JEI_MODULE)
    if not jeiApiModule:
        return None
    # 获取注册表单例实例
    registry = jeiApiModule.JeiRecipeRegistry.getInstance()
    return registry

def SetAllRecipes(registry, recipeTag, provider):
    """新的 arrisJei（ALL_RECIPES）：给这一类登"交出全部配方"的函数 provider()——取一类的全部配方、对催化剂查用途（U）时它调，
    不再把物品表逐件问一遍懒加载函数（不缓存的那几类每次都要现算）。旧版没有这个口，返回 False。"""
    if not getattr(registry, "ALL_RECIPES", False):
        return False
    return registry.setAllRecipesProvider(recipeTag, provider)


def SetHoverText(recipeControl, renderPath, itemName, aux=0, userData=None, extra=None, extraColor="§7"):
    """
    设置物品鼠标悬停文本；extra 是再加在最后的一行（说明这个位置的东西怎么用、砧板产物的概率），extraColor 是它的颜色码（缺省灰色）
    """
    hoverTextControl = recipeControl.GetChildByPath(renderPath + "/button_ref/hover/hover_text")
    if not hoverTextControl:
        return

    # 获取物品的格式化悬停文本
    itemComp = compFactory.CreateItem(levelId)
    if userData:
        hoverText = itemComp.GetItemFormattedHoverText(itemName, aux, False, userData)
    else:
        hoverText = itemComp.GetItemFormattedHoverText(itemName, aux, False)

    # 添加命名空间标识
    namespace = itemName.split(":")[0].capitalize()
    hoverText += "\n§9" + namespace
    if extra:
        hoverText += "\n" + extraColor + extra

    hoverTextControl.SetPropertyBag({"#hover_text": hoverText})
