# 农夫乐事联动接口（新接口）

给别的模组作者看：怎么拿到农夫乐事（arrisFarmersDelight）的联动接口 `ext`、它能做什么、农夫乐事没装时怎么办。

- 文档有哪几篇、农夫乐事一共提供了哪些接口、先读哪篇：入口页 [README.md](README.md)。
- 旧接口（`CreateModAttr("arris")` 拿的三个函数，见 [linkage.md](../linkage.md)）照常可用，本文叫它"兼容入口"：不改不删，不再加新功能，新功能只进 `ext`。
- 兼容承诺见 [COMPATIBILITY.md](COMPATIBILITY.md)，每次增减见 [API-CHANGELOG.md](API-CHANGELOG.md)，
  配方 JSON 的写法见 [RECIPE-JSON.md](RECIPE-JSON.md)，标签（`netease_tags`）见 [TAGS.md](TAGS.md)。
- 事件和名字照机械动力（arrisCreate）的扩展接口取，命名空间换成 `arrisFarmersDelight`：对接过机械动力的不用重学。

---

## 1. 拿到 ext：监听 ready 事件

农夫乐事在服务端、客户端各广播一次 ready 事件，载荷里的 `"extension"` 就是这一端的 `ext`。

### 1.1 原生系统

```python
# mymodScripts/FarmersDelightLink.py
import mod.server.extraServerApi as serverApi

ServerSystem = serverApi.GetServerSystemCls()


class MyServerSystem(ServerSystem):
    def __init__(self, namespace, systemName):
        ServerSystem.__init__(self, namespace, systemName)
        # 在 __init__ 里监听（理由见 1.3）。农夫乐事没装时这个事件永远不来，监听本身不出错。
        self.ListenForEvent("arrisFarmersDelight", "ExtensionApi", "ServerExtensionApiReady", self, self.onFarmersDelightReady)

    def onFarmersDelightReady(self, args):
        ext = args["extension"]
        if ext.hasCapability("cooking_recipes"):
            answer = ext.recipes.createBuilder("mymod:cooking/tomato_stew", "cooking") \
                .ingredient("#common:tomato").ingredient("#common:tomato").ingredient("mymod:tofu") \
                .output("mymod:tomato_stew").container("minecraft:bowl").cookingTime(200).register()
            if not answer["ok"]:
                print("[mymod] 农夫乐事的厨锅配方没登记上：%s" % answer)
```

客户端一样，系统换成 `GetClientSystemCls()`，事件名换成 `"ClientExtensionApiReady"`。客户端的 `ext` 只能查（见 §5、§7），登记都在服务端做。

### 1.2 QuModLibs 模组

QuModLibs 的 `@Listen` / `ListenForEvent` 只听引擎自己的事件（命名空间固定是引擎的），而且要等加载器第一次 `Update` 才导入你的模块、登记监听，
不保证赶得上农夫乐事的广播。用 QuModLibs 的 `regNativePyServer` / `regNativePyClient` 注册一个只管接 ready 的原生小系统：
它在 `InitServer` 时就构造，`__init__` 里的监听一定在广播之前。

```python
# modMain.py
from .QuModLibs.QuMod import *

MOD = EasyMod()
MOD.Server("Server")                  # 你原来的 QuModLibs 服务端
MOD.Client("Client")
# 只为接农夫乐事的 ready：命名空间、系统名用你自己的，最后一段是"模块路径.类名"（相对你的脚本目录）
MOD.regNativePyServer("myMod", "FarmersDelightServerLink", "FarmersDelightServerLink.FarmersDelightServerLink")
MOD.regNativePyClient("myMod", "FarmersDelightClientLink", "FarmersDelightClientLink.FarmersDelightClientLink")
```

```python
# FarmersDelightServerLink.py（和 modMain.py 在同一层）
# -*- coding: utf-8 -*-
import mod.server.extraServerApi as serverApi

ServerSystem = serverApi.GetServerSystemCls()


class FarmersDelightServerLink(ServerSystem):
    def __init__(self, namespace, systemName):
        ServerSystem.__init__(self, namespace, systemName)
        self.ListenForEvent("arrisFarmersDelight", "ExtensionApi", "ServerExtensionApiReady", self, self.onReady)

    def onReady(self, args):
        from .FarmersDelightRecipes import register     # 你的登记代码（普通函数，QuModLibs 的模块里也能写）
        register(args["extension"])
```

```python
# FarmersDelightClientLink.py：客户端要查配方、问标签时把 ext 存下来
# -*- coding: utf-8 -*-
import mod.client.extraClientApi as clientApi

ClientSystem = clientApi.GetClientSystemCls()
LINK = {}


class FarmersDelightClientLink(ClientSystem):
    def __init__(self, namespace, systemName):
        ClientSystem.__init__(self, namespace, systemName)
        self.ListenForEvent("arrisFarmersDelight", "ExtensionApi", "ClientExtensionApiReady", self, self.onReady)

    def onReady(self, args):
        LINK["ext"] = args["extension"]
```

服务端、客户端的系统分两个文件写：服务端的文件不要导入客户端的接口，反过来也一样。

这一节是对着 QuModLibs 的源码写的（农夫乐事带的那份，arrisCreate 的 kit），**还没在游戏里跑过**（2026-11-26 实机核的是 §1.1 原生系统的写法）。
源码里看得到的：`regNativePyServer(命名空间, 系统名, 路径)` 只是记下来，路径前面拼上你的脚本目录名（`EasyMod` 的 `_modDirName`）；
QuMod 在自己的 `InitServer` 里对记下的每一个调 `serverApi.RegisterSystem`（引擎当场构造系统，`__init__` 里的监听在这时就登记了），
这早于引擎发 `LoadServerAddonScriptsAfter`，所以赶得上农夫乐事的广播；客户端的 `regNativePyClient` 同理（`InitClient`）。
别的版本的 QuModLibs 没核过：用之前看一眼它的 `QuMod.py` 里有没有 `regNativePyServer`。

### 1.3 什么时候监听、先后顺序

- **在系统的 `__init__` 里监听**（或者 QuModLibs 的原生小系统，1.2）。不要在你自己的 `LoadServerAddonScriptsAfter` 处理函数里才监听：
  各模组的 `LoadServerAddonScriptsAfter` 谁先谁后没有保证，农夫乐事可能已经播过了，你就永远收不到。
- **各模组的 ready 处理函数之间也没有先后保证**：你在 ready 里查到的配方表里，不一定已经有别的模组在 ready 里登记的配方。
  要等"大家都登记完"再做的事（比如把农夫乐事的厨锅配方抄进你自己的机器），放进 `ext.recipes.onRecipesChanged` 的处理函数里
  （开服时 ready 广播和行为包配方 JSON 读完之后调一次，§5.8），或者用到的时候再查。
- **不冻结**：农夫乐事的表一直是活的，ready 之后再登记照样生效。建议在 ready 里登记完；进服之后再改配方，改完调 `ext.recipes.syncToClients()`。

服务端的先后：

```text
T0  各模组的系统 __init__：监听 ServerExtensionApiReady
T1  引擎发 LoadServerAddonScriptsAfter
T2  农夫乐事广播 ServerExtensionApiReady（载荷带服务端的 ext）
T3  各模组的处理函数登记配方、刀、热源……
T4  农夫乐事读全部行为包里的 farmersdelight_recipes/**.json（RECIPE-JSON.md）
T5  调一次 onRecipesChanged 的处理函数（types、recipeIds 都是 None）
T6  玩家进服：表同步把 T3、T4 的改动发给他的客户端
```

T2 → T5 的先后 2026-11-26 在游戏里核过：第三方在 ready 的处理函数里查不到行为包里的 JSON 配方（还没读），`onRecipesChanged` 在读完之后才调。

客户端：`__init__` 里监听 `ClientExtensionApiReady` → 引擎发 `LoadClientAddonScriptsAfter` → 农夫乐事广播。客户端的配方表是服务端同步过来的：
玩家进服之前，客户端只有农夫乐事自带的配方。

### 1.4 兜底：主动导入（兼容入口）

实在接不到事件时，可以主动导入这个包，写法和机械动力的兜底一样（`ImportModule("arrisCreateScripts.Api.ExtensionApi").getExtensionApi(side)`）：

```python
try:
    package = serverApi.ImportModule("arrisFarmersDelightScripts.Api.ExtensionApi")   # 农夫乐事没装是 None
    ext = package.getExtensionApi("server") if package else None                      # 客户端写 "client"
except Exception:
    ext = None              # 装的是还没有这个包的旧版本，或者这个包、门面导入时出错
```

农夫乐事没装时 `ImportModule` 返回 `None`。装的是还没有这个包的旧版本时它不给 `None`，而是抛 `ImportError: No module named ExtensionApi`
（引擎的 `ImportModule` 只在模组的脚本目录不在时给 `None`，目录在、下面没有这个模块就抛；2026-11-26 在 3.10 的游戏里量过）；
这个包或者 `getExtensionApi` 这时才导入的门面自己出错，异常也原样抛进你的代码。这几种都当拿不到。

拿到的和 ready 载荷里的是同一个对象。原来写在这里的 `ImportModule("arrisFarmersDelightScripts.Api.ExtensionApi.Facade").getExtensionApi(side)`
照旧能用（同一个对象）。导入这个包不会顺带拉起门面：门面到调 `getExtensionApi` 时才导入。**只在 `LoadServerAddonScriptsAfter` 之后用**（比如玩家进服时）：表同步的基线是农夫乐事服务端模块导入那一刻的表，
在那之前登记的配方会被当成"本来就有"，不会同步给客户端（站点、书、JEI 不认它）。能监听事件就别用这条路。

### 1.5 农夫乐事没装时

事件永远不来，处理函数不会被调，不用 `try/except`。主动导入（1.4）拿到 `None`。

---

## 2. 事件协议

| 常量 | 值 |
| --- | --- |
| `EXTENSION_API_VERSION` | `1` |
| `EXTENSION_API_NAMESPACE` | `"arrisFarmersDelight"` |
| `EXTENSION_API_SYSTEM_NAME` | `"ExtensionApi"` |
| `SERVER_EXTENSION_API_READY_EVENT` | `"ServerExtensionApiReady"` |
| `CLIENT_EXTENSION_API_READY_EVENT` | `"ClientExtensionApiReady"` |

常量在 `arrisFarmersDelightScripts.Api.ExtensionApi.Events`（只放常量，导入它不会拉起别的模块），也可以直接写字符串。载荷：

```python
{"extension": ext, "side": "server",   # 或 "client"
 "apiVersion": 1}                      # = EXTENSION_API_VERSION
```

事件由农夫乐事专用的系统 `("arrisFarmersDelight", "ExtensionApi")` 用 `BroadcastEvent` 在本端广播：服务端事件只有服务端收得到，客户端事件只有客户端收得到。
`ext` 是同一个进程里的对象，**不能跨端、不能经 Call / 网络事件转发**。你的处理函数抛了异常不会拖垮农夫乐事，也挡不住同一次广播里排在你后面的处理函数：
引擎的事件总线逐个接住监听抛的异常、往错误日志打一段调用栈，接着调下一个，广播的农夫乐事收不到这个异常（2026-11-26 在 3.10 的游戏里两端量过，自定义事件和引擎事件一样）。
只是你的处理函数停在了出错的那一行，后面的登记没做：要紧的地方自己接住异常。

`Events` 里两端的能力名表 `SERVER_CAPABILITIES`、`CLIENT_CAPABILITIES`（`frozenset`，就是那一端的 `ext.capabilities`）**也是公开的常量**：
客户端的界面问不到服务端的 `ext.hasCapability`，要知道装着的农夫乐事有没有某项服务端能力（比如有没有设备接口，§11）时，直接读
`ImportModule("arrisFarmersDelightScripts.Api.ExtensionApi.Events").SERVER_CAPABILITIES`。读到的是本机装着的这一版有哪些接口，
不说服务端此刻准备好没有；农夫乐事没装时 `ImportModule` 给 `None`，装的是还没有这个包的旧版本时照 §1.4 接住异常，当没有。

---

## 3. ext 的标识和能力名

| 成员 | 说明 |
| --- | --- |
| `ext.side` | `"server"` 或 `"client"` |
| `ext.apiVersion` | 公共接口的版本，只有破坏性变更（改名、删除、改含义）才加一。现在是 1 |
| `ext.hostVersion` | 农夫乐事的版本号元组，如 `(1, 0, 2)`，和 manifest 的 `header.version` 一样，每次发版都变 |
| `ext.capabilities` | 这一端的全部能力名（`frozenset`） |
| `ext.hasCapability(name)` | 这一端有没有这项能力；名字不是字符串时是 `False`，不抛 |

**某个接口在不在，看能力名，不要拿版本号猜。** 能力名按端分，只在一端有用的只登记在那一端：

| 能力名 | 端 | 接口 |
| --- | --- | --- |
| `cooking_recipes` | 服务端 | `ext.recipes` 的 `cooking` 类型：厨锅配方的登记、覆盖、删除，原料能写标签（§5） |
| `cutting_recipes` | 服务端 | `ext.recipes` 的 `cutting` 类型：砧板配方，原料是一样物品或一个标签（§5） |
| `campfire_recipes` | 服务端 | `ext.recipes` 的 `campfire_cooking` 类型：煎锅、炉灶、手持煎锅能煎烤什么（§5） |
| `recipe_json_registration` | 服务端 | `ext.recipes.registerFromJson`（§5.4） |
| `recipe_queries` | 两端 | `ext.recipes.getRecipeById` / `getRecipesOfType`（§5.5） |
| `recipe_client_sync` | 服务端 | `ext.recipes.syncToClients`（§5.8） |
| `recipe_change_events` | 服务端 | `ext.recipes.onRecipesChanged`（§5.8） |
| `cooking_match` | 两端 | `ext.recipes.matchCooking`（§5.7） |
| `recipe_lookup` | 两端 | `ext.recipes.findRecipe`：一件东西在砧板 / 营火上按哪条配方做（§5.5） |
| `cutting_by_tool` | 两端 | 同一样原料按工具分几条砧板配方（JE 按"原料 + 工具"认）：服务端登记工具不重的第二条起（§5.2）；`ext.recipes.findRecipe(..., tool=)`、`findRecipes`（§5.5）；`ext.devices` 砧板的 `recipes` 键、`board.cut` 按工具挑（§11.3、§11.5） |
| `knives` | 服务端 | `ext.registerKnife`（§6） |
| `knife_query` | 两端 | `ext.isKnife(物品)`：这件东西算不算刀，和农夫乐事自己问的同一条规则（§6.2） |
| `heat_sources` | 服务端 | `ext.registerHeatSource`（§6） |
| `knife_drops` | 服务端 | `ext.knifeDrops(生物, burning=False, looting=0)`：这种生物被刀打死多掉什么，照农夫乐事自己的表掷一次（§6.8） |
| `knife_drops_any_killer` | 服务端 | 农夫乐事自己给刀的额外掉落不看击杀者是不是玩家（没有新方法）：女仆、拿着刀的僵尸打死的它也加过了；没有这项能力的（1.0.7 及以前）只给玩家加（§6.8） |
| `heat_source_states` | 服务端 | `ext.registerHeatSource(方块名, states=...)`：带状态条件的热源（§6.1） |
| `stoves` | 服务端 | `ext.registerStove`（§6） |
| `stove_twins` | 服务端 | `ext.registerStove(方块名, unlit=None, coverCheck=False, flame=True, unlitTicks=True)`：农夫乐事替下游炉灶点火 / 灭火、换方块时带着烤位上的东西；盖住判定照 JE 只对要判的炉灶；火口的火、烟和噼啪声谁画；熄着时走不走一步（§6.3） |
| `compostables` | 服务端 | `ext.registerCompostable`（§6） |
| `remainders` | 服务端 | `ext.registerRemainder(物品名, 剩下的)`：你的物品用掉以后剩下的容器（§6.4） |
| `remainder_queries` | 两端 | `ext.remainderOf(物品, pot=False)`：这件东西用掉以后剩下什么（§6.4） |
| `villager_food` | 服务端 | `ext.registerVillagerFood(物品名)`：村民把它当吃的（照胡萝卜：会捡、多了分给别的村民）（§6.5） |
| `bee_flowers` | 服务端 | `ext.registerBeeFlower(方块名, 物品名=None)`：蜜蜂把它当花（照虞美人：找它采蜜、被它的物品吸引、拿它繁殖和喂小蜜蜂；物品名给 `False` 只采蜜）（§6.6） |
| `flat_displays` | 两端 | `ext.registerFlatDisplay(物品名, 显示用的物品名=None)`：JE 里物品是一张平面图的方块，砧板上平躺着画、站点里拿在手上照平面物品画（§6.9） |
| `cabinets` | 服务端 | 下游的柜子（没有新方法，靠方块标签）：登记进 `farmersdelight:cabinets` / `cabinets/wooden` 的方块当橱柜，带 `arris:facing` / `arris:open` 的和农夫乐事的橱柜一样换样子（§6.7） |
| `item_tags` | 两端 | `ext.tags`（§7） |
| `recipe_json_files` | 服务端 | 行为包里的 `farmersdelight_recipes/`（[RECIPE-JSON.md](RECIPE-JSON.md)；跨行为包读文件 2026-11-26 在游戏里核过） |
| `cutting_tool_check` | 两端 | `ext.recipes.toolFits(recipeId, item)`：这件东西能不能当这条砧板配方的工具，和砧板自己判的同一条规则（§5.10） |
| `device_state_query` | 服务端 | `ext.devices.blocks()` / `view(blockPos, dimensionId)`：厨锅、砧板、煎锅、炉灶的状态（§11） |
| `device_intents` | 服务端 | `ext.devices.insert` / `extract` / `operate`：替不是玩家的执行者放料、取东西、切菜（§11.5） |
| `heat_query` | 服务端 | `ext.devices.isHeated(blockPos, dimensionId)`：这一格下面热不热，和厨锅 / 煎锅判自己的同一条规则（§11.4） |
| `stove_replace` | 服务端 | `ext.devices.replaceStove(blockPos, dimensionId, newBlockName)`：把一座炉灶换成另一座农夫乐事认的炉灶（点着、熄着都算），烤位上的东西、进度、朝向带过去，和点火 / 灭火同一步（§11.9） |
| `crop_farming` | 服务端 | `ext.crops`：作物熟没熟、种子怎么种，照玩家的规矩种下、收获（§12） |
| `crop_handlers` | 服务端 | `ext.crops.registerHandler`：下游登记自己的作物，`ext.crops` 问完农夫乐事自己的再问它（§12.1） |
| `crop_mature_states` | 服务端 | `matureState` 能带 `"anyOf"`：一种方块有几个成熟状态（双果的茎……），`harvest` 任一条够了就交（§12.1） |
| `rich_soil_boost` | 服务端 | 沃土 / 湿的沃土耕地催熟下游的作物、树苗：问处理者可选的第五个方法 `boneMeal(方块名, 那一格, 维度)`（§12.2） |
| `crop_boost` | 服务端 | `ext.crops.boost(blockPos, dimensionId)`：下游的土催熟那一格上农夫乐事自己的植物，和农夫乐事的沃土对它做的一样（§12.3） |

---

## 4. 返回值和错误码

登记、删除这类方法返回字典 `{"ok": bool, "error": 错误码或 None, "id": 配方 ID 或名字}`，有的错误另带说明的键。
**看 `ok` 判断成败，不要只比对已知的错误码**：以后可能加新的错误码，也可能多出新的键。

| 错误码 | 什么时候 | 另带的键 |
| --- | --- | --- |
| `server_only` | 在客户端调了登记、删除、`syncToClients`、`onRecipesChanged`、`ext.crops.registerHandler` | |
| `invalid_id` | 配方 ID 不是 `命名空间:路径` 的写法 | |
| `reserved_namespace` | ID 是 `legacy:`，或者是 `farmersdelight:` 却不是覆盖农夫乐事已有的配方 | |
| `invalid_recipe` | 配方的格式不对 | `message`：哪里不对 |
| `invalid_json` | `registerFromJson` 给的文本不是 JSON | `message` |
| `type_mismatch` | 用已有的 ID 登记了另一类配方（农夫乐事自带的砧板 / 营火配方的 ID 删掉以后也算：它只能登记回原来那一类） | `current`：那个 ID 现在（删掉了的自带 ID 是原来）的类型 |
| `input_mismatch` | 用农夫乐事自带的砧板 / 营火配方的 ID 登记（覆盖，或删掉以后加回来）时，原料不是这个 ID 原来的那一样 | |
| `input_taken` | 营火：这样原料已经有一条别的 ID 的配方（一样原料只有一条）；砧板：这样原料已经有一条别的 ID、工具和它重了的配方（§5.2） | `by`：占着它的配方 ID |
| `not_found` | 删除时没有这个 ID（或者已经删了） | |
| `invalid_handler` | `onRecipesChanged` 给的不是函数；`ext.crops.registerHandler` 给的对象缺 §12 的四个方法 | |
| `invalid_recipe_types` | `syncToClients` 给的类型不认识 | |
| `invalid_name` | §6 的登记口：名字不是 `命名空间:名字`（或 aux 不对） | |
| `invalid_chance` | `registerCompostable` 的概率不在 (0, 100] 里 | |
| `invalid_states` | `registerHeatSource` 的 `states` 写法不对（§6.1） | `message`：哪里不对 |
| `invalid_twin` | `registerStove` 的 `unlit` 和已有的炉灶对不上：和点着的是同一个方块、它本身是点着的炉灶、已经是别的炉灶的熄灭版、这座炉灶已经有别的熄灭版（§6.3） | `message`：哪里不对 |

客户端调登记类方法一律返回 `server_only`、不抛异常：两端可以共用同一份登记代码（`registerFlatDisplay` 两端都能登，§6.9）。

---

## 5. 配方：ext.recipes

配方有两条路，登记的是同一种配方（文件读出来也是交给 `registerFromJson`），写法和规矩一样：

| 方式 | 入口 | 适合 |
| --- | --- | --- |
| 配方 JSON | 你的行为包根下的 `farmersdelight_recipes/` 里放 JSON 文件（[RECIPE-JSON.md](RECIPE-JSON.md)） | 固定的配方、从 JE 搬配方、不想写 Python |
| Python | `ext.recipes.createBuilder(...).register()`、`ext.recipes.registerFromJson(...)`（本节） | 按条件登记、批量生成、删除、进服以后改 |

什么时候用哪条、两边怎么对应，见 RECIPE-JSON.md「JSON 还是 Python」和 §7。

### 5.1 三类配方

| 类型 | 写法（都认） | 是什么 | 删了怎样 |
| --- | --- | --- | --- |
| `cooking` | `"cooking"`、`"farmersdelight:cooking"` | 厨锅：1 到 6 格配料，一份出几个成品，可以要容器 | 留墓碑（见 5.6） |
| `cutting` | `"cutting"`、`"farmersdelight:cutting"` | 砧板：一样原料（物品或一个标签）、一种工具、1 到 4 个产物（可以带概率）；同一样原料可以有几条、各用各的工具（§5.2） | 真删 |
| `campfire_cooking` | `"campfire_cooking"`、`"minecraft:campfire_cooking"` | 煎锅、炉灶、手持煎锅"能煎烤什么"：一样物品 -> 一样物品 | 真删 |

**同一个成品只有一套容器、时间**：锅里存的是成品，盛的时候按表里这个成品的**第一条活配方**要容器、算时间。
再登记一条同成品、容器不同的配方，锅里实际照第一条来（`matchCooking` 报的也是这一套）；要换掉自带那道菜的容器，就用它的 ID 覆盖它。
**经验按煮的时候用的那条配方**（2026-12-16 起，JE 的 `usedRecipeTracker`）：锅记着每条配方煮了几份（按配方 ID），盛出、拆锅时各按各的
`experience` 给；同一个成品两条配方经验不一样也各算各的。用 ID 覆盖过的按覆盖以后的给，删了的照它自己的给，ID 找不到的（配方没了）给 0。

配方存在农夫乐事原来那几张表里（和兼容入口同一份数据：`CookingPotRecipeList`、`CuttingBoardDict` / `CuttingTagDict`、`CanCookedFoodDict`），
所以两种接口登记的配方是一回事：旧接口追加的新接口查得到，新接口登记的旧读者（下游包、表同步）也看得到。
玩家进服时客户端由表同步拿到这些表（服务端改了之后 5 秒内补发，或者调 `syncToClients` 现在就发）。

`campfire_cooking` 只认物品：煎锅、炉灶按物品名查这张表，查不到再问引擎有没有以它为原料的营火配方（配方 JSON 的 `tags` 里带 `campfire` 的）。
所以给你的生肉写一份原版写法的营火配方，不登记到这里也能煎；登记到这里的好处是食谱书和 JEI 的煎锅 / 炉灶页会列出它（那两处只列这张表）。

### 5.2 配方 ID

- 写成 `命名空间:路径`，用你自己的命名空间，如 `mymod:cooking/tomato_stew`（路径里写不写类型随你，建议写）。
- **同一个 ID 再登记 = 覆盖**：厨锅配方原地换掉（在表里的位置不变），砧板 / 营火换掉那一条。
- `farmersdelight:` 留给农夫乐事：只能用来覆盖农夫乐事已有的配方（比如改一道菜的配料），不能新加。
  农夫乐事的厨锅配方 ID 照 JE：`farmersdelight:cooking/<JE 的配方文件名>`，如 `farmersdelight:cooking/beef_stew`；
  砧板 `farmersdelight:cutting/<物品的命名空间>/<物品名>`（aux 不是 0 时后面加 `_<aux>`），按标签的那条照 JE 叫 `farmersdelight:cutting/tag_dough`；
  营火 `farmersdelight:campfire_cooking/<物品的命名空间>/<物品名>`。不确定就 `getRecipesOfType` 列出来看。
- `legacy:` 是兼容入口追加的配方的派生 ID，只读：能查、能删，不能用来登记。
  厨锅 `legacy:cooking/<成品的命名空间>/<成品名>`，同一个成品的第 2、3 条按表里的先后加 `_2`、`_3`；派生的名字被占了（明写的 ID
  或先派生的）就接着加 `_n` 直到没人用（成品 pie、pie、pie_2 三行是 `…/pie`、`…/pie_2`、`…/pie_2_2`）；兼容入口的行里明写的 `Id`
  是 `legacy:` 开头的、写法不对的、或者是农夫乐事自带的砧板 / 营火配方的 ID，都当没写、照样派生；
  砧板 `legacy:cutting/<原料的命名空间>/<原料名>`（aux 不是 0 加 `_<aux>`），按标签的 `legacy:cutting/tag/<标签的命名空间>/<标签名>`；
  营火 `legacy:campfire_cooking/<原料的命名空间>/<原料名>`。派生 ID 跟着表里的东西走：下游包加载的先后变了，`_2`、`_3` 可能对调。
- 农夫乐事自带的砧板、营火配方 ID 是从原料派生的，**和原料绑死**：用它登记（覆盖，或删掉以后加回来）时原料必须还是那一样，
  否则 `input_mismatch`；也只能登记回原来那一类配方（删掉以后拿它登记厨锅配方之类是 `type_mismatch`）。
  想"不切卷心菜、改切海带"：删掉自带的那条，再用你自己的 ID 登记海带。
- 营火一样原料只有一条配方。要换掉别人占着的那条：用它的 ID 覆盖，或者先 `removeRecipe` 它再登记你的。
- **砧板同一样原料可以有几条、各用各的工具**（能力 `cutting_by_tool`；JE 的砧板按"原料 + 工具"认配方，`CuttingBoardBlockEntity.getMatchingRecipe`）：
  末地乐事拿刀把末影珍珠切成珍珠粒，末影乐事拿圆石把它砸成末影碎片，两条都收。工具和这样原料已有的哪一条**重了**就不收（`input_taken`，`by` 是那条的 ID），
  重的意思是有一件东西两条都认：列出的工具有同一件；要求同一种物品类型（两条都是斧头削的……）；一条是刀切的、另一条也是或者列着一把刀（刀切的配方认任何刀）。
  列出的工具是什么物品类型离线问不出，那一种不算重（一条要求斧头、另一条列着你的某把斧头，两条都收，拿那把斧头切按靠前的那条）。
  - 切的时候按手里的工具挑：这件东西的配方里第一条工具对得上的。先后是：原料正好是这件东西的几条（先登记的在前），再是收它的标签的（按标签名排）。
    JE 是按成品的描述 ID 排、再记着上一次用的那条；这边不让同一样原料登记工具重了的两条，所以只有"列着的工具是某种物品类型"那种情况先后才要紧。
    只问"切不切得了"的地方（放不放得上板、托盘亮不亮、食谱书翻到哪页、`findRecipe` 不给工具）照旧看第一条。
  - 兼容入口的 `CuttingBoardDict` / `CuttingTagDict` 结构不变：一样原料还是只放一条，就是现在的第一条；第二条起的在农夫乐事自己的表里（随表同步给客户端），
    只读兼容入口的下游看不到它们。删掉第一条，第二条起的第一条顶上去（ID 不变）。同一个 ID 再登记就地换掉，位置不变。

### 5.3 Builder

```python
recipes = ext.recipes
recipes.createBuilder("mymod:cooking/tomato_stew", "cooking") \
    .ingredient("#common:tomato") \
    .ingredient("#common:raw_beef", "mymod:tofu") \
    .output("mymod:tomato_stew", count=1) \
    .container("minecraft:bowl") \
    .cookingTime(200).experience(1.0) \
    .register()                          # {"ok": True, "error": None, "id": "mymod:cooking/tomato_stew"}

recipes.createBuilder("mymod:cutting/tofu", "cutting") \
    .ingredient("mymod:tofu_block") \
    .tool("knife") \
    .output("mymod:tofu", count=4).output("mymod:okara", chance=0.5) \
    .register()

recipes.createBuilder("mymod:campfire_cooking/tofu", "campfire_cooking") \
    .ingredient("mymod:tofu").output("mymod:grilled_tofu").register()
```

| 方法 | 用在 | 说明 |
| --- | --- | --- |
| `ingredient(*选项, count=1, data=None)` | 三类 | 加一格配料；给几个就是这一格的几个选项（任一个都行）。厨锅最多 6 格；砧板、营火只有一格、一个选项。两个关键字照机械动力：`data` 是 aux（只给一样写成 `"ns:name"` 的物品时），`count` 是几格（厨锅一格一件，`count=2` 是两格同样的；砧板、营火只能是 1）。数量、aux 只收关键字：位置参数都是这一格的选项 |
| `ingredientTag(标签, count=1)` | 三类 | 机械动力的写法：加 `count` 格这个标签，和 `ingredient("#标签")` 一样（标签名写不写 `#` 都行） |
| `output(物品, count=1, data=0, chance=None)` | 三类 | 成品。厨锅、营火一个（厨锅的 `count` 是一份出几个，营火不看）；砧板可以加几个（最多 4 个），`chance` 是概率（0 到 1，不写是必出）。参数的次序和机械动力一样：第三个位置参数是 `data`，概率写 `chance=` |
| `container(物品, data=0)` | 厨锅 | 盛这道菜要的容器（JE 的 `container`）。不写时照 JE 推：成品在农夫乐事的剩余物表里（碗装的菜、饮料……）就要那个容器，没有就不要（RECIPE-JSON.md §2） |
| `cookingTime(刻)` | 厨锅 | 一份煮多少刻（20 刻一秒），不写是 200 |
| `experience(数)` | 厨锅 | 一份给多少经验，不写是 0（JE 的缺省） |
| `tool(工具)` | 砧板 | `"knife"`、`"axe"`、`"pickaxe"`、`"shovel"`、`"hoe"`、`"shears"`，或 `"#标签"`、`"物品名"`、它们的列表（见 RECIPE-JSON.md §4） |
| `text(名字)` | 厨锅 | 经典厨锅界面详情的标题，搜索框也拿它比。不写时标题显示成品物品的显示名（界面所在那一端的语言；要不到时显示物品 ID）。搜索框照 JEI 按成品和食材的显示名、物品 ID 搜（看界面的那一端自己的语言），写不写 `text` 都搜得到。覆盖已有配方时不写：成品没变才沿用原来的名字，换了成品就当没写。`getRecipeById` 给的样子里只有写了的 `text` |
| `toJson()` | | 写成 JE 配方 JSON 的样子（带 `"id"`），可以存成 `farmersdelight_recipes/` 下的文件 |
| `register()` | | 查格式、登记，返回 §4 的字典 |

物品写 `"命名空间:名字"`（aux 0）、`("命名空间:名字", aux)` 或 `"命名空间:名字:aux"`（机械动力的简写），标签写 `"#标签名"`（标签没有 aux）。Builder 写出来的就是一份 JSON，
`register()` 和 `registerFromJson` 走同一条路：两种写法的规矩一模一样。

写错了不抛异常：不认识的关键字、把数量写成位置参数（`ingredient("minecraft:carrot", 2)`）、`data` 用在标签或几个选项上、`count` 不是正整数，
都记下来，`register()` 答 `invalid_recipe`，`message` 说哪里不对（客户端照旧先答 `server_only`）。照机械动力的手感写的：

```python
recipes.createBuilder("mymod:cooking/potion_soup", "cooking") \
    .ingredient("minecraft:potion", data=4) \
    .ingredientTag("common:tomato", count=2) \
    .output("mymod:potion_soup", count=2) \
    .register()
# 等于 .ingredient(("minecraft:potion", 4)).ingredient("#common:tomato").ingredient("#common:tomato")
```

### 5.4 registerFromJson

```python
ext.recipes.registerFromJson(文本或字典, recipeId=None)
```

JE 农夫乐事写法的配方 JSON（[RECIPE-JSON.md](RECIPE-JSON.md)），物品名写网易的。ID 不给就用 JSON 里的 `"id"`。JE 的标签名（1.20.1 的 `forge:raw_beef`、
1.21 的 `c:foods/raw_beef`……）自动换成农夫乐事词表里的 `common:` 名（对照表在 TAGS.md）。文本、已经读出来的字典都收（机械动力的 `registerFromJson` 只收文本，那边得先 `json.dumps`）。

没有批量登记的口（机械动力也没有）：一张字典表就一条一条交，记下没登记上的——成就系统 `registerAdvancements(列表)` 那种用法这样写：

```python
failed = []
for recipe in RECIPES:                       # 一条一个 JE 写法的字典（也可以是从你自己的 JSON 读出来的）
    answer = ext.recipes.registerFromJson(recipe)
    if not answer["ok"]:
        failed.append(answer)                # {"ok": False, "error": ..., "id": ..., "message": ...}
if failed:
    print("[mymod] 农夫乐事的配方有 %d 条没登记上：%r" % (len(failed), failed))
```

### 5.5 查询

```python
ext.recipes.getRecipeById("farmersdelight:cooking/beef_stew")
# {"id": "farmersdelight:cooking/beef_stew", "type": "farmersdelight:cooking",
#  "ingredients": [{"tag": "common:raw_beef"}, {"tag": "common:carrot"}, {"tag": "common:potato"}],
#  "result": {"item": "arris:cookbeef_stew"}, "cookingtime": 200, "experience": 1.0, "container": {"item": "minecraft:bowl"},
#  "text": "牛肉炖"}
ext.recipes.getRecipesOfType("cutting")      # 这一类的全部，同样的样子；类型不认识是 []
ext.recipes.findRecipe("cutting", "minecraft:cake")            # 这件东西放上砧板按哪条切；切不了是 None
ext.recipes.findRecipe("cutting", "minecraft:ender_pearl", tool="minecraft:cobblestone")   # 拿这件工具切按哪条（cutting_by_tool）
ext.recipes.findRecipes("cutting", "minecraft:ender_pearl")    # 能按哪几条切（列表，第一条就是不给工具时那条；cutting_by_tool）
ext.recipes.findRecipe("campfire_cooking", "minecraft:beef")   # 煎锅、炉灶的表里它煎成什么；同样的样子
```

`findRecipe(类型, 物品名, aux=0)`（能力 `recipe_lookup`，两端）照机械动力的 `findRecipe`，给自己的机器（自动切菜、自动煎）找农夫乐事的配方用：
砧板先找原料正好是这件东西（物品名加 aux）的那条，再按标签（按标签名排，第一个收它的那条），和砧板自己认的一样；营火只查农夫乐事的表
（`CanCookedFoodDict`；引擎自己的营火配方不在这里，煎锅、炉灶查不到这张表时才去问引擎，见 §5.1）。厨锅是几件一起放的，用 `matchCooking`（§5.7）；
类型是 `cooking` 或认不出、物品名不是文字时是 `None`。

`findRecipe(类型, 物品名, aux=0, tool=None)` 的 `tool`（能力 `cutting_by_tool`，两端）：拿这件工具切按哪条——同一样原料几条配方各用各的工具（§5.2），
取第一条工具对得上的，和砧板自己挑的一样；`tool` 写法同 §5.10 的 `toolFits`（物品字典、`(物品名, aux)` 或物品名，字典照 §11.5 查）。
不给 `tool` 照旧是第一条；给的不是一件物品、这件工具一条都切不了是 `None`；营火不看 `tool`。
`findRecipes(类型, 物品名, aux=0)`（能力 `cutting_by_tool`，两端）：这件东西能按哪几条做，同样的样子的列表，按认的先后（第一条就是 `findRecipe` 不给工具时那条）；
营火最多一条；做不了、类型不认识、物品名不是文字是 `[]`。

给的是 JE 配方 JSON 的样子（带 `"id"`），改几个字段原样交回 `registerFromJson` 就是覆盖。删了的查不到（`None`）。
兼容入口只写了物品写法的厨锅配方，`ingredients` 按它的第一种写法一格一样东西给。

客户端也能查，查的是表同步过来的那一份（玩家进服之后才有别的模组的配方）。厨锅、砧板的配方 ID 两端一样；**营火烹饪例外**：那张表的值只是成品的物品名，
放不下 ID，新接口登记的营火配方在客户端查到的是派生的 `legacy:campfire_cooking/...` ID。

### 5.6 删除

```python
ext.recipes.removeRecipe("legacy:cooking/mymod/old_stew")
```

厨锅配方删了留一个墓碑（表里那一行带 `"Disabled": True`）：农夫乐事和站点拿"配方在表里的位置"当身份，不能从表里摘掉。
删了的厨锅配方哪里都不认（锅、书、界面、JEI），同 ID 再登记就回来（还在原来的位置）。砧板、营火是真删，删除也会同步给客户端。

### 5.7 matchCooking

```python
ext.recipes.matchCooking(["mymod:tomato", "mymod:tomato", ("minecraft:beef", 0)])
# {"id": 配方 ID, "result": 成品物品字典（count 是一份出几个）, "container": ("minecraft:bowl", 0) 或 None, "pushItems": 余料}，做不成是 None
```

只读：这几件东西放进厨锅会做成什么（一件算一格；物品字典、`(物品名, aux)`、物品名都行）。给别的模组的锅、机器做回退用。两端都能用。

### 5.8 onRecipesChanged 和 syncToClients（服务端）

```python
def onChanged(event):
    event.types        # 涉及的类型列表（"cooking" / "cutting" / "campfire_cooking"），不分类型时 None
    event.recipeIds    # 调用的人给的配方 ID 列表，没给时 None
ext.recipes.onRecipesChanged(onChanged)

ext.recipes.syncToClients(recipeTypes=None, recipeIds=None)   # 类型可以是一个或列表
```

- `syncToClients`：进服之后改了配方，现在就把表的改动发给在线的玩家（不调也会在 5 秒内补发），然后调 `onRecipesChanged` 的处理函数。
- `onRecipesChanged` 的处理函数在两种时候被调：每次 `syncToClients` 之后（带它的参数）；开服时 ready 广播和行为包配方 JSON 读完之后一次（两个都是 `None`）。
  按登记的先后调，同一个函数只登记一次；处理函数抛了异常只打一次调用栈，不耽误别的处理函数。

### 5.9 标签格怎么配

厨锅的一格写 `#common:tomato`，就收"现在带这个标签的任何物品"：农夫乐事自己的番茄，加上别的模组在自己的 `netease_tags` 里登记进
`common:tomato` 的番茄（TAGS.md）。配对照 JE（`RecipeMatcher`）：锅里每件东西分给一个收它的格，格子正好用完就配上；几条配方都配得上时表里靠前的赢。
远端玩家的客户端在进世界之前读不全标签，农夫乐事那时按自己的词表答，进世界后跟上。

表里那一行（`CookingPotRecipeList` 的元素）对新接口登记的配方多三个键：`Id`、`Slots`（每格的选项）、`Recipe`。
**`Recipe` 只是给旧读者看的快照**：按登记那一刻标签的成员展开成具体物品的写法（最多 64 种），给只认物品写法的下游包读；配方以 `Slots` 为准。
读这张表的下游包请容忍 `Recipe` 是空列表（只写了格子、展开不出写法的配方）。

### 5.10 toolFits：砧板的工具对不对（两端，能力 `cutting_tool_check`）

```python
ext.recipes.toolFits("farmersdelight:cutting/arris/cabbage", knife)    # True / False；knife 是物品字典、(物品名, aux) 或物品名
```

只读：这件东西能不能当这条砧板配方的工具，和砧板自己判的**同一条规则**：配方列出的工具（刀切的配方就是 `knifeList`，`ext.registerKnife`
登记的也在里面）；配方要求的物品类型（斧头削皮、镐敲碎……按引擎的 `itemType` 认，所以别的模组的斧头也算）；刀切的配方另认任何刀
（带 `arris:knife` 或 `common:knife` 标签的）。配方 ID 从 `findRecipe` / `getRecipesOfType("cutting")` 拿。
配方不是砧板配方、没有这条（删了也算）、给的不是一件物品，都是 `False`，不抛。物品字典和 `ext.devices` 的 `item` 用**同一套查法**（§11.5 入参）：
`count` 是正整数（不写算 1）、`newAuxValue` 是整数（不写算 0）、`durability` 是整数、附魔是 `[(编号, 等级), ...]`，写得不对（`count` 是 0、`newAuxValue` 是 `[]`……）
就是 `False`——`board.cut` 拿它会回 `bad_args`，这里不会说它切得了。两端都能用：客户端读表同步过来的配方，物品类型问本端的引擎。
用处：执行者走过去之前先挑身上哪件工具切得了（板还空着时 `ext.devices.operate(..., "board.cut", simulate=True)` 先回 `empty`，试不了刀）。

---

## 6. 配方以外的登记口（服务端）

| 方法 | 做什么 |
| --- | --- |
| `ext.registerKnife(物品名)` | 这件物品算刀（砧板上切东西、刀杀生物多掉东西、切蛋糕……），追加进 `knifeList` |
| `ext.registerHeatSource(方块名, states=None)` | 这个方块给厨锅、煎锅加热。不给 `states`：不看方块状态，追加进 `CanProvideHeatBlockList`；给了 `states`：只在满足状态条件时热（§6.1） |
| `ext.registerStove(方块名, unlit=None, coverCheck=False, flame=True, unlitTicks=True)` | 这个方块是点着的炉灶（会烤上面的东西、站上去烫脚、炉灶站点认它），追加进 `StoveList`；方块要像农夫乐事的炉灶一样带方块实体。后面四个可选参数见 §6.3（能力 `stove_twins`） |
| `ext.registerCompostable(物品名, 概率, aux=0)` | 这件物品能放进原版堆肥桶，概率是让桶升一层的百分数（大于 0、不超过 100），写进 `ComposterItemDict`（随表同步，新的 arrisJei 的「堆肥」页里也列出） |
| `ext.registerRemainder(物品名, 剩下的)` | 这件物品用掉以后剩下的容器（JE 的物品属性 `craftRemainder`：紫颂酱剩碗、奶瓶剩玻璃瓶），见 §6.4（能力 `remainders`） |
| `ext.registerVillagerFood(物品名)` | 村民把它当吃的，照胡萝卜那一项进村民的 `minecraft:shareables`，见 §6.5（能力 `villager_food`） |
| `ext.registerBeeFlower(方块名, 物品名=None)` | 蜜蜂把这种方块当花，照虞美人那一项进蜜蜂的四处（物品名给 `False` 只进找花的那一处），见 §6.6（能力 `bee_flowers`） |
| `ext.registerFlatDisplay(物品名, 显示用的物品名=None)` | JE 里物品是一张平面图的方块：砧板上平躺着画、站点里拿在手上照平面物品画，见 §6.9（能力 `flat_displays`，两端都能登） |

- **刀和热源优先用标签**：在你自己的 `netease_tags` 里把刀登记进 `common:knife`、热源方块登记进 `farmersdelight:heat_sources`
  （方块有点燃状态的——`lit` / `*:lit` / `extinguished`——点着才算，和 JE 一样），见 TAGS.md。这几个登记口是给没法用标签的情况。
  锅、煎锅放上去要画托盘的登记进 `farmersdelight:tray_heat_sources`：**只画托盘、不加热**（农夫乐事的 `heat_sources` 不引它，2026-12-17 起），
  熄着的火盆这种"画托盘、不热"的方块只登记进它，点着的两个标签都登记（TAGS.md「热源方块」最后一段）。
- 名字写 `命名空间:名字`；已经在表里的不重复加，照样返回 `ok`。返回 §4 的字典，`"id"` 是登记的名字。
  名字末尾的空格原样收、存进表里的也是原样（有的 ID 引擎里注册的就是末尾带空格的：农夫暇事的 `"arris:tea_seeds "`，去掉了对不上）；
  开头、中间有空格的是 `invalid_name`。配方里的物品名同一条规则（[RECIPE-JSON.md](RECIPE-JSON.md) §3），`ext.crops` 也是（§12.1）。
- 炉灶不给 `unlit` 时只登记点着的那个方块（和以前一样）：没有熄灭版，农夫乐事不替它点火、灭火。给了见 §6.3。

### 6.1 带状态条件的热源（能力 `heat_source_states`）

方块只在某些状态下才热（盛着熔岩的炼药锅、烧着炭的火盆……）：`states` 写 `{状态名: 条件}`，几条都满足才算热。条件三种写法：

| 写法 | 例子 | 满足的时候 |
| --- | --- | --- |
| 一个值（`str` / `int` / `bool`） | `"cauldron_liquid": "lava"` | 状态等于它（写 `True` 时状态是 `1`、`"true"` 也算） |
| 一组值（`list` / `tuple`，不空） | `"mymod:fuel": ["coal", "charcoal"]` | 状态是其中之一 |
| 数值范围 | `"fill_level": {"min": 1}`、`"mymod:level": {"min": 1, "max": 3}` | 状态是数（布尔不算），在范围里（含两端） |

```python
if ext.hasCapability("heat_source_states"):
    ext.registerHeatSource("mymod:brazier", states={"mymod:coals": {"min": 1}, "mymod:lit": True})
```

- **写了条件处处按条件判**：放在它上面的厨锅、煎锅，手持煎锅身边（JE 的手持煎锅不看点燃状态，写明的条件照样判），都看；
  状态读不到、方块没有这个状态都算不满足。已经靠自己的 `netease_tags` 进了 `farmersdelight:heat_sources` 的方块、或者在 `CanProvideHeatBlockList` 里的，
  写了条件也按条件判。农夫乐事自带的一条就是炼药锅（JE 的熔岩炼药锅）：`{"cauldron_liquid": "lava", "fill_level": {"min": 1}}`（TAGS.md「热源方块」）。
- **只登记条件、不进名单**：带 `states` 的这一次不往 `CanProvideHeatBlockList` 里加名字（那张是旧接口"不看状态的热源"，读它的下游会以为这个方块一直热）；
  写了条件的方块不在名单、不在标签里，满足条件也算热源。对同一个方块不带 `states` 再调一次（进名单），条件照旧算数。
- 同一个方块再带 `states` 登记一次，换成新的条件。写法不对返回 `invalid_states`（`message` 说哪里不对），表不动；名字不对是 `invalid_name`。
- 客户端读不到方块状态：农夫乐事在服务端照引擎把满足条件的方块附加值（aux）列出来，随表同步发给客户端，客户端手持煎锅那一下"煎还是吃"按 aux 判。
  登记以后最晚约 5 秒到客户端，`ext.recipes.syncToClients()` 现在就发；到之前客户端当它不热（服务端照条件判，不受影响）。
  服务端一个状态也问不出来的方块（方块不存在……），客户端一直当它不热。
- 只看点燃状态（`lit` / `*:lit` / `extinguished`）的方块不用写条件：进 `farmersdelight:heat_sources` 标签就是"点着才热"（TAGS.md）。

### 6.2 认刀：ext.isKnife（两端，能力 `knife_query`）

```python
ext.isKnife("mymod:jade_knife")            # True / False；也收物品字典、(物品名, aux)
```

这件东西算不算刀，和农夫乐事自己问的是**同一条规则**（砧板的刀切配方认什么刀、刀切蛋糕、刀收稻草、炉灶站点开不开……）：在 `knifeList` 里
（`ext.registerKnife` 登记的也在），或者带 `arris:knife` / `common:knife` 物品标签（TAGS.md）。`ext.recipes.toolFits` 对刀切的配方认的刀也是这一条。
给的不是一件物品（物品字典照 §11.5 的 `item` 查：`count` 是 0、`newAuxValue` 不是整数……）是 `False`，不抛。客户端也能问：刀表是表同步过来的
（玩家进服之后才有别的模组经 `registerKnife` 加的刀），标签问本端的引擎。别再自己读兼容入口的 `knifeList`、自己拼标签判断：农夫乐事以后认刀的规矩变了，
问这里的跟着变。

### 6.3 下游炉灶：熄灭版、盖住判定、火、熄着时（能力 `stove_twins`）

```python
if ext.hasCapability("stove_twins"):
    ext.registerStove("ends_delight:end_stove", unlit="ends_delight:end_stove_extinguish")
```

JE 的炉灶是一个方块，点没点着是方块状态 `LIT`；基岩版的方块状态改不了名字，熄着的是另一个方块（农夫乐事自己的是 `arris:stove` 和 `arris:stove_extinguish`）。
给了 `unlit`，农夫乐事对你的炉灶做的和对自己的一样：

- **点火 / 灭火**（JE 的 `AbstractStoveBlock.use`）：熄着的拿打火石（磨 1 点耐久）、火焰弹（少一个）点着，点着的拿铲子（磨 1 点）、水桶（换成空桶）熄灭，
  照 JE 的声音；创造模式不扣；潜行拿着东西右键是物品自己的用法，不点不灭。用上了就不再往烤架上放东西，引擎自己那一下（放火、倒水）也不要。
- **换方块时东西跟着走**：六个烤位上的东西、烤到哪、沉浸式交互前置的手放进度、朝向（`direction` 状态）原样带到另一个方块上；换的那一下旧方块的移除事件不当拆炉灶，
  东西不掉出来。新方块的方块实体一直建不出来（5 秒）就把东西丢在炉灶的位置，不让它凭空没了。
- **熄着的也算炉灶**：收食物（右键、`ext.devices` 的 `stove.item`）、开炉灶站点、画烤架上的东西、拆了掉东西、活塞推不动；只是不烤（照原样烤的那件每秒往回凉 2 秒，
  JE 的 `coolItems`）、不烫脚、不给上面的锅热。`ext.devices.blocks()["stove"]` 里有它，`view` 的 `lit` 是 `False`。
- 熄着的方块 JSON 要有：`netease:block_entity`（`tick: true`，每步冷却）、`netease:face_directional`（`type: direction`，朝向跟着带）、
  `netease:listen_block_remove`（拆了掉东西）；不写 `netease:on_stand_on`（熄着的不烫脚）。点着的那个照 `arris:stove` 的写法（还要 `netease:on_stand_on`）。
  照农夫乐事自己的写法，熄着的掉落表掉点着的那个炉灶物品、不进创造栏。
- 写法不对是 `invalid_name`；`unlit` 和已有的炉灶对不上（和点着的是同一个方块、它本身在 `StoveList` 里、已经是别的炉灶的熄灭版、这座炉灶已经有别的熄灭版）
  是 `invalid_twin`，带 `message`，什么都不改。同一对再登记一次照样 `ok`。熄灭版随表同步给客户端（站点、画烤架要认它），最晚约 5 秒到。

**盖住判定**（`coverCheck`）：上面那格盖住了烤架（锅、煎锅、砧板、地毯、下半砖……；上半砖、开着的活板门不算）时，农夫乐事自己的炉灶放不上东西、
烤架上的东西掉出来、炉灶站点不开、`ext.devices.view` 的 `covered` 是 `True`。JE 的 `isStoveTopCovered` 开头就是 `instanceof StoveBlock`：
**只判农夫乐事自己的炉灶**，继承 `AbstractStoveBlock` 的下游炉灶（末地乐事 2.6.1 的末地炉灶）上面放什么都照样放、照样烤——所以 `coverCheck` 缺省是 `False`，
没登记 `coverCheck=True` 的炉灶（不管给没给 `unlit`、是不是旧接口追加的）`covered` 一直是 `False`。你的炉灶在 JE 里自己判盖住（末影乐事 1.1.4 的末地石炉灶照它自己的
`isStoveBlockedAbove` 判）就写 `coverCheck=True`。只能打开、不能关掉：之后再登记一次不带它，不会把已经打开的关掉。

**火口的火、烟和噼啪声**（JE 的 `StoveBlock.animateTick`、`StoveBlockEntity.particleTick`）：`StoveList` 里点着的炉灶都有，下游的也是，熄着的没有。两样**各跟各的事件**：
- 火口：正面（`direction` 那一面）随机高度放一颗烟一颗火，1/10 的概率响营火的噼啪声。跟着 `BlockAnimateRandomTickEvent`：点着的方块 JSON 写了
  `netease:block_animate_random_tick`（`send_event: true`、`trigger_rate: 1.0`）引擎才发。火是原版的火焰粒子（`arris:stove_flame`），末地乐事的末地炉灶在 JE 里也是。
  **`flame=False`**：农夫乐事不放这座炉灶火口的烟、火、噼啪声，你自己画（末影乐事的末地石炉灶是 `END_FLAME`：照样写这个组件，自己收这个事件放）。
- 灶上每件东西每刻 20% 冒 3 颗烟（沉浸式交互前置的炉灶站点在场时这一圈烟交给站点）：跟着 `ModBlockEntityTickClientEvent`，`netease:block_entity` 写了
  `client_tick: true` 引擎才发。`flame=False` 不管这一样。
- 两个组件都不写就都没有（以前就是这样）。

**熄着时**（`unlitTicks`）：农夫乐事自己的炉灶熄着时照 JE 的 `serverTick` 还走：照原样烤的那件每秒往回凉 2 秒（`coolItems`），盖住了照样掉东西。
**`unlitTicks=False`**：熄着时这座炉灶整个不走一步，进度停住不往回凉，盖住了也不掉东西（末影乐事 1.1.4 的 `EndstoneStoveBlock.getTicker` 熄着时是 `null`）。
点着以后照常。`ext.devices.view` 里它的 `remaining` 也停住。

`coverCheck`、`flame`、`unlitTicks` 都**只能从缺省改过去、不能改回来**：之后再登记一次不带它们，不会把已经改过的改回去（农夫乐事自己的炉灶也不会被谁关掉盖住判定）。

**换成另一座炉灶**（一座炉灶几种火：下界乐事的下界炉灶有普通火、灵魂火两种，JE 是一个方块的状态，基岩版是几个方块）：用 `ext.devices.replaceStove`
（§11.9，能力 `stove_replace`），东西、进度、朝向和农夫乐事自己点火 / 灭火时一样带过去。别自己搬农夫乐事炉灶方块实体里的键（烤位、手放的进度存在哪是内部的，会变）。

### 6.4 合成剩余物：registerRemainder / remainderOf

```python
if ext.hasCapability("remainders"):
    ext.registerRemainder("ends_delight:chorus_sauce", "minecraft:bowl")     # 紫颂酱用掉以后剩一个碗
ext.remainderOf("arris:milk_bottle")              # "minecraft:glass_bottle"（两端，能力 remainder_queries）
ext.remainderOf("minecraft:cod_bucket", pot=True)  # "minecraft:bucket"：厨锅另认的
```

JE 里"用掉以后剩下什么"是物品自己的属性（`Item.getCraftingRemainingItem`：碗装的菜剩碗、饮料剩玻璃瓶、奶桶剩桶），农夫乐事的工作台、砧板摆盘、厨锅都按它还。
基岩版的物品没有这个属性，农夫乐事自己记了一张表（`Shared/Data/Remainders.py`），`registerRemainder` 把你的物品写进去（同一件再登记换成新的；比物品名，不看 aux）：

- **厨锅**：用掉它的那一份出锅时，从锅的侧面吐出这件容器（JE 的 `ejectIngredientRemainder`，§11.5 的末尾那一条；`ext.recipes.matchCooking` 的 `pushItems` 里也有它）；
  沉浸式交互前置的厨锅站点里，它悬着的样子是这件容器。
- **砧板摆盘**（沉浸式交互前置的砧板站点）：用它摆的那一层，摆完还这件容器。
- **原版工作台**：农夫乐事自己的无序配方（按标签收料的那些）用到它时还它；你自己的无序配方农夫乐事在这里认不出、不还，要还就自己做
  （挂 `CraftItemOutputChangeServerEvent`，问 `remainderOf`）。有序配方的容器写进配方的 `result` 数组，引擎自己给。
- **沉浸式交互前置的工作台站点**（它的原版工作台、背包场景的 2×2：脚本合成，不发引擎的合成事件，你挂在那个事件上的补还在站点上不起作用）：
  农夫乐事替**所有无序配方**还——你的也算——按九格里每格用掉的原料查这张表，一份每格还一件、放回原来那格（放不回进背包，再放不下掉在脚下）。
  想让你的东西在站点上也还容器，用 `registerRemainder` 登记就行；**别再往前置包的 `addRemainder` 上挂你自己的补还**，会和农夫乐事的重复。
  原版的、农夫乐事的带容器原料（奶桶、蜂蜜瓶、奶瓶、熟米饭、番茄酱……）本来就在表里，不用登。有序配方照旧交给 `result` 数组：站点照它给，
  农夫乐事不另还（没写 `result` 数组的有序配方站点上和原版工作台上一样不还）。做完原样留下原料的（JE 面团配方留水桶）只有农夫乐事自己的配方认，
  你的无序配方里的水桶在站点上按表还空桶。1.0.6 起才这样（[API-CHANGELOG.md](API-CHANGELOG.md) 的 hostVersion 1.0.6 那一条）；没有能力名，
  要依赖它就比 `hostVersion`（比 `(1, 0, 5)` 新）。
- **厨锅配方的缺省容器**：登记厨锅配方没写 `container` 时，成品在这张表里就要那件当容器（JE 的 `CookingPotBlockEntity.getContainer`）。
  这一条是登记配方那一刻算的：**先登记剩余物，再登记配方**（或者在配方里写明 `container`）。
- 只在服务端登记（客户端 `server_only`）；写法不对 `invalid_name`。随表同步给客户端（约 5 秒，`ext.recipes.syncToClients()` 现在就发）。

`remainderOf(物品, pot=False)`：这件东西（物品字典、`(物品名, aux)` 或物品名，字典照 §11.5 的 `item` 查）用掉以后剩下什么，物品名或 `None`。
不给 `pot` 是工作台、砧板按的那张；`pot=True` 是厨锅按的：再加 JE 厨锅另认的几样（`INGREDIENT_REMAINDER_OVERRIDES`：鱼桶、细雪桶剩空桶，
原版的炖菜和汤剩碗，药水、附魔之瓶剩玻璃瓶）。做自己的合成剩余物（工作台还容器）时问它，别把农夫乐事的物品写死在自己的表里。

### 6.5 村民的食物：registerVillagerFood（能力 `villager_food`）

```python
if ext.hasCapability("villager_food"):
    ext.registerVillagerFood("corn_delight:corn")
```

JE 里模组把自己的作物加进 `Villager.WANTED_ITEMS`（会捡）和 `FOOD_POINTS`（算食物点数），农夫乐事给卷心菜、番茄、洋葱、稻米就是这么做的，
玉米乐事 1.20.1 用 mmlib 的 `VillagerUtils.addFoodToVillage(玉米, 1)`。基岩版村民捡什么、分什么给别的村民是实体组件 `minecraft:shareables`，
农夫乐事运行时读村民生效的定义、在三处（务农的 `behavior_peasant`、不务农的 `behavior_non_peasant`、农民上班的 `work_schedule_farmer`）
照**胡萝卜那一项的写法**（想要几个、多出几个分出去，三处的数量不一样）接上自己的作物，读回现值、和别的模组加的合并以后再发（不整份覆盖原版村民）。
`registerVillagerFood` 把你的物品接进同一份补丁：之后出现的村民、换了日程（上班、回家……）的村民都带上它；登记之前已经补过的村民等它下一次换日程或重新加载。

- 只做"吃的"（捡、分给别的村民）。繁殖意愿的食物点数（JE 的 `FOOD_POINTS`，够 12 点才愿意繁殖）、农民种什么（JE 的 `minecraft:villager_plantable_seeds`）
  在基岩版的引擎里：`behavior.make_love`、`behavior.harvest_farm_block` 没有物品字段，农夫乐事自己的作物也做不到。
- 名字写 `命名空间:名字`，写法不对 `invalid_name`；只在服务端（客户端 `server_only`）；再登记不重复加，照样 `ok`。返回 §4 的字典。
- 别自己给村民 `AddActorComponent` 打 `minecraft:shareables`：两家照定义整份打会互相盖掉，交给这里合并。

### 6.6 蜜蜂的花：registerBeeFlower（能力 `bee_flowers`）

```python
if ext.hasCapability("bee_flowers"):
    ext.registerBeeFlower("corn_delight:wild_corn", False)                # 只登记方块：蜜蜂去采，物品不吸引、不能拿来繁殖（JE 玉米乐事 1.2.11 的野生玉米）
    ext.registerBeeFlower("mymod:daisy")                                  # 方块和物品同名，两样都算
    ext.registerBeeFlower("mymod:pink_bell", "mymod:pink_bell_item")      # 方块和物品不同名
```

JE 里蜜蜂认花靠标签：方块标签 `minecraft:flowers`（包括 `small_flowers`、`tall_flowers`）决定它找哪些方块采蜜，物品标签 `minecraft:flowers`
决定什么能吸引它、拿来繁殖（`Bee.isFood`）。农夫乐事把六种野生作物放进 `small_flowers`、野生稻放进 `tall_flowers`（方块、物品两个标签都放）；
玉米乐事 1.2.11 的野生玉米只在方块标签 `small_flowers` 里，物品不在任何花的物品标签里：蜜蜂会去采，拿着它不吸引蜜蜂、也不能拿来繁殖——这种写 `物品名=False`。
基岩版的蜜蜂是实体组件：农夫乐事运行时读蜜蜂生效的定义，**照虞美人那一项的写法**在四处接上野生作物——找花采蜜的 `minecraft:behavior.move_to_block`
（`target_blocks`）接方块，吸引（`minecraft:behavior.tempt`）、繁殖（`minecraft:breedable`）、喂小蜜蜂（`minecraft:ageable`）接物品；
找蜂巢的那个 `move_to_block` 里没有虞美人，不接。读回现值、和别的模组加的合并以后再发（不整份覆盖原版蜜蜂）。
`registerBeeFlower` 把你的方块和物品接进同一份补丁：之后出现的蜜蜂、换了组件组（找花、回巢、长大……）的蜜蜂都带上它；登记之前已经补过的蜜蜂等它下一次换组或重新加载。

- `物品名` 不给就和方块同名（方块物品）；给 `False` 只登记方块（只进找花的 `move_to_block`，不进吸引、繁殖、喂小蜜蜂）：照你的 JE 原作，
  物品也在花的物品标签里才给物品。只管蜜蜂：JE 的这几个标签别的用处（末影人搬方块、花盆……）不在这里。
- 两个名字都写 `命名空间:名字`，哪个写法不对都是 `invalid_name`，什么都不改；只在服务端（客户端 `server_only`）；再登记不重复加，照样 `ok`。
  返回 §4 的字典，`"id"` 是方块名。
- 别自己给蜜蜂 `AddActorComponent` 打这几个组件：两家照定义整份打会互相盖掉，交给这里合并。

### 6.7 下游的柜子（能力 `cabinets`）

没有登记方法：在你自己行为包的 `netease_tags` 里把柜子登记进**方块标签** `farmersdelight:cabinets/wooden`（木头的；JE 的 `farmersdelight:cabinets`
只用 `#` 引它，农夫乐事问的是 `farmersdelight:cabinets`，两个登记哪个都行），农夫乐事就把它当橱柜（JE 里下游的柜子也是 FD 的 `CabinetBlock`）：

```json
{"type": "block", "identifier": "farmersdelight:cabinets/wooden", "items": ["crabbersdelight:palm_cabinet"]}
```

| 方块是什么样的 | 农夫乐事替它做的 |
| --- | --- |
| 箱子式方块（`netease:block_chest`），新格式（`format_version` 1.21.90）带方块态 `arris:facing`（`north` / `south` / `west` / `east`）和 `arris:open`（`0` / `1`），照农夫乐事自己的 11 种橱柜做 | 全套：第一个人打开、最后一个人离开时响木桶的开 / 关声（在柜门那一面），`arris:open` 换成 1 / 0；玩家放下时照引擎给的 `facing_direction` 写 `arris:facing`（柜门朝着他）；随机刻里没人开着却还开着门的换回关门（方块 JSON 要写 `netease:random_tick`，`tick_to_script` 为真）；右键占交互冷却；活塞推不动、粘性活塞拉不走 |
| 没有这两个方块态（旧格式的箱子式方块） | 只有开 / 关声（柜门那一面照 aux 读：旧格式的 aux 就是 `facing_direction`）、交互冷却、活塞推不动；样子归引擎 |

- 改方块态一律"先把 27 格取出来、改、原样放回"（新格式的箱子式方块直接 `SetBlockStates` 会把东西倒出来，见 ARCHITECTURE「橱柜的朝向和开着门的样子」）：
  别自己改这两个方块态；开着门的样子（`arris:open` 为 1 的那面贴图）、柜门画在哪一面（按 `arris:facing` 的 permutation）是你的方块 JSON 的事。
- 声音的开 / 关靠客户端的箱子界面事件，客户端也按这个方块标签认（远端的客户端也认得到，只追加进兼容入口 `cabinetList` 的不行：那张表不同步）。
- 兼容入口的 `cabinetList` 照旧算橱柜，规则一样（带不带那两个方块态）。
- 同时登记同名的**物品标签**（JE 的 `farmersdelight:cabinets/wooden` 物品标签，给别的模组认），农夫乐事不读它。

### 6.8 刀杀多掉什么：ext.knifeDrops（服务端，能力 `knife_drops`、`knife_drops_any_killer`）

```python
if ext.hasCapability("knife_drops"):
    ext.knifeDrops("minecraft:cow")                                # [("minecraft:leather", 1)]
    ext.knifeDrops("minecraft:pig", burning=True, looting=2)       # 70% 是 [("arris:smoked_ham", 1)]，不然 []
    ext.knifeDrops("minecraft:zombie")                             # []：刀杀没有额外掉落
```

拿刀打死牛、马、鸡、兔、蜘蛛、潜影贝、猪、疣猪兽时，农夫乐事在掉落后面多加皮革、羽毛、兔子皮、线、潜影壳、火腿（JE 的 `scavenging_*` 战利品修改器：
只看击杀者的主手，玩家、女仆、拿着刀的僵尸都算，射出来的箭、三叉戟算射它的那个）。
这里把它自己用的那张表、那套概率露出来，**掷一次、只给答案**：你自己改掉落时用（下界乐事的盗猎照"被拿着燧石刀的猪灵蛮兵打死"再掷一遍），
不用抄一份表，表改了也跟着变。

- 回答 `[(物品名, 个数), ...]`，没有是 `[]`；火腿按概率（猪 50%，抢夺每级加 10%；疣猪兽必掉），`burning` 为真时是烟熏火腿。
- 不看是谁、拿什么打的，也不看游戏规则、是不是幼年：JE 的幼年动物不掷战利品表，农夫乐事自己也不给幼年的加，你问之前一样要判。
- 真拿着刀打死的，农夫乐事自己已经加过了（`EntityDieLoottableServerEvent`），别再加一遍。**击杀者不是玩家时先看能力 `knife_drops_any_killer`**：
  有就是加过了；没有的是 1.0.7 及以前，那时只给玩家加，要的话你自己补。写成一句：
  `added = heldKnife and (killedByPlayer or ext.hasCapability("knife_drops_any_killer"))`，`added` 为假才问 `ext.knifeDrops`。
- 不认识的生物、参数不对、客户端都是 `[]`，不抛。

### 6.9 砧板上、手上画成平面图：registerFlatDisplay（两端，能力 `flat_displays`）

```python
if ext.hasCapability("flat_displays"):
    ext.registerFlatDisplay("mymod:coconut", "mymod:coconut_look")     # 引擎画成立体模型或薄片的：换成另一件平面物品来画
    ext.registerFlatDisplay("mymod:wild_corn")                         # 引擎已经画成一张平面图的：画它自己
```

JE 里有的方块物品是一张图（物品模型是 `item/generated`：野生作物、菌落、椰子……），摆在砧板上像食物一样平躺，拿在手上也是一张图。
基岩版的物品类型（`itemType`）都是 `block`，农夫乐事分不出来，没登记的一律当方块立着。登记以后，砧板上（沉浸式交互前置的砧板站点、没开站时的世界展示、
没装前置包的砧板都算）平躺着画，在农夫乐事的四个站点里拿在手上照平面物品画。只换画出来的样子：板上存的、切的、取回的、掉的都还是它自己。

怎么登看引擎把这件方块物品画成什么（掉在地上、拿在手里的样子）：

| 你的方块 | 引擎画成 | 怎么登 |
| --- | --- | --- |
| 新格式（`minecraft:geometry`，写没写 `minecraft:item_visual` 都一样）；网易方块模型（`netease_model`）没写 `item_texture` 的 | 立体模型，或者一张立着的薄片 | 另做一件只用来显示的平面物品，图标用 JE 物品模型的 `layer0` 那张贴图，`"register_to_create_menu": false` 不进创造栏；第二个参数写它 |
| 网易方块模型的 `description` 写了 `item_texture` 的 | 一张平面图，整体抬高 0.2 格（和原版的花一样） | 不用另做物品，只写物品名；抬高的那段农夫乐事摆的时候扣掉 |

- 写在两端各自的 ready 回调里都行；只在服务端登的随表同步到客户端，那之前已经画好的砧板收到以后重画一遍。两端各登一次、再登记同样的都照样 `ok`，登记成别的就换成新的。
- 你的配方用到的原版东西也一样：原版的花、蘑菇、菌、菌索、缠怨藤、竹子、海泡菜、海草、发光地衣、垂根农夫乐事自己带着（`Shared/Data/FlatBlockItems`），别的（珊瑚、玫瑰丛……）
  引擎已经画成平面图，只写物品名登一遍。农夫乐事已经带着的再登一遍也没关系。
- 比物品名，不看 aux。两个名字都写 `命名空间:名字`，哪个写法不对都是 `invalid_name`，什么都不改；有没有显示用的那件物品这里不核对，名字写错了就画不出来。
  返回 §4 的字典，`"id"` 是物品名。
- **切口按整格算**：刀口的虚线、切开的缝照图标的轮廓走，轮廓是农夫乐事离线从自己的和原版的贴图里读出来的（`Shared/Data/ItemMasks.py`），你的物品没有，
  按 16×16 的整格画：线从图标的一边画到另一边，比 JE 长一点。切法、产物不受影响。
- 沉浸式交互前置自己的站点（工作台、熔炉……）不看这张表。
- 显示用的那件不进创造栏，但装着 arrisJei 时玩家打开"显示隐藏物品"还看得到它；不想让它出现就登进 arrisJei 的 `addForceHiddenItems`。
- 登得对不对：`Server/Debug/McdkFlatDisplayTest` 把登记的每一件（和农夫乐事自己带着的 18 种：12 种原版东西、6 种整盘的大菜）、三块对照摆在砧板上排开，并核对物品有没有定义（源码里有，发布包里没有）。

---

## 7. 标签：ext.tags（两端，只读）

```python
tags = ext.tags
tags.RAW_BEEF                                  # "common:raw_beef"：词表里每个标签都有一个名字常量（TAGS.md）
tags.has("mymod:steak", tags.RAW_BEEF)         # 这件物品带不带这个标签
tags.itemsOf(tags.TOMATO)                      # 标签现在的全部成员（元组：农夫乐事词表里的在前，别的模组登记的接在后面）
tags.tagsOf("mymod:steak")                     # 这件物品的全部标签（frozenset），可以给 aux
tags.blockHas("mymod:hot_rock", tags.HEAT_SOURCES)
tags.blocksOf(tags.HEAT_SOURCES)
tags.generation()                              # 答案可能变了就加一：按标签建了索引的，拿它判断要不要重建
tags.names()                                   # 词表里的物品标签名，排好序
```

农夫乐事所有"按标签认"的地方问的都是这一份答案。引擎的标签读不全时（远端客户端进世界之前）按农夫乐事的词表答，`generation()` 变了说明答案可能变了。

名字常量是标签名冒号后那段的大写，`/` 换成 `_`（`common:raw_beef` → `RAW_BEEF`、`farmersdelight:heat_sources` → `HEAT_SOURCES`、
`farmersdelight:cabinets/wooden` → `CABINETS_WOODEN`、`farmersdelight:mineable/knife` → `MINEABLE_KNIFE`）。JE 农夫乐事的分类标签（`farmersdelight:feasts`、
`pies`、`wild_crops`、`mushroom_colonies`、`cabinets`、`cabinets/wooden`）照 JE 物品、方块各一份，同一个常量既能给 `has` / `itemsOf`，也能给
`blockHas` / `blocksOf`。例外两个：
团队规范的 `"common:egg"` 叫 `ANY_EGG`（`EGG` 是原版的 `"minecraft:egg"`，农夫乐事的鸡蛋格子读它），农夫乐事的老标签 `"arris:knife"` 叫 `LEGACY_KNIFE`。
`common:` 物品标签一律单数（团队 2026-11-26 定：模组的 `common:` 物品标签都用单数），常量也就是单数：`SEED`（`"common:seed"`）、`CROP`、`FLOWER`、
`CABBAGE_SEED`、`TOMATO_SEED`、`MUTTON_CHOP`……；照 JE 原名的 `farmersdelight:` 标签不在此列（`HEAT_SOURCES`、`MEALS`）。

---

## 8. 最小模板

```text
mymod_bp/
├── pack_manifest.json           # 不用声明依赖农夫乐事：运行时看事件来不来
├── netease_tags/                # 可选：把你的番茄、刀……登记进 common: 标签（TAGS.md）
├── farmersdelight_recipes/      # 可选：配方 JSON（RECIPE-JSON.md）
│   └── mymod/cooking/tomato_stew.json
└── mymodScripts/
    ├── modMain.py
    └── FarmersDelightLink.py    # §1.1 或 §1.2 的系统
```

```python
# 服务端的登记代码
def register(ext):
    recipes = ext.recipes
    if ext.hasCapability("cooking_recipes"):
        recipes.createBuilder("mymod:cooking/tomato_stew", "cooking") \
            .ingredient("#common:tomato").ingredient("#common:tomato").ingredient("mymod:tofu") \
            .output("mymod:tomato_stew").container("minecraft:bowl").register()
    if ext.hasCapability("cutting_recipes"):
        recipes.createBuilder("mymod:cutting/tofu", "cutting") \
            .ingredient("mymod:tofu_block").tool("knife").output("mymod:tofu", count=4).register()
    if ext.hasCapability("knives"):
        ext.registerKnife("mymod:jade_knife")      # 更好的做法：netease_tags 里登记进 common:knife
```

---

## 9. 常见问题

**问：ready 里登记的配方，玩家的客户端什么时候有？** 玩家进服时表同步一次发过去。进服之后改的，调 `syncToClients()` 或等 5 秒。

**问：我用兼容入口（旧接口）加的配方，新接口查得到吗？** 查得到，ID 是 `legacy:` 开头的派生 ID（§5.2），也能删。

**问：怎么改农夫乐事自带的一道菜？** 用它的 `farmersdelight:` ID 覆盖：`getRecipeById` 拿到 JSON，改了交回 `registerFromJson`。
别的模组用兼容入口（`AddCookingPotRecipe`）给这道菜加的写法，覆盖之后照样留着（接在新行的 `Recipe` 后面），和谁先加载无关；
覆盖时换了成品就不接：那几种写法是按成品名加给原来那道菜的，接过来就成了做新成品的写法。

**问：一个标签里没有成员会怎样？** 那一格什么都不收，这条配方配不上；不报错。等有模组登记了成员（或玩家装了那个模组）就能配。

**问：我的模组给农民、渔夫、流浪商人加交易，能交给农夫乐事合并吗？** 不能，没有这个接口，以后也加不了：
基岩版的交易表是行为包里的文件（`trading/economy_trades/<职业>_trades.json`），引擎只在进世界时读一次被实体定义引用的那几张，
同一路径几个包都有时只用包栈最上面那一份、整份替换，不合并；脚本没有给村民、流浪商人添一笔交易的接口（网易 3.10 的 ModAPI 只有读 / 改交易等级），
运行时换交易组件的路径也只能换成另一张整表。农夫乐事自己整份覆盖了原版的 `farmer_trades.json`（农民收洋葱、番茄、卷心菜、稻米）和
`wandering_trader_trades.json`（流浪商人卖卷心菜种子、番茄种子、稻米、洋葱），照原版原样抄来、只在末尾加（`tools/gen_vanilla_overrides.py`）。
所以：别再覆盖这两张（会把农夫乐事的交易整个换掉，看包的先后谁赢）；要加交易的职业农夫乐事没碰过（渔夫……），覆盖它照样是"谁在上面谁赢"，
和别的同样覆盖它的附属包撞了只能留一家。JE 那几笔交易实在要，只能几个附属包商量好由一家出整表，或者干脆不做、写进你自己的"和 JE 的出入"。

**问：为什么不像机械动力那样在 ready 之后冻结？** 农夫乐事的表从旧接口起就一直允许随时追加，表同步每 5 秒比一次；没有哪里要在某一刻之后才建好的缓存。

---

## 10. 从机械动力过来

对接过机械动力（arrisCreate）扩展接口的，大部分照搬；不一样的地方：

| 机械动力 | 农夫乐事 | 说明 |
| --- | --- | --- |
| `ListenForEvent("arrisCreate", "ExtensionApi", "ServerExtensionApiReady", ...)` | `ListenForEvent("arrisFarmersDelight", "ExtensionApi", "ServerExtensionApiReady", ...)` | 载荷一样：`extension`、`side`、`apiVersion`（§2） |
| `ext.hasCapability`、`ext.hostVersion`、`ext.apiVersion` | 一样 | 能力名各是各的（§3） |
| ready 的处理函数一返回就冻结 | 不冻结 | 表一直是活的，进服之后改了调 `syncToClients`（§1.3、§5.8） |
| `ImportModule("arrisCreateScripts.Api.ExtensionApi").getExtensionApi(side)` | `ImportModule("arrisFarmersDelightScripts.Api.ExtensionApi").getExtensionApi(side)` | 兜底入口，写法一样（§1.4） |
| 行为包的 `create_recipes/` | 行为包的 `farmersdelight_recipes/` | 一个文件一条、能写注释。没写 `id` 时机械动力落进 `create:<路径>`，这里取第一层目录当命名空间（RECIPE-JSON.md §1） |
| `createBuilder(id, "milling")`、`ingredient(item, count, data)`、`ingredientTag(tag, count)`、`output(item, count, data, chance)`、`processingTime(t)` | `createBuilder(id, "cooking")`，`ingredient` / `ingredientTag` / `output` 的写法一样，时间是 `cookingTime(刻)` | 厨锅一格一件：`count=2` 是两格；位置参数是这一格的几个选项（§5.3） |
| `register()` 返回配方对象，格式不对抛 `ValueError` | `register()` 返回 `{"ok", "error", "id"}`，从不抛 | 看 `ok`（§4） |
| `registerFromJson(文本)`，失败返回 `None` | `registerFromJson(文本或字典)`，返回回答字典 | 字典不用先 `json.dumps`（§5.4） |
| JSON 的 `results`、`processingTime` | 厨锅、营火写 `result`，砧板的 `result` 是列表；时间写 `cookingtime`（`cookingTime` 也认） | 照 JE 农夫乐事的写法（RECIPE-JSON.md） |
| `"minecraft:wool:3"`、`{"id": ...}` | 一样认 | RECIPE-JSON.md §3 |
| `getRecipeById` / `getRecipesOfType` 给配方对象 | 给 JE 配方 JSON 的样子（带 `"id"`） | 改几个字段交回 `registerFromJson` 就是覆盖（§5.5） |
| `findRecipe(类型, 物品, data)` | `findRecipe(类型, 物品, aux)`：砧板、营火；厨锅用 `matchCooking` | §5.5、§5.7 |
| `removeRecipe` 返回布尔，`removeAllOfType` | `removeRecipe` 返回回答字典；没有 `removeAllOfType` | 厨锅删了留墓碑（§5.6） |
| 客户端调 `ext.recipes` 的任何方法抛 `RuntimeError` | 客户端能查；登记类的答 `server_only`，不抛 | 两端可以共用一份登记代码（§4） |
| `syncToClients(类型, ID)`、`onRecipesChanged(handler)` | 一样 | 不调也会在 5 秒内补发（§5.8） |

---

## 11. 设备：ext.devices（服务端）

读厨锅、砧板、煎锅、炉灶的状态，替**不是玩家的执行者**（车万女仆的女仆这类）放料、取东西、切菜。只有状态（`view`）和意图级动作
（`insert` / `extract` / `operate`）：没有"点一下"那种点击级的接口，也没有"下一步做什么"的提示。另有一个只读查询 `isHeated`：某一格下面热不热；
和一个给下游炉灶用的 `replaceStove`：把一座炉灶换成另一座（换火），东西带过去。

| 能力名 | 接口 |
| --- | --- |
| `device_state_query` | `ext.devices.blocks()`、`ext.devices.view(blockPos, dimensionId)`（§11.2、§11.3） |
| `device_intents` | `ext.devices.insert` / `extract` / `operate`（§11.5） |
| `heat_query` | `ext.devices.isHeated(blockPos, dimensionId)`（§11.4） |
| `stove_replace` | `ext.devices.replaceStove(blockPos, dimensionId, newBlockName)`（§11.9） |

### 11.1 约定

- 坐标 `blockPos` 是 `(x, y, z)` 三个整数（列表也收），`dimensionId` 是整数；所有维度都能用。
- 物品是引擎的物品字典 `{"newItemName", "newAuxValue", "count", ...}`，可以带 `userData`、`enchantData`、`durability`、`customTips`、`extraId`……，原样保留。
- 只读接口返回新的字典 / 列表，查不到返回 `None`（`isHeated` 是 `False`），不抛异常。
- 动作返回字典，**判断成败只看 `ok`**，原因码以后可能新增（§11.6）。入参不对回 `bad_args`；农夫乐事内部出错打一条带调用栈的日志（前缀 `[arrisFarmersDelight]`）、
  回 `internal`，异常不抛给你。
- 只在服务端。客户端的 `ext.devices`：`view` / `blocks` 回 `None`，`isHeated` 回 `False`，动作和 `replaceStove` 回 `server_only`，都不抛。
- **不用等 ready**：农夫乐事的服务端模块一导入就把实现交进门面，所以在你自己的 `LoadServerAddonScriptsAfter` 里主动导入（§1.4）拿到的 `ext.devices`
  马上能用（别的模组的 `LoadServerAddonScriptsAfter` 和农夫乐事的谁先谁后没有保证）。实现还没交进来的时候（只导入了 Api 包的离线测试）
  `view` / `blocks` 回 `None`、`isHeated` 回 `False`、动作和 `replaceStove` 回 `unavailable`。

### 11.2 blocks()

```python
ext.devices.blocks()
# {"cooking_pot": ["arris:cooking_pot"], "cutting_board": ["arris:cutting_board"], "skillet": ["arris:skillet"],
#  "stove": ["arris:stove", "arris:stove_extinguish"]}
```

设备代码认的全部方块，每次给新字典。煎锅是放在地上的那个方块；炉灶是农夫乐事认的全部灶方块：点着的（`StoveList`，`ext.registerStove` 登记的也在）
和熄着的（`arris:stove_extinguish`，`registerStove(..., unlit=...)` 登记的熄灭版也在，§6.3）。拿它按调色板扫附近的方块，再逐个 `view`。

### 11.3 view(blockPos, dimensionId)

这一格设备现在的状态（新字典）。返回 `None`：这一格不是上表的方块；区块没加载；入参不对；方块实体数据读不到（炉灶刚点着 / 熄灭、换方块带过去的东西
还没写进新方块实体的那一刻也算，通常不到一刻）。**读状态没有副作用**：不写存档、不弹提示、不建任何状态。

共同的键：`kind`（`"cooking_pot"` / `"cutting_board"` / `"skillet"` / `"stove"`）、`block`（方块名）、`pos`（元组）、`dimensionId`、
`idle`（空闲：能从头开始一单，各设备的定义在下面）。

**cooking_pot**

| 键 | 含义 |
| --- | --- |
| `heated` | 下面有没有热源：就是 `isHeated(这一格)`（§11.4，和锅自己判的同一条规则） |
| `inputs` | 6 个原料格，列表长度恒为 6，空格是 `None` |
| `container` | 容器格（6 号）的物品，空是 `None` |
| `output` | 成品格（7 号）的物品，空是 `None` |
| `pending` | 煮好了、还没装进容器的成品（预览槽，带 count），没有是 `None` |
| `cooking` | 正在煮：`{"result": 一份的成品物品字典, "recipeId": 配方 ID, "remaining": 这一份还剩几秒, "total": 一份几秒, "container": 盛这道菜要的容器 (物品名, aux) 或 None}`；没在煮（没热源、料对不上、预览槽被别的菜占着、成品放不下、锅在等沉浸式交互前置的厨师搅）是 `None` |
| `match` | 现在的原料会煮成什么（`ext.recipes.matchCooking` 的样子，§5.7），对不上任何配方是 `None` |
| `idle` | 6 个原料格、预览槽、成品格都空（容器格不算：看 `container` 自己决定） |

煮的规矩照锅自己的：同一格叠 N 个就煮 N 份，每份依次 `total` 秒（配方的时间乘整合包配置的倍率）；煮好进预览槽，容器格有对的容器（只比物品名）时
一份一份转进成品格。用这里的动作放进去的料不算厨师手放的（和漏斗放的一样），照农夫乐事原样一份一份煮，不用搅；同一步里厨师也在工位手放了料、
或者你取空又放回一样多，也都按自动放进来的算（整锅照原样煮，不会让你放的料等勺子）。锅里只有厨师手放的料、他站在工位上等着搅的时候，
锅不往前煮，`cooking` 是 `None`。

**cutting_board**

| 键 | 含义 |
| --- | --- |
| `item` | 板上的东西（带 count），空是 `None` |
| `carved` | 板上的是不是插着展示的工具（玩家潜行插上去的那种）；插着的不能切 |
| `recipe` | 板上这件东西按哪条切（`ext.recipes.findRecipe("cutting", ...)` 的样子，§5.5），切不了、空着、插着工具是 `None` |
| `recipes` | 板上这件东西能按哪几条切（`ext.recipes.findRecipes("cutting", ...)` 的样子，第一条就是 `recipe`；同一样原料几条配方各用各的工具，§5.2），切不了、空着、插着工具是 `[]`（能力 `cutting_by_tool`） |
| `idle` | 板上什么都没有（沉浸式交互前置的砧板站点摆着菜的层时也不算空闲） |

**skillet**（放在地上的煎锅）

| 键 | 含义 |
| --- | --- |
| `heated` | 下面有没有热源：就是 `isHeated(这一格)` |
| `waterlogged` | 含水（含水的煎锅不能煎、不收东西） |
| `item` | 锅里那一叠（带 count），空是 `None` |
| `result` | 锅里的东西煎成什么（物品字典，count 1），空、煎不了是 `None` |
| `remaining` / `total` | 当前这一件还剩几秒、一件几秒（锅里那件煎锅带火焰附加时按附魔算）；空、煎不了是 `None`；沉浸式交互前置的厨师颠过的那一锅（两面分开煎、等人颠）也是 `None` |
| `idle` | 锅里什么都没有 |

**stove**

| 键 | 含义 |
| --- | --- |
| `lit` | 点着没有（熄着的是 `arris:stove_extinguish`） |
| `covered` | 上面那格盖住了烤架（锅、煎锅、砧板、地毯、下半砖……；上半砖、开着的活板门不算），盖住了放不上去，烤架上原有的东西也会掉出来。只有照 JE 判盖住的炉灶才会是 `True`（农夫乐事自己的、`registerStove(..., coverCheck=True)` 登记的，§6.3），别的炉灶一直是 `False` |
| `slots` | 6 个烤位，列表长度恒为 6；每个是 `{"item": 物品字典或 None, "result": 烤成什么或 None, "remaining": 秒或 None, "total": 秒或 None, "done": 烤好了还留在烤位上}`。`remaining` / `total` 只对照原样烤的那件有数（一件 30 秒，熄着时往回凉）；`done` 只在沉浸式交互前置的手动翻面模式里出现（那种烤位 `remaining` / `total` 是 `None`） |
| `free` | 空烤位个数 |
| `idle` | 6 个烤位都空 |

### 11.4 isHeated(blockPos, dimensionId)

```python
ext.devices.isHeated((x, y, z), dimensionId)    # True / False
```

这一格下面热不热，规则和厨锅、煎锅判自己热不热的**完全一样**（JE 的 `HeatableBlockEntity.isHeated`）：正下方是热源；或者正下方是导热方块
（漏斗，或带 `farmersdelight:heat_conductors` 标签的）、再往下一格是热源。什么算热源见 §6、§6.1 和 TAGS.md：名单 `CanProvideHeatBlockList`、
标签 `farmersdelight:heat_sources`（有点燃状态的要点着：营火看 `extinguished`，炉灶熄着的是另一个方块）、带状态条件登记的（盛着熔岩的炼药锅……）；
只在 `farmersdelight:tray_heat_sources` 里的方块不算（那个标签只管画不画托盘）。
**这一格本身是什么方块都行**，不要求是农夫乐事的设备：做自己的锅、茶壶的模组拿它问"我下面热不热"，判法就和农夫乐事的锅一致。
区块没加载、入参不对是 `False`；客户端、实现还没交进来时也是 `False`，都不抛。`view` 里厨锅、煎锅的 `heated` 就是它。

### 11.5 insert / extract / operate

```python
insert (actorId, blockPos, dimensionId, action, item=None, count=1, simulate=False, slot=None)
extract(actorId, blockPos, dimensionId, action, count=None, simulate=False, slot=None)
operate(actorId, blockPos, dimensionId, action, item=None, simulate=False)
    -> {"ok": bool, "moved": int, "items": [物品字典, ...], "result": str 或 None, "error": str 或 None,
        "said": [unicode, ...], "swing": bool, "toolDamage": int, "experience": float}      # 九个键总是都在
```

**物品只走字典模式**：`item` 是执行者手上那件东西的物品字典，农夫乐事**不改**这个字典；`moved` 是从它身上用掉几个，你自己扣。
取出来的、切出来的东西全进返回值的 `items`（同样的东西叠在一起，每叠不超过它的堆叠上限）。执行者可以是任何活着的实体（女仆、玩家……），
农夫乐事不碰执行者的背包和手，也不替他挥手。

入参：

- `item`：物品字典，`newItemName` 是字，`newAuxValue` 是整数（可以不写），`count` 是正整数（不写算 1），`durability` 是整数（可以不写），
  `enchantData` 是 `[(附魔编号, 等级), ...]`、`modEnchantData` 是 `[(名字, 等级), ...]`（元组、列表都收，可以不写）；整个字典嵌套不超过 32 层、
  不超过 4096 个值。写得不对就是 `bad_args`（砧板切菜要拿耐久、附魔算这一刀的磨损和时运，写错的在门口挡掉，不会切到一半才出错）。
  `ext.recipes.toolFits` 的物品字典也照这个查（§5.10）。
- `count`（insert）：这次最多放几个，正整数；手上那件不够时放到用完为止（用完了停下不算错）。`count`（extract）：最多取几个，`None` 是全部。
- `slot`：只有 `pot.ingredient` 收（0–5）；别的动作给了 `slot` 回 `bad_args`。
- `simulate=True`：只算这一下会怎样，不改任何东西、不出声、不发广播；`moved` / `items` / `error` / `said` 是预测值，算不算数以真做为准。
  切菜的随机产物给期望（按概率的期望四舍五入），`toolDamage` 不掷耐久附魔（有耐久就是 1），取成品的 `experience` 给不掷零头的期望。

**门**（按顺序，第一个不过的就是 `error`）：

1. 入参（坐标、维度、执行者不是字、action 不是字、item 不是物品字典或写得不对、count 不是正整数、slot 不对……）→ `bad_args`
2. 这一格不是设备（不是 `blocks()` 的方块、区块没加载、方块实体数据读不到；炉灶刚换过方块、带过去的东西还没写进来）→ `not_a_device`
3. action 认不出、和这种设备对不上 → `bad_action`
4. 执行者不存在 / 死了 → `denied`
5. 执行者不在 `dimensionId` → `wrong_dimension`
6. 执行者脚下到方块中心超过 7 格 → `too_far`

**结果**：

- `ok`：insert / extract 至少做成一个时为真；operate 做成时为真。**`ok` 为真时 `error` 也可能有值，表示只做了一部分**
  （要放 3 个、放进 2 个就满了：`ok=True`、`moved=2`、`error="full"`；从厨锅取好几格、取到一半引擎没照做：`ok=True`、`error="internal"`，
  已经取出来的照样在 `items` 里、`moved` 是它们的件数）。`ok` 为假时什么都没改，`error` 是原因。
- 数都按设备里**实际**变了多少算：厨锅的格子写完会读回来核对，引擎没写进去就是 `ok=False`、`internal`（锅里的东西、经验记着的份数都没动），不会按想写的数报成功。
- `moved`：insert 是从 `item` 上用掉几个；extract 是取出的件数；operate 恒为 0（工具不消耗，只掉耐久，见 `toolDamage`）。
- `result`：只有 operate 用，做成时是动作的词（`board.cut` 是 `"cut"`）；别的情况是 `None`。
- `said`：换成玩家来做这一下时农夫乐事会弹的提示（语言文件里的中文，带不带 `§` 颜色码照原文），按顺序收在这里，不发给任何人。
- `swing`：这一下要不要执行者挥手：做成了（放上去、取走、切）是真，没做成（只弹提示的也是）是假。
- `toolDamage`：只有 `board.cut` 用：这一刀给工具掉几点耐久（0 或 1），照砧板自己的规矩（耐久附魔按概率免掉；不会坏的、字典里没有 `durability` 的是 0；
  执行者是创造模式的玩家才不掉）。你自己扣；扣到 0 以下就是碎了（照引擎的约定），农夫乐事不替你放破碎声。
- `experience`：只有 `extract pot.output` 用：这次取走成品，锅里记着的份数该给多少经验——照经典界面从成品格取走给玩家的那一份算法
  （每道菜"煮了几份 × 一份的经验"，整数部分照给、零头按概率进一），记着的份数照常清零（第一次取走时一并给完，之后再取是 0）。
  农夫乐事不生成经验球，你自己决定给谁。其余动作是 0。
- 设备的外观、声音、广播照玩家做同一下时一样更新（放上去的声音、切菜声和碎屑、锅里的显示、炉灶上的显示……），开着厨锅界面的玩家看到的格子跟着变。
  东西先结算、声音和广播最后发：声音、广播出了错只打一条日志，回答照样是做成了的那个（不会东西进了设备、回答却是 `internal`）。

**动作表**

| action | 动词 | 设备 | 做什么 | 常见 error |
| --- | --- | --- | --- | --- |
| `pot.ingredient` | insert | 厨锅 | 把 `item` 最多 `count` 个放进**一个**原料格：给了 `slot`（0–5）放那一格（空的，或者同样的东西叠上去）；没给放序号最小的空格，不往已有东西的格子上叠 | `full`（没有空格 / 那一格放不下）、`occupied`（那一格是别的东西） |
| `pot.container` | insert | 厨锅 | 把 `item` 最多 `count` 个放进容器格（空的，或者同样的东西叠上去） | `full`、`occupied` |
| `pot.output` | extract | 厨锅 | 取成品格里最多 `count` 个（`None` 是全部）进 `items`，`experience` 见上 | `empty` |
| `pot.ingredient` | extract | 厨锅 | 取回原料格（给了 `slot` 只取那一格，没给按格子的先后取全部 6 格）进 `items` | `empty` |
| `pot.container` | extract | 厨锅 | 取回容器格里的东西进 `items` | `empty` |
| `board.item` | insert | 砧板 | 把 `item` 最多 `count` 个放上砧板（空的，或者同样的东西叠上去，叠到堆叠上限）；只收切得了的东西（有砧板配方） | `no_recipe`、`occupied`（插着工具、摆着菜、是别的东西）、`full`、`wrong_item`（数据存不进方块） |
| `board.item` | extract | 砧板 | 取回板上的东西（插着的工具也算）进 `items` | `empty` |
| `board.cut` | operate | 砧板 | 拿 `item`（工具）切一件：按这件工具挑配方（同一样原料几条配方里第一条工具对得上的，和玩家拿它切一样），挑得到才切，板上的东西少一个，这一件的产物（按那条配方的数量和概率）进 `items`，`toolDamage` 是这一刀的耐久 | `empty`、`no_recipe`、`need_tool`（哪一条都不认这件工具、没给工具）、`occupied`（插着的是工具、摆着菜） |
| `skillet.item` | insert | 煎锅 | 把 `item` 最多 `count` 个放进锅里（空的，或者同样的东西叠上去）；只收煎得了的东西（营火配方：表或引擎的） | `wrong_item`（煎不了、数据存不进方块）、`waterlogged`、`occupied`、`full` |
| `skillet.item` | extract | 煎锅 | 取回锅里的那一叠进 `items` | `empty` |
| `stove.item` | insert | 炉灶 | 把 `item` 最多 `count` 个一个一个放进空烤位（一个烤位一件，序号从小到大）；只收烤得了的东西；上面盖住了不放 | `wrong_item`（烤不了、数据存不进方块）、`covered`、`full` |

- 煎锅、炉灶烤好的东西照原玩法弹出来（掉在世界里），接口不另外交给你：自己去捡。煎锅煎好的一件从锅心往上、往侧面带着初速弹出去
  （侧面是锅柄朝向逆时针转 90° 的那一边），炉灶烤好的从灶面正中往上弹出去（带一点随机的横向初速）。沉浸式交互前置的手动翻面模式里，烤好的东西留在烤位上
  （`slots[i].done` 为真），v1 没有取它的动作。
- **厨锅煮完一份用料剩下的空容器**（JE 的 `ejectIngredientRemainder`：牛奶桶用完剩的桶、奶瓶剩的玻璃瓶、番茄酱剩的碗这类）照原玩法掉在世界里：
  从锅心往侧面 0.25 格、离锅底 0.7 格的地方带着一点初速弹出去（往上，往侧面），侧面是锅的朝向（放锅时朝着放它的玩家）逆时针转 90° 的那一边；
  沉浸式交互前置的厨师这一刻正站在这口锅的工位上时交给他。接口不另外交给你，`items` 里没有它：要就自己去捡。
- 炉灶不收熄灭的点火动作；没点着时照样能放（照原玩法），只是不烤：看 `lit`。煎锅没热源时同理看 `heated`。
- 厨锅放进去的料、放进去的容器，锅自己的下一步（每 0.2 秒）才煮、才把煮好的转进成品格。
- 切菜之前想知道身上哪件工具切得了这条配方（板还空着时 `board.cut` 的 simulate 先回 `empty`）：问 `ext.recipes.toolFits`（§5.10，能力 `cutting_tool_check`），
  和这里判 `need_tool` 是同一条规则。

### 11.6 原因码

字符串值永不改，以后可能新增；判断成败只看 `ok`，别只比对已知的这几个。

| 原因码 | 什么时候 |
| --- | --- |
| `bad_args` | 入参不对：坐标、维度、执行者、action 不是字、item 不是物品字典、count 不是正整数、slot 不对 |
| `not_a_device` | 这一格不是设备、区块没加载、方块实体数据读不到（炉灶刚点着 / 熄灭、换方块带过去的东西还没写进新方块实体也算） |
| `bad_action` | action 认不出，或者和这种设备、这个动词对不上 |
| `denied` | 执行者不存在、已死亡 |
| `wrong_dimension` | 执行者不在 `dimensionId` |
| `too_far` | 执行者脚下到方块中心超过 7 格 |
| `internal` | 农夫乐事内部出错、引擎没照做（写进去读回来对不上），记了带调用栈的日志；`ok` 为真时带它是做到一半停下，做成的那部分照样算数 |
| `server_only` | 在客户端调了动作 |
| `unavailable` | 服务端的实现还没交进门面（只导入了 Api 包的离线环境） |
| `full` | 装满了：那一格放不下、没有空格、没有空烤位（放了一部分时 `ok` 为真也会带它） |
| `empty` | 没有可取、可切的东西 |
| `occupied` | 那一格是别的东西；砧板上插着工具、摆着沉浸式交互前置的菜 |
| `wrong_item` | 这里不收这件：煎锅、炉灶煎烤不了；砧板、煎锅、炉灶存不下它的数据（附魔、改名这类存不进方块实体数据的；煎锅、炉灶的 `said` 是空的） |
| `no_recipe` | 砧板：这件东西没有砧板配方 |
| `need_tool` | 砧板：工具不对，或者没给工具 |
| `covered` | 炉灶：上面那格盖住了烤架 |
| `waterlogged` | 煎锅：含水 |
| `not_a_stove` | 换炉灶（§11.9）：要换成的方块不是农夫乐事认的炉灶 |

`replaceStove`（§11.9）不是执行者的动作，回答只有 `ok`、`error` 两个键，用到的原因码是上表里的 `bad_args`、`not_a_device`、`not_a_stove`、`internal`、
`server_only`、`unavailable`。

### 11.7 和玩家做同一下的出入

放料、取东西、切菜和玩家右键是同一段代码（声音、碎屑、广播、计时一样），不一样的地方：

- **厨锅**：格子就是锅的容器格，放料、取东西和漏斗、经典界面里拿放一样，没有声音；从成品格取走时经验交给你（不生成经验球），
  也不记"做过几份"（那是沉浸式交互前置里玩家亲手做菜开星用的）。
- **砧板**：玩家什么都能放上板，这里只收切得了的东西（`no_recipe`）；产物进 `items`，不从板的侧面弹出去；工具不扣耐久，只报 `toolDamage`；
  不算玩家"在砧板上切了东西"（成就）。取下来的东西进 `items`，不进谁的背包；沉浸式交互前置摆着菜的层不动。
- **煎锅**：东西不从执行者手里扣、不往他手里塞；含水时回 `waterlogged`（玩家那一下弹"被水泡着可没法烹饪啊……"，在 `said` 里）。
  数据存不进方块的东西玩家也放不进去（什么也不发生），这里回 `wrong_item`、`said` 是空的；炉灶一样。
- **炉灶**：一次能放好几件（玩家一下一件）；放不上去照 JE 什么也不说（`said` 是空的）。
- 都没有点击冷却：节奏由你掌握。玩家和执行者同时操作同一台设备时以先到的为准，没有预约。

### 11.8 示例

```python
devices = ext.devices
if not (ext.hasCapability("device_state_query") and ext.hasCapability("device_intents")):
    return
# 一单 N 份番茄酱：找一口 idle、heated 的锅
view = devices.view(pos, dim)
if view and view["kind"] == "cooking_pot" and view["idle"] and view["heated"]:
    placed = True
    for stack in plan:                                       # 每格一件原料（女仆背包里那一格的物品字典）
        answer = devices.insert(maid, pos, dim, "pot.ingredient", item=stack, count=N)
        takeFromMaid(stack, answer["moved"])                 # 每一次都按 moved 扣（ok 为假时 moved 是 0）
        if not answer["ok"] or answer["moved"] < N:
            placed = False                                   # 没放够：停下，别再放碗（已经放进去的要就 extract 取回来）
            break
    if placed:
        answer = devices.insert(maid, pos, dim, "pot.container", item=bowl, count=N)
        takeFromMaid(bowl, answer["moved"])                  # 碗也按 moved 扣
# 之后每秒 view：output 的 count 到 N 了（或者 cooking、pending 都是 None）就取
answer = devices.extract(maid, pos, dim, "pot.output", count=N)
giveToMaid(answer["items"])                                  # ok 为真、error 有值（只取出一部分）时 items 照样是你的
addMaidExperience(maid, answer["experience"])

# 切菜：先挑身上切得了的工具（能力 cutting_tool_check，§5.10），板上放卷心菜，一件一件切
recipe = ext.recipes.findRecipe("cutting", "arris:cabbage")
pickKnife = lambda: next((tool for tool in maidTools if ext.recipes.toolFits(recipe["id"], tool)), None) if recipe else None
knife = pickKnife()
answer = devices.insert(maid, boardPos, dim, "board.item", item=cabbages, count=4)
takeFromMaid(cabbages, answer["moved"])                      # 放上去几个就扣几个
while knife and answer["ok"]:
    answer = devices.operate(maid, boardPos, dim, "board.cut", item=knife)
    if not answer["ok"]:
        break                                                # empty：切完了；need_tool：换把刀
    giveToMaid(answer["items"])
    if knife.get("durability") is not None:
        knife["durability"] -= answer["toolDamage"]          # 你的刀，你自己扣（写回它在女仆身上的那一格）
        if knife["durability"] < 0:                          # 降到 0 以下就碎了（照引擎的约定）：拿掉它，换一把
            breakMaidTool(knife)
            knife = pickKnife()

# 自己的茶壶问"我下面热不热"（能力 heat_query）
if ext.hasCapability("heat_query") and ext.devices.isHeated(teapotPos, dim):
    ...
```

### 11.9 换炉灶：replaceStove（能力 `stove_replace`）

```python
ext.devices.replaceStove((x, y, z), dimensionId, "mymod:soul_stove")     # {"ok": True, "error": None}
```

把这一格上农夫乐事认的炉灶换成另一座农夫乐事认的炉灶，和农夫乐事自己点火 / 灭火换方块是同一步：六个烤位上的东西、烤到哪、
沉浸式交互前置的手放进度、朝向（`direction` 状态）原样带过去，换的那一下旧方块的移除不当拆炉灶、东西不掉出来，世界里灶上的东西照常重画。
给"一座炉灶几种火"用：下界乐事的下界炉灶换普通火 / 灵魂火（JE 是一个方块的状态，基岩版是两个方块），换火就是换方块。

- "农夫乐事认的炉灶"就是 `ext.devices.blocks()["stove"]`：`StoveList` 里点着的（`ext.registerStove` 登记的、兼容入口追加的）和登记过的熄灭版（§6.3）。
  点着、熄着之间，两座不同的炉灶之间都能换（普通火点着的换成灵魂火熄着的也行）。先登记两座炉灶，再换。
- 只换方块：不响声、不扣谁的东西，没有执行者（不过 §11.5 的那几道门），不看上面盖没盖住。换火的声音、用掉的东西是你的事；
  点火 / 灭火（打火石、铲子、水桶……）农夫乐事替登记了熄灭版的炉灶做（§6.3），不用走这里。
- 两个方块都照农夫乐事的炉灶写（§6.3）：带方块实体（`netease:block_entity`，`tick: true`）、`netease:face_directional`（`type: direction`，朝向才带得过去）、
  `netease:listen_block_remove`。新方块的方块实体一直建不出来（5 秒）就把东西丢在炉灶的位置，不让它凭空没了。
- 回答 `{"ok": bool, "error": 原因码或 None}`，判断成败只看 `ok`（原因码以后可能新增）：

| error | 什么时候 |
| --- | --- |
| `bad_args` | 坐标不是三个整数、维度不是整数、方块名不是 `命名空间:名字` |
| `not_a_device` | 这一格不是农夫乐事认的炉灶、区块没加载（读到的是空气）、方块实体数据读不到（这时换了，东西会跟着旧的方块实体没了，所以不换） |
| `not_a_stove` | 要换成的方块不是农夫乐事认的炉灶（没登记，或者登记没成） |
| `internal` | 引擎没换成（`SetBlockNew` 答 `False`：区块没加载、离玩家太远……）或者农夫乐事内部出错：什么都没变，打一条带调用栈的日志 |
| `server_only` / `unavailable` | 在客户端调了 / 服务端的实现还没交进门面 |

- 已经是这个方块：`ok` 为真，什么都不做。不是这几个错，`ok` 为真时方块已经换了（同一刻里新方块实体可能还没建好，带过去的东西随后写进去，
  这一刻 `view` 是 `None`、动作回 `not_a_device`，§11.3）；这一刻再换一次也行，接着带那一份。
- 和别的设备接口一样不用等 ready（§11.1）。

```python
# 你自己的换火（比如拿某样东西右键普通火的炉灶，换成灵魂火）：声音、扣东西是自己的事
if ext.hasCapability("stove_replace"):
    answer = ext.devices.replaceStove(pos, dim, "mymod:soul_stove")
    if answer["ok"]:
        playSoulFireSound(pos)
        takeOneFromHand(player)
```

---

## 12. 作物：ext.crops（服务端）

给替玩家种地的模组用（车万女仆的种田模式就靠它收、种农夫乐事的作物）：作物哪一阶算熟、种子怎么种，以及照玩家的规矩种下、收获。
能力 `crop_farming`，只在服务端；客户端的 `ext.crops` 四个方法一律答 `None` / `False`、`registerHandler` 答 `server_only`，不抛。
别的模组能把自己的作物登记进来（§12.1，能力 `crop_handlers`）：调用方照样只问 `ext.crops`，登记进来的作物自动就能收能种。
自己有土的模组（下界乐事的复生土）要催熟上面农夫乐事自己的植物，用 `ext.crops.boost`（§12.3，能力 `crop_boost`）。

```python
if ext.hasCapability("crop_farming"):
    crops = ext.crops
    crops.matureState("arris:cabbages_stage7")                          # {"state": None, "value": None}：熟了、该收
    crops.seedPlanting("arris:rice")                                    # {"crop": "arris:rice_stage0", "soils": [...], "medium": "water"}
    crops.plant("arris:rice", (x, y, z), dimensionId, simulate=True)    # (x, y, z) 是作物那一格：种得下是 True（不动世界）
    crops.harvest((x, y, z), dimensionId, actorId=maidId)               # 收了是 True
```

| 方法 | 做什么 |
| --- | --- |
| `matureState(方块名)` | 熟了、该收的作物给 `{"state": None, "value": None}`——熟不熟写在方块名里（农夫乐事的作物都是：每一阶是一个方块），不用再看方块状态；登记进来的作物要看方块状态时，`state` 是状态名、`value` 是最小值（状态 ≥ `value` 算熟：你找活时照这条判那一格，`harvest` 交出去之前门面也现读核对一遍）；一种方块有几个成熟状态的另带 `"anyOf": [{"state", "value"}, ...]`（任一条够了就算熟，`state` / `value` 是其中一条；能力 `crop_mature_states`，§12.1）。没熟、没人收、名字写法不对是 `None`。每次给一个新字典 |
| `seedPlanting(种子名)` | 这颗种子怎么种：`{"crop": 种成的方块, "soils": [能种的土壤方块名], "medium": "air" 或 "water"}`；没人种的是 `None`。每次给新的字典、列表 |
| `plant(种子名, 作物那一格, 维度, simulate=False)` | 照玩家种的规矩在那一格种下：下面一格是这颗种子的土壤、这一格是它的介质（空气 / 水源）、要看光的作物这一格的原始亮度确定得到 8（JE 的 `canSurvive`；稻苗不看光）；种成什么按下面的土壤定。种下了（`simulate` 为真时：种得下，世界不动）是 `True`；种不下，或者放作物那一下没写进世界（引擎写方块答 `False`：区块没加载、离玩家太远……），是 `False`、不响声。**不扣种子**、不发成就 |
| `harvest(作物那一格, 维度, actorId=None, replant=True)` | 照玩家收的规矩收那一株熟作物，掉落物掉在世界里、声音照常；收了是 `True`。没熟、没人认的，打掉 / 摘的那一下没写进世界（引擎写方块答 `False`）的，是 `False`、什么都不动：不掉东西、不补种、不出稻草 |

四个方法是一条分发：农夫乐事自己的作物是第一个处理者，登记进来的按登记先后排在后面。`matureState` / `seedPlanting` 按这个顺序问，第一个不是 `None` 的算数；
`plant` 交给第一个认这颗种子的处理者（它的 `seedPlanting` 不是 `None`），`harvest` 交给第一个认那一格方块的（它的 `matureState` 不是 `None`），
由它说成没成，不再往后问。所以一颗种子、一种方块只归一个处理者：农夫乐事自己的（下面两张表）登记进来的抢不走。

农夫乐事自己的作物，哪些、怎么收：

| 熟了的方块 | 收法 | 收完 |
| --- | --- | --- |
| `arris:cabbages_stage7`、`arris:onions_stage3`，沃土耕地上的 `arris:rich_soil_wheat7`、`arris:rich_soil_beetroot3`、`arris:rich_soil_carrots3`、`arris:rich_soil_potatoes3` | 打掉，照战利品表掉东西 | `replant` 为真时原地种回这一族的第 0 阶（`arris:cabbages_stage0`……），为假时是空气 |
| `arris:budding_tomatoes_stage6`（地上那株）、`arris:tomatoes_vine_stage3`（绳上的藤，可能在地上那株头顶 1–3 格） | 照玩家右键摘：掉 1–2 个番茄、5% 再掉一个烂番茄，响摘番茄的声音 | 地上那株退回 `arris:budding_tomatoes_stage3`、藤退回 `arris:tomatoes_vine_stage0`，株子留着；`replant` 不管 |
| `arris:rice_upper_crop_stage3`（熟稻穗，稻苗上面那一格） | 打掉，照战利品表掉稻穗 | 下半从 `arris:rice_supporting` 当场回到 `arris:rice_stage3`，过一阵再长穗：不用补种，`replant` 不管 |

- `actorId`（谁收的：玩家、女仆这类生物都行，可以不给）主手拿着刀时照玩家拿刀收：熟稻穗掉稻米、不掉稻穗；熟稻穗和沃土上的熟小麦另掉稻草（JE 的 `straw_from_*`）。摘番茄不算打掉，拿刀也不出稻草。
- 不收的：开了花的火把花（JE 里是花，不是作物）、南瓜 / 西瓜茎（结的瓜是原版方块）、蘑菇菌落、野生作物（JE 的车万女仆也不收）。原版作物（`minecraft:wheat`……）不归农夫乐事。

农夫乐事自己的种子怎么种：

| 种子 | 种成 | 土壤 `soils` | 介质 `medium` |
| --- | --- | --- | --- |
| `arris:cabbage_seeds`、`arris:tomato_seeds`、`arris:onion` | `arris:cabbages_stage0`、`arris:budding_tomatoes_stage0`、`arris:onions_stage0` | 原版耕地、沃土耕地（干、湿） | `"air"` |
| `arris:rice` | `arris:rice_stage0` | 泥土类（泥土、草方块、灰化土、砂土、菌丝、缠根泥土、苔藓块、泥巴、沾泥的红树根、沃土）和三种耕地 | `"water"`：那一格要是水源——`minecraft:water` 或 `minecraft:flowing_water`、方块状态 `liquid_depth` 是 0（同玩家拿稻米种、放野生稻的判法） |
| 原版的小麦种子、甜菜种子、土豆、胡萝卜、火把花种子、南瓜种子、西瓜种子 | `arris:rich_soil_wheat0` 这一类沃土作物 | 只有沃土耕地（干、湿） | `"air"` |

- 原版种子种在原版耕地上是原版作物，不归农夫乐事：`seedPlanting` 只答沃土耕地上的种法。同一颗种子你自己也会种的，按脚下的土壤选谁来种：土壤在 `soils` 里就交给 `plant`。
- `"water"` 是满格的水源（JE 的 `RiceBlock` 要那一格的流体是水、`getAmount() == 8`，不分静水 / 流水）：名字是 `minecraft:water` 或
  `minecraft:flowing_water`（正在更新的水源也叫它）、方块状态 `liquid_depth` 是 0；`liquid_depth` 不是 0 的（流水、往下落的水）都不算，
  读不到方块状态当不是水源。你找活时照这条判那一格，`plant` 自己也现读核对。只在种下那一刻看：种下以后那一格的水变成流水，稻苗照样活着
  （JE 的稻苗自己就报满格的水源）。
- `plant` 只管世界：放下作物（同玩家种的不通知邻居；稻苗是含水的方块，种进水里水还在），在作物那一格底下响 `dig.grass`。扣种子是你的事：
  先 `simulate=True` 问一次，种得下再扣种子、真种，真种没成（`False`：比如那一格写不上）把种子退回去。
- 打掉写进世界了就算收了：补种、熟稻穗下半回到稻苗是打掉以后的事，它们没写上也答 `True`（那一格是空气，东西已经掉了）。

约定：

- 位置一律是作物那一格的方块坐标（三个数，小数往下取整），维度是整数；名字是 `"命名空间:名字"`（末尾带空格的原样认，见 §12.1）；
  写法不对返回 `None` / `False`，不抛。
- 不查领地、冒险模式这些，调用方自己判；不发成就（农夫乐事的成就是玩家做的事）。
- 农夫乐事的服务端一导入就接上自己的那一半，不等 `LoadServerAddonScriptsAfter`：什么时候拿到 `ext` 都能用；接上之前四个方法答 `None` / `False`。
- 处理者（农夫乐事自己的、登记进来的）抛了异常、答案写法不对：接住、日志里只打一次，当它不认识（`plant` / `harvest` 答 `False`），不连累你。
  写法不对的有：`matureState` 的答案少了 `state` / `value` 哪个键（`{}` 也是，不算"熟了"）；`plant` / `harvest` 答的不是 `True` / `False` / `None`
  （字符串 `"false"`、`1` 这些当没成）。
- `harvest` 交给看方块状态的作物（`state` 是状态名）之前，门面现读那一格的方块状态：状态值 ≥ `value` 才交；没有这个状态、读不到、
  状态值不是数都当没熟，答 `False`、不调处理者（布尔的状态按 0 / 1 比）。
- 下游往兼容入口的 `cropsDict` 里加的作物不在这里：要让替玩家种地的模组收、种你的作物，照 §12.1 登记处理者。

### 12.1 登记自己的作物（能力 `crop_handlers`）

`ext.crops.registerHandler(处理者)`：处理者是带 `matureState` / `seedPlanting` / `plant` / `harvest` 四个方法的对象（类的实例、模块都行），
签名、返回值、语义和上面 `ext.crops` 的一模一样，**不认识的方块 / 种子答 `None` / `False`**（别抛异常，也别答别人的作物）。
返回 `{"ok": bool, "error": 错误码或 None}`：缺方法是 `invalid_handler`，在客户端调是 `server_only`；同一个对象再登记不重复加，照样 `ok`。没有注销，登记一次管整局。

- 门面替你把参数规整好再交给你：名字是 `str`、坐标是整数元组、维度是整数、`actorId` 是字符串或 `None`、`replant` / `simulate` 是布尔。
- 名字末尾的空格原样留着交给你（不去掉）：有的 ID 引擎里注册的就是末尾带空格的（农夫暇事的茶籽 `"arris:tea_seeds "`，老存档里也是它），
  去掉了就对不上引擎里的物品、方块。去掉末尾的空格以后要是 `"命名空间:名字"`；开头、中间有空格的照旧算写法不对，不交给你。
- 一种方块有几个成熟状态（农夫暇事的双果咖啡茎：第一个果位 `arris:age`、第二个果位 `arris:age1`，哪个熟了都能收）：`matureState` 另带
  `"anyOf": [{"state": 状态名, "value": 最小值}, ...]`，`state` / `value` 照旧写其中一条（只看这两个键的老调用方照它判），`anyOf` 里得有这一条。
  门面的答案原样带上 `anyOf`（新列表），`harvest` 交给你之前任一条够了就交，收哪个果位你自己看（能力 `crop_mature_states`；没有这项能力的旧版本只认
  `state` / `value` 那一条）。`anyOf` 空的、不是列表、里面有写错的、没有 `state` 那一条、熟不熟看方块名（`state` 是 `None`）却带了它，都是写法不对。
- `matureState` 答 `{"state": None, "value": None}`（熟不熟看方块名）或 `{"state": 状态名, "value": 最小值}`（有限的数），两个键都要写：
  `{}`、少一个键是写法不对，不是"熟了"；`seedPlanting` 答 `{"crop", "soils", "medium"}`，`soils` 不能空、`medium` 是 `"air"` 或 `"water"`
  （`"water"` 是水源，调用方照上面那条判，你的 `plant` 也照它核对）。
  写法不对的答案当你不认识，日志里打一次。
- `plant` / `harvest` 答布尔：`True` 是成了，`False`（或 `None`）是没成；别的写法（字符串 `"false"`、`1`……）当没成，日志里打一次。
- `harvest` 只在那一格的方块你的 `matureState` 答了熟时才调到你：写了状态名的，门面先现读那一格的方块状态，状态值 ≥ 最小值才调
  （没有这个状态、读不到、不是数都当没熟，不调你）；`plant` 只在你的 `seedPlanting` 认这颗种子时才调到你。两格高的作物在 `plant` / `harvest` 里
  自己处理上下两格，调用方只知道"那一格"。
- 规矩照玩家在你的模组里种、收的样子（亮度、土壤、介质、掉落、声音、收完退回哪一阶）；不扣种子（调用方扣）、不发成就、不查领地。
- 玩家拿骨粉点你的作物照旧归你自己的骨粉处理：农夫乐事的骨粉只认它自己的植物，点别的方块不占玩家的交互冷却、不挥手（2026-12-16 起；以前都占）。
- 改世界看引擎的回答：`SetBlockNew` 在区块没加载、离玩家太远时答 `False`、世界不动。种下 / 打掉那一下没写上就答 `False`，别接着掉东西、
  补种、响声（调用方见了 `False` 会把种子退回去；答了 `True` 世界却没变，就是白扣种子、白掉东西）。

```python
# 服务端：在 ready 事件里登记（例子是两格高的玉米，熟了的是上半那一格）
import mod.server.extraServerApi as serverApi

_blocks = serverApi.GetEngineCompFactory().CreateBlockInfo(serverApi.GetLevelId())


def _name(pos, dimensionId):
    block = _blocks.GetBlockNew(pos, dimensionId)
    return block["name"] if block else None


class CornCrops(object):
    def matureState(self, blockName):
        return {"state": None, "value": None} if blockName == "mymod:corn_upper_ripe" else None

    def seedPlanting(self, seedName):
        if seedName == "mymod:corn_seeds":
            return {"crop": "mymod:corn_lower0", "soils": ["minecraft:farmland"], "medium": "air"}
        return None

    def plant(self, seedName, pos, dimensionId, simulate=False):
        """pos 是下半那一格：下面是耕地、这一格和上面一格都空着才种得下（上半等长到那一阶再长出来）。"""
        above = (pos[0], pos[1] + 1, pos[2])
        if seedName != "mymod:corn_seeds" or _name((pos[0], pos[1] - 1, pos[2]), dimensionId) != "minecraft:farmland" \
                or _name(pos, dimensionId) != "minecraft:air" or _name(above, dimensionId) != "minecraft:air":
            return False
        if simulate:
            return True
        return _blocks.SetBlockNew(pos, {"name": "mymod:corn_lower0", "aux": 0}, 0, dimensionId) is True    # 没写上：没种下

    def harvest(self, pos, dimensionId, actorId=None, replant=True):
        """pos 是熟了的上半：打掉它（照战利品表掉玉米），下半退回还在长的那一阶；replant 为假时下半也拆掉。"""
        if _name(pos, dimensionId) != "mymod:corn_upper_ripe":
            return False
        if _blocks.SetBlockNew(pos, {"name": "minecraft:air", "aux": 0}, 1, dimensionId) is not True:
            return False                     # 没打掉：什么都没掉，下半也别动
        below = (pos[0], pos[1] - 1, pos[2])
        _blocks.SetBlockNew(below, {"name": "mymod:corn_lower3" if replant else "minecraft:air", "aux": 0}, 0, dimensionId)
        return True


def register(ext):
    if ext.hasCapability("crop_handlers"):
        ext.crops.registerHandler(CornCrops())
```

### 12.2 沃土催熟你的作物、树苗（能力 `rich_soil_boost`）

JE 的沃土和湿的沃土耕地每次随机刻掷一次（配置 `richSoilBoostChance`，缺省 0.2），中了就对上面那一格的植物照骨粉催一次
（`RichSoilBlock.boostPlant`：是 `BonemealableBlock`、`isValidBonemealTarget` 为真就 `performBonemeal`，冒长大的粒子）；上面那一格是倒挂的或者催不动，
再看下面那一格是不是 `farmersdelight:planted_from_below` 里倒挂着长的。JE 里这对什么模组的作物、树苗都起作用，基岩版的作物都是各模组自己的脚本，
农夫乐事没法替你长：处理者多写一个**可选的**方法 `boneMeal(方块名, 那一格, 维度)`，沃土催到你的方块时调它。

```python
class CornCrops(object):
    ...                                          # §12.1 的四个方法

    def boneMeal(self, blockName, pos, dimensionId):
        """沃土催熟：照你自己的骨粉处理长一下。长了 True，认这个方块但这一下没长（熟透了）False，不是你的方块 None。"""
        if blockName not in CORN_STAGES:
            return None
        return grow_corn_like_bone_meal(pos, dimensionId)       # 两格高的玉米按你自己的整株规则长
```

- 什么时候调：沃土 / 湿的沃土耕地的随机刻掷中了（概率、湿度照农夫乐事自己的作物：JE 的 0.2 换算成基岩版的随机刻），上面那一格（或下面倒挂的那一格）
  是农夫乐事的骨粉不认的方块、不在 `farmersdelight:unaffected_by_rich_soil`（标签或名单）里，就按登记先后问带 `boneMeal` 的处理者。
  空气不问；农夫乐事自己的作物、原版的植物不走这里（原版植物在基岩版站不住沃土）；玩家拿骨粉点你的作物也不走这里（那一下归你自己的骨粉处理，§12.1）。
- 答案：`True` 催熟了（农夫乐事在那一格冒骨粉的粒子，没有声音，同 JE 的 `levelEvent 2005`；你别再放），`False` 认这个方块、这一下没长（不再问后面的），
  `None` 不认识（问下一个）。别的写法当不认识、日志里打一次；抛了异常接住、打一次调用栈、当不认识。
- 怎么长你自己定，照你的骨粉：两格高的作物自己处理上下两格；树苗照 JE `SaplingBlock.performBonemeal`（第 0 阶到第 1 阶，第 1 阶直接长树）。
  不用再掷概率（农夫乐事掷过了）；JE 的沃土也不看 `isBonemealSuccess`（那是骨粉物品看的，原版树苗 45%），调到就照 `performBonemeal` 长。
  写方块没写上（引擎答 `False`）就答 `False`。
- 没有 `boneMeal` 的处理者照旧：`registerHandler` 不要求它，不算 `invalid_handler`。
- 倒挂着长的植物：在你的 `netease_tags` 里把它登记进方块标签 `farmersdelight:planted_from_below`，沃土上面是空的或者催不动时就问它。

### 12.3 你的土催熟农夫乐事自己的植物：boost（能力 `crop_boost`）

```python
if ext.hasCapability("crop_boost"):
    ext.crops.boost((x, y, z), dimensionId)     # 那一格上农夫乐事自己的植物：True 催熟了，False 没催熟
```

§12.2 的反方向：**你的土**（下界乐事的复生土这类，JE 里照骨粉催熟上面的植物的）催熟那一格上**农夫乐事自己的植物**，效果和农夫乐事的沃土对它做的一样——
照农夫乐事的骨粉规矩长一下（JE 的 `performBonemeal`：卷心菜、洋葱、沃土耕地上的小麦这类 +2–5 个年龄，番茄长不下就往上面的绳子爬，
稻苗长满了长出稻穗，南瓜 / 西瓜茎长满了当场试一次结瓜……），在那一格冒骨粉的粒子，没有声音（JE 的 `levelEvent 2005`，你别再放）。

- 只管农夫乐事自己的植物：作物、番茄（地上的、绳上的）、稻（稻苗、稻穗）、沃土耕地上的原版作物（`arris:rich_soil_wheat0`……）、南瓜 / 西瓜茎。
  原版的、别的模组的方块、空气答 `False`、不碰世界；也不转去问 `registerHandler` 登记的处理者（那是 §12.2 的路）。
- 和沃土一样，不受沃土影响的答 `False`：`farmersdelight:unaffected_by_rich_soil`（方块标签或名单）里的蘑菇菌落、野生作物、沙地灌木。
  JE 的下游土也这样（My Nether's Delight 复生土的 `boostConnectedPlant` 一开头就跳过这个标签）。蘑菇菌落在你的土上长不长看方块标签
  `farmersdelight:mushroom_colony_growable_on`：把你的土登记进去，菌落自己的随机刻每次 25% 长一龄（只有一颗蘑菇的那一档也是它换成年龄 0），不用这个方法。
- 这一下没长的答 `False`：熟透了的作物、熟了的番茄上面没处爬、上面的稻穗已经熟了。写方块没写上（区块没加载、离玩家太远：引擎答 `False`）也答 `False`、不冒粒子。
- 不掷概率、不看湿不湿（你的土自己掷、自己判），每调一次长一下；骨粉规矩里本来要看的照看（茎结瓜要够亮……）。沿着同一种植物往上一格一格催（JE 复生土的
  `boostConnectedPlant`）是你的事：每一格调一次。
- 坐标是那一格的方块坐标（三个数，小数往下取整），维度是整数；写法不对答 `False`。客户端、农夫乐事那一半还没交进来答 `False`；
  农夫乐事那一半出错接住、只打一次调用栈，答 `False`，都不抛。不用等 ready（和 §12 的四个方法一样，服务端一导入就接上）。
