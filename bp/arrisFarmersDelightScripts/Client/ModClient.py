# -*- coding: utf-8 -*-
"""ModClient - 客户端入口：导入各客户端模块（导入即登记），注册 query 变量与指南书界面（客户端）

JEI 联动在 Compat/Jei/JeiClient.py，单独登记。

客户端的引擎事件少且互不重叠，各模块直接用 @Listen，不需要事件注册表。
"""
from ..QuModLibs.Client import Listen
from .Engine import clientApi, compFactory, levelId
from ..Shared.Data.GuideBook import uiGuideBookPath, uiGuideBookScreen

from . import Tags  # noqa: F401  标签的引擎口最先装上（Shared/Rules/ItemTags）
from . import Endpoints  # noqa: F401
from . import TableSync  # noqa: F401
from . import BlockEntityRestore  # noqa: F401
from . import BlockItems  # noqa: F401
from . import BlockSparkle  # noqa: F401
from . import CompostDust  # noqa: F401  有机肥顶上冒菌丝（BlockAnimateRandomTickEvent）
from . import StoveFlame  # noqa: F401
from . import SkilletSteam  # noqa: F401
from . import Input  # noqa: F401
from . import CabinetDoors  # noqa: F401  橱柜开 / 关报给服务端（开门 / 关门声）
from . import UseBursts  # noqa: F401  喂狗粮 / 马饲料的星星、堆肥桶收东西的粒子（服务端广播位置）
from . import CookingPotUi  # noqa: F401
from .Ui import CookingPotScreen  # noqa: F401
from . import ExtensionReady  # noqa: F401  新联动接口的客户端 ready 事件

# 展示实体的渲染控制器读这两个 query 变量
_QUERY_VARIABLES = ("query.mod.item_display_mode", "query.mod.item_display_animation")


@Listen("LoadClientAddonScriptsAfter")
def OnLoadClientAddonScriptsAfter(args):
    queryComp = compFactory.CreateQueryVariable(levelId)
    for name in _QUERY_VARIABLES:
        queryComp.Register(name, 0.0)


@Listen("UiInitFinished")
def OnUiInitFinished(args):
    clientApi.RegisterUI("arris", "farmerDelightGuideBook", uiGuideBookPath, uiGuideBookScreen)
