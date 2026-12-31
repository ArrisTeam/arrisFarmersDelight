# 公共接口变更记录

记录农夫乐事公共接口（范围见 [COMPATIBILITY.md](COMPATIBILITY.md) §2）的增减，新的在上面。

以后每次改公共接口，都在本文最上方加一条：标题写 `hostVersion`、日期和 `apiVersion`，内容按"新增 / 变更 / 废弃 / 删除"分项；
新增能力时写出能力名和所在的端，联动代码据此用 `ext.hasCapability(name)` 探测。还没发版的改动先记在"未发版"那一条下，发版时把标题换成那一版的 `hostVersion`。

---

## hostVersion 1.0.8（2026-12-31，apiVersion 1）

变更：

- **刀的额外掉落不再只给玩家**（服务端，能力 `knife_drops_any_killer`；没有新方法）：照 JE 的 `scavenging_*` 只看击杀者的主手，车万女仆的女仆、拿着刀的僵尸
  打死牛、鸡、猪……也多掉皮革、羽毛、火腿……（玩家的不变，幼年的照旧不掉）。`ext.knifeDrops` 的答案不变。
  自己替非玩家补过这几样的下游要看这一项：有就别再补，没有（1.0.7 及以前）才补，不看的会多一份（下界乐事 1.0.1 及以前：不是玩家的拿着带盗猎的刀
  打成功时多一份，更新下界乐事就好）。见 [EXTENSION-API.md](EXTENSION-API.md) §6.8。
  洋葱（JE 写着 `killed_by_player`）除了玩家只多给车万女仆的女仆：JE 里驯服的动物打死的算它主人打死的，她就是。

---

## hostVersion 1.0.6（2026-12-20，apiVersion 1）

新增：

- **砧板上、手上画成平面图 `ext.registerFlatDisplay(物品名, 显示用的物品名=None)`**（两端，能力 `flat_displays`）：JE 里物品是一张平面图的方块（菌落、椰子、野生玉米……）
  在砧板上平躺着画、在农夫乐事的站点里拿在手上照平面物品画，不再当方块立着。引擎把它画成立体模型或薄片的，另给一件只用来显示的平面物品；引擎已经画成平面图的
  （网易方块模型写了 `item_texture`）只写物品名。只在服务端登的随表同步到客户端。没登记的照旧。下游的物品没有图标轮廓，切口按整格画。
  原版的花、蘑菇、菌、菌索、缠怨藤、竹子、海泡菜、海草、发光地衣、垂根农夫乐事自己带着，不用登。见 [EXTENSION-API.md](EXTENSION-API.md) §6.9。
- **你的土催熟农夫乐事自己的植物 `ext.crops.boost(blockPos, dimensionId)`**（服务端，能力 `crop_boost`；§12.2 的反方向）：照农夫乐事的沃土对这一格植物做的那样催一次
  （农夫乐事的骨粉规矩长一下、冒骨粉的粒子、没有声音），催熟了答 `True`；不是农夫乐事的植物（原版的、别的模组的、空气）、不受沃土影响的
  （`farmersdelight:unaffected_by_rich_soil`：蘑菇菌落、野生作物、沙地灌木）、这一下没长、写方块没写上都答 `False`。不掷概率、不问下游的处理者。
  给下界乐事的复生土这类"照 JE 催熟上面的植物"的土用；菌落在你的土上长不长看 `farmersdelight:mushroom_colony_growable_on`。
  见 [EXTENSION-API.md](EXTENSION-API.md) §12.3。
- **刀杀多掉什么 `ext.knifeDrops(生物, burning=False, looting=0)`**（服务端，能力 `knife_drops`）：把农夫乐事自己"刀杀死生物多掉皮革、羽毛、火腿……"的那张表、那套概率露出来，
  掷一次、只给答案 `[(物品名, 个数), ...]`，不碰世界。给下游自己改掉落时用（下界乐事的盗猎）。见 [EXTENSION-API.md](EXTENSION-API.md) §6.8。
- **方块标签 `minecraft:mushroom_grow_block`**（没有新方法、没有新能力名）：蘑菇菌落在它上面多亮都放得下、站得住。名字照 JE 的原版标签，基岩版没有这个标签，
  农夫乐事写了成员（菌丝、灰化土、两种菌岩、有机肥、沃土，以前只认这张名单）；别的模组的土登记进来就算。想让菌落在你的土上还能长，另登记进
  `farmersdelight:mushroom_colony_growable_on`。见 [TAGS.md](TAGS.md)。
- **换炉灶 `ext.devices.replaceStove(blockPos, dimensionId, newBlockName)`**（服务端，能力 `stove_replace`）：把这一格上农夫乐事认的炉灶（`StoveList` 里点着的、
  登记过的熄灭版）换成另一座认的炉灶，和农夫乐事自己点火 / 灭火换方块同一步——六个烤位上的东西、烤到哪、手放的进度、朝向原样带过去，旧方块的移除不当拆炉灶，
  世界里的展示照常重发；不响声、不扣东西。给"一座炉灶几种火"用（下界乐事的普通火 / 灵魂火是两个方块），下游不用再自己搬农夫乐事炉灶方块实体里的键。
  回答 `{"ok", "error"}`；新的原因码 `not_a_stove`（要换成的不是认的炉灶），别的用 `bad_args`、`not_a_device`、`internal`、`server_only`、`unavailable`。
  见 [EXTENSION-API.md](EXTENSION-API.md) §11.9。
- **沃土催熟下游的作物、树苗**（服务端，能力 `rich_soil_boost`）：`ext.crops` 的处理者可以多写一个可选的方法 `boneMeal(方块名, 那一格, 维度)`，
  沃土 / 湿的沃土耕地的随机刻掷中了（概率、湿度照农夫乐事自己的作物），上面那一格（或下面倒挂的那一格）是它的方块时调它（JE 的
  `RichSoilBlock.boostPlant` 对任何 `BonemealableBlock` 都 `performBonemeal`）；答 `True` 农夫乐事冒骨粉的粒子。没有这个方法的处理者照旧，登记不要求它。
  见 [EXTENSION-API.md](EXTENSION-API.md) §12.2。
- **一种方块报几个成熟状态**（服务端，能力 `crop_mature_states`）：`matureState` 的答案可以另带 `"anyOf": [{"state", "value"}, ...]`，`"state"` / `"value"`
  照旧是其中一条；`ext.crops.matureState` 原样带上它，`harvest` 交给处理者之前任一条够了就交（农夫暇事的双果咖啡茎第二个果位）。没带的照旧。
  见 [EXTENSION-API.md](EXTENSION-API.md) §12.1。
- **蜜蜂的花 `ext.registerBeeFlower(方块名, 物品名=None)`**（服务端，能力 `bee_flowers`）：蜜蜂把这种方块当花——方块照虞美人那一项接进找花采蜜的
  `minecraft:behavior.move_to_block`，物品（不给就和方块同名）照虞美人接进吸引、繁殖、喂小蜜蜂（`behavior.tempt`、`breedable`、`ageable`），
  和农夫乐事的野生作物进的是同一份补丁（读现值合并后发，不覆盖别的模组的）。对应 JE 的标签 `minecraft:small_flowers` / `tall_flowers`。
  `物品名` 给 `False` 只登记方块（只进找花的那一处）：JE 里只在方块标签里、物品不在花的物品标签里的花，比如玉米乐事 1.2.11 的野生玉米
  （蜜蜂去采，物品不吸引、不能拿来繁殖）。见 [EXTENSION-API.md](EXTENSION-API.md) §6.6。
- **下游的柜子**（服务端，能力 `cabinets`；没有新方法）：方块标签 `farmersdelight:cabinets`（含 `#` 引的 `cabinets/wooden`）里的方块和兼容入口
  `cabinetList` 里的一样算橱柜——开 / 关声、右键占交互冷却、活塞推不动、拿着榻榻米点它不放榻榻米；带 `arris:facing` / `arris:open` 两个方块态的新格式柜还和农夫乐事的
  11 种一样换开门的样子、放下时写朝向、随机刻里关门（以前这三样只认农夫乐事自己的 11 种，活塞、交互冷却只认 `cabinetList`）。见 [EXTENSION-API.md](EXTENSION-API.md) §6.7。
- **村民的食物 `ext.registerVillagerFood(物品名)`**（服务端，能力 `villager_food`）：村民把它当吃的——照胡萝卜那一项的写法接进农夫乐事给村民打的
  `minecraft:shareables` 补丁（务农、不务农、农民上班三处；读现值合并后发，不覆盖别的模组的）。对应 JE 的 `Villager.WANTED_ITEMS` / `FOOD_POINTS`
  （玉米乐事的 `VillagerUtils.addFoodToVillage`）；繁殖意愿的食物点数、农民种什么基岩版引擎做不到。见 [EXTENSION-API.md](EXTENSION-API.md) §6.5。
- **合成剩余物的登记和查询**：`ext.registerRemainder(物品名, 剩下的)`（服务端，能力 `remainders`）把下游物品用掉以后剩下的容器写进农夫乐事的剩余物表
  （厨锅从锅边吐出、砧板摆盘还、农夫乐事自己的无序工作台配方还、之后登记的厨锅配方缺省要它当容器）；`ext.remainderOf(物品, pot=False)`（两端，能力
  `remainder_queries`）查一件东西用掉以后剩下什么（`pot=True` 再加厨锅另认的）。剩余物表随表同步给客户端。见 [EXTENSION-API.md](EXTENSION-API.md) §6.4。
- **下游炉灶的熄灭版**：`ext.registerStove(方块名, unlit=None, coverCheck=False, flame=True, unlitTicks=True)`（末尾加的四个可选参数，不给照旧）。给了 `unlit`，农夫乐事替这座炉灶点火 / 灭火
  （打火石、火焰弹、铲子、水桶，照 JE），换方块时六个烤位、烤到哪、手放进度、朝向原样带过去；熄着的也收食物、开站点、拆了掉东西，只是不烤、不烫脚、不给热。
  `coverCheck=True`：上面盖住了照农夫乐事自己的炉灶处理。`unlit` 和已有的炉灶对不上是新的错误码 `invalid_twin`（带 `message`）。
  `flame=False`：火口的烟、火、噼啪声自己画；`unlitTicks=False`：熄着时整个不走一步（进度停住、盖住不掉东西）。`StoveList` 里点着的炉灶（下游的也是）
  方块 JSON 写了动画刻组件的有火口的火、烟和噼啪声，写了客户端 tick 的有灶上东西的烟（两样各跟各的）。能力名 `stove_twins`（服务端）。
  见 [EXTENSION-API.md](EXTENSION-API.md) §6.3。
- **`ext.isKnife(物品)`（两端）**：这件东西算不算刀，和农夫乐事自己问的同一条规则（`knifeList`，或带 `arris:knife` / `common:knife` 标签；物品字典照 `ext.devices` 的 `item` 查，不是一件物品是 `False`）。能力名 `knife_query`（两端）。见 [EXTENSION-API.md](EXTENSION-API.md) §6.2。
- **同一样原料按工具分几条砧板配方**（JE 的砧板按"原料 + 工具"认配方；末地乐事拿刀切末影珍珠、末影乐事拿圆石砸它，两条都要）：能力 `cutting_by_tool`（两端）。
  - 登记砧板配方时，这样原料已经有配方、工具和其中哪一条都不重，就收下当第二条起的（以前一律 `input_taken`）；工具重了照旧 `input_taken`（`by` 是重了的那条）。
    重的意思是有一件东西两条都认：列出的工具有同一件、要求同一种物品类型、一条刀切另一条也刀切或列着刀（[EXTENSION-API.md](EXTENSION-API.md) §5.2）。
  - 切的时候按手里的工具挑：经典砧板、沉浸式交互前置的砧板站点、`ext.devices` 的 `board.cut` 都取第一条工具对得上的，一条都对不上提示换工具 / 回 `need_tool`。
  - `ext.recipes.findRecipe(类型, 物品名, aux=0, tool=None)`：末尾加的可选参数 `tool`，给了答这件工具切的那条，不给照旧答第一条；
    `ext.recipes.findRecipes(类型, 物品名, aux=0)`：能按哪几条做（列表）；`ext.devices.view` 砧板多一个 `recipes` 键（`recipe` 照旧是第一条）。§5.5、§11.3。
  - `getRecipeById` / `getRecipesOfType` / `toolFits` / `removeRecipe` 认第二条起的 ID；JEI 和砧板站点的食谱书每条都列。
  - 兼容入口的 `CuttingBoardDict` / `CuttingTagDict` 结构不变：一样原料还是只放一条，就是现在的第一条（删了由第二条顶上，ID 不变）；
    第二条起的在农夫乐事自己的表里（随表同步），只读兼容入口的下游看不到它们。
- **设备接口 `ext.devices`（服务端）**：读厨锅、砧板、煎锅、炉灶的状态，替不是玩家的执行者（女仆这类）放料、取东西、切菜（[EXTENSION-API.md](EXTENSION-API.md) §11）。
  实现在农夫乐事的服务端模块导入时就交进门面，不用等 ready；客户端的 `ext.devices` 动作答 `server_only`。
  - 能力名 `device_state_query`（服务端）：`ext.devices.blocks()`、`ext.devices.view(blockPos, dimensionId)`。
  - 能力名 `device_intents`（服务端）：`ext.devices.insert` / `extract` / `operate`：九个键的回答、六道门、原因码（§11.5、§11.6）。
  - 能力名 `heat_query`（服务端）：`ext.devices.isHeated(blockPos, dimensionId)`：这一格下面热不热，和厨锅 / 煎锅判自己的同一条规则（§11.4）。
  - 审计（2026-12-16）后改的，照草案写了调用方的要跟上：`item` 的耐久（整数）、附魔（`[(编号, 等级), ...]`）、嵌套（不超过 32 层 / 4096 个值）在第一道门就查，
    写错是 `bad_args`（查入参也在异常边界里，不会再有异常逃出接口）；煎锅、炉灶不收数据存不进方块实体数据的东西（`wrong_item`、`said` 空，
    玩家那一下也放不进去），收进去的整件存（py2 的 unicode 换成 str）；厨锅的格子写完读回来核对，引擎没写进去回 `ok=False`、`internal`，
    取几格取到一半停下回 `ok=True`、`error="internal"`、`items` 是已经取出来的，成品真取出来了才结算经验；炉灶刚换过方块、快照还没写进来的那一刻
    `view` 是 `None`、动作回 `not_a_device`；厨锅等沉浸式交互前置的厨师搅时 `view` 的 `cooking` 是 `None`，接口放的料同一步里有厨师手放也按自动的算；
    声音、广播出错不再让动作回 `internal`（东西照样结算）。玩家右键这几样设备也改成先结算再表现，手里的东西写不上时设备改回去。
- **`ext.recipes.toolFits(recipeId, item)`（两端）**：这件东西能不能当这条砧板配方的工具，和砧板自己判的同一条规则（§5.10）。能力名 `cutting_tool_check`（两端）。
  物品字典和 `ext.devices` 的 `item` 用同一套查法（`count` 是 0、`newAuxValue` 不是整数、耐久 / 附魔写错的答 `False`）。
- **能力名表是公开的常量**：`arrisFarmersDelightScripts.Api.ExtensionApi.Events` 的 `SERVER_CAPABILITIES` / `CLIENT_CAPABILITIES`，
  客户端可以读服务端那张判断装着的版本有没有某项服务端能力（EXTENSION-API.md §2，[COMPATIBILITY.md](COMPATIBILITY.md) §2）。
- **作物 `ext.crops`**（给替玩家种地的模组用，车万女仆的种田模式靠它收、种农夫乐事的作物）：`matureState(方块名)`——农夫乐事该收的熟作物给
  `{"state": None, "value": None}`（熟不熟写在方块名里）；`seedPlanting(种子名)`——种成什么、能种的土壤、介质（稻米 `"water"`，原版种子只答沃土耕地上的种法）；
  `plant(种子名, 作物那一格, 维度, simulate=False)`——照玩家种的规矩种下（土壤、介质、亮度），不扣种子；`"water"` 是水源：`minecraft:water` 或
  `minecraft:flowing_water`、方块状态 `liquid_depth` 是 0（JE 的 `RiceBlock` 只看流体是水、满格，不分静水 / 流水；同放野生稻），`liquid_depth`
  不是 0 的（流水、往下落的水）和读不到状态的都种不下，玩家拿稻米种也一起改成只认水源（以前两边都只看方块名是不是 `minecraft:water`）；
  只在种下那一刻看，已经种下的稻苗不因为水变了掉；`harvest(作物那一格, 维度, actorId=None, replant=True)`——
  照玩家收的规矩收：番茄右键摘、熟稻穗打掉以后下半回到成熟的稻苗、卷心菜 / 洋葱 / 沃土作物打掉以后可以种回第 0 阶，收的人拿着刀照玩家拿刀收。
  种下、打掉 / 摘的那一下没写进世界（引擎写方块答 `False`：区块没加载、离玩家太远……）时 `plant` / `harvest` 答 `False`，不掉东西、不补种、
  不出稻草、不响声。客户端一律 `None` / `False`。能力 `crop_farming`（服务端）。见 [EXTENSION-API.md](EXTENSION-API.md) §12。
- **登记自己的作物 `ext.crops.registerHandler(处理者)`**：处理者带和 `ext.crops` 一样的四个方法，不认识的答 `None` / `False`；`ext.crops` 先问农夫乐事自己的、
  再按登记先后问下游的，`matureState` / `seedPlanting` 第一个不是 `None` 的算数，`plant` / `harvest` 交给第一个认这颗种子 / 这一格方块的处理者。
  处理者抛了异常、答得不对接住、只打一次、当它不认识；同一个对象不重复加。返回 `{"ok", "error"}`（缺方法 `invalid_handler`，客户端 `server_only`）。
  `matureState` 的答案两个键都要写（`{}`、少一个键算答得不对，不是"熟了"）；写了状态名的，`harvest` 交给它之前门面现读那一格的方块状态，
  状态值 ≥ 最小值才交（没有这个状态、读不到、不是数当没熟）；`plant` / `harvest` 只认 `True`，字符串 `"false"`、`1` 这些当没成、只打一次。
  名字末尾的空格原样留着、照样交给处理者（农夫暇事的茶籽 `"arris:tea_seeds "` 引擎里就是这么注册的，去掉了对不上），开头、中间有空格的照旧当写法不对。
  能力 `crop_handlers`（服务端）。见 EXTENSION-API.md §12.1。

变更：

- **托盘和加热照 JE 拆开**（方块标签；没有新方法，不加能力名）：`farmersdelight:heat_sources` 不再用 `#` 引 `farmersdelight:tray_heat_sources`，
  托盘的那几样（熔岩、流动的熔岩、营火、灵魂营火、火、灵魂火）逐个写进去，农夫乐事自己的方块照旧又画托盘又热。别的模组**只登记进 `tray_heat_sources`
  的方块现在只画托盘、不加热**（以前跟着 `#` 也成了热源：基岩版熄着的火盆是另一个方块、没有点燃状态，做不出 JE 里靠 `LIT` 为假的"画托盘、不热"）；
  又要画托盘又要热的（点着的火盆、岩浆蛋糕这类）两个标签都登记。`ext.devices.isHeated`、手持煎锅身边的判断同一条规则。见 [TAGS.md](TAGS.md)「热源方块」。
- **沉浸式交互前置的工作台站点上，任何无序配方都照剩余物表还容器**（服务端；没有新方法，不加能力名）：站点（前置包的原版工作台、背包场景的 2×2）
  是脚本合成、不发 `CraftItemOutputChangeServerEvent`，以前农夫乐事在那里只还自己的无序配方，下游挂在那个事件上的补还在站点上不起作用
  （附属包的无序配方用掉的蜂蜜瓶、奶瓶、碗装的菜，容器被吞掉）。现在对所有无序配方都按九格里每格用掉的原料查剩余物表（农夫乐事的、原版的、
  `ext.registerRemainder` 登的），一份每格还一件、放回原格；有序配方照旧交给 `result` 数组（站点照它给，农夫乐事不另还）。下游想在站点上也还容器，
  用 `registerRemainder` 登记自己的东西，不要再往前置包的 `addRemainder` 上挂自己的补还（会重复）。原版工作台上不变：下游自己的无序配方照旧自己补。
  要依赖这一条的比 `hostVersion`。见 [EXTENSION-API.md](EXTENSION-API.md) §6.4。
- **JEI 里下游的炉灶也是"炉灶"那一类的催化剂**（客户端）：`StoveList` 里的炉灶（`registerStove` / 兼容入口追加的）和农夫乐事自己的炉灶一样
  （JE 的 `JEIPlugin.registerRecipeCatalysts`）。新的 arrisJei（有能力标志 `RECIPE_CATALYSTS` 的）上登正式的催化剂：配方页左边列出它，按 U 打开整类，
  还照 JE 挂在内置的营火一类上；表同步并进新的炉灶时整份重登。栏里照 JE 只列玩家拿得到的物品：只登点着的炉灶，`registerStove(..., unlit=...)` 的熄灭版
  不进栏（农夫乐事自己的熄着的炉灶、放下的煎锅方块也不进）。旧版 arrisJei 没有这个口，农夫乐事拿"用途"顶：按点着的、熄着的炉灶查用途都给全部页。
  下游不用再自己往这一类挂：新版上自己挂的会被农夫乐事整份换掉，旧版上挂的那份会被农夫乐事现算的盖过去（懒加载函数不缓存时，答了就不看静态登记的）。
  同一次起"烹饪""砧板""煎锅""炉灶""砧板摆盘"的页都是查的那一刻照现在的表和标签算：联机时表同步晚到的配方、标签口准备好以后才认得的下游标签都查得到。
- **下游的堆肥物品进 JEI 的「堆肥」页**（客户端）：`ext.registerCompostable` / 兼容入口往 `ComposterItemDict` 追加的，在新的 arrisJei（能力标志
  `COMPOSTING_RECIPES`）的「堆肥」页里列出（概率照登记的），和农夫乐事自己的一样；为此 `ComposterItemDict` 随表同步给客户端（以前只在服务端）。
  写了 `netease:compostable` 的物品 arrisJei 自己读，不用登。旧版 arrisJei 没有这一页。
- **名字末尾带空格的物品 / 方块 ID 原样收下**（和 `ext.crops` 同一条规则）：`registerKnife` / `registerHeatSource` / `registerStove` / `registerCompostable` /
  `registerRemainder` / `registerVillagerFood` 的名字、配方 JSON（含 Builder）的物品名、厨锅配方格子里的物品名，末尾的空格不再当写法不对，存的、配的都是原样
  （农夫暇事的 `"arris:tea_seeds "`、`"arris:green_tea_cookie "`：引擎就是带着空格注册的）。开头、中间有空格的照旧 `invalid_name` / `invalid_recipe`。
  见 [EXTENSION-API.md](EXTENSION-API.md) §6、[RECIPE-JSON.md](RECIPE-JSON.md) §3。
- **厨锅的经验按煮的时候用的那条配方给**（JE 的 `usedRecipeTracker` / `awardUsedRecipes`）：以前锅只记"这道菜煮了几份"，盛出时按同成品的
  第一条活配方算经验，下游登记的同成品配方（玉米乐事的玉米面包填馅南瓜 0.5，主包原配方 2.0）拿到的是第一条的。现在煮的时候按配方 ID 记份数，
  各按各的 `experience` 给；用 ID 覆盖过的按覆盖以后的、删了的照它自己的、ID 找不到的给 0。存档：厨锅的方块实体数据**加了一个键** `potUsedRecipes`
  （`{配方 ID: 份数}`），旧键 `potUsed`（`{成品名: 份数}`）不变：旧存档里记着的照旧按成品给，不知道是哪条配方时也还记在它下面。容器、煮的时间照旧按
  同成品的第一条活配方。见 [EXTENSION-API.md](EXTENSION-API.md) §5.1。
- **骨粉只在农夫乐事自己的植物上占交互冷却**：拿骨粉点原版的、下游模组的方块，农夫乐事不再占玩家的交互冷却、不挥手（以前对什么方块都占，
  下游自己的骨粉处理要是也认这个冷却就拿不到这一下）。点农夫乐事自己的作物、茎、番茄、稻、菌落、野生作物照旧。见 [EXTENSION-API.md](EXTENSION-API.md) §12.1。
- **炉灶的盖住判定照 JE 只对农夫乐事自己的炉灶**（核对过 JE 源码：`AbstractStoveBlock.isStoveTopCovered` 开头是 `instanceof StoveBlock`，HoD 的
  `StoveCooking.isCovered` 问的也是它；末地乐事 2.6.1 的 `EndStoveBlock` 继承 `AbstractStoveBlock`）：下游往 `StoveList` 追加 / `registerStove` 登记的炉灶，
  上面放了锅、砧板、地毯也照样收食物、照样烤、站点照样开，`ext.devices.view` 的 `covered` 一直是 `False`；要判的写 `registerStove(..., coverCheck=True)`。
  以前所有炉灶都判。

---

## hostVersion 1.0.5（2026-12-14，apiVersion 1）

变更：

- **上架拆成前置和本体两个作品**（照创想附加）：前置「棱花Arris-农夫乐事 前置」是全部内容（`bp/`、`rp/`），本体「棱花Arris-农夫乐事」是两个空包。
  发版一次出两个 zip：`arrisFarmersDelightContent_v<版本>.zip`（前置）和 `arrisFarmersDelight_v<版本>.zip`（本体）。
  公共接口没有变：脚本根、物品方块的标识符、标签、兼容入口和新联动接口都在前置里，写法和以前一样。
  下游模组上架时，建议把「棱花Arris-农夫乐事 前置」设为前置模组（[COMPATIBILITY.md](COMPATIBILITY.md) §6）。

---

## hostVersion 1.0.4（2026-12-11，apiVersion 1）

新增：

- **JE 农夫乐事的分类方块标签**（照 JE 的名字和成员）：`farmersdelight:feasts`（盛宴的每一份、空盘）、`farmersdelight:pies`、`farmersdelight:wild_crops`、
  `farmersdelight:mushroom_colonies`、`farmersdelight:cabinets`、`farmersdelight:cabinets/wooden`；物品标签多一个 `farmersdelight:cabinets/wooden`，
  物品、方块的 `farmersdelight:cabinets` 照 JE 只用 `#` 引它。`farmersdelight:compost_activators` 改用 `#` 引 `farmersdelight:mushroom_colonies`、
  `farmersdelight:unaffected_by_rich_soil` 改用 `#` 引 `farmersdelight:wild_crops`（成员没变；别的模组登记进那两个分类的方块也跟着算）。
  `ext.tags` 多一个常量 `CABINETS_WOODEN`（名字常量里的 `/` 写成 `_`）。见 [TAGS.md](TAGS.md)。

变更：

- **橱柜换成新格式方块，带朝向、开门两个方块态**（2026-12-10，对照 JE 的 `CabinetBlock` 的 `FACING` / `OPEN`）：11 种橱柜（`arris:<木头>_cabinet`）的方块 JSON
  换成 1.21.90 格式，方块态 `arris:facing`（`north` / `south` / `west` / `east`：柜门在哪一面，玩家放下时柜门朝着他，缺省 `north`）和 `arris:open`
  （`0` / `1`：有人开着时是 1，换成开着门的贴图）；标识符、合成、掉落（拆下来的物品 aux 0）、标签、`cabinetList` 都没变。
  - **aux 的含义变了**：以前就是原版箱子的 `facing_direction`（2 北 3 南 4 西 5 东），现在是几个方块态按位拼起来的数（2026-12-10 实机：
    aux = `arris:open` + 2 × `arris:facing` 的序号（north 0、south 1、west 2、east 3）+ 8 × `facing_direction`），不再等于柜门朝向；要知道柜门朝哪，
    读方块态 `arris:facing`（`GetBlockStates`），别按 aux。
  - 别直接 `SetBlockStates` 改这两个方块态：新格式的箱子式方块改任何一个方块态，柜里的东西会全掉出来（农夫乐事自己改的时候先把东西取出来、改完原样放回）。
  - **旧存档里已经摆着的橱柜朝向会乱**（用户定的，不做修正）：引擎读档按 aux 重新拆方块态，原来柜门朝哪就不对了（2026-12-10 实机：旧的 aux 2 / 3 / 4 / 5
    读成柜门朝南关着 / 朝南开着 / 朝西关着 / 朝西开着），读成开着门的随机刻里会换回关门；柜里的东西不受影响。
  - 下游往 `cabinetList` 里加的旧格式橱柜照旧有开门 / 关门声、柜门照旧按 aux 读，没有开着门的样子（它们没有 `arris:open`）。
- **兼容入口整局都取得到**：`CreateModAttr("arris")` 的三个函数以前进世界十分钟以后就取不到了——引擎定时清掉不属于任何实体的组件，
  之后 `CreateModAttr("arris")` 给的是一个空组件（在 `LoadServerAddonScriptsAfter` 里取到手、自己留着的不受影响）。现在农夫乐事每秒查一次，
  被清掉了就重新挂上，什么时候取都取得到（清掉到挂回去之间最多一秒）。推荐的取法照旧：在 `LoadServerAddonScriptsAfter` 里取一次、自己留着引用
  （[linkage.md](../linkage.md)「使用前的准备」）。
- **兼容入口的 `horseComponentsDict` / `wolfComponentsDict` 里不再有 `minecraft:bribeable` 这个键**：`ArrisFarmersDelightObtain("horseComponentsDict")` /
  `("wolfComponentsDict")` 拿到的还是同一个字典对象，`minecraft:behavior.tempt` / `minecraft:behavior.beg` 照旧在、照旧在马 / 狼出现时加上；
  去掉的那一项是 2026-11-16 加的喂食记号（1.0.1–1.0.3 里有）。狗粮 / 马饲料的喂食改成往生物现在的 `minecraft:interact` 里并一条交互
  （[ARCHITECTURE.md](ARCHITECTURE.md)「战利品、刀与喂养」的喂食一条）。马、驴、骡、骷髅马、僵尸马、羊驼、狼身上
  `bribe_items` 里有狗粮 / 马饲料的 `minecraft:bribeable`（本包原来那种；往这两张表里把它加回去的也一样），农夫乐事在这只出现以后约 0.1 秒、
  换了带 `minecraft:interact` 的组件组以后约 0.1 秒读到就 `RemoveActorComponent` 掉（读不到这种生物的实体定义时不去）：留着的话点一下引擎会按"贿赂"
  自己多扣一个。别的模组给这些生物加的 `minecraft:bribeable`（`bribe_items` 里没有狗粮 / 马饲料）、读回看不懂的不动。
- **修了**：拿着狗粮 / 马饲料，准星一对上驯服的狼 / 马、不用点就喂掉一份（2026-11-16 起）；现在真点一下才喂，没驯服的点了什么都不发生、玩家也不会吃狗粮。

---

## hostVersion 1.0.3（2026-11-27，apiVersion 1）

新增：

- **新联动接口**：农夫乐事在服务端的 `LoadServerAddonScriptsAfter`、客户端的 `LoadClientAddonScriptsAfter` 各广播一次 ready 事件
  （命名空间 `arrisFarmersDelight`、系统 `ExtensionApi`，事件 `ServerExtensionApiReady` / `ClientExtensionApiReady`），载荷带这一端的门面 `ext`。
  `ext.side`、`ext.apiVersion`（1）、`ext.hostVersion`、`ext.capabilities`、`ext.hasCapability(name)`。也可以主动导入包
  `arrisFarmersDelightScripts.Api.ExtensionApi` 调 `getExtensionApi(side)`（兜底，写法和机械动力一样；
  `arrisFarmersDelightScripts.Api.ExtensionApi.Facade.getExtensionApi(side)` 也照旧能用）。见 [EXTENSION-API.md](EXTENSION-API.md) §1–§3。
- **配方 `ext.recipes`**：厨锅（`cooking`）、砧板（`cutting`）、营火烹饪（`campfire_cooking`）三类配方有 ID，能用 Builder（`createBuilder`）
  或 JE 写法的 JSON（`registerFromJson`）登记，同 ID 覆盖，`getRecipeById` / `getRecipesOfType` 查（JE 写法，带 `id`），`removeRecipe` 删；
  厨锅的配料能写标签（`{"tag": "common:tomato"}`），配对照 JE 逐格配；砧板的原料能是一个标签；兼容入口追加的配方有 `legacy:` 开头的派生 ID。
  `matchCooking(物品列表)`：只读，这几件东西在厨锅里做成什么。`syncToClients()`：进服之后改了配方，现在就发给在线玩家。
  `onRecipesChanged(handler)`：`syncToClients` 之后、开服读完行为包配方 JSON 之后调。
  能力 `cooking_recipes`、`cutting_recipes`、`campfire_recipes`、`recipe_json_registration`、`recipe_client_sync`、`recipe_change_events`（服务端），
  `recipe_queries`、`cooking_match`（两端）。见 EXTENSION-API.md §4、§5。
- **Builder 认机械动力的写法**：`ingredient(..., data=aux, count=格数)`（只收关键字）、`ingredientTag(标签, count=1)`，`output(物品, count, data, chance)`、
  `container(物品, data)` 的参数次序和机械动力一样（`output` 的第三个位置参数是 `data`，概率写 `chance=`）；写法上的错不抛，`register()` 答
  `invalid_recipe` 并说哪里不对。见 EXTENSION-API.md §5.3。
- **`ext.recipes.findRecipe(类型, 物品名, aux=0)`**（照机械动力的 `findRecipe`）：一件东西在砧板（精确的先，再按标签）/ 营火上按哪条配方做，
  JE 配方 JSON 的样子（带 `id`），没有是 `None`；厨锅照旧用 `matchCooking`。能力 `recipe_lookup`（两端）。见 EXTENSION-API.md §5.5。
- **配方 JSON 照机械动力多认几种写法**：字符串 `"ns:name:aux"`（带 aux 的简写）、物品字典里的 `"id"`（当 `"item"`）、`"cookingTime"` /
  `"cooking_time"`（当 `"cookingtime"`）；物品名只能有一个冒号，别的多冒号写法报 `invalid_recipe`（以前被当成一个永远配不上的物品名收下，
  `cookingTime` 以前被忽略、照缺省 200 刻）。见 RECIPE-JSON.md §2、§3。
- **配方以外的登记口**：`ext.registerKnife`、`ext.registerHeatSource`、`ext.registerStove`（点着的炉灶）、`ext.registerCompostable`。
  能力 `knives`、`heat_sources`、`stoves`、`compostables`（服务端）。见 EXTENSION-API.md §6。
- **带状态条件的热源**：`ext.registerHeatSource(方块名, states={状态名: 条件})`（末尾加的可选参数，不给照旧）：方块只在几条条件都满足时热
  （条件写一个值、一组值或 `{"min": n, "max": n}`），厨锅 / 煎锅下面、手持煎锅身边处处按条件判，已经在名单、标签里的方块也一样；
  只写进农夫乐事的状态条件表、不进 `CanProvideHeatBlockList`；客户端按服务端照条件算好、随表同步发来的方块附加值（aux）判。
  能力 `heat_source_states`（服务端），新错误码 `invalid_states`（带 `message`）。见 EXTENSION-API.md §6.1。
- **标签 `ext.tags`**：`has` / `itemsOf` / `tagsOf` / `blockHas` / `blocksOf` / `generation` / `names`，词表里每个标签的名字常量。
  能力 `item_tags`（两端）。见 EXTENSION-API.md §7、[TAGS.md](TAGS.md)。
- **团队烹饪原料标签的规范**（森罗物语厨房网易版定的 18 个平铺、单数的 `common:` 标签，生的熟的都算）：农夫乐事把自己的东西登记进其中的
  `common:beef`、`common:chicken`、`common:lamb`、`common:pork`、`common:fish`（都是 `#` 嵌生、熟两个细标签）、
  `common:egg`（煎蛋）、`common:seed`（卷心菜种子、米、番茄种子，还有四种原版种子：它也是 JE 的 `forge:seeds`），森罗物语的模糊配方就认农夫乐事的这些原料；
  农夫乐事自己的配方照旧读细标签。
  `ext.tags` 新增常量 `BEEF`、`CHICKEN`、`LAMB`、`PORK`、`FISH`、`SEED`、`ANY_EGG`（`"common:egg"`；`EGG` 照旧是原版的 `"minecraft:egg"`）。
  见 TAGS.md「和森罗物语的标签对照」。
- **行为包里的配方 JSON**：任何行为包根下的 `farmersdelight_recipes/**.json`，开服时在 ready 广播之后读，写法同 `registerFromJson`。
  跨行为包读文件 2026-11-26 在游戏里核过。能力 `recipe_json_files`（服务端）。见 [RECIPE-JSON.md](RECIPE-JSON.md)。
- **兼容入口的表**：白名单多一个名字 `CuttingTagDict`（原料是一个物品标签的砧板配方，`{标签名: 和 CuttingBoardDict 一样的值}`），
  JE 的 `cutting/tag_dough`（`common:dough` 切成生意面）在这里。

变更：

- 标签词表照 JE 的约定定名（名字照 JE 1.21 的 `c:` 名、成员照 1.20.1，见 [TAGS.md](TAGS.md)「名字和成员照什么定」）：`common:fried_egg` → `common:cooked_egg`；
  两个热源标签 `common:heat_source`、`common:heat_source_lit` 合成 JE 的方块标签
  `farmersdelight:heat_sources`（方块有点燃状态的要点着才算）；去掉没有成员的 `common:chili`；新增 `common:cooked_meat`、`common:leafy_green`；
  作物、种子的标签加上原版的作物、种子（名字后来改成了单数，见下面"一律单数"那一条）；几个标签照 JE 用 `#` 引别的标签（登记进 `common:tomato` 的番茄也就算蔬菜、作物）。
  `ext.tags` 的名字常量跟着改，不留旧名：`HEAT_SOURCE`、`HEAT_SOURCE_LIT` → `HEAT_SOURCES`，
  `FRIED_EGG` → `COOKED_EGG`，去掉 `CHILI`；新增 `COOKED_MEAT`、`LEAFY_GREEN`。配方 JSON 里 JE 1.21 的 `c:` 标签名（`c:foods/raw_beef`、
  `c:tools/knife`、`c:eggs`……）也认（RECIPE-JSON.md §3、§4）。
- 蘑菇、骨头的标签名对上团队的烹饪原料标签规范（森罗物语厨房定的，平铺、单数）：`common:mushrooms` → `common:mushroom`、`common:bones` → `common:bone`
  （这两个复数名只在这一版的开发中用过，没有发过版）；`ext.tags` 的名字常量跟着改，不留旧名：`MUSHROOMS` → `MUSHROOM`，`BONES` → `BONE`。
  配方 JSON 里 JE 的 `forge:mushrooms` / `c:mushrooms`、`forge:bones` / `c:bones` 换成新名字。
- `common:` 物品标签一律单数（团队 2026-11-26 定：模组的 `common:` 物品标签都用单数）：`common:crops` → `common:crop`、`common:flowers` → `common:flower`、
  `common:cabbage_seeds` → `common:cabbage_seed`、`common:tomato_seeds` → `common:tomato_seed`、`common:mutton_chops` → `common:mutton_chop`、
  `common:cooked_mutton_chops` → `common:cooked_mutton_chop`；复数的 `common:seeds` 并进规范的 `common:seed`，`common:seed` 的成员是原来 `common:seeds` 的
  （农夫乐事的三样加四种原版种子）。这些复数名只在这一版的开发中用过，没有发过版。`ext.tags` 的名字常量跟着改，不留旧名：`CROPS` → `CROP`、
  `FLOWERS` → `FLOWER`、`CABBAGE_SEEDS` → `CABBAGE_SEED`、`TOMATO_SEEDS` → `TOMATO_SEED`、`MUTTON_CHOPS` → `MUTTON_CHOP`、
  `COOKED_MUTTON_CHOPS` → `COOKED_MUTTON_CHOP`，`SEEDS` 去掉（用 `SEED`）。配方 JSON 里 JE 的 `forge:seeds` / `c:seeds`、`forge:crops` / `c:crops`、
  `forge:seeds/cabbage`、`forge:seeds/tomato` 换成新名字。照 JE 原名的 `farmersdelight:` 标签（`heat_sources`、`meals`……）不改。见 TAGS.md「名字和成员照什么定」。
- 生意面不再登记进团队规范的 `common:noodle`（用户 2026-11-26 定：意面和面条不是一种；生意面只在 `common:pasta` 里，和 JE 一样），
  农夫乐事不再生成 `common:noodle` 的标签文件；`ext.tags` 去掉常量 `NOODLE`（只在这一版的开发中有过，没有发过版）。见 TAGS.md「和森罗物语的标签对照」。
- 方块标签 `farmersdelight:heat_sources` 多了成员 `minecraft:cauldron`（JE 标签里的熔岩炼药锅：基岩版没有这个方块，是炼药锅盛着熔岩的状态）。
  农夫乐事只在它盛着熔岩（`cauldron_liquid` 是 `lava`、`fill_level` 至少 1）时当热源；按这个标签认热源的模组也要看这两个状态。见 TAGS.md「热源方块」。
- 厨锅配方的 `text`：经典厨锅界面的搜索框照 JEI 按成品、食材的显示名和物品 ID 搜（看界面的那一端自己的语言），不再只按 `text` 比；
  没写 `text` 的配方也按名字搜得到（EXTENSION-API.md §5.3、RECIPE-JSON.md §2）。
- 农夫乐事自带的砧板 / 营火配方 ID 和原料绑死：用它登记（覆盖，或删掉以后加回来）时原料必须还是那一样，否则新的错误码 `input_mismatch`；
  也只能登记回原来那一类配方，否则 `type_mismatch`（EXTENSION-API.md §4、§5.2）。
- 兼容入口的 `CookingPotRecipeList`：被新接口删掉的配方留一个墓碑（行里多 `"Disabled": True`，`Recipe` / `Slots` 原样留着），遍历这张表的下游包要跳过它；
  新接口登记的配方 `Recipe` 可能是空列表。见 linkage.md、[COMPATIBILITY.md](COMPATIBILITY.md) §2。
- 农夫乐事自带的 28 道厨锅菜按 JE 还原了标签格（厨锅配方行多了 `Id`、`Slots` 两个键；`Recipe` 里的写法和原来一样）：别的模组的番茄、米、面团、生肉……
  登记进同名的 `netease_tags` 就能进这些菜。鸡蛋的格子收普通、蓝色、棕色三种蛋。
- 兼容入口的字典表（`CuttingBoardDict`、`CanCookedFoodDict`……）删掉的键也会同步给客户端（以前只同步新增和改动）。
- 砧板上剪刀的 6 条拆解配方多了 `item_type: "shears"`：别的模组的剪刀（物品类型是剪刀的）也能用。
- 兜底入口（主动导入 `arrisFarmersDelightScripts.Api.ExtensionApi`）的示例包上了 `try / except Exception`：农夫乐事没装时 `ImportModule` 返回 `None`，
  装的是还没有这个包的旧版本时它抛 `ImportError`（不给 `None`），这个包或门面导入时出错也原样抛出来，都当拿不到。接口本身没变。见 EXTENSION-API.md §1.4。
