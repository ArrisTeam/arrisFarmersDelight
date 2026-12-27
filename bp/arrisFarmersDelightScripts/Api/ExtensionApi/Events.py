# -*- coding: utf-8 -*-
"""Events - 新联动接口的事件协议：命名空间、系统名、两端的 ready 事件、接口版本、两端的能力名（双端，不碰引擎）

名字和机械动力（arrisCreate 的 Api/ExtensionApi/_events.py）同一套，命名空间换成 arrisFarmersDelight：学过那边的作者不用重学。
别的模组在自己的 ServerSystem / ClientSystem 的 __init__ 里监听（农夫乐事没装时这个事件永远不来，监听本身不出错）：

    self.ListenForEvent("arrisFarmersDelight", "ExtensionApi", "ServerExtensionApiReady", self, self.onFarmersDelightReady)

    def onFarmersDelightReady(self, args):
        ext = args["extension"]          # 这一端的门面（Facade.ExtensionApiFacade）
        if ext.hasCapability("..."):     # 某个接口在不在，看能力名，不拿版本号猜
            ...

载荷是 {"extension": ext, "side": "server" 或 "client", "apiVersion": EXTENSION_API_VERSION}。ext 是同一个进程里的对象：不能跨端，不能经 Call / Notify 转发。
农夫乐事在服务端的 LoadServerAddonScriptsAfter、客户端的 LoadClientAddonScriptsAfter 里各广播一次（Ready）。
本模块只放常量、不导入别的：别的模组 ImportModule 它拿常量，不会顺带拉起门面。
"""

# 公共接口的版本：只有破坏性变更（改名、删除、改变含义）才加一；新增接口不动它，各自登记能力名
EXTENSION_API_VERSION = 1

EXTENSION_API_NAMESPACE = "arrisFarmersDelight"
EXTENSION_API_SYSTEM_NAME = "ExtensionApi"

SERVER_EXTENSION_API_READY_EVENT = "ServerExtensionApiReady"
SERVER_EXTENSION_API_READY_EVENT_ID = "arrisFarmersDelight:ExtensionApi:ServerExtensionApiReady"
CLIENT_EXTENSION_API_READY_EVENT = "ClientExtensionApiReady"
CLIENT_EXTENSION_API_READY_EVENT_ID = "arrisFarmersDelight:ExtensionApi:ClientExtensionApiReady"

SIDES = ("server", "client")
READY_EVENTS = {"server": SERVER_EXTENSION_API_READY_EVENT, "client": CLIENT_EXTENSION_API_READY_EVENT}

# 行为包里的 farmersdelight_recipes/（Api/ExtensionApi/RecipeFiles.py）：跨包读文件用的是引擎内部的 server_resource（Server/Helpers/PackJson.py）。
# 2026-11-26 在游戏里核过（另一个行为包里不写 id 的配方 JSON 开服时读到了、按路径派生了 ID），能力名 recipe_json_files 登记上。
RECIPE_JSON_FILES_VERIFIED = True

# 两端各自的能力名（ext.hasCapability 查的就是这两张）：一项接口实现了、有测试、写进对外文档了才登记，按端分（只在一端有用的只登记那一端）。
# 门面的标识（side、apiVersion、hostVersion、capabilities、hasCapability）是 apiVersion 1 起就有的，不单列能力名。
# 每一项是什么、在哪一端：docs/EXTENSION-API.md §3（tests/test_extension_docs.py 核对两边一样）。
# 这两张表本身也是公开的常量（EXTENSION-API.md §2）：客户端的界面问不到服务端的 hasCapability，直接读 SERVER_CAPABILITIES。
SERVER_CAPABILITIES = frozenset([
    "cooking_recipes",           # ext.recipes 的 cooking 类型：厨锅配方的登记、覆盖、删除（Builder 和 JSON），原料能写标签
    "cutting_recipes",           # ext.recipes 的 cutting 类型：砧板配方（原料是物品或一个标签）
    "campfire_recipes",          # ext.recipes 的 campfire_cooking 类型：煎锅、炉灶、手持煎锅读的"能煎烤什么"（只认物品）
    "recipe_json_registration",  # ext.recipes.registerFromJson（JE 写法的配方 JSON，文本或字典）
    "recipe_queries",            # ext.recipes.getRecipeById / getRecipesOfType（JE 写法，带 id；旧接口追加的有 legacy: 派生 ID）
    "recipe_client_sync",        # ext.recipes.syncToClients（进服之后改了配方：现在就发给在线的玩家）
    "recipe_change_events",      # ext.recipes.onRecipesChanged（syncToClients 之后、开服读完行为包 JSON 之后调）
    "cooking_match",             # ext.recipes.matchCooking（只读：这几件东西在厨锅里做成什么）
    "recipe_lookup",             # ext.recipes.findRecipe（只读：这件东西在砧板 / 营火上按哪条配方做，同机械动力的 findRecipe）
    "knives",                    # ext.registerKnife
    "heat_sources",              # ext.registerHeatSource
    "heat_source_states",        # ext.registerHeatSource 的 states：带状态条件的热源（盛着熔岩的炼药锅那样，"方块 + 状态"）
    "stoves",                    # ext.registerStove（点着的炉灶方块）
    "stove_twins",               # ext.registerStove 的 unlit / coverCheck / flame / unlitTicks：熄灭版（替它点火灭火、换方块带东西）、照 JE 判盖住、火口、熄着时走不走
    "compostables",              # ext.registerCompostable
    "remainders",                # ext.registerRemainder（下游物品用掉以后剩下的容器：厨锅吐出、砧板摆盘还、缺省的厨锅容器）
    "villager_food",             # ext.registerVillagerFood（村民把它当吃的：照胡萝卜进 minecraft:shareables）
    "bee_flowers",               # ext.registerBeeFlower（蜜蜂把它当花：照虞美人进找花、吸引、繁殖、喂小蜜蜂四处）
    "flat_displays",             # ext.registerFlatDisplay（JE 里是一张平面图的方块物品：砧板上平躺、站点里拿在手上照平面物品画）
    "cabinets",                  # 下游的柜子：方块标签 farmersdelight:cabinets（含 cabinets/wooden）里的当橱柜，带 arris:facing / arris:open 的换样子（没有新方法）
    "remainder_queries",         # ext.remainderOf（只读：这件东西用掉以后剩下什么，工作台 / 厨锅两种）
    "item_tags",                 # ext.tags（标签的只读查询、词表的名字常量）
    "crop_farming",              # ext.crops：作物熟没熟、种子怎么种、照玩家的规矩种下和收获（替玩家种地的模组用）
    "crop_handlers",             # ext.crops.registerHandler：下游登记自己的作物（排在农夫乐事自己的后面）
    "crop_mature_states",        # ext.crops.matureState 能带 "anyOf"：一种方块几个成熟状态，harvest 任一条够了就交
    "rich_soil_boost",           # 沃土催熟下游的作物、树苗：问 ext.crops 处理者可选的 boneMeal(方块名, 那一格, 维度)
    "crop_boost",                # ext.crops.boost(那一格, 维度)：下游的土催熟农夫乐事自己的植物，和农夫乐事的沃土对它做的一样
    "cutting_tool_check",        # ext.recipes.toolFits（只读：这件东西能不能当这条砧板配方的工具，和砧板自己判的一样）
    "device_state_query",        # ext.devices.blocks / view（厨锅、砧板、煎锅、炉灶的状态）
    "device_intents",            # ext.devices.insert / extract / operate（替不是玩家的执行者放料、取东西、切菜）
    "heat_query",                # ext.devices.isHeated（这一格下面热不热，和厨锅 / 煎锅判自己的同一条规则）
    "stove_replace",             # ext.devices.replaceStove（把一座炉灶换成另一座认的炉灶：烤位上的东西、进度、朝向带过去，和点火 / 灭火同一步）
    "cutting_by_tool",           # 同一样原料按工具分几条砧板配方：登记工具不重的第二条起、findRecipe(..., tool=)、findRecipes、设备的 recipes 键
    "knife_query",               # ext.isKnife（只读：这件东西算不算刀，和砧板、刀切蛋糕……问的同一条规则）
    "knife_drops",               # ext.knifeDrops（只读：这种生物被刀打死多掉什么，照农夫乐事自己的表掷一次）
    "knife_drops_any_killer",    # 农夫乐事自己给刀的额外掉落不看击杀者是不是玩家（没有新方法）：女仆、拿着刀的僵尸打死的它也加过了，下游别再补；没有这一项的只给玩家加
] + (["recipe_json_files"] if RECIPE_JSON_FILES_VERIFIED else []))   # 行为包里的 farmersdelight_recipes/（docs/RECIPE-JSON.md）
CLIENT_CAPABILITIES = frozenset([
    "recipe_queries",            # 客户端读的是表同步过来的那一份
    "cooking_match",
    "recipe_lookup",
    "item_tags",
    "cutting_tool_check",        # 客户端读的是表同步过来的配方，物品类型问本端的引擎
    "cutting_by_tool",           # findRecipe(..., tool=)、findRecipes：客户端读表同步过来的第二条起的配方
    "knife_query",               # ext.isKnife：客户端的刀表是表同步过来的，标签问本端的引擎
    "remainder_queries",         # ext.remainderOf：客户端的剩余物表是表同步过来的
    "flat_displays",             # ext.registerFlatDisplay：画的是客户端，自己登也行，不等表同步
])
