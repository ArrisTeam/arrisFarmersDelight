# 农夫乐事联动文档

给要让自己的模组接上农夫乐事（arrisFarmersDelight）、或者写农夫乐事附属包的作者看。先看下面的文档表和接口总览，细节到对应的那一篇里找。

- 接口都在「棱花Arris-农夫乐事 前置」这个作品里（`bp/`、`rp/`）；本体「棱花Arris-农夫乐事」是空包，联动不用管它（[COMPATIBILITY.md](COMPATIBILITY.md) §6）。
- 农夫乐事没装时，联动不生效，也不报错：ready 事件不来，`farmersdelight_recipes/` 没人读；你登记的标签照样在引擎里，只是没有农夫乐事来认。

---

## 文档

| 文档 | 讲什么 | 给谁读 |
| --- | --- | --- |
| [EXTENSION-API.md](EXTENSION-API.md) | 新联动接口：怎么拿到 `ext`，配方，刀、热源、炉灶这类登记口，标签查询，设备，作物 | 写 Python 联动的作者，第一篇读它 |
| [RECIPE-JSON.md](RECIPE-JSON.md) | 在行为包的 `farmersdelight_recipes/` 里写配方 JSON，不写 Python | 只加配方、改配方的作者 |
| [TAGS.md](TAGS.md) | 标签（`netease_tags`）：农夫乐事登记了哪些、按哪些标签认东西，和 JE、森罗物语厨房的对照 | 想让农夫乐事认自己的番茄、刀、热源的作者 |
| [COMPATIBILITY.md](COMPATIBILITY.md) | 兼容承诺：哪些算公共接口，`hostVersion` 和 `apiVersion`，接口怎么废弃，前置和本体两个作品 | 依赖农夫乐事接口的作者 |
| [API-CHANGELOG.md](API-CHANGELOG.md) | 公共接口每一版加了什么、改了什么，能力名从哪一版起有 | 要确认某个接口哪一版起能用的作者 |
| [linkage.md](../linkage.md) | 旧接口（兼容入口）：`CreateModAttr("arris")` 的三个函数和能追加的表 | 维护老联动代码的作者；新写的用新接口 |
| [ARCHITECTURE.md](ARCHITECTURE.md) | 农夫乐事内部怎么写的：模块、事件、站点、和 JE 的出入、踩过的引擎坑 | 改农夫乐事本身的人；接入用不到 |

---

## 农夫乐事提供了哪些接口

### 入口

| 接口 | 端 | 说明 | 在哪 |
| --- | --- | --- | --- |
| ready 事件 `ServerExtensionApiReady` / `ClientExtensionApiReady` | 服务端 / 客户端 | 系统 `("arrisFarmersDelight", "ExtensionApi")` 在本端广播一次，载荷 `{"extension": ext, "side", "apiVersion"}`；在你的系统的 `__init__` 里监听 | EXTENSION-API.md §1、§2 |
| `ImportModule("arrisFarmersDelightScripts.Api.ExtensionApi").getExtensionApi(side)` | 两端 | 兜底：主动导入，拿到的和 ready 里的是同一个 `ext`；接不到事件时才用 | EXTENSION-API.md §1.4 |
| `arrisFarmersDelightScripts.Api.ExtensionApi.Events` | 两端 | 只放常量：命名空间、事件名、`EXTENSION_API_VERSION`、两端的能力名表 | EXTENSION-API.md §2 |
| `CreateModAttr("arris")` 上的 `ArrisFarmersDelightInterface`、`ArrisFarmersDelightObtain`、`ArrisAddCookingPotRecipe` | 服务端 | 旧接口：往表里追加、拿表的活引用、给已有的菜加写法。照常可用，不再加新功能 | linkage.md |

### ext 上的接口

某个接口在不在，用 `ext.hasCapability(能力名)` 判断，不要拿版本号猜。下面"在哪"一列没写文档名的都是 EXTENSION-API.md。

**版本与能力**

| 接口 | 端 | 能力名 | 在哪 |
| --- | --- | --- | --- |
| `ext.side`、`ext.apiVersion`、`ext.hostVersion` | 两端 | — | §3 |
| `ext.capabilities`、`ext.hasCapability(name)` | 两端 | — | §3 |

**配方 `ext.recipes`**（厨锅、砧板、营火烹饪三类）

| 接口 | 端 | 能力名 | 在哪 |
| --- | --- | --- | --- |
| `ext.recipes.createBuilder(配方 ID, 类型)` 一句一句写，`.register()` 登记；同一个 ID 再登记就是覆盖 | 服务端 | `cooking_recipes`、`cutting_recipes`、`campfire_recipes` | §5.1、§5.3 |
| `ext.recipes.registerFromJson(JSON, recipeId=None)`：JE 写法的配方 JSON | 服务端 | `recipe_json_registration` | §5.4 |
| `ext.recipes.removeRecipe(配方 ID)`：厨锅留墓碑，砧板、营火真删 | 服务端 | `cooking_recipes`、`cutting_recipes`、`campfire_recipes` | §5.6 |
| `ext.recipes.getRecipeById(配方 ID)`、`ext.recipes.getRecipesOfType(类型)` | 两端 | `recipe_queries` | §5.5 |
| `ext.recipes.findRecipe(类型, 物品名, aux=0, tool=None)`：一件东西在砧板 / 营火上按哪条做 | 两端 | `recipe_lookup`；给了 tool 参数的是 `cutting_by_tool` | §5.5 |
| `ext.recipes.findRecipes(类型, 物品名, aux=0)`：能按哪几条做 | 两端 | `cutting_by_tool` | §5.5 |
| `ext.recipes.matchCooking(物品列表)`：这几件东西在厨锅里做成什么 | 两端 | `cooking_match` | §5.7 |
| `ext.recipes.toolFits(配方 ID, 物品)`：能不能当这条砧板配方的工具 | 两端 | `cutting_tool_check` | §5.10 |
| `ext.recipes.onRecipesChanged(处理函数)` | 服务端 | `recipe_change_events` | §5.8 |
| `ext.recipes.syncToClients(recipeTypes=None, recipeIds=None)` | 服务端 | `recipe_client_sync` | §5.8 |
| 行为包里的 `farmersdelight_recipes/**.json` | 服务端 | `recipe_json_files` | RECIPE-JSON.md |

**刀、热源、炉灶和别的登记口**

| 接口 | 端 | 能力名 | 在哪 |
| --- | --- | --- | --- |
| `ext.registerKnife(物品名)` | 服务端 | `knives` | §6 |
| `ext.isKnife(物品)`：算不算刀，和农夫乐事自己问的同一条规则 | 两端 | `knife_query` | §6.2 |
| `ext.knifeDrops(生物, burning=False, looting=0)`：这种生物被刀打死多掉什么，照农夫乐事自己的表掷一次 | 服务端 | `knife_drops` | §6.8 |
| 刀的额外掉落农夫乐事自己加，不看击杀者是不是玩家（没有方法）：自己也给非玩家补的下游据此决定还补不补 | 服务端 | `knife_drops_any_killer` | §6.8 |
| `ext.registerHeatSource(方块名, states=None)` | 服务端 | `heat_sources`；带状态条件的是 `heat_source_states` | §6、§6.1 |
| `ext.registerStove(方块名, unlit=None, coverCheck=False, flame=True, unlitTicks=True)` | 服务端 | `stoves`；后四个参数是 `stove_twins` | §6、§6.3 |
| `ext.registerCompostable(物品名, 概率, aux=0)`：原版堆肥桶收它 | 服务端 | `compostables` | §6 |
| `ext.registerRemainder(物品名, 剩下的)`：用掉以后剩下的容器 | 服务端 | `remainders` | §6.4 |
| `ext.remainderOf(物品, pot=False)` | 两端 | `remainder_queries` | §6.4 |
| `ext.registerVillagerFood(物品名)`：村民把它当吃的 | 服务端 | `villager_food` | §6.5 |
| `ext.registerBeeFlower(方块名, 物品名=None)`：蜜蜂把它当花 | 服务端 | `bee_flowers` | §6.6 |
| 柜子：没有方法，登记进方块标签 `farmersdelight:cabinets/wooden` | 服务端 | `cabinets` | §6.7 |
| `ext.registerFlatDisplay(物品名, 显示用的物品名=None)`：JE 里是一张平面图的方块物品，砧板上平躺、拿在手上照平面物品画 | 两端 | `flat_displays` | §6.9 |

**标签 `ext.tags`**（只读）

| 接口 | 端 | 能力名 | 在哪 |
| --- | --- | --- | --- |
| `ext.tags.has(物品名, 标签)`、`ext.tags.itemsOf(标签)`、`ext.tags.tagsOf(物品名, aux=0)` | 两端 | `item_tags` | §7 |
| `ext.tags.blockHas(方块名, 标签)`、`ext.tags.blocksOf(标签)`、`ext.tags.generation()`、`ext.tags.names()` | 两端 | `item_tags` | §7 |
| 词表里每个标签的名字常量：`ext.tags.RAW_BEEF`（`"common:raw_beef"`）、`ext.tags.HEAT_SOURCES`…… | 两端 | `item_tags` | §7 |

**设备 `ext.devices`**（厨锅、砧板、煎锅、炉灶；给女仆这类不是玩家的执行者用，`replaceStove` 给有几种火的下游炉灶用）

| 接口 | 端 | 能力名 | 在哪 |
| --- | --- | --- | --- |
| `ext.devices.blocks()`、`ext.devices.view(blockPos, dimensionId)` | 服务端 | `device_state_query` | §11.2、§11.3 |
| `ext.devices.isHeated(blockPos, dimensionId)`：这一格下面热不热 | 服务端 | `heat_query` | §11.4 |
| `ext.devices.insert(...)`、`ext.devices.extract(...)`、`ext.devices.operate(...)` | 服务端 | `device_intents` | §11.5 |
| `ext.devices.replaceStove(blockPos, dimensionId, newBlockName)`：把一座炉灶换成另一座（换火），烤位上的东西、进度、朝向带过去 | 服务端 | `stove_replace` | §11.9 |

**作物 `ext.crops`**（给替玩家种地的模组用；`boost` 给自己有土的模组用）

| 接口 | 端 | 能力名 | 在哪 |
| --- | --- | --- | --- |
| `ext.crops.matureState(方块名)`、`ext.crops.seedPlanting(种子名)`、`ext.crops.plant(...)`、`ext.crops.harvest(...)` | 服务端 | `crop_farming` | §12 |
| `ext.crops.registerHandler(处理者)`：登记你自己的作物 | 服务端 | `crop_handlers` | §12.1 |
| 处理者的 `matureState` 答案带 `"anyOf"`：一种方块有几个成熟状态 | 服务端 | `crop_mature_states` | §12.1 |
| 处理者可选的 `boneMeal(方块名, 那一格, 维度)`：沃土催熟你的作物、树苗 | 服务端 | `rich_soil_boost` | §12.2 |
| `ext.crops.boost(blockPos, dimensionId)`：你的土催熟那一格上农夫乐事自己的植物，和沃土对它做的一样 | 服务端 | `crop_boost` | §12.3 |

### 不写 Python 能做的

**配方**：在你的行为包根下放 `farmersdelight_recipes/**.json`，写法照 JE 农夫乐事的配方 JSON（[RECIPE-JSON.md](RECIPE-JSON.md)）。删配方做不到，要用代码。

**往标签里登记**：在你的行为包的 `netease_tags/` 里登记同名的标签，只写你自己的和原版的东西（写法见 [TAGS.md](TAGS.md)「别的模组怎么加入」）。
农夫乐事按下面这些标签认东西：

| 标签 | 种类 | 登记进去以后 | 在哪 |
| --- | --- | --- | --- |
| `common:knife` | 物品 | 当刀：砧板上刀切的配方、刀切蛋糕和派、刀收稻草…… | TAGS.md「刀」 |
| 配方格子里写的标签（`common:tomato`、`common:raw_beef`、`common:dough`……）和原版的 `minecraft:egg` | 物品 | 进农夫乐事按标签收料的配方：厨锅、砧板、工作台里照 JE 写了标签的那些格子 | TAGS.md「配方里的标签原料」；哪个标签用在哪道配方，见词表的最后一列 |
| `farmersdelight:serving_containers` | 物品 | 经典厨锅界面里 Shift 点它，进容器格 | TAGS.md 的词表 |
| `farmersdelight:heat_sources` | 方块 | 放在上面的厨锅、煎锅会热；有点燃状态的要点着才算 | TAGS.md「热源方块」 |
| `farmersdelight:heat_conductors` | 方块 | 厨锅、煎锅下面是它时，再看下面一格是不是热源 | TAGS.md「JE 农夫乐事自己的标签」 |
| `farmersdelight:tray_heat_sources` | 方块 | 放在上面的厨锅、煎锅画托盘；只画托盘、不加热，要热另登记进 `heat_sources` | TAGS.md「热源方块」 |
| `farmersdelight:compost_activators` | 方块 | 有机堆肥周围有它，变成沃土快一点 | TAGS.md「JE 农夫乐事自己的标签」 |
| `farmersdelight:unaffected_by_rich_soil` | 方块 | 长在沃土、沃土耕地上也不被催熟 | 同上 |
| `farmersdelight:mushroom_colony_growable_on` | 方块 | 蘑菇菌落在它上面才长 | 同上 |
| `minecraft:mushroom_grow_block` | 方块 | 蘑菇菌落在它上面多亮都站得住（你的土想放得下菌落就登记它） | 同上 |
| `farmersdelight:planted_from_below` | 方块 | 倒挂着长的植物：沃土在它上面时，催熟问你登记的 `boneMeal` | EXTENSION-API.md §12.2 |
| `farmersdelight:drops_cake_slice` | 方块 | 拿刀右键切下一片蛋糕 | TAGS.md「JE 农夫乐事自己的标签」 |
| `farmersdelight:ropes` | 方块 | 番茄藤能沿着它往上爬 | 同上 |
| `farmersdelight:mineable/knife` | 方块 | 农夫乐事的刀挖它按刀的速度挖 | 同上 |
| `farmersdelight:cabinets/wooden`（或 `farmersdelight:cabinets`） | 方块 | 当橱柜：开关门的声音、活塞推不动；方块带 `arris:facing` / `arris:open` 的还换开门的样子 | EXTENSION-API.md §6.7 |

**写在物品、方块 JSON 里的**

| 写在哪 | 写什么 | 农夫乐事怎么认 | 在哪 |
| --- | --- | --- | --- |
| 物品 JSON 的 `minecraft:tags` | `arris:knife`（老写法） | 当刀，和登记进 `common:knife` 一样 | linkage.md「添加小刀」、TAGS.md「刀」 |
| 方块的状态 | 名字是 `lit`、以 `:lit` 结尾，或者 `extinguished` | 这个方块在 `farmersdelight:heat_sources` 里时，按它判点没点着 | TAGS.md「热源方块」 |
| 箱子式方块（`netease:block_chest`，新格式）的状态 | `arris:facing`（`north` / `south` / `west` / `east`）、`arris:open`（`0` / `1`），再写 `netease:random_tick`（`tick_to_script` 为真） | 在 `farmersdelight:cabinets` 里时：开关门换样子、玩家放下时写朝向、没人开着时随机刻里关门 | EXTENSION-API.md §6.7 |

### 农夫乐事接了哪些别的模组

都是可选的：没装就不生效、不报错，农夫乐事照常用。

| 模组 | 装了以后 |
| --- | --- |
| 沉浸式交互前置（arrisDiegesis） | 厨锅、砧板、煎锅、炉灶右键进亲手做菜的站点（Hands-On Delight 的玩法）；砧板站点开着时，砧板上摆的菜不再从工作台出；前置包够新时，网易的通用设置里有总开关和每个站点的开关。没装时四个方块照农夫乐事原样用，站点的代码一行不跑 |
| arrisJei | 农夫乐事的配方页：烹饪、砧板、煎锅、炉灶、分解五类；联动着沉浸式交互前置、砧板站点开着时多一类砧板摆盘。催化剂照 JE：厨锅、砧板、煎锅、`StoveList` 里点着的炉灶（下游登记的也算；炉灶和煎锅还挂在 arrisJei 的营火一类上）、有机堆肥，在它们上面按 U 打开那一类。arrisJei 有对应的能力标志时，另登物品说明页（面团、草秆、火腿、五把刀、七种野生作物）和「堆肥」页（`ComposterItemDict`，下游 `registerCompostable` 登的也在）。旧版 arrisJei 没有催化剂的口，在工作站上按用途查给那一类的全部页 |
| 机械动力（arrisCreate） | 农夫乐事的作物、食材进它的石磨（8 条）、搅拌（3 条）、灌注（1 条）；土豆加农炮认农夫乐事的七种弹药 |
| 成就系统（arrisAdvancements） | JE 农夫乐事的 21 条进度 |
| 森罗物语厨房（网易版） | 不是代码联动，靠标签：两边都登记了团队的 `common:` 烹饪原料标签，原料和刀互认，森罗的炉灶也是农夫乐事的热源（[TAGS.md](TAGS.md)「和森罗物语的标签对照」） |

---

## 命名空间和 ID

这里只是汇总，规矩以各篇为准：

- 农夫乐事自己的物品、方块是 `arris:` 命名空间；名字不全和 JE 一样，比如牛肉炖是 `arris:cookbeef_stew`。
- 配方 ID 写成 `命名空间:路径`，用你自己的命名空间（`mymod:cooking/tomato_stew`）。`farmersdelight:` 留给农夫乐事，只能用来覆盖它已有的配方；
  `legacy:` 是旧接口追加的配方的派生 ID，能查、能删，不能用来登记（EXTENSION-API.md §5.2）。
- 配方文件没写 `"id"` 时，`farmersdelight_recipes/` 下的第一层目录就是命名空间（RECIPE-JSON.md §1）。
- 标签：`common:` 物品标签一律单数（`common:seed`、`common:crop`）；烹饪原料以团队定的 18 个为准（森罗物语厨房的 `common:beef`、`common:egg`……）；
  农夫乐事自己的 `farmersdelight:` 标签照 JE 的原名，带 `/` 的也照抄（`farmersdelight:cabinets/wooden`）（TAGS.md「名字和成员照什么定」）。
- 往标签里登记只写你自己的和原版的物品、方块：写别的模组的名字，对方没装时引擎会一直往日志里写错误（TAGS.md「别的模组怎么加入」）。

---

## 建议阅读顺序

1. 只加配方：RECIPE-JSON.md，先看「JSON 还是 Python」和 §1。
2. 写 Python 联动：EXTENSION-API.md §1–§4（拿到 `ext`、事件、能力名、返回值），再按要做的事查后面的各节。
3. 想让农夫乐事认你的番茄、刀、热源：TAGS.md「别的模组怎么加入」，再看上面「不写 Python 能做的」那张表。
4. 上架以前：COMPATIBILITY.md，弄清哪些接口能放心依赖；用到较新的接口时到 API-CHANGELOG.md 查它的能力名，运行时用 `ext.hasCapability` 探测。
5. 老代码用的是旧接口的照常能用（linkage.md）；新写的用新接口。
