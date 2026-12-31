# 农夫乐事脚本架构

行为包脚本根：`bp/arrisFarmersDelightScripts/`（Python 2.7，网易 ModSDK + QuModLibs）。

```
modMain.py              入口：dolorContainer 两端服务 + MOD.Server("Server.ModServer") / MOD.Client("Client.ModClient") + 各联动入口
QuModLibs/              框架（arrisCreate kit 的加固精简版），只读，不改
dolorContainer/         容器界面库：团队自有，由 dolorContainer 仓库的 tools/vendor.py 原样拷入（dolor.lock 记哈希），只读，不改
dolorLayouts.py         布局的绑定表：vendor 时从仓库根 layouts/*.json 编译生成，不手改
Shared/                 双端共用；不导入引擎、QuModLibs、Server、Client —— 离线可测
  Data/                 纯数据表：Cooking  Cutting  CookingPotRecipes  Farming  Food  Blocks  Effects  Mobs  MobLoot  Slicing  ChestLoot  GuideBook
                        Dishes（砧板摆盘的菜谱，tools/gen_dishes.py 从合成配方生成）
                        Remainders（原料用掉后剩下的容器：JE 的合成剩余物 + 厨锅的特例表）
                        CraftReturns（无序合成配方补还的剩余物，tools/gen_crafts.py 从合成配方生成）
                        MinedDrops（精准采集挖掉也照战利品表掉的方块 -> 哪张表，tools/gen_mined_drops.py 从方块 JSON 和战利品表生成）
                        CrumbArt  CrumbColors（盛菜、吃 / 切派、收菌落飞的方块碎屑：每块方块用 JE 哪张粒子贴图；那张贴图的颜色，FoodColors 同一个算法，tools/gen_crumb_colors.py 从 JE 的贴图生成）
                        FoodColors  BrothColors（按贴图算的颜色：FoodColors 是厨锅汤色用的图标加权平均；BrothColors 里有汤色、碎料色、倒进锅里的液体色，和砧板碎屑、煎锅 / 炉灶上东西朝上那面的熟色用的主色 MainColors，tools/gen_food_colors.py / gen_broth_colors.py 生成）
                        Fishes（JE 的物品标签 minecraft:fishes：煎着的东西朝上那面"肉和鱼"多带一点焦色的鱼那一半）
                        BiomeWater（各群系的水色，tools/gen_biome_water.py 按原版资源包每个群系的 water_appearance 生成；厨锅里的清水取它）
                        PotSunk（下锅就沉的料：倒的、打的、化的）  PotPieceTraits（配料切成碎料时算谷物 / 意面 / 肉，还是煮完拣出来）
                        HandsOnConfig（HoD 的配置表：四个站点的开关、工作台合成、搅拌、食谱书、三种烹饪倍率，缺省同 JE；整合包作者改它，不经联动契约；读法在 Rules/HandsOnOptions）
                        Tips（服务端提示说的每一句：(语言文件的键, 中文)，客户端按玩家的语言查，见「砧板和站点的几处补齐」）
                        Advancements（JE 的 21 条进度：交给成就系统的节点、每条怎么算做到，见「成就系统联动」）
  Rules/                纯规则：CookingPot（厨锅配方匹配 / 出料结算，公共函数都在这里） CropGrowth（催熟阶段表） Placement（朝向 / 放置位置；`directionOfAux` 是读方块 aux 的唯一一处） Ticks（错峰 / 概率）
                        PotSlots（厨锅配方的格子：选项的写法、逐格配对、种类的各种摆法、展开成写法）  PotRecipeTable（厨锅配方表的索引和记着的答案，只有 CookingPot 用）
                        RecipeJson（JE 写法的配方 JSON 读成规整的配方：厨锅、砧板、营火烹饪；新联动接口和行为包配方 JSON 共用）
                        CookingPotBook（厨锅经典界面的食谱：容器格号、哪些行列出来、按行号取配方、详情格与写法轮换、补食材的计划与试写法的先后）、PotSearch（经典界面的搜索：照 JEI，只在看界面的那一端用）
                        CuttingStation（切菜板站点：FD 配方 -> 刀口计划、工具判定、整批产物）
                        PotStation（厨锅站点：槽位声明、什么能放、什么用得上、盛这道菜的容器）  PotLayout（按哪道菜摆料、照书放料的计划）
                        PotLookState（厨锅"看上去是什么样"的广播怎么读）  PotModelMath（方块朝向、勺子骨骼的位移和欧拉角）
                        PotPiecesLook（汤里的碎料交给着色器的数：配料槽、出现 / 缩走的钟）  PotItem（拆下来的锅带着菜）
                        PotSupport（厨锅的支架：没有 / 托盘 / 吊把手，放下时点的是不是方块的下面、两个旗读成哪种、切换的声音）
                        PotWater（厨锅里清水的颜色：锅所在区块里 5x5 列的群系水色取平均，群系名由客户端 Compat/Diegesis/PotBiome 问来）
                        PanStation（煎锅站点：能煎什么、哪些只煎一面 / 哪些是蛋、一面多久、徽章与提示文字）  PanLookState（煎锅"看上去是什么样"的广播怎么读）
                        GrillStation（炉灶站点：能放什么、一面多久、这一下右键开不开）  StoveCover（炉灶上面盖没盖东西：JE 看那一格的形状碰不碰得到烤架区——给了选取框按它，只给名字就除了空气、液体都算）
                        GrillBlocks（灶方块 = 点着的 `StoveList` + 熄着的孪生方块 `arris:stove_extinguish`：isLit / isGrill / twinOf、前置包登记站点用的活容器 `GRILL_BLOCKS`（只读，`in`、长度、下标、遍历都行：原来的 `STOVE_BLOCKS` 就是 `StoveList` 这个列表）、
                        熄着时 FD 的件怎么冷却 `cooledTimer`、什么点得着 / 灭得了炉灶 `useOf`）
                        StoveFacing（炉灶的朝向：方块的 aux -> 站点朝向，炉灶自己的坐标 / 姿态 -> 世界，六件跟着炉灶转）
                        StoveLookState（炉灶"看上去是什么样"：广播和方块实体里存的那份怎么读）  EggLook（煎锅 / 炉灶里的蛋从生到熟的三档专用图标）
                        FryingTint（煎锅 / 炉灶上一件朝上那面的熟色：JE 的 fryingTint 用哪两张主色、哪些算肉和鱼，叠层粒子的颜色和不透明度）
                        TopOverlay（叠在一件平躺的掉落物朝上那面上的图标粒子摆在哪、SetRot 转多少、多大，掉落物停稳了没有）
                        DishStation（砧板摆盘：哪些菜搬到砧板、什么能打底、下一层、做成哪道、做几份）
                        StationBooks（四个站点旁的食谱书页：厨锅、砧板摆盘 + 切、煎锅、炉灶；服务端放料挑写法、凑份数；页脚的秒数带着配置的倍率）
                        HandsOnOptions（HoD 配置表的读法：JE 的缺省、read / readTime 的兜法、倍率夹进 0.1..10、派生规则、scaled；每次现读表，两端共用；没联动时说 HoD 不在）
                        HandsOnMode（沉浸式交互前置联动了没有：每端一个运行模式 pending / linked / outdated / standalone，linked() 问整个进程，whenDecided；只有 Compat/Diegesis/Presence 往里写）
                        SyncTables  TableWire  TableDiff  TableMerge（下游在服务端追加的表怎么发给客户端：登记哪些表 / 编码 / 算差异 / 并表，见"联动契约与客户端的表"）
                        TipWire（服务端提示发给那个玩家的客户端的写法：哪一句、填什么）
                        FoodEffects（吃喝之后的追加结算：牛奶瓶 / 热可可 / 西瓜汁 / 冰棒 / 原版汤；只返回动作，Server/FoodEffects 执行）
                        BlockDisplay（砧板 / 煎锅 / 炉灶上的物品怎么摆） ItemPose（客户端掉落物姿态换算，实机标定）
                        BoardSupport（砧板下面撑不撑得住：JE 的 canSurvive，下面那格的顶面要盖住正中 2x2 像素——按引擎给的碰撞盒判，包围盒说不准的按名字）
                        RigidSupport（盛宴、派下面撑不撑得住：JE 的 canSupportRigidBlock，顶面要盖满外圈——同一份碰撞盒、名字另加会连起来的栅栏 / 墙 / 玻璃板）
                        PistonPush（活塞推不动、粘性活塞拉不走的方块：JE 里带方块实体的那些，名单用各自现成的表，见「活塞推不动带方块实体的方块」）
                        MobLoot（刀杀死生物的额外掉落、洋葱掉落的概率结算） Slicing（刀切派 / 蛋糕 / 南瓜：剩几片、切片单） Eating（吃一份食物的饥饿 / 饱和度）
                        KnifeWear（刀挖方块 / 雕南瓜掉的那 1 点：硬度 0 不掉、创造模式不掉、耐久魔咒、剩余降到 0 以下才碎，见「刀」）
                        PumpkinCarve（拿刀雕南瓜：脸朝哪、种子从哪弹出去、初速，见「刀」）
                        Livestock（马饲料 / 狗粮喂给谁、有什么效果） ChestLoot（战利品箱追加物品的掷骰）
                        AnimalFood（原版六种动物认本包的食物：生效的实体定义 -> 每个组件每个出处追加以后的 JSON、换组的事件、定义栈折成现在该下发哪几个、
                        对着读回的现值合并：本包的都在就不发、接上别的模组加的）
                        GrowthRates（JE 作物的生长概率 -> 基岩随机刻的概率，换算只在这里） CropTick（一次随机刻长不长、长几级）
                        FarmEdits（随机刻 / 骨粉要改哪些方块） BoneMealRules（骨粉照 JE） WildSpread（野生作物骨粉蔓延）
                        CompostRules（有机肥堆沤） CompostDust（有机肥顶上冒菌丝：1/10、冒在哪） ColonyRules（蘑菇菌落） RichSoilRules（沃土催熟与湿度） StrawRules（刀收草秆）
                        CropPlanting（种子种在什么地上、种成什么、作物那一格要空着还是水源：玩家种和 ext.crops 共用） CropHarvest（哪一阶算熟、怎么收：ext.crops）
                        BlockCrumbs（盛菜、吃 / 切派、收菌落时飞的方块碎屑：JE 的 sendParticles(BLOCK) 在哪、几颗、散多开，哪块方块用 JE 的哪张粒子贴图）
                        ItemCrumbs（经典砧板切一件时飞的物品碎片：JE 的 sendParticles(ITEM) 在哪、几颗、散多开、给的速度多大）
                        Sparkle（闪亮沙拉的闪光粒子：哪些阶段冒、概率 0.05 × 份数、冒在哪）
                        Crafting（工作台合成：格子里摆的是哪条配方、实际做了几份、剩余物放回哪）
                        TableReturns（前置包工作台站点上任意配方补还剩余物：每格还什么、对上的引擎配方是不是无序、要不要补）
                        Backstabbing（背刺魔咒：物品上几级、是不是从背后打的、伤害乘多少）
                        SkilletRules（煎锅照 JE：烹饪时间含火焰附加的换算、手持热源范围、攻击冷却挑音效、耐久磨损、存取煎锅物品、创造拆煎锅记录）
                        SkilletHandRules（手持煎锅烹饪：右键按住的上报与记录、一次烹饪的计时、滋滋声概率）
                        Basket（篮子吸掉落物：收集区、往 27 格里塞的次序、冷却） RopeReel（卷绳子：整根绳子最下面一节）
                        NetBounce（安全网：摔落距离推撞击速度、弹跳系数） StoveBurn（站在点燃炉灶上的烫伤：烤架区、豁免条件）
                        BaleFall（摔在稻草捆、稻米捆上只受两成伤害：JE 的伤害、交还引擎的摔落距离）
                        BaleFacing（稻草捆、稻米捆放下时朝哪：点的那一面；方块态 arris:axis / arris:facing / arris:legacy_direction 的取值）
                        RopeClimb（爬绳子：下一刻该走的那一步） Replaceable（放方块时能直接占掉的格子、点了哪个方块放进哪一格）
                        StoveFlame（点着的炉灶自己的火：火口的火星 / 烟 / 噼啪声、灶上每件东西冒烟的概率和位置，JE 的 animateTick / particleTick）
                        TatamiMat（长榻榻米垫两格怎么摆、另一半在哪、脚下没了方块） RopeFence（绳栅栏门的开关、朝向、声音）
                        TatamiPair（榻榻米方块两两配对：放下时和谁配、另一半没了拆开；方块态 arris:tatami_facing / arris:paired 的取值）
                        SoundMix（JE 的音量 / 音调换成交给引擎的数：乘上 JE 采样自带的、除掉这边定义里采样自带的，见「声音（对照 JE）」）
                        JeSounds（橱柜开门 / 关门、吃派、喂食这几声的数和方块中心、柜门那一面） CabinetOpeners（橱柜开着的人头：第一个人开、最后一个人走才响）
                        CabinetLook（橱柜的方块态 arris:facing / arris:open：放下时柜门朝哪、柜门在哪一面、要改的是哪几个；本包的 11 种） CutMaterials（砧板上被切的东西的材质、它的破坏 / 被敲声、配方自带的切声）
                        ItemDrops（东西从方块里掉出来 / 弹出去的位置和初速，照 JE 的 Containers.dropItemStack / ItemUtils.spawnItemEntity；砧板切出来、煎锅煎好的往方块侧面弹：boardPop / panPop）
    HandsOn/            Hands-On Delight 规则内核的移植：搅锅评星、批量烹饪、刀口、煎锅 / 灶台两面、摆盘（MIT）；
                        厨锅的表现也在这里（纯计算，Pot 开头的那些）：汤面（水位、汤色、沸腾）、勺子的手感、漂着的料、碎料、
                        出锅的收尾、声音日程、徽章、盛汤和倒 / 打 / 抖的手部动作；
                        砧板的表现也在这里（Board 开头的）：板上东西的动作（落下 / 拿走 / 融掉 / 弹出）、刀口、手倒液体和磕蛋，
                        以及做成一道菜之前的十种收尾（BoardFinishKit 常量 + Plan，BoardFinishGroup / BoardFinishPlace 各种怎么演，BoardFinish.plan 入口）
  Menus/                dolorContainer 的界面模型（两端各建一份）：CookingPot（厨锅），PotRecipes（厨锅界面的食谱格：算出的内容、触屏抬起才选中的手势），
                        PotFill（厨锅界面的"添加食材"：挑写法、找来源、整体搬）
Api/
  LegacyModAttr.py      对外联动契约 v1（linkage.md 的三个函数，显式白名单）
  ExtensionApi/         新联动接口（照机械动力的 ready 事件 + 门面 ext；对外文档 docs/EXTENSION-API.md，内部见「新联动接口与配方的登记」）：
                        Events（命名空间 arrisFarmersDelight、系统名 ExtensionApi、两端的 ready 事件、接口版本、两端的能力名）、
                        Version（主包版本号 HOST_VERSION，tools/version.py 和 manifest 一起改）、Facade（ext：每端一个）、
                        Ready（每端广播一次，别的模组的处理函数出错不连累农夫乐事）；广播用的系统在 Server/ExtensionSystem、Client/ExtensionSystem；
                        Recipes（ext.recipes）+ RecipeBuilder（一句一句写成 JE 写法的 JSON）+ RecipeTables（配方存进那几张契约表、覆盖、删、写成 JE 写法）+
                        RecipeIds（配方 ID 的规矩、旧接口追加的配方的 legacy: 派生 ID）+ RecipeFiles（行为包里 farmersdelight_recipes/ 的文件定 ID、登记）；
                        Registries（registerKnife / HeatSource / Stove / Compostable 和 ext.tags）；
                        Crops（ext.crops：作物熟没熟、种子怎么种、种下、收获的分发，农夫乐事自己的处理者由 Server/ExtensionCrops 导入时交进来、
                        下游的 registerHandler 登记）
                        Devices（ext.devices 的门面）+ DeviceCalls（入参查成请求、九个键的回答、原因码、动作表），见「设备接口 ext.devices」
Server/                 服务端
  ModServer.py          导入全部玩法模块；40 个引擎事件各只挂一次监听（一张事件表加一个循环），转给 EventRegistry
  ExtensionReady        LoadServerAddonScriptsAfter：发新联动接口的服务端 ready 事件（ExtensionSystem 是广播用的系统，要广播时才注册），
                        再读全部行为包里的 farmersdelight_recipes/（Helpers/PackJson 跨包读文件），最后调一次 onRecipesChanged 的处理函数
  DeviceApi             ext.devices 的服务端：被 ModServer 导入时就把实现交进门面，认设备、过门，分给 DevicePot / DeviceBoard / DevicePan /
                        DeviceStove（各管一种设备的状态和动作，见「设备接口 ext.devices」）
  ExtensionCrops        新联动接口 ext.crops 里农夫乐事自己的处理者（照玩家的规矩种下 / 收获；摘番茄和玩家右键共用 Crops.PickTomato）：被 ModServer 导入时就交给门面
  EventRegistry.py      registerHandler / dispatch：按方块 / 物品名匹配、优先级、短路、异常隔离
  Helpers/              Engine（引擎入口唯一出处）Player Fx Heat Items Placement BlockItems（方块上的物品：广播 + 清理旧展示实体）
                        Drops（东西从方块里掉出来 / 弹出去：位置照 JE 的 dropItemStack，初速经 SetMotion 给——设不上只打日志；PopFromBoard / PopFromPan 读方块朝向往侧面弹）
                        Settle（设备上东西的结算：方块实体数据几个键的快照 / 撤回、扣手给手没成就撤回、表现层出错只打一次日志，见「设备接口 ext.devices」）
                        MinedDrops（玩家挖掉一块时，把引擎替这一格掉的换成该掉的）ScriptDrops（战利品表是空的、东西由脚本掉的厨锅、煎锅：精准采集时拿走引擎多掉的那一份），
                        见「战利品、刀与喂养」
                        PotContainer（厨锅容器格与预览槽的读写：出一份、加份数、装碗转出）
                        BoardDish（砧板摆盘的存档：叠着的层、做好的那叠；经典右键还回、拆板掉落）
                        PackJson（读全部行为包里某个目录下的 JSON：引擎内部的 server_resource，经 traceback.sys.modules 取，只在这里碰它；2026-11-26 游戏里核过）
                        Deeds（玩家做成了某件事的登记点：砧板切开一件、手持煎锅煎好一件、脚本替玩家放下方块、右键采摘；玩法模块在做成的地方报一声，
                        想知道的订阅——成就联动 Compat/Advancements 用它；没人订阅时就是一次字典查找，核心里没有"成就"这回事）
  CookingPot Skillet Stove CuttingBoard ItemToBlock Crops BoneMeal RichSoil WildCrops
  MinedBlocks           精准采集挖掉的方块照自己的战利品表掉，不掉方块自己（见「战利品、刀与喂养」）
  SkilletStock          放下的煎锅里那一叠的放进去 / 取出来（经典右键 Skillet.py 和设备接口 DevicePan 共用这一步）
  BoardStock StoveStock 砧板上那一叠的放上去 / 取下来 / 切一件，炉灶六个烤位的缺省数据 / 空烤位 / 放上去（经典右键 CuttingBoard.py、Stove.py 和
                        设备接口 DeviceBoard、DeviceStove 共用这一步；每一步分"结算"和"表现"两半，见「设备接口 ext.devices」）
  SkilletItem           煎锅物品：潜行才放成方块、方块实体里记着放下的那件煎锅（耐久 / 附魔 / 名字）、拆掉原样掉回、打一下只磨损 1 点
  SkilletHand           手持煎锅烹饪：一只手煎锅、另一只手原料，热源旁按住右键煎好一件（SkilletHold 是客户端右键上报的 RPC 端点）
  HeatConduct           下面是漏斗的厨锅 / 煎锅：热源在漏斗再下面一格，那一格变了没有邻居事件，每 0.5 秒自己重算、变了交给原来的邻居事件处理函数（热源规则在 Helpers/Heat，见"厨锅 / 煎锅下面的热源"）
  CropTicks FarmWorld   作物随机刻（照 JE 的生长概率）与它读写世界的那一层；OrganicCompost MushroomColony Straw 同属种植
  FarmlandKeep          干耕地上的作物：干的原版耕地退成泥土时先不拆作物，等 FarmBlockToDirtBlockServerEvent、看上面有没有刚落地的生物，分清是干掉（放回耕地）还是踩坏（照旧拆）
  HandCooking           每口锅的烹饪计时（HoD PotClock）：FD 原样一份一份煮，或厨师搅着整批煮、按星多送；料换了菜进度从头来（Shared/Rules/PotRecipeMemory），有人开着经典界面也按 FD 原样
  PotLook               厨锅的世界外观广播：锅里有什么、勺子在哪、煮到哪，发给 32 格内的人，静态部分写进方块实体数据
  PotServe              盛菜：取一份、记"做过几份"、给经验；主手拿着容器右键直接盛
  HandFrying            煎锅手放的一批（HoD Frying）：先煎贴锅面、等颠锅翻面、两面熟了留在锅里；右键放的照 FD 原样
  HandGrill             炉灶手放的每一件（HoD Grill）：逐件两面分开烤、等翻面、烤好留在灶台上；右键放的照 FD 原样
  StoveSwap StoveFire   炉灶点火 / 灭火：点着的是 `arris:stove`、熄着的是 `arris:stove_extinguish`（下游经 `registerStove(…, unlit=…)` 登记的一对同样，
                        `Shared/Data/Cooking.StoveUnlitDict`），换方块名等于换方块实体，StoveSwap 换之前拍炉灶自己的键（六个烤位、
                        handGrill）和朝向的快照、换完写回（事件先后两种都兜；5 秒还写不上把东西丢在地上；旧方块的移除事件用 claims 挡住；换完一秒里重发世界外观），
                        StoveFire 是 `ServerItemUseOnEvent` 优先级 11 的处理：打火石、火焰弹点着，铲子、水桶熄灭（JE 的 AbstractStoveBlock.use），用上了就认领，不再放食物
  PanLook StoveLook     煎锅 / 炉灶的世界外观广播：东西、两面烤到哪、翻面 / 取走 / 放不进 / 烤好的一次性事件，发给 32 格内的人（站点开不开着都一样），
                        新走进 32 格的人单发一份当前的、样子没变时每 5 秒再单发一份（广播丢了就这么补）、开站那一刻单发给开站的人
                        （Helpers/LookWatch：玩家位置快照 + 每口锅 / 灶一份"已经收到当前样子的人和时刻"）
  CookingPotHost        厨锅接入 dolorContainer：容器类型 + 方块宿主 + 界面数据读数；宿主的 onViewers 告诉烹饪谁开着界面
  CookingPotItem        厨锅拆下来带着锅里的菜、放回去菜还在（JE 的 copy_meal；规则在 Shared/Rules/PotItem.py）
  PotSupport            厨锅的支架：挂在天花板下面放下就是吊把手（放置前事件记点的面），潜行空手右键在吊把手和托盘 / 没有之间切（见"厨锅的支架"）
  FoodBlocks Storage RopeAndNet FoodEffects Livestock Tools DisplayGuard PlayerSession
  LegacyApi             兼容入口：导入时把三个函数挂到 ModAttr("arris")，LoadServerAddonScriptsAfter 起每秒查一次、被引擎清掉就挂回去（见「联动契约与客户端的表」）
  AnimalFood            原版猫 / 鸡 / 猪 / 兔子 / 鹦鹉 / 狼认本包的食物：读生效的实体定义、实体出现和换组以后晚两拍读现值、合并、AddActorComponent（见"战利品、刀与喂养"）
  TableSync             下游在服务端追加的表发给客户端：玩家进服发一次累计的差异，之后每 5 秒看表变没变、补发（客户端的站点表现读的是客户端那一份表）
  Basket                篮子吸掉落物（事件 + 每 0.25 秒轮询，由 Storage 导入来登记）；RopeAndNet 另管卷绳子、安全网弹跳、两种捆的摔落减伤，Stove 另管站上去的烫伤
  CabinetDoors          橱柜开 / 关门的那两个时刻：客户端（Client/CabinetDoors）报开 / 关到端点 CabinetDoorReport，按格子数人头，第一个人开、最后一个人走才响、
                        换开着 / 关着门的样子（arris:open），每 0.25 秒重数；随机刻里没人开着却还开着门的换回关门
  CabinetStates         改橱柜方块态的唯一一处（apply：柜里的东西先取出来、改、原样放回——直接 SetBlockStates 会把东西倒出来）；放下时照 facing_direction 写柜门朝向
  KnifeSlicing          刀切蛋糕、用刀拆派 / 蛋糕 / 南瓜掉切片（拆的时候先记切片单、方块真没了才兑现）
  PumpkinCarving        拿刀右键南瓜雕成雕刻南瓜、弹出 4 颗南瓜种子（ServerItemUseOnEvent 优先级 60，见「刀」）
  ChestLoot             战利品箱第一次打开时追加 FD 的物品（JE 的 add_loot_table），原版战利品表一个字不动
  CraftReturns          工作台合成后补还无序配方的剩余物（读合成格，照 JE 放回原格 / 进背包）
  Backstabbing          背刺魔咒：玩家、车万女仆的女仆从背后打中目标时在 DamageEvent 里加伤害
  TatamiMats            长榻榻米垫两格一起放、一起拆（只掉一个）、长短垫脚下没了方块就碎；RopeFences  绳栅栏门右键开关
  TatamiPairs           榻榻米方块两两配对：放下（EntityPlaceBlockAfterServerEvent）时写两块的方块态，另一半没了拆开；样子全在方块 JSON 的 permutations 里
  Pistons               活塞推 / 拉厨锅、煎锅、炉灶、砧板、橱柜、篮子时取消 PistonActionServerEvent（名单在 Shared/Rules/PistonPush，见「活塞推不动带方块实体的方块」）
Client/                 客户端
  ModClient.py          入口：query 变量、指南书界面
  ExtensionReady.py     LoadClientAddonScriptsAfter：发新联动接口的客户端 ready 事件（ExtensionSystem.py 是广播用的系统）
  Engine.py             compFactory 等 + unwrap（客户端方块实体数据的 __value__ 解包）
  Endpoints.py          服务端调用的 7 个客户端端点：放声音（可带音量 / 音调）、经典砧板切一件的物品碎片、盛菜 / 吃派 / 切派 / 收菌落的方块碎屑、粒子、方块实体 molang、挥手、提示（OnTip：按玩家的语言查出那一句再弹）
  TableSync.py          客户端端点 OnTableSync：把服务端发来的"下游追加的表内容"并进本端自己的表，重算依赖它的缓存
  Texts.py              站点界面上我们自己写的字按玩家的语言给：of(键, 缺省中文) / fill(键, 缺省, 值)，查 rp/texts 的语言文件，见「砧板和站点的几处补齐」
  BlockEntityRestore.py BlockItems.py（方块上的物品用客户端掉落物渲染）
  Input.py              跳跃键、指南书、对着方块拿原版南瓜派不吃、主手煎锅时右键的按住 / 松开上报
  CabinetDoors.py       箱子界面开 / 关的客户端事件（ClientChestOpenEvent / ClientChestCloseEvent）是橱柜就报给服务端（端点 CabinetDoorReport）
  BlockSparkle.py       闪亮沙拉的闪光：收到 BlockAnimateRandomTickEvent 就放 arris:sparkle 粒子
  CompostDust.py        有机肥顶上冒菌丝：收到 BlockAnimateRandomTickEvent 就在顶上放一颗 arris:mycelium
  StoveFlame.py         点着的炉灶自己的火：BlockAnimateRandomTickEvent 在火口放烟和火、1/10 的概率噼啪；ModBlockEntityTickClientEvent 让灶上每件东西冒烟（炉灶站点在场时不放）
  CookingPotUi.py       厨锅的 dolor 界面：登记界面模型、导入方块宿主的客户端一半和食谱格的控件（按行回收的 scroll_grid）
  Ui/                   GuideBook；CookingPotProxy + CookingPotScreen 是厨锅的旧原生界面（只在 DOLOR_SCREEN 关掉时用）
Compat/
  Jei/                  arrisJei 配方页（未安装则不做任何事；JE 的催化剂——厨锅、砧板、煎锅、炉灶、有机肥，联动时砧板也是"砧板摆盘"的，煎锅、炉灶还挂在内置的营火上——新的 arrisJei 上是正式的催化剂（Catalysts，栏里照 JE 只列玩家拿得到的物品：煎锅的物品，炉灶跟着 StoveList 里点着的换，放下的煎锅方块、熄着的炉灶不列），旧版上按它查用途给那一类的全部页（煎锅两个名字、熄着的炉灶也算））；Decomposition = JE 的"分解"分类（有机肥 → 沃土）；BoardAssembly = 联动着、砧板站点开着时多出的"砧板摆盘"分类，并把被拦的工作台配方藏起来；
                        CookPages = 煎锅、炉灶两个分类共用的分页（StationBooks.cookGroups：三种蛋一页）和配方页；厨锅、砧板的配方页轮换标签格的成员
  Create/               机械动力配方（未安装则不做任何事）：照 JE 的 recipes/integration/create 逐条（石磨 8、搅拌 3、灌注 1），JE 写标签的原料这边写同一个标签
                        （番茄酱的 2 × common:tomato，对照表 C-308），`tests/test_create_recipes.py` 拿假的 RecipeApi 记下每一句和 JE 的 JSON 逐条比
  Advancements/         成就系统（arrisAdvancements）：JE 的 21 条进度（未安装则不做任何事）。AdvBoot 听它的 ready，AdvBridge 登记节点、挂监听，
                        AdvTriggers 算推进哪一条；见「成就系统联动」
  Diegesis/             沉浸式交互前置（diegesisBp）在场时的亲手做菜站点：ServerBoot / ClientBoot 只挂 Presence（找前置包的接口、定本端的运行模式、跑步骤表，Steps 是执行器），
                        ServerSteps / ClientSteps 是步骤表（只放数据）、每个站点一步，步骤的实现是 BoardServerLink / PotServerLink / PanServerLink / GrillServerLink 和
                        BoardClientLink / PotClientLink / PanClientLink / GrillClientLink（调站点的 register，登记上了再开连带的东西）；站点模块在步骤里才导入，见「联动（沉浸式交互前置）」，
                        BoardLogic + BoardSlots / BoardGive / BoardChop / BoardAssemble / BoardTools / BoardEmit（服务端）+ BoardView + BoardDraw /
                        BoardDrawEvents / BoardThing / BoardFinishPlay（做成一道菜之前的十种收尾）/ BoardHandDraw（液体层倒、蛋层磕的那只手）/ BoardCutter + BoardMarkLine（刀口虚线，半透明粒子）+ BoardSeams（切过的缝，暗色半透明粒子）+ BoardStand（立着的刀 / 工具，
                        借来的半透明粒子）/ BoardEffects / BoardFx / BoardInv / BoardGlow（客户端）= 切菜板站点（切、摆盘、插工具），
                        声音按 Shared/Rules/BoardSounds，旁边没开站点的人由 Server/BoardLook 广播 + BoardWatch（客户端）补上声音；
                        PotLogic + PotSync + PotScoop（服务端）+ PotView + PotPick + PotHud + PotOffer（客户端，开着站点的人：点击、拾取盒和
                        拿着东西点下去怎么办（盛 / 点锅口放进去，松手才发）、勺子在手里时的 busy() 和冻住的悬停、徽章和提示、悬着的容器和它浸汤的动作）= 厨锅站点；
                        PotScenes + PotScene + PotProps + PotSceneFx + PotModel + PotFx + PotHands + PotBiome（客户端）= 谁都看得见的锅里场景：开盖、
                        汤面（清水按所在群系取色）、漂着的料、碎料、勺子、气泡蒸汽和声音、倒 / 磕 / 抖进锅的手部动作（docs/diegesis/DESIGN.md §10）；
                        PanLogic（服务端）+ PanView（客户端，开着站点的人）+ PanScenes / PanScene / PanModel / PanFx（客户端，谁都看得见的
                        锅里场景：食物落进来、颠锅、油膜热气）= 煎锅站点，世界外观由 Server/PanLook 广播；
                        GrillLogic（服务端）+ GrillView（客户端，开着站点的人：机位、托盘、命中盒、点击变动作）+ StoveScenes / StoveScene /
                        StoveWorld / GrillPieces / GrillSpace / GrillGhosts / GrillFx（客户端，谁都看得见的烤架场景：东西、落下 / 翻面 / 取走的动作、
                        热浪蒸汽和该翻了的烟、声音）= 炉灶站点，世界外观由 Server/StoveLook 广播；
                        FryTints（客户端，两个场景共用：朝上那面半熟的件上叠一颗熟色粒子，见「煎锅 / 炉灶上东西朝上那面的熟色」）；
                        DishCrafts（工作台摆出砧板菜的配方时拦下）；三个站点照 JE 的做法见 docs/diegesis/DESIGN.md §11；
                        TableHooksLink（服务端，前置包的原版工作台站点上登补还剩余物（本包的无序配方，别的无序配方按剩余物表）和砧板菜否决，table / board 两步调它）+ TableServerLink / TableClientLink（table 步骤；客户端那一步给前置包配方书的登记口登砧板菜不进书）；
                        DropPoseClientLink（客户端的 drops 步骤：前置包格子里的砧板照抬高过的手持几何重登一次摆法，见「引擎坑」里方块物品在背包里画成什么那一条）；
                        TouchFeel（客户端，四个站点共用：触屏的轻震、双击间隔、点选的东西飞上站点，问前置包的 view.buzz / view.doubleSeconds / view.flyIn，老版本没有就算了，
                        docs/diegesis/DESIGN.md §9；砧板、煎锅、炉灶在发 place 的地方调 flyIn，只在照客户端的状态放得上去时调，厨锅走内核自己的点击）；
                        FlatSprites（客户端，纯逻辑，四个站点的表现类共用：答前置包的可选钩子 flatSprite，手上拿着的方块物品里哪些引擎画成一张平面图——查 Shared/Data/FlatBlockItems（从四个站点的配方推出来的；下游经 ext.registerFlatDisplay 登的也在里面）；
                        前置包没有 FLAT_SPRITES 就不挂，docs/diegesis/DESIGN.md §9；同一个模块还答 shownAs：蘑菇丛在手上画成它那件只用来显示的平面物品，前置包没有 SHOWN_AS 就不挂）；
                        HoldMenu + PotHold / BoardHold / PanHold / GrillHold（客户端，触屏长按菜单：前置包的可选钩子 onHold 的条目和各站点的判断，只给和点一下不一样的右键 /
                        Shift 点击变体，老版本的前置包没有 HOLD_MENU 就永远不会被问，docs/diegesis/DESIGN.md §9）；
                        四个站点的开关、搅拌、食谱书、烹饪倍率读 Shared/Data/HandsOnConfig（docs/diegesis/DESIGN.md §4.1）：每个站点的 register 在配置里关了返回 None
                        （服务端、客户端同一个条件），各站点的步骤看返回值连带广播、场景、旁观声音、DishCrafts（返回 False 的步骤记成 skipped）；
                        BookSources（客户端，把各站点的食谱书交给前置包）+ BookFill（服务端，照书从背包放料）；
                        未安装（或前置包太旧）则不做任何事：除了两个入口、Presence、Steps、两张步骤表，这里的模块一个也不会被导入
```

## 分层与导入规则（tests/test_architecture.py 守着）

- `Shared/` 不导入引擎模块（`mod.*`）、`QuModLibs`、`Server`、`Client`、`Compat`、`Api`。`Shared/Menus/` 的界面模型可以导入
  dolorContainer 的纯逻辑部分（`Common/`、`Std/` 里不带 `Server` / `Client` 的模块）；库的引擎一半（`Server/`、`Client/`、
  `Std/Block/Server.py` 这类）只由 `Server/`、`Client/` 的模块导入。tests/test_cooking_pot_menu.py 在没有引擎的环境里导入界面模型，
  混进引擎的导入会让它失败。
- `QuModLibs/`、`dolorContainer/` 与生成的 `dolorLayouts.py` 是拷入件，不进下面的任何规则（完整性由 kit 与 `tests/test_dolor_vendor.py` 守着）。
- `Api/` 只导入 `Shared/`。
- `Server/` 与 `Client/` 互不导入，也不导入 `Compat/`；联动模块在 `modMain.py` 里单独登记。
  联动模块按端分：服务端的（如 `Compat/Diegesis/BoardLogic.py`）不导入 `Client/`，客户端的反之。
  联动的入口、判定和步骤表（`ServerBoot` / `ClientBoot` / `Presence` / `Steps` / `ServerSteps` / `ClientSteps`）规则表里带一份"只许导入"的清单（QuModLibs、它们自己这一组、`Shared/Rules/HandsOnMode`、
  客户端入口提醒用的 `Client/Engine`），站点模块只能在步骤里才导入（见「联动（沉浸式交互前置）」）。
- 一律显式导入，不用星号导入（`modMain.py` 的 QuMod 模板除外）。
- 不出现 `import sys`、`__import__`、`namedtuple`、`eval` / `exec`、`pickle.loads`（网易机审与安全规则）。
- 每个相对导入都要解析到真实模块；层级写错只有引擎加载时才报错，还会连累整条导入链。
- 模块名不要与 py2 会被隐式相对导入劫持的名字同名（`random.py`、`time.py`、`common.py`……）。
- 单文件 ≤ 250 行（`Shared/Data/` 纯数据表除外）、单函数 ≤ 120 行。

## 服务端事件

每个引擎事件只在 `Server/ModServer.py` 里挂一次监听：`_EVENTS` 一行一个事件（事件名，匹配键从参数里怎么取：键名、函数，或者没有），
下面的循环给每一行造一个只把参数字典原样连同匹配键交给 `EventRegistry.dispatch` 的监听挂上（`LoadServerAddonScriptsAfter` 单独一个 `@Listen`：引擎可能不给参数）。
监听函数名各不相同（`"_on" + 事件名`）：QuModLibs 的 `Listen` 按"模块.函数名"去重，重名的只挂第一个。加事件就加一行，
`tests/test_mod_server_events.py` 把每个事件和它的匹配键钉着（`tests/modserverkit.py` 把 ModServer 照着跑一遍：假的 `Listen` / `dispatch`，别的模块给空壳）。
玩法模块这样登记：

```python
from .EventRegistry import registerHandler

@registerHandler("ServerBlockUseEvent", match="arris:skillet")
def OnServerSkilletBlockUse(args):
    ...
```

- `match` 可以是名字、固定名字组（tuple）、**活的配置容器**（list / dict：下游往 `StoveList` 之类追加的名字立即生效）或谓词。
  匹配键缺省是 `ModServer` 传进来的方块名 / 物品名；`keyOf=` 可以改成从事件参数里取。
- `priority` 从大到小执行；处理函数返回 `True` 时后面的不再调用。
- `ServerItemUseOnEvent` 与 `DamageEvent` 的处理函数靠顺序区分谁来处理，优先级写在 `ModServer.py` 的模块说明里，新增处理函数要按那张表选值。
- 同一次点击会同时触发 `ServerItemUseOnEvent` 与 `ServerBlockUseEvent`，按住右键时引擎每 tick 重发。
  所有交互处理共用 `Helpers.Player.SetPlayerUsedCD` 的 0.2 秒冷却：先处理的一方认领这次点击，其余在冷却内直接 return。

## 活塞推不动带方块实体的方块（对照 JE）

JE：原版 `PistonBaseBlock.isPushable` 的最后一句是 `!state.hasBlockEntity()`（方块是 `EntityBlock` 就推不动）：伸出时这样的方块挡住整个推（`PistonStructureResolver`），
粘性活塞缩回时只收回活塞头、方块留在原地（`triggerEvent`）。农夫乐事里是 `EntityBlock` 的：炉灶、厨锅、煎锅、竹篮和木篮、砧板、11 种橱柜
（红树木那种 `ModBlockEntityTypes` 漏写了，可它是 `CabinetBlock`，照样推不动），还有帆布告示牌（这边没做）。
基岩版的引擎照推：`netease:block_entity` 的 `movable: false` 只管得住拉（粘性活塞缩回时煎锅、炉灶不在 `blockList` 里），管不住推。原来被推走的厨锅、煎锅原地还掉出一口锅 / 一把煎锅
（推一次多一个，等于被推走时脚本当成了拆掉）；厨锅原来那道"那一格是 `moving_block` 就不算拆"的判断没拦住（为什么没追），删了。

这边（规则 `Shared/Rules/PistonPush.py`，服务端 `Server/Pistons.py`）：
- 名单不另抄，用各自现成的表：厨锅 `PotItem.POT`、煎锅 `SkilletRules.SKILLET_BLOCK`、炉灶 `GrillBlocks.isGrill`（联动表 `StoveList` 里点着的，加上熄着的孪生方块）、
  砧板 `CuttingStation.BOARD_BLOCKS`、橱柜联动表 `cabinetList`、篮子 `Data/Blocks.basketList`（JE 的竹篮是这边的 `arris:basket`）；下游往这些表里追加的方块一样推不动。
- `PistonActionServerEvent`（`ModServer` 转，没有匹配键）在方块挪动之前来，这时 `blockList` 那几格上还是原来的方块：有一个在名单里就把 `cancel` 置真，
  伸出、缩回一样。只看 `blockList`（`breakBlockList` 是被推碎的），只读那几格的名字、碰到第一个就停。
- 实机（3.10.0.467018，2026-12-07）：伸出时取消，活塞不伸、方块原地不动、什么都不掉（厨锅、煎锅、点着 / 熄着的炉灶、砧板、橡木橱柜、竹篮、木篮都量过；
  对照：石头照推、黑曜石推不动、不在名单里的苹果派照推）；粘性活塞缩回时取消，活塞自己缩回去、方块留在原地（厨锅、竹篮量过）；煎锅、炉灶的缩回事件
  `blockList` 本来就是空的（引擎不拉 `movable: false` 的方块）；砧板在缩回的活塞头上会因为脚下没了支撑自己掉下来（`BoardSupport`，和 JE 一样）。
- 被取消的活塞只要还通着电就一直重试：每个被挡住的活塞每秒约 10 次事件（JE 被挡住的活塞只在邻居变了时再试，`checkIfExtend`），所以处理函数要便宜。
- 和 JE 不一样的：粘液块带着走的方块里挨着这些方块时，JE 把它们留下、别的照推；这边引擎把它们也算进 `blockList`，事件只能整个取消，整个活塞都推不动
  （2026-12-07 实机，游戏内自检的 `slime` 一项：`blockList` 是粘液块和厨锅，取消以后两个都没动；蜂蜜块没量；见「和 JE 的出入」）。
- 测试：`tests/test_piston_push.py`（本包全部方块里推不动的正好是这 18 个；有 `.refs` 时从 JE 源码再推一遍对账；下游追加的也算）、`tests/test_pistons_server.py`
  （假引擎 + 真注册表：伸出 / 缩回 × 名单里的 / 外的 / 混着的 / 空的）、`tests/test_pot_item.py` / `test_pot_break.py`（移除事件来了就掉锅、弹经验）、
  `tests/test_piston_selftest.py`（游戏内自检离线整条跑一遍，粗略模拟活塞）；接线在 `test_mod_server_events.py`、`test_event_wiring.py`。
- 游戏内自检：`Server/Debug/McdkPistonTest.py`（`mcdk_test_piston_start()`，约 6 秒后 `mcdk_test_piston_collect()`，各项的意思写在文件开头）。

## 方块 JSON 照 JE 的方块属性（被推就碎、被流水冲掉、形状、挖掘工具、拆下来的 aux）

每一样都是一张从 JE 推出来的表写在测试里，有 `.refs` 时从 FD 1.3.4 的 ModBlocks、方块类、生成的标签再推一遍对账；FD copy 原版方块的照原版 1.20.1 的写法
（表旁边写着行号）。`bp/netease_blocks` 里每个方块都要对得上一个 JE 方块（`tests/blockkit.py` 的 `OURS` / `VANILLA_CROPS`：每级作物、每级盛宴各是一个方块，
沃土耕地上的原版作物在 JE 里就是原版作物本身），新加方块要在那里登记。
- 被活塞推就碎（`tests/test_block_push.py`）：JE 的 `PushReaction.DESTROY` 写 `netease:redstone_property {"value": "break_on_push"}`（官方文档只认这一个值，
  不写的自定义方块被推着走）。DESTROY 的：六种盛宴（`feastProperties()`）、短榻榻米垫，照抄小麦的作物（卷心菜、洋葱、番茄苗、稻、稻穗）、照抄高草的（沙生灌木、
  六种野生作物、野生稻）、两种菌落、四种派，沃土耕地上的原版作物；地上的番茄藤、挂绳番茄、地毯 / 羊毛 / 栅栏一类是 NORMAL，不写。长榻榻米垫两半都写是有意差异
  （见「榻榻米垫与绳栅栏」），推不动的方块不写（见上一节）。2026-12-09 实机（3.10.0.467018，单机只加载农夫乐事，游戏内自检两轮）：写了的都被推碎、
  照各自的战利品表掉东西——卷心菜 3 级掉种子、熟的掉卷心菜和种子，熟洋葱掉洋葱（这次 4 个），番茄苗 1 级掉种子，熟稻穗掉稻穗，沃土上的熟小麦掉小麦和种子，六种野生作物各掉各的，
  菌落按年龄掉 1 / 2 / 3 / 5 个蘑菇，烤鸡满份掉自己，火腿 2 级掉骨头和碗，短垫掉自己；带方块实体的苹果派碎了什么都不掉（JE 派的战利品表本来是空的），
  脚本那边也没有多掉一份。没写的地上番茄藤、石头被推着走。
- 被流水冲掉（`tests/test_block_water.py`）：JE 流水进得去的格子里的方块被冲掉、照战利品表掉东西——进得去要方块不会含水（不是 `LiquidBlockContainer`）、
  `BlockBehaviour.calculateSolid` 又不算实心（`forceSolidOn` 的实心；没有碰撞箱的不实心；碰撞箱外接盒三边平均到 0.7292 或者高满一格的实心）。这样的写
  `netease:water_destory {"value": true}`：照抄小麦的作物、地上的番茄藤、挂绳番茄、稻穗、沙生灌木、六种野生作物、两种菌落（都没有碰撞箱）、帆布地毯（1 像素高）、
  长短榻榻米垫（2 像素高，平均 0.708）、沃土上的原版作物。稻苗、野生稻长在水里（JE 也是含水的），不写；派、盛宴、绳栅栏门是 `forceSolidOn`，锅、砧板、篮子、网、
  绳子、栅栏会含水，整格的和 15 像素高的沃土耕地算实心，都冲不掉。2026-12-09 实机：卷心菜、地上的番茄藤、野生作物、菌落、帆布地毯、短垫、沃土上的小麦被冲掉、
  照战利品表掉东西（对照的原版小麦也是）；稻苗、野生稻、苹果派、原版蛋糕不动；长垫没量。写了的方块 `MayPlace` 说放不进水源格（见「和 JE 的出入」）。
- 含水（`tests/test_block_water.py` 的 `KEEPS_WATER`，对照表 A-188、A-208、A-225、B-053、B-158、A-232）：JE 的篮子、绳子、安全网、厨锅、砧板、
  绳栅栏（原版 `CrossCollisionBlock`）是 `SimpleWaterloggedBlock`，放进水源格时水留着
  （`getStateForPlacement` 里 `WATERLOGGED = 那一格的流体是 Fluids.WATER`，流水不算），拆掉以后那一格是水源。网易有方块组件 `netease:water_source`
  （官方文档《自定义含水方块》："是否在水源方块中表现为含水"；另有只在水里放得下的 `water_only`、流水里也含水的 `water_flow_source`），
  稻苗、野生稻就是靠它（2026-12-07 实机：水里的稻苗拆掉以后那一格是水源）。篮子、木篮、绳子、安全网、煎锅写 `water_source`（2026-12-10 之前没写，放进水里把水挤掉；煎锅以前也只放进空气，见「煎锅」）；
  厨锅、砧板、绳栅栏同一天后来也写上（对照表 B-053、B-158 原来记的是引擎限制，A-232 记的是"没做的"）：JE 里含水的厨锅、砧板没有别的不同
  （`CookingPotBlock` / `CuttingBoardBlock` 只多了 `getFluidState` 和 `updateShape` 里给水排的 tick，方块实体不看 `WATERLOGGED`：泡着水的锅照样煮、热源照样看下面），
  这边也不读它们的液体层（含水的煎锅不能煎是 JE 的 `SkilletBlockEntity` 自己看的，见「煎锅」）；绳栅栏门是原版 `FenceGateBlock`（1.20.1 不含水），不写。
  这些方块本来就没有 `water_destory`（JE 里会含水的流水冲不掉），两样不打架。引擎自己放（玩家拿方块物品放）、脚本 `SetBlockNew` 放进水源格时液体层是不是水、
  拆掉留不留水、放在空气里照不照样放得下，游戏内自检 `Server/Debug/McdkWaterlogTest` 量：2026-12-10 实机篮子、木篮、绳子、安全网各三格全过（脚本放、引擎放进水源格，
  液体层都是水，拆掉那一格是水；放在空气里液体层空着、拆完是空气）；厨锅、砧板、绳栅栏的 9 格是后加的，还没在游戏里跑（厨锅是 `netease:block_container`、
  砧板和厨锅带方块实体，和 `water_source` 放在一起引擎认不认，就看这 9 格）。
- 形状（`tests/test_block_shapes.py`）：`netease:aabb` 的 `clip`（准星）、`collision`（碰撞）照 JE 各方块类的 `getShape`（作物这类 noCollission 的只有选取框，碰撞写全 0）；
  菌落（1.21.90 格式）写在每个 permutation 的 `minecraft:selection_box`。一个方块盖着 JE 好几个年龄的（洋葱、沃土上的胡萝卜 / 土豆；番茄苗第 2 级 2026-12-10 拆成了两级，各是一个年龄）取这几个年龄的外接盒，
  盛宴取托盘和菜的外接盒（托盘 1..15 见方、菜在它里面，哪个朝向都一样），饭卷拼盘按朝向写外接盒、由引擎跟着 `direction` 转（JSON 写 direction 0 朝南的
  1..15 × 0..3 × 2..14，见「和 JE 的出入」），菌落多出来的"单个蘑菇"那一档照原版蘑菇（6 × 6 × 6）。沃土耕地的碰撞 15 像素高
  （JE 的耕地形状就是碰撞）：砧板的支撑照碰撞箱判（`BoardSupport`），所以它和原版耕地一样撑不住砧板（照 JE 代码读也撑不住：支撑形状缺省就是碰撞箱）。
  2026-12-09 实机：`GetBlockClip` / `GetBlockCollision` 读回来的盒子，有预期的 21 个里 20 个和 JSON（也就是这张表）一模一样，剩下那个是沙生灌木的碰撞读成了
  大小 0 的盒子（就是没有，见「引擎坑」）；绳栅栏门的盒子跟着 `direction` 转。饭卷拼盘改成按朝向以后还没读过。
- 挖掘工具（`tests/test_block_tools.py`）：JE 生成的 `mineable/axe|hoe|pickaxe|shovel` 标签里的方块写 `netease:tier`（斧是 `hatchet`），`level` 0；只有炉灶（copy 砖块，
  要对的工具才掉）`destroy_special` 为真，别的空手照样掉。硬度 0 的沙生灌木不写。刀的那张（`farmersdelight:mineable/knife`）`netease:tier` 表达不了。
  2026-12-09 实机，`GetDestroyTotalTime`（引擎按公式算的秒数，空手 / 拿铁的对的工具）：砧板 3.0 / 0.5（铁斧），烤鸡满份 0.75 / 0.12（铁斧），稻草捆、稻米捆都是
  0.75 / 0.12（铁锄，和原版干草块一样），橡木橱柜 3.75 / 0.62（铁斧）；没写 tier 的米袋拿铁斧不变（1.2 / 1.2）。都等于 JE 的算法（1.5 × 硬度 ÷ 工具速度，铁 6）。
  真拿工具挖得快不快没量过。
- 拆下来的物品 aux 是 0（`tests/test_block_drops.py`）：带方块态的方块（`face_directional`、`block_chest`、自己写的方块态）都写战利品表，表里给出这些方块的物品的条目
  都带 `set_data 0`（不写表时引擎掉它自己、方块态进 aux，见「引擎坑」）。11 种橱柜、两种篮子、短垫、砧板各一张只掉自己的表；长垫的脚和头、关着和开着的门、
  点着和熄着的炉灶两两共用一张。厨锅、煎锅的战利品表是空的，物品由脚本掉（厨锅 aux 0；煎锅掉存着的那件煎锅物品；
  精准采集不查表，引擎多掉的那一份由 `Helpers/ScriptDrops` 拿走，见「战利品、刀与喂养」）。
  2026-12-09 实机：放成别的朝向（aux 1–3）再用 `SetBlockNew(…, 1, …)` 带掉落地拆，橱柜、红树橱柜、竹篮、木篮、短垫、长垫的脚、关着的门、砧板、点着的炉灶
  都掉一个 aux 0 的自己，熄着的炉灶掉 aux 0 的点着的；橡木橱柜里放的苹果照掉、橱柜自己只掉一个。点着的炉灶（`destroy_special`）这样拆也掉，拿空手 / 镐真拆没量。
- 游戏内自检：`Server/Debug/McdkBlockPropsTest.py`（`mcdk_test_blockprops_start()`，约 8 秒后 `mcdk_test_blockprops_collect()`；摆的方块和预期在同目录的
  `BlockPropsCases.py`，各项的意思写在文件开头），离线把它整条跑一遍的是 `tests/test_block_props_selftest.py`。上面各条 2026-12-09 的实机结果都是它量的
  （两轮；第二轮把活塞、流水两排换成六种野生作物、菌落四个年龄、红菌落和几种原版植物）。之后按结果改了自检本身：脚下两层石头（沙子下面空着会掉，
  第一轮沙生灌木因此没测到）、会弹出掉落物的格子用玻璃罩住（第一轮平台 3 格宽、上面敞着，掉落物掉下平台，同一种方块被推、被冲有时读不到掉落）、
  作物在等的几秒里长一级不算动过、原版箱子只记下来、饭卷拼盘两个朝向都读；改过的这一版还没在游戏里跑。

## 联动契约与客户端的表（下游追加的内容怎么到站点客户端）

联动契约（`Api/LegacyModAttr.py`，对外文档 linkage.md）是服务端的：`ArrisFarmersDelightInterface / Obtain / AddCookingPotRecipe` 按显式白名单把 `Shared/Data` 里的容器**按引用**交给下游，
下游在 `LoadServerAddonScriptsAfter` 里往里追加厨锅配方、砧板配方（`tool` 就是 `obtain("knifeList")` 拿到的那个列表）、可烹饪物、炉灶和热源方块，也有直接改 `obtain` 拿到的对象的。
**客户端是另一个进程，有自己的一份 `Shared/Data`，下游追加的它没有。** 经典玩法（右键）全在服务端判，不受影响；四个站点的客户端表现读的是客户端那一份，
没同步时就是"服务端认、站点客户端不认"：托盘里不亮、借不到下游的刀、点板只敲一声、下游的炉灶不开站点、食谱书里没有那一页、书里放料发的键对不上服务端的下标……

**三个函数挂在哪、怎么整局都取得到**（`Server/LegacyApi.py`）：导入时 `SetAttr` 到 `CreateModAttr("arris")`。`"arris"` 不是实体，引擎每 18000 帧（30 帧 / 秒，10 分钟）
清一次"主人不是现存实体"的组件（`ServerApp.TickApp` → `EntityMgrServer.CleanNonExistComponent`，分几批销毁；3.10 实机），之后工厂给的是一个新的空组件、三个函数都取不到：
照 linkage.md 在 `LoadServerAddonScriptsAfter` 里取到手的下游不受影响（拿着的是函数本身），用到时才去取的、十分钟以后取到的是 `None`（游戏内自检
`McdkSelfTest` 的 legacy_modattr、`McdkTableSyncTest` 都是用到时才取）。所以 `LegacyApi` 在 `LoadServerAddonScriptsAfter` 时起一个每秒的重复定时器（`KEEP_SECONDS`；
不等玩家进服——专用服务器上没人时清扫照来；引擎的重复定时器在清扫前后照常触发、`CreateGame(levelId)` 的组件也没换，3.10 实机）：工厂这会儿给的组件上
三个键一个都取不到，就三个都挂回去；还有哪一个在就不动（别的模组往这几个键上挂了自己的东西，不和它抢）。被清掉到挂回去最多空一秒。
在 `LoadServerAddonScriptsAfter` 时起定时器还没在游戏里核过（游戏内自检返回的 `checksAtStart`）。离线 `tests/test_legacy_keep.py`；游戏内自检
`Server/Debug/McdkLegacyKeepTest.py`：把清扫周期临时改成 300 帧（10 秒），看清扫真的来了、每次一秒多一点以内挂回去，collect 把周期改回去。

**联动契约原有的 21 个名字一个字没动**（`tests/test_legacy_modattr_contract.py` 锁着；同步登记的容器必须就是契约交出去的那个对象，`tests/test_table_sync.py` 逐个核对）。
2026-11-19 往白名单里加了三个给站点用的名字（只加不改，`tests/test_contract_station_tables.py`）：`DishList`、`OneSidedList`、`NotOnGrillList`——HoD 里后两样是物品标签（`KitchenTags.ONE_SIDED / NOT_ON_GRILL`）、
摆盘的菜是配方，数据包都能加；我们这边原来是规则里写死的 frozenset 和不在白名单里的生成表，下游够不着。
2026-11-26 又加了一个（只加不改）：`CuttingTagDict`，原料是一个物品标签的砧板配方（`{标签名: 和 CuttingBoardDict 一样的值}`，JE 的 `cutting/tag_dough` 还原在这里）；
契约表里不放 `#` 开头的假物品名，所以单开一张。查配方一律经 `Shared/Rules/CuttingStation.recipeOf`（精确的先，再按标签名的顺序看标签）。
同步是旁路：服务端在模块导入时记下各张表的样子，下游追加完之后把"现在 - 基线"发给客户端，客户端并进它自己的表。

**同步哪些表**（表名即契约的变量名，`Shared/Rules/SyncTables.py` 登记；客户端真有地方读的才同步，`OneSidedList` 例外，见它那一行）：

| 表 | 下游怎么改 | 客户端哪里读 |
|---|---|---|
| `CuttingBoardDict`（键 `(物品名, aux)`） | 追加键；`tool` 引用 `knifeList` / `axeList` | 砧板 `BoardStation.Env` 的 `recipeOf / cuttable / cutsWith / isToolItem / usable / shiftPlaces`（托盘亮不亮、借哪把刀、Shift 放不放、点板是落刀还是敲一声，`BoardView.py:68-101,125-130,179`）、`BoardDraw.kindOf`（问 `Env.isCarving`：板上是不是插着的工具，没开站时 `Client/BlockItems` 问同一个）、`StationBooks.boardPages / boardCurrent`（食谱书"切"的页） |
| `CuttingTagDict`（键是标签名） | 追加键 | 同上：`CuttingStation.recipeOf` 在精确的查不到时看它；食谱书的 `c:#标签名` 那一页、JEI 按标签的成员登记 |
| `knifeList`、`axeList` | 追加名字（`append`） | `Client/BlockItems.isKnife`（站点和没开站时的展示都问它）、`CuttingStation.isKnifeRecipe / fitsTool`、`BoardStation._tools`（全部配方的工具名）、`GrillStation.opens`（手里拿刀开不开炉灶，`GrillStation.py:78`） |
| `CanCookedFoodDict` | 追加键 | 都经 `Shared/Rules/Grilling`（先查这张表，查不到问引擎的营火配方）：煎锅 `PanStation.usable / canFry / friedOf / acceptsFryable`（`PanView.py:112,123`）、炉灶 `GrillStation.usable / canGrill / mayPlace / opens`（`GrillView.py:46,49,69`）、手持煎锅"煎还是吃"（`Client/Input.py:42`）；`StationBooks.panPages / grillPages`（`cookGroups`：三种蛋一页）和 JEI 的煎锅 / 炉灶页只列这张表 |
| `StoveList`、`CanProvideHeatBlockList` | 追加名字 | `GrillStation.STOVE_BLOCKS`（`GrillBlocks.GRILL_BLOCKS`：每次按 `StoveList`（还是那个列表对象）加上熄着的孪生方块现判，`GrillView.py` 交给前置包按"方块名 in 它"认站点方块：客户端先判再请求开站）、`StoveScenes`（哪些方块有场景）、`Client/BlockItems.kindOf`（灶上的东西怎么摆）、`Client/Input._nearHeat`（手持煎锅身边有没有热源，`HeatSources.heatsByAux` 读 `CanProvideHeatBlockList`）。熄着的方块不进这两张表（不烤、不烫脚、不给锅热） |
| `CookingPotRecipeList`（按下标对应） | `interface` 追加配方；`AddCookingPotRecipe` 给已有配方的 `Recipe` 列表就地加一种写法 | 厨锅索引 `CookingPot.rebuildIndex`（`PotStation.usable / mayPlace / isIngredient / isVessel`，`PotView.py:62,65`；`PotLayout`、`vesselOf`、`cookSecondsOf`）、`PotScenes.opensStation`（`:49`，读 `Vessel`）、`StationBooks.potPages / potRecipe / potCurrent`（书页的键就是下标）、dolor 经典界面的食谱格（选中的是行号；`PotSearch` 按搜索词记着过滤结果，表的长度或 `CookingPot.revision`（重建索引的次数）变了就重算：并表之后的 `rebuildIndex` 让它跟上） |
| `platePackagedFoodDict` | 追加键 | `BoardInv.typeOf`（盘装的盛宴当食物，和服务端 `GetItemType` 一致）、`BoardStation.Env.isRaised`（登记成平面图的照样扣抬高：引擎那儿是方块物品） |
| `DishList`（按下标对应） | `interface` 追加一行或几行（写法同 `Shared/Data/Dishes.py`：`result` (物品名, aux)、`count`、`ingredients` 1 到 9 个 (物品名, aux)、`extras`、`keeps`；写坏的行整批拒绝，返回 False） | 摆盘菜的索引 `DishStation.rebuildIndex`（契约追加后服务端当场重建，客户端并表后重建）：托盘里哪些亮、层接不接得上、做成哪道、食谱书的页、工作台拦哪些菜 |
| `OneSidedList` | 追加名字 | 客户端眼下没有地方读，照旧同步（下游在用这张契约表，两端一样）。服务端的煎法 `PanStation.isOneSided`（`ONE_SIDED` 就是这个列表）：煎锅 / 炉灶站点上只煎一面、不用翻。不管样子：蛋看 `PanStation.isCracked`（`PotSunk.CRACKED`，HoD 的 `cracked`），追加进来的照样画它自己、照染；也不管书上的秒数（`SkilletBook` / `StoveBook` 都写两面的时间，`StationBooks._cookPages`） |
| `NotOnGrillList` | 追加名字 | `GrillStation.canGrill`（`NOT_ON_GRILL` 就是这个列表）：炉灶站点的烤架不收，托盘里不亮 |
| `ComposterItemDict`（键 `(物品名, aux)`，2026-12-17 起同步） | 追加键；`ext.registerCompostable` | `Compat/Jei/Composting`：逐条交给新 arrisJei 的「堆肥」页（`addCompostable`），表同步并进新内容时再对一遍（删掉的键撤回）。堆肥本身还是只有服务端做 |

契约之外也同步的两张（不在白名单里，`SyncTables.OUTSIDE_CONTRACT` 写着原因，2026-11-26）：热源的状态条件 `HeatSourceStateDict`（`{方块名: {状态名: 条件}}`，
服务端登记的条件客户端也要知道）和它派生的 `HeatSourceAuxDict`（`{方块名: [满足条件的 aux]}`：只有服务端问得出方块状态，`Server/HeatAux` 照引擎的
`GetBlockStatesFromAuxValue` 算，`TableSync._refresh` 每次算差异之前先让它跟上，所以条件和 aux 集合在同一版差异里到）；客户端读它们的是
`HeatSources.heatsByAux`（`Client/Input._nearHeat`：手持煎锅身边有没有热源，见「厨锅 / 煎锅下面的热源」）。
2026-12-19 又加了 `ShownAs`（`Shared/Data/FlatBlockItems`：JE 里是一张平面图的方块物品画成哪一件，`ext.registerFlatDisplay` 往里写）：读它的是
`BoardStation` 的 `shownItem` / `drawnFlat`；并进新内容以后 `Client/BlockItems._redrawBoards` 把已经画着的砧板重画一遍。

没有同步的（`SyncTables.NOT_SYNCED` 逐个写着原因，测试核对"白名单 = 同步的（除了契约之外那两张）+ 这里的"，新增变量时会红）：`itemChangeBlockDict`、`shapedRecipeContainerDict`、`pieList`、
`canClimbList`、`cabinetList`、`WildCropDict`、`cropsDict`、`negativeEffect`、`horseComponentsDict`、`wolfComponentsDict`（只有服务端读），`uiGuideBookPath / Screen`（字符串常量，契约没法往里追加）。
联动契约之外的表（`BrothColors / FoodColors / ItemMasks`……）下游本来就够不到，没有"追加"可同步：下游的菜用兜底汤色，没有刀口遮罩（刀口线按整格画）。

**怎么同步**（纯规则在 `Shared/Rules/`，服务端和客户端各一个薄模块）：
- **基线与差异**（`TableDiff.Syncer`，服务端）：`Server/TableSync.py` 导入时建一个，记下各表那一刻的编码——下游在 `LoadServerAddonScriptsAfter` 里才追加，晚于任何模块的导入，
  客户端导入后的表也是这个样子。发的是**累计**的"现在 - 基线"，只含新增和改动：名字列表是基线里没有的名字；字典是键不在基线里、或值不一样的条目；
  厨锅配方按下标，新增的行和被 `AddCookingPotRecipe` 加了写法的行（带基线的行数 `base`）。字典表（砧板、按标签的砧板、能煎烤的东西……）**删掉的键也同步**（2026-11-26）：基线里有的、或者曾经发出去过的键现在没有了，发 `{"k": 键, "gone": true}`，客户端照删；删了又加回来的再发一次（哪怕和基线一样）。名字列表照旧只加不删；厨锅配方删配方是打墓碑（`Disabled`，一行变了）。
- **编码**（`TableWire.Codec`）：Call 载荷的规矩是键 `str`、列表元素类型一致、没有 `unicode`、元组到对端变列表（前置包 `Shared/Wire.py` 记着同一组，两个包互不导入，
  测试用它的 `wireProblem` 核对每条消息），所以数据表里的值要换写法：`(物品名, aux)` 压成 `{"$pair": "名字|aux"}`，别的元组 `{"$tuple": …}`，类型混着的列表 `{"$mixed": {"0": …}}`；
  **就是** `knifeList` / `axeList` 等登记过的那个列表对象的，写成 `{"$ref": "knifeList"}`，客户端换回它自己的那一个——砧板配方的 `tool` 和服务端一样是引用，之后追加的刀对所有配方一起生效。
  py2 的 `unicode` 两端各换一次 `str`。传不了的值（自定义对象、集合、键不是 `str` 的嵌套字典、嵌套超过 16 层）：**那一条跳过并记日志**（`[arrisFarmersDelight] 表同步：…`），别的照发；
  厨锅配方新增的那一行编不了时放一个空行占着下标（书页的键、书里放料发的键都是下标，后面几行不能错位）。deepcopy 不认的东西让"变没变"的快速检查退成每次重算，同步不会停。
- **并表**（`TableMerge.apply`，客户端）：就地改、不换对象（前置包拿着的容器每次按 `StoveList` 这个列表对象判）；幂等（本端已经有一样的东西就不动它：重复收、晚收都一样，
  单机联机两端共用一份表时也不会把下游手里的配方字典换成副本）；厨锅配方里本端已有的行就地合并（行字典、`Recipe` 列表都原地换内容，不换对象；每格的选项是行里的 `Slots` 键，照常过线）；
  一条条隔离，换不回来的条目记日志跳过，消息本身不对（版本、表名、种类，或 `base` 比本端的表还长：两端不是同一版）整条不理；
  并进去有变化的表重算缓存：厨锅配方索引（`CookingPot.rebuildIndex`）和砧板的工具表（`BoardStation.invalidate`，它的缓存键现在也看 `knifeList` / `axeList` 的长度）。其它站点读表都是现读的，没有缓存。
- **什么时候发**（`Server/TableSync.py`）：① 玩家进服（`ClientLoadAddonsFinishServerEvent`：客户端刚加载完 Addon、端点已经登记好；dolorContainer 也在这时把绑定的方块名告诉客户端）
  发一次累计的差异——必须在他开任何站点之前，而且"这一下右键开不开站点"是客户端先判的（`StoveList` 里没有的方块客户端根本不会去请求开站），**所以不能等开站时再发**；
  ② 之后每 5 秒看一眼表变没变（下游可以随时追加，也可以不经接口直接改 `obtain` 拿到的对象，没有事件可听；一次检查是几张表和上次的深拷贝在 C 层比一下，开发机上不到 0.1 毫秒），
  变了就把新的一版补发给进过服的人，每张表记着自己的版本（`rev`），补发只要他没收过的那几张；没进服的人（客户端还没加载完）和走了的人不发。没有任何追加时什么都不发。
  两条路都要：万一某个环境里 `ClientLoadAddonsFinishServerEvent` 比下游的 `LoadServerAddonScriptsAfter` 还早，定时那条 5 秒内补上。热重载脚本之后进过服的名单是空的、
  也不会再有进服事件，调试时用 `TableSync.step(everyone=True)`（游戏内自检的追加函数里就是它）。
- 客户端端点 `OnTableSync`（`Client/TableSync.py`；`status()` 给调试看收了几条、改了几张、跳过几个）。并进去有变化时叫 `SyncTables.watch` 登记的函数
  （2026-12-17 起；JEI 联动拿它在 `StoveList` 变了时重登炉灶的催化剂、`ComposterItemDict` 变了时重登堆肥页），一个出错只打印。单人游戏两端共用一份表，不走这一路。

**限制**：名字列表（刀、炉灶……）只同步新增，下游从列表里删的名字客户端留着（多认一个不会坏事）；只靠标签认的刀（`arris:knife` / `common:knife`，不在 `knifeList` 里），
客户端经 ItemTags 问客户端的口（`Client/BlockItems.isKnife` → `Shared/Rules/Knives`，见「标签（netease_tags）」）；JEI 联动（`Compat/Jei`）里"烹饪""砧板""煎锅""炉灶"四类和联动时的"砧板摆盘"登的是懒加载函数（不缓存，查的那一刻照现在的客户端表和标签算：晚到的下游内容、表同步晚于界面就绪时才到的附属包配方、标签的引擎口准备好以后才认得的附属包标签（玉米乐事的 `common:corn`）都在，`ItemTags.generation()` 变了下次查就按新的答；以前界面就绪时登记一次——"烹饪""煎锅""炉灶"按 arrisJei 的物品表走一遍，进世界头几秒那张表可能只有原版物品，模组的菜就没页；"砧板"按自己的表登，那一刻口没准备好的话只认静态词表，附属包标签的配方整条不登；"砧板摆盘"在联动判定出来时按 DishList 登，表同步晚到的菜没页），只有"分解"还是界面就绪时登一次（就一页，不读表）；新的 arrisJei（能力标志 `ALL_RECIPES`）上这五类还各登了交出全部配方的函数（`Compat/Jei/Registry.SetAllRecipes`：取一类的全部、对催化剂按 U 时现给，不再把物品表逐件问一遍不缓存的懒加载函数）；站点开着时表又变了，托盘亮不亮等下次开站才按新表算
（`BoardView._usable` 每次开站建一份）；已经加载好的下游炉灶方块，场景要等下次加载 / 广播才建。

## 标签（netease_tags）

网易 3.10 的 `netease_tags`：农夫乐事登记一套 `common:` 词表，别的模组往同名的标签里放自己的东西，双方就认得对方的番茄、刀、热源（对外文档 docs/TAGS.md）。

- **团队的规范**（2026-11-26 起）：烹饪原料的标签以森罗物语厨房网易版定的 18 个平铺、单数的 `common:` 标签为准（`Tags.COOKING_STANDARD`；
  TAGS.md「和森罗物语的标签对照」）。它们是"粗"的类，生的熟的都算。农夫乐事登记了其中 12 个：牛、鸡、羊、猪、鱼用 `#` 嵌自己的生、熟两个细标签，
  蛋嵌做熟的蛋，番茄、米、面团、蔬菜、蘑菇本来就同名，种子 `common:seed` 就是 JE 的 `forge:seeds`（嵌卷心菜种子、米、番茄种子，原版的四种种子也写上）；
  辣椒、面粉、生菜、肉丸、肉不登记，面条也不登记（用户 2026-11-26 定：意面和面条不是一种，生意面只在 `common:pasta` 里）。
  农夫乐事自己的配方只读细标签（生 / 熟分开是 JE 配方的原意）和原版的 `minecraft:egg`，不读粗标签（`tests/test_netease_tags.py` 的 `testTheTeamStandard` 守着）。
- **名字一律单数**（团队 2026-11-26 定：模组的 `common:` 物品标签都用单数）：细标签的名字照 JE 1.21 的 `c:` 名取最后一段，JE 写复数的这边写单数
  （`common:bone`、`common:mushroom`、`common:crop`、`common:seed`、`common:flower`），照物品名起的也是（`common:tomato_seed`、`common:mutton_chop`）；
  常量名跟着标签名（`Tags.SEED`、`Tags.CROP`……），改了名的不留旧名。例外只有照 JE 原名的 `farmersdelight:` 标签（`heat_sources`、`meals`……）。
  作物、种子、花这三个标签机械动力附属也读，它同一天改读单数名（它的提交 `aa8fc45`）；原来另有的复数种子标签并进了规范的 `common:seed`
  （`tests/test_netease_tags.py` 的 `testCommonItemTagsAreSingular` 守着，改名的对照在 docs/API-CHANGELOG.md）。
- **词表**：`Shared/Data/Tags.py` 一张表说了算（标签名常量、`ITEM_TAGS` / `BLOCK_TAGS` 的成员、原版自带的 `VANILLA_TAGS`、JE 标签名的对照 `JE_NAMES`）；
  `py -3 tools/gen_tags.py` 从它生成 `bp/netease_tags/`（一个标签一个文件）和 docs/TAGS.md 里的词表，`tests/test_netease_tags.py` 核对是不是最新。
- **JE 农夫乐事自己的 `farmersdelight:` 标签**照 JE 的名字，带 `/` 的照抄（`farmersdelight:cabinets/wooden`，3.10 实机标签名可以有 `/`；名字常量把 `/` 写成 `_`：
  `Tags.CABINETS_WOODEN`）。读的方块标签九个（热源、导热、托盘、堆肥催化剂、沃土不催熟、菌落长在哪、倒挂着长的植物、切蛋糕、番茄藤爬的绳子），每个对着一张原来的名单；
  分类的物品标签十一个、方块标签六个（`Tags.CATEGORY_BLOCK_TAGS`：feasts、pies、wild_crops、mushroom_colonies、cabinets、cabinets/wooden，2026-12-09 补的，对照表 C-299），
  给别的模组用、农夫乐事自己不读；分类标签物品、方块两份同名（`testTheVocabulary` 只许这六个两边同名），方块那份的成员是这边的方块名——盛宴的每一份、空盘各一个方块，都列上。
  JE 用 `#` 引分类标签的地方这边也引（堆肥催化剂引 `mushroom_colonies`、沃土不催熟引 `wild_crops`、`cabinets` 只引 `cabinets/wooden`）。
  `farmersdelight:ropes`（2026-12-10，对照表 A-055、C-186）对着 `CropTick.ROPES`，番茄藤随机刻往上爬、骨粉催熟番茄时都经 `CropTick.canClimb` 认（JE `TomatoBlock.canClimbBlock`，
  配置 `enableTomatoVineClimbingTaggedRopes` 缺省开）；藤没了放回去的仍是本包的绳子（JE 的 `defaultTomatoVineRope`）。
  JE 另外三个方块标签（`campfire_signal_smoke`、`straw_blocks`、`terrain`）没登记：它们管的玩法这边要么不读标签、要么没做，登记了也不起作用（TAGS.md 有一句）。
- **查询**一律经 `Shared/Rules/ItemTags`（`has` / `itemsOf` / `tagsOf` / `blockHas` / `blocksOf` / `generation` / `refresh`），不直接调引擎。
  引擎口是 `Shared/Rules/TagPort.EnginePort`，两端的 `Tags` 模块（`Server/Helpers/Tags.py`、`Client/Tags.py`）装上它，由两端入口最先导入；
  单机时两端在一个进程里，两个口都在用服务端的。
- **准备好之前**（客户端进世界之前读不全）：枚举（`itemsOf` / `blocksOf`）只给静态表；按单件问的（`tagsOf`、`has` 里按物品问的那一半）照样问引擎、
  并上静态表，但不缓存。**准备好**（有反查接口时，反查 `common:raw_beef` 里出现了原版的 `minecraft:beef`；3.10 以前按物品问得出原版物品的标签）之后：
  静态表 ∪ 引擎的答案，按标签 / 物品缓存；准备好的那一刻、装卸口、`refresh()` 时换代（`generation` 加一），按标签建了索引的地方据此重建
  （厨锅的 `PotRecipeTable` 准备好之前一个答案都不记，见下一节）。
- **判断点**：`Shared/Rules/Knives`（是不是刀：`knifeList` ∪ `arris:knife` ∪ `common:knife`）、`HeatSources`（热源方块：`CanProvideHeatBlockList` ∪
  JE 的 `farmersdelight:heat_sources`，有点燃状态的要点着；写了状态条件的方块——`HeatSourceStateDict`，炼药锅要盛着熔岩——只按条件判，见「厨锅 / 煎锅下面的热源」）、
  `Grilling`（能煎烤什么：先查 `CanCookedFoodDict`，查不到问引擎的营火配方，自己也有一个口；营火配方只在自己那一端的线程里答得出，
  客户端线程里问服务端的口引擎会记两行 ERROR（`Not on server thread` / `get_client_recipes_by_input error: level is null`），所以按线程记着先问哪一端，
  还没记着时先问在这个线程里装口的那一端）；
  厨锅的标签格、砧板按标签的配方也问 `ItemTags`（见下一节）。
- **自检**：两端的 `McdkTagsTest`（`Server/Debug`、`Client/Debug`：口准备好没有、词表每个标签引擎反查到的成员和静态表比、刀、营火配方的原始返回值和解析、
  热源标签；`mcdk_test_tags_standard` 报团队规范的 18 个标签引擎里现在的成员、`#` 嵌套并没并上，装了森罗物语厨房时服务端那份再问它的认料函数
  `item_matches_ingredient` 认不认农夫乐事的东西、两端看它按标签名记的缓存过没过时；怎么调写在文件头）。反方向是 `Server/Debug/McdkKcTagsTest`：
  森罗把十样东西登记进农夫乐事读的细标签以后（它 2026-11-26 的提交 `9ea2b05`，TAGS.md「森罗已经登记了」），引擎里有没有、`ItemTags` / `Knives` /
  `HeatSources`（炉灶点着 / 没点着）认不认、厨锅拿森罗的原料凑不凑得出菜；没装森罗时说明没装。`tests/test_netease_tags.py` 的
  `testTheStandardIsKaleidoscopesOwnFiles` 对着森罗工程里的文件核对对照表和那张表，`testKaleidoscopeAlsoReadsOurKnivesAndRice` 核对森罗反过来认农夫乐事的
  刀、米饭、卷心菜（它 2026-11-26 晚上的 `c254893` / `6287898` / `4be4319`，TAGS.md「森罗也认农夫乐事的东西」）；森罗的 main 进这几个提交之前、之后两种样子都认
  （`FD_KC_DIR` 指定森罗工程）。

## 新联动接口与配方的登记

对外文档：docs/EXTENSION-API.md（接口）、docs/RECIPE-JSON.md（配方 JSON）、docs/COMPATIBILITY.md（兼容承诺）、docs/API-CHANGELOG.md（变更记录）。
兼容入口（linkage.md 的 ModAttr 三个函数，`Api/LegacyModAttr.py`）照旧，新接口和它读写同一份数据。

**ready 和门面**（`Api/ExtensionApi/`）：服务端 `Server/ExtensionReady.py` 在 `LoadServerAddonScriptsAfter`（经 ModServer → EventRegistry）、客户端
`Client/ExtensionReady.py` 在 `LoadClientAddonScriptsAfter` 调 `Ready.publish(side, 系统)`：每端只播一次，载荷 `{"extension": ext, "side", "apiVersion"}`，
广播用的系统 `("arrisFarmersDelight", "ExtensionApi")` 到要广播时才注册（`Server/ExtensionSystem.py`、`Client/ExtensionSystem.py`），拿不到系统只打日志、
别的模组的处理函数抛了异常接住打一次调用栈。门面 `Facade.getExtensionApi(side)` 每端一个；能力名在 `Events.SERVER_CAPABILITIES / CLIENT_CAPABILITIES`
（`tests/test_extension_docs.py` 核对和 EXTENSION-API.md §3 的表一样）。`Api/` 只导入 `Shared/`：服务端要做的引擎的事（`syncToClients` 时现在就同步）
由 `Server/ExtensionReady` 在广播之前经 `Recipes.provide(syncNow=…)` 交进去。服务端广播之后接着读行为包里的 `farmersdelight_recipes/**.json`
（`Api/ExtensionApi/RecipeFiles.py` 定 ID、登记；跨包读文件的 `Server/Helpers/PackJson.py` 用引擎内部的 `server_resource`，经 `traceback.sys.modules` 取，
`files()` 自己往下列子目录——成就系统记着引擎的 `list_server_directory` 只给一层、专用服务器上不往下列就读不到，我们只在开发版游戏里量到过它递归，
打包后、专用服务器上没量过；`listing()` 照旧只列一层。2026-11-26 在游戏里核过：探针包里不写 id 的 JSON 读到了，能力名 `recipe_json_files` 因此登记，`Events.RECIPE_JSON_FILES_VERIFIED`），再调一次 `onRecipesChanged` 的处理函数；
`ExtensionReady.scanReport()` 给自检读这一次读了什么。

**配方存在哪**：不另起存储，还是联动契约的那几张表（表同步、六个下游包、十几个读表的地方都建在上面），只加可选的键：
- 厨锅：`CookingPotRecipeList` 的一行多 `Id`（配方 ID）、`Slots`（每格的选项：`"ns:name"`、`(名, aux)`、`"#标签"`）、`Disabled`（墓碑）。
  农夫乐事自己的 28 道照 JE 写 `Id`（`farmersdelight:cooking/<JE 文件名>`）和 `Slots`（JE 的 forge: 标签换成词表名，`tests/test_cooking_pot_data.py`
  在 `.refs` 在场时逐格核对），`Recipe` 照旧是原来那 170 种写法（`CookingPotRecipes._dish` 由同一份格子展开：标签按词表里农夫乐事登记的成员，蛋只展开普通鸡蛋）。
  新接口登记的那一行，`Recipe` 是按登记那一刻标签的成员展开的快照（最多 64 种，`RecipeTables.SNAPSHOT_WAYS`），只给只认物品写法的旧读者看。
  下标是身份（书页的键、`PotRecipeMemory`、站点），所以同 ID 覆盖是原地换内容、删除是打墓碑，都不挪下标。
- 砧板：原料是物品的在 `CuttingBoardDict`，是一个标签的在 `CuttingTagDict`（键是标签名，不带 `#`；联动契约白名单第 25 个名字）；查配方一律经
  `CuttingStation.recipeOf / recipeKeyOf`（精确的先，再按标签名排序看 `ItemTags.has`）。新接口登记的条目多一个 `"id"`（随表同步，两端按 ID 查到的一样）。
  同一样原料按工具分的第二条起（JE 按"原料 + 工具"认配方：末影珍珠拿刀切、拿圆石砸）在 `CuttingVariantDict`（`{原料的键: [条目, ...]}`，
  不在契约里、随表同步，能力 `cutting_by_tool`）：契约表一样原料照旧只放一条（现在的第一条，删了由第二条顶上，`Api/ExtensionApi/CuttingTables.py`），
  工具重了的不收（`Shared/Rules/CuttingRecipes.overlaps`）。一件东西的候选、拿哪件工具按哪条切在 `Shared/Rules/CuttingRecipes.py`：
  真切的那一下（经典右键 `Server/CuttingBoard._process`、设备接口的 `board.cut`、站点的 `BoardChop`）按工具挑（`CuttingStation.recipeForTool`），
  只问"切不切得了 / 第一条是哪条"的照旧 `recipeOf`；站点的刀口计划按第一条（HoD 的 `plan` 取 `recipesFor` 的第一条），这一刀的产物、声音按挑到的那条。
  JEI、食谱书每条一页（第二条起的书页键是 `c:物品名:aux@配方 ID`）。测试 `tests/test_cutting_variants.py`。
- 营火：`CanCookedFoodDict[原料] = 成品名`，值的形状不变；登记用的 ID 只在服务端的 `RecipeTables._ids / _keys` 里，客户端查到的是派生 ID。
- 配方 ID 的规矩和旧接口追加的配方的派生 ID（`legacy:…`，厨锅同一成品按表的先后加 `_2`、`_3`）在 `RecipeIds.py`；
  JE 写法的 JSON → 规整的配方在 `Shared/Rules/RecipeJson.py`（Builder 写出来的就是同一份 JSON，`registerFromJson` 和 `register()` 走同一条路）。

**厨锅怎么配**（`Shared/Rules/CookingPot.py` 是公共函数，索引和记着的答案在 `PotRecipeTable.py`，格子在 `PotSlots.py`）：照 JE 的 `RecipeMatcher.findMatches`，
一条配方有 `Slots` 形（锅里每件东西分给一个收它的格、格子正好用完：二分图完美匹配，最多 6 格）和 `Recipe` 里每种旧写法（多重集合相等）两种形，
几条都配得上时表里靠前的赢；墓碑和坏行哪里都不认。配上的是旧写法时余料照那种写法算（和原来一样）。按排好序的输入记答案；`rebuildIndex()` 只作废、
下次用到时重算（登记一条不再整张重建），`ItemTags.generation()` 变了清掉记着的答案，引擎口准备好之前不记。站点的候选摆法 `candidatesFor` /
`partsFor` 在旧写法之外加上格子能给的摆法（`PotSlots.partsOf`）。读格子的地方：经典界面的详情轮换（`CookingPot.framesOf`）、"添加食材"
（`waysWith`：按锅里和背包里有的料把格子具体化成写法）、站点的食谱书（`optionsOf`）、JEI（`usesOf`）、汤里漂的碎料（第一帧）。

**表同步**：新键都是 `str` / `list` / `tuple` / `dict`，照常过线（`tests/test_table_sync.py` 核对并表后 `Slots` 还在）；字典表删掉的键也同步
（见上面「联动契约与客户端的表」），所以新接口删砧板、营火配方客户端跟着删；厨锅删配方是墓碑（一行变了）。
不冻结：表一直是活的，ready 之后再登记照样生效、5 秒内同步，`syncToClients()` 现在就发（`TableSync.step()`）。

**测试**：`test_extension_api`（协议、门面、ready、接线）、`test_extension_recipes`（三类配方、ID、覆盖、删除、客户端）、`test_extension_registries`、
`test_recipe_files`（行为包 JSON、PackJson、先广播再读再通知）、`test_extension_docs`（能力名和文档一致）、`test_pot_slots`、`test_cooking_pot_data`、
`test_cooking_pot_match`（和原来的索引逐种写法同一结果）、`test_pot_slot_readers`、`test_cutting_tags`、`test_table_sync_deletions`。
游戏内自检 `Server/Debug/McdkExtApiTest.py`（文件头写着怎么调）。

**作物 `ext.crops`**（能力 `crop_farming`、`crop_handlers`，只在服务端；EXTENSION-API.md §12）：给替玩家种地的模组（车万女仆的种田）问熟没熟、
种子怎么种，照玩家的规矩种下、收获；下游模组（玉米乐事的两格高玉米、农夫暇事的茶树 / 咖啡……）能 `registerHandler` 登记自己的作物。
门面 `Api/ExtensionApi/Crops.py` 是一条分发（只导入 `Shared`）：处理者是带同样四个方法的对象，农夫乐事自己的是第一个（`Server/ExtensionCrops.FarmersDelightCrops`），
下游的按登记先后排在后面；`matureState` / `seedPlanting` 第一个不是 `None` 的算数，`plant` 交给第一个认这颗种子的、`harvest` 交给第一个认那一格方块的
（读方块名用交进来的 `nameAt`）；`matureState` 写了状态名的（下游看方块状态的作物），`harvest` 交出去之前用交进来的 `statesAt` 现读那一格，
状态值 ≥ 最小值才交（没有这个状态、读不到、不是数当没熟）；一种方块几个成熟状态的另带 `anyOf`（2026-12-16，能力 `crop_mature_states`，
农夫暇事的双果咖啡茎），任一条够了就交，规整和核对在 `Api/ExtensionApi/CropMaturity.py`。处理者可选的第五个方法 `boneMeal` 给沃土催熟用
（`CropBoost.askHandlers`，能力 `rich_soil_boost`，见「沃土与沃土耕地」）；反过来下游的土催熟农夫乐事自己的植物是门面的 `boost`
（2026-12-17，能力 `crop_boost`）：不是分发，只交给农夫乐事自己的处理者（`FarmersDelightCrops.boost` = `Server/BoneMeal.BoostOwnPlant`），不问下游的。处理者抛了异常、答案写法不对（`matureState` 少了 `state` / `value` 哪个键——`{}`
不能当"无条件熟了"抢走后面的处理者；`plant` / `harvest` 答的不是 `True` / `False` / `None`，只认真的 `True`）：接住、按 (处理者, 方法, 哪种错)
只打一次、当它不认识 / 没成；门面替处理者把参数规整好、把答案规整成新字典（调用方改了不影响处理者）。名字（`_name`）去掉末尾的空格以后
要是 `ns:name`，交出去的是原样、不 strip：农夫暇事的茶籽 ID 引擎里注册的就是 `"arris:tea_seeds "`（老存档里也是），去掉了对不上；开头、中间有空格的不认。
`Server/ExtensionCrops.py` 被 ModServer **导入时**就 `Crops.provide(own=…, nameAt=…, statesAt=…)`（三样交齐才算接上），
不挂在 `LoadServerAddonScriptsAfter` 上（各模组这个事件的先后没有保证，别的模组什么时候拿到 ext 都要能用），交进来之前四个方法答 `None` / `False`。
农夫乐事自己的表是纯规则、玩家和接口读同一份：`Shared/Rules/CropPlanting`（种子 → 种成的方块、土壤、介质：引擎替种子种的三样、稻米、
沃土耕地上的原版种子；`Server/Crops` 的 `SEED_CROPS` / `SEED_GROUND` / `_RICE_GROUND`、`Server/RichSoil.SEEDS` 就是这里的对象）、
`Shared/Rules/CropHarvest`（熟了的方块 → 收法：BREAK 打掉可种回第 0 阶、PICK 照右键摘番茄（`TomatoVine.PICKED`）、PANICLE 打掉熟稻穗、
下半回到成熟的稻苗）。摘番茄和玩家右键共用 `Server/Crops.PickTomato`（掉落、5% 烂番茄、声音、退回的那一阶一样）：它先现读那一格，
还是调用方以为的那株熟番茄才摘（玩家这次点击的事件可能在别的模组经接口摘过以后才处理到，事件里的方块名就过期了），先退阶、写上了才掉番茄、
响声，玩家那边摘成了才记 `Deeds.HARVESTED`（成就）；打掉的走 `FarmEdits.destroy`（照战利品表掉）再放第 0 阶；
熟稻穗打掉以后当场把下半 `rice_supporting` 换回 `rice_stage3`（不等邻居事件）；收的实体主手拿着刀时照 `Server/Straw`
换成稻米、掉稻草。种下不扣种子、收获不发成就、都不查领地（调用方的事）；种下要看光的作物照 `CropTick.tooDark`（稻苗不看光、不读亮度）。
稻米的介质是水源（`CropPlanting.waterSource`：`minecraft:water` 或 `minecraft:flowing_water`、方块状态 `liquid_depth` 是 0；JE
`RiceBlock.getStateForPlacement` 要那一格的流体是水、`getAmount() == 8`，不分静水 / 流水；`liquid_depth` 不是 0、读不到状态的都不算；
放野生稻的 `WildCrops._fullWaterSource` 用的是同一个函数）：玩家拿稻米种（`Server/Crops._plantRice`，`GetBlockStates`）和 `plant`（交进来的 `statesAt`）
都是那一格是水才读状态。只管种下那一刻：稻苗活着（`OnCropNeighborChanged`）只看脚下、不看水源——JE 的稻苗 `getFluidState` 自己报满格的水源，
`canSurvive` 的水那一半对种下了的稻苗永远成立；这边照着改的话，以前只按方块名种进流水里的稻苗下一次邻居更新就被冲掉。
菌落、野生作物不收（JE 的车万女仆也不收）。改世界的那一下写上了才结算：`FarmWorld.apply` 看引擎的回答（`SetBlockNew` / `SetBlockStates`
在区块没加载、离玩家太远时答 False），有一条没写上就停下、答 False、后面的不写不掉；种下没写上答 False、不响声，打掉 / 摘没写上答 False、
不掉稻米 / 稻草 / 番茄、不补种；补种、稻穗下半回到稻苗是打掉以后的事，没写上不改答案。
测试 `tests/test_extension_crops.py`（表对着阶段表和方块定义、门面两端、实现没交之前、参数写法、假引擎里种和收的每一种、拿刀、
接口摘过以后才处理到的玩家点击、写方块没成（注入 SetBlockNew 答 False）的种、收、摘和 `FarmWorld.apply` 停在哪、
下游登记：两格高的作物、先后、第一个认的说了算、抛异常 / 答错（`{}` 和缺键、`"false"` 这类答案）、看方块状态的作物没熟不交、
重复登记、缺方法、接线；稻米只种水源：流水、`liquid_depth` 不是 0、读不到状态的不种，叫 `flowing_water` 的水源照种，
接口和玩家两条路、和放野生稻同一个函数；末尾带空格的名字原样交到处理者、开头 / 中间有空格的不交）；
游戏内自检 `Server/Debug/McdkCropsTest.py`（`refused_rice_flowing`：写 aux 3 的水、读 `liquid_depth`、种不下；
`tests/test_crops_selftest.py` 离线跑一遍）。


## 设备接口 ext.devices（给女仆这类非玩家执行者，2026-12-16）

对外文档 docs/EXTENSION-API.md §11（能力 `device_state_query` / `device_intents` / `heat_query` / `stove_replace`），挑工具的 `ext.recipes.toolFits` 在 §5.10
（能力 `cutting_tool_check`，两端）。给车万女仆点单用：女仆读厨锅 / 砧板 / 煎锅 / 炉灶的状态，按意图放料、取东西、切菜。

**分层**：门面 `Api/ExtensionApi/Devices.py`（只导入 Shared）查入参（第一道门 `bad_args`，`DeviceCalls.request`）、把进出的东西拷一份、接住异常
（打调用栈，动作回 `internal`、`view` / `blocks` 回 None、`isHeated` 回 False）。服务端 `Server/DeviceApi.py` 在**被 ModServer 导入时**就
`Devices.provide(...)` 交进实现，不等 `LoadServerAddonScriptsAfter`（别的模组的那一刻和农夫乐事的谁先谁后没有保证，女仆可能比 ready 先用到它）；
它过后五道门（not_a_device → bad_action → denied → wrong_dimension → too_far，执行者脚下到方块中心 7 格），再分给四个设备模块
`DevicePot` / `DeviceBoard` / `DevicePan` / `DeviceStove`（各有 `BLOCKS`、`view`、`act`）。回答的九个键、原因码、动作表在 `Api/ExtensionApi/DeviceCalls.py`。

**不另抄玩法**：放料、取料、切一件和玩家右键是同一步——砧板 `BoardStock.room / putOn / takeOff / cutOne`，煎锅 `SkilletStock.room / fill / takeOut`，
炉灶 `StoveStock.freeSlots / placeFood`（CuttingBoard.py、Skillet.py、Stove.py 都快到 250 行，这几步各搬进了一个模块，Stove 照旧导出它们）；
厨锅的格子直接是容器格（`Helpers/PotContainer`，和漏斗一样：锅照 FD 原样一份一份煮，开着经典界面的人由界面库按引擎的容器改动推过去），
取成品的经验是 `PotContainer.rollExperience`（先算）+ `forgetExperience`（真取出来了才清零；`takeExperience` = 两个连着，`awardExperience` = 它 + 放经验球）。
经典右键调的就是这几步，声音、碎屑、广播、计时、HoD 手工状态的交接（`HandFrying.byFarmersDelight`、`grill.farmersDelightsWay`）都在里面。

**结算顺序**（2026-12-16 审计后改，`Server/Helpers/Settle.py`）：每一步分两半。前一半只改方块实体数据（`putOn / takeOff / cutOne`、`fill / takeOut`、
`placeFood`），返回改之前的那几个键（`Settle.keep`）；玩家右键接着扣他手里的 / 把东西给他（`Settle.settle`：`Engine.SetCarriedItem` 现在返回引擎
`SetEntityItem` 的结果，`Player.SetNotCreateItem / SetCarriedDurability / GiveOrDropItem` 也报成没成），没成（返回 False、抛异常）就 `Settle.undo` 把设备改回去；
都结算好了才调后一半（`showPut / showTake / showCut`、`filled / tookOut`、`placed`）：声音、碎屑、广播、世界外观、提示，每一样用 `Settle.show` 包着，
出错同一处只打一次调用栈、不往外抛。原来先写设备、再发声音广播、最后才扣手：广播一出错，设备收了东西、手里的还在（玩家自己右键也能刷），
反过来取出时设备空了、人没拿到。玩家切一件也是先扣板上的、磨刀（磨不上就撤回），再弹产物，最后碎屑和声音；设备接口切一件在改板之前算好这一刀的磨损。
煎锅煎好一件、炉灶盖住了丢出来、煎锅泡水浮出来：先把那一件从方块里扣掉（新字典整个赋值落盘），再生成掉落物（`Drops.PopItem` 设初速出错只打日志）——
原来先弹再扣，初速设不上时一件牛肉弹两次；生成掉落物的那一刻有人来取锅里剩下的，原来锅的这一步最后又把旧数据写回去。
厨锅的容器格写完都读回来核对（`DevicePot._write`：按名字和 aux 认那一格现在有几个），按实际变了几个算 moved / items；取几格先读完、算好再一格一格写，
哪一格没写成就停在那里，前面取成的照样交出去（ok 为真、error `internal`）；成品真取出来了才结算经验。
煎锅、炉灶也照砧板整件存（`ItemData.stored`：py2 的 unicode 换成 str、元组换成列表，方块实体数据只收这些），拿出来交给引擎时换回 `ItemData.restored`；
存不进去的（`ItemData.storable` 说否）不收：设备接口 `wrong_item`，玩家那一下什么也不发生。炉灶只缺几个烤位键时逐格补缺省值（`StoveStock.EnsureStoveData`），
原来只看 "5"、缺了就六格全清（0 号位的东西没了）。炉灶刚点着 / 熄灭、带过去的快照还没写进新方块实体时（`StoveSwap.pending`），
设备接口当这一格读不到设备（view None、`not_a_device`），玩家右键不放：这时放上去的会被随后写进去的快照盖掉。
`/setblock`、结构放出的煎锅没走放置事件、没有 `heatEnable`，第一次 tick 补上热源（同厨锅），原来 view 说热、锅却一直不煎。
厨锅接口放进原料格的料记成自动放进来的（`HandCooking.fedAutomatically` → `PotClock.feedAutomatically`）：同一步里厨师也在工位手放了料、或者接口取空又放回一样多，
锅都按 FD 原样煮，不等勺子；锅在等厨师搅的时候（`HandCooking.waitsForStir`，不建 PotHand）view 的 `cooking` 是 None。
门面的第一道门把物品字典查全（`DeviceCalls.validItem`：耐久是整数、附魔是 [(编号, 等级), ...]、嵌套不过 32 层 / 4096 个值，不递归地数），
查入参、拷贝也在异常边界里（嵌套很深的 userData 原来在门外 deepcopy 时递归出错、异常逃出接口）；`ext.recipes.toolFits` 的物品字典用同一个 `validItem`。
剩 0 耐久的刀是"还能再用一次"：`ItemData` 不再把耐久 0 当成没有（比是不是同一种时 0 和没有算一样），放上板再取回耐久 0 还在、下一刀照样掉 1 点。
引擎给每件普通东西读出来也是耐久 0，所以问"带没带要紧的数据"用 `ItemData.bare`，别看 `dataOf` 空不空：砧板食谱书里点菜挑料（`BoardAssemble`）2026-12-16 到 12-20 就错在这里，背包里什么都不算料。
`isHeated` 是 `Helpers/Heat.IsHeatedAt`（区块没加载是 False，别的就是锅自己的 `IsHeated`），
`view` 里厨锅 / 煎锅的 `heated` 也问它（现算，不读 heatEnable）。`toolFits` 是 `CuttingStation.fitsTool`，物品类型经 `ItemTags.typeOf`
（两端的引擎口 `TagPort.EnginePort.itemType` = `GetItemBasicInfo` 的 itemType，答出来的记着）。

**和玩家的出入**（执行者不一定是玩家）：不碰执行者的背包和手（物品只走字典：`moved` 是用掉几个、取出来 / 切出来的进 `items`），提示收进 `said`
不发，不替他挥手（`swing` 报要不要挥），没有点击冷却（`Helpers/Player.SetPlayerUsedCD` 会 Call 玩家的客户端，非玩家不能走）；砧板只收切得了的东西、
产物不弹到世界里、工具不扣耐久（报 `toolDamage`，执行者是创造模式的玩家才不磨）、不报 `Deeds.CUT_ON_BOARD`；厨锅取成品的经验交给调用方、
不生成经验球、不记做过几份（`HandCooking.addMade`）；煎锅含水回 `waterlogged`；炉灶一次能放好几件。
煎锅、炉灶烤好的和厨锅用料剩下的空容器照原玩法弹到世界里，接口不交给调用方。

**换炉灶**（2026-12-17，能力 `stove_replace`，EXTENSION-API.md §11.9）：`ext.devices.replaceStove(坐标, 维度, 方块名)` 给"一座炉灶几种火"的下游用
（下界乐事的普通火 / 灵魂火是两个方块；原来它换火时自己搬农夫乐事炉灶方块实体里的 `0`..`5`、`handGrill`）。不是执行者的动作：门面查坐标、维度、方块名
（`DeviceCalls.blockName`），回答只有 `ok`、`error`（`DeviceCalls.outcome`）。服务端 `DeviceStove.replace` 不过执行者的那几道门：这一格得是认的炉灶
（`GrillBlocks.isGrill`），方块实体数据读得到、或者还有没写进去的快照（`StoveSwap.pending`；都没有时换了，东西会跟着旧方块实体没了），不然 `not_a_device`；
要换成的也得是认的炉灶，不然 `not_a_stove`（新原因码）；已经是它就什么都不做。然后就是点火 / 灭火那一步 `StoveSwap.swap`（快照、朝向、移除事件的 `claims`、
等新方块实体、5 秒还没有就丢在原地、`settling` 重发展示），`SetBlockNew` 答 False 回 `internal`、打日志、什么都没变。不响声、不扣东西、不看盖没盖住。
测试 `tests/test_stove_replace.py`（stovefirekit 的几种事件先后、点着 / 熄着 / 跨炉灶、拒掉的不改东西、快照还没写进去时再换、新方块实体一直没有）、
`test_extension_devices`（门面：客户端、没交进来、bad_args、出错、拷贝）。

**测试**：`test_extension_devices`（门面：客户端、没交进来、bad_args（连耐久、附魔、嵌套）、拷贝、异常（查入参也在边界里）、九个键、文档的原因码表和动作表）、
`test_devices_gates`（blocks、view 的 None、五道门的先后、读状态没副作用、ModServer 导入时交进来）、`test_devices_pot` / `_board` / `_skillet` / `_stove`
（各动作的成功、一部分、原因码、said、simulate 不改东西）、`test_devices_heat`（isHeated：正下方、隔漏斗、隔石头不算、点着 / 熄灭、没加载）、
`test_extension_tool_fits`；审计（2026-12-16）的回归：`test_devices_settle_board` / `_settle_pan_stove`（玩家右键和设备接口的结算顺序、手里写不上撤回、
广播 / 声音 / 初速出错、整件存、炉灶缺键、换方块的快照、第一次 tick 补热源、剩 0 耐久的刀）、`test_devices_pot_faults`（厨锅写不进去、读格子出错、
取到一半停下、经验、接口放的料不等勺子、等搅时 cooking 是 None）。假引擎是 `tests/deviceskit.py`（fakeengine + skilletkit 加容器格、执行者、区块加载、选取框，
不要前置包；故障注入 `patched` / `refusingHand` / `failingCalls`）。游戏内自检 `Server/Debug/McdkDevicesTest.py`（文件头写着怎么调；2026-12-17 第三轮实机过了；
后加的 `board_recipes` 一项现场用 ext.recipes 给卷心菜登记一条镐切的，看砧板 view 的 `recipes` 两条都列，读完删掉——这一项还没进游戏跑过）。

待实机核实（2026-12-16 审计后改的，离线假引擎里注入故障核过）：
- `SpawnItemToContainer` 之后马上 `GetContainerItem` 读得到新值：厨锅的读回核对靠它，读到的要是旧值，写成了也会当成没写进去（回 `internal`、调用方不扣，东西却进了锅）；
- `SetEntityItem` 换不上时返回 False、手里不变（马铠、狼铠实机量过），别的东西换不上是不是也这样：玩家右键的撤回靠它；
- 生成掉落物（`CreateEngineItemEntity`）时引擎会不会同步发事件、别的模组在那一刻重入设备接口（审计第 17 条；已改成先扣后弹）；
- 炉灶换方块到快照写进新方块实体之间有没有窗口（第 18 条）：有的话这一刻 view 是 None、动作回 `not_a_device`，玩家右键不放；
- `/setblock` 放的煎锅、设备自检（McdkDevicesTest）摆的煎锅第一次 tick 补上热源、照样煎（第 19 条）；
- 带改名（userData 里是 py2 的 unicode）的牛肉放进煎锅 / 炉灶、区块卸载再加载以后还在（第 7 条：现在整件存成 str）；
- 这次没改、顺带记下：`Helpers/Player.GiveOrDropItem` 在 `SpawnItemToPlayerInv` 返回 False 时把整叠掉在脚下，引擎要是背包只放得下一部分时
  先放进去再返回 False（车万女仆工程的说明里记着这么一条），就多出一份（砧板空手取回、盛菜都走它）；是的话改成先数放得下几个、剩下的才掉（同机械动力 ArrisKit 的 giveItemToPlayer）。

## 联动（沉浸式交互前置）

亲手做菜的站点（Hands-On Delight 的移植）要装单独的作品「沉浸式交互前置」才有；本包不依赖它：没装时就是原样的农夫乐事，Hands-On Delight 的东西一样也不跑。
本文里写的 `docs/diegesis/DESIGN.md`（前置包内核和四个站点照 JE 怎么做的、实机量到的事实）是**前置包工程里的文档**，不在本仓库、不随本仓库上传（2026-11-18 起）：
前置包是独立工程 arrisDiegesis（`ArrisTeam/netease-diegesis`，2026-11-25 从本目录搬出去），开发机上在旁边的 `../arrisDiegesis/docs/diegesis/DESIGN.md`。
联动的做法照机械动力系列的附属包（无中生有等）：运行模式每端判定一次、记在一个地方，注册写成步骤表，业务模块在自己的步骤里才导入，一步出错不拦别的步骤。
不一样的只有怎么发现前置包：不用联动 SDK 的 ready 事件，照旧 `ImportModule("arrisDiegesisScripts.Api.Server" / ".Api.Client")` 取接口模块、读 `API_VERSION`，可选功能读接口上的功能旗。

- **运行模式**（`Shared/Rules/HandsOnMode.py`，纯逻辑）：每端一个——`pending`（加载期到判定点之前）、`linked`（接口够新，步骤表在跑或跑完了，个别步骤可能失败或跳过）、
  `outdated`（前置包在，接口比本包要的老，一步不跑）、`standalone`（判定点到了还是没有前置包）。`mode(side)`；`linked()` 问"这个进程里联动了没有"——服务端的代码和 Shared 的规则不知道自己在哪一端，
  一个进程又只联动它自己跑的那一端（单机两端同进程，两端都联动），所以任何一端联动了就是联动了；`whenDecided(side, callback)` 判定好了才调、已经判定了马上调、之后模式又变了带着新模式再调一次；
  `decide(side, 模式)` 只有 `Presence` 调。判定之前一律当没联动。
- **判定**（`Compat/Diegesis/Presence.py`，两端共用、不碰引擎）：入口 `ServerBoot` / `ClientBoot` 在 `modMain.py` 里登记，导入时 `Presence.attach(side, 步骤表, listen=, find=, load=)`，
  引擎的 `Listen`、找前置包接口用的 `ImportModule`（前置包没装是 `None`；`Presence` 经 `Compat/OtherMods.find` 调它，见「引擎坑」里 `ImportModule` 那一条）
  和步骤导入本包自己的模块用的 QuModLibs `ImportModule` 由入口交进去。
  - 接口在、`API_VERSION` 不低于 `Presence.REQUIRED_API_VERSION`（3；前置包没有发过更低的版本，原来按站点分的 1 / 2 / 3 三个门槛并成这一个）：**先把模式拨到 `linked`，再跑步骤表**——
    站点自己的 `register` 问 `HandsOnOptions`，没联动时它说 HoD 不在（站点开关是假），不先拨的话每个站点都登记成"关了"；
  - 接口在、版本比它低：`outdated`，一步不跑；
  - 找不到：服务端导入时找一次（前置包的服务端接口是纯 Python，早于它的系统导入也安全），`LoadServerAddonScriptsAfter` 里再找最后一次（前置包比本包后加载时）；客户端只在
    `LoadClientAddonScriptsAfter` 里找（前置包的客户端接口会带进它自己的 QuModLibs，更早导入不安全）；最后一次还没有就是 `standalone`；
  - 接口模块导入出错（装坏了、版本混了）经 `Compat/OtherMods` 记一条日志（同一个模块只记一次）、当它没装（见「引擎坑」里 `ImportModule` 那一条）；判定只做一次，步骤也只跑一次。
- **步骤表**（`ServerSteps.py` / `ClientSteps.py`，只放数据，`Steps.py` 执行）：一项 `(步骤名, "相对脚本根的模块路径:函数名", 条件或 None)`，一个站点一步，顺序是原来登记的顺序
  （砧板 `board`、厨锅 `pot`、煎锅 `pan`、炉灶 `grill`），最后一步 `table` 不是本包的站点（见“合成与合成剩余物”最后一段：前置包的原版工作台站点上登记本包的规则）；
  条件是接口上的可选功能旗（炉灶要 `FACING_HOOK`），接口没有这一步就 `skipped`、连模块都不导入。步骤函数（`BoardServerLink.link(ctx)` 这一类）
  做原来入口里这个站点做的全部：调站点自己的 `register(ctx.api)`，返回 `None`（配置里关了这个站点）就返回 `False`、这一步记成 `skipped`，登记上了再开连带的东西——`pot` 开 `PotLook`、`pan` 开 `PanLook`、
  `grill` 开 `StoveLook`（客户端还让出灶上东西的烟）、`board` 开 `BoardLook`（客户端 `BoardWatch`）并在 `remove_crafting_recipes` 开着时登记 `DishCrafts`；客户端的步骤同时开场景
  （`PotScenes` / `PanScenes` / `StoveScenes`）。步骤抛异常记成 `failed`、打印 traceback，别的步骤照常跑。`ctx`（`Steps.Context`）有 `side`、握过手的前置包接口 `api`、它的 `apiVersion`。
- **没联动时关掉了什么**：入口只导入 QuModLibs、`Presence`、`Steps`、`HandsOnMode`、步骤表（客户端入口还有提醒用的 `Client/Engine`），**站点模块在步骤里才导入**——所以没装（或太旧）时 `Compat/Diegesis` 里别的模块一个也不存在，
  它们的 `@Listen`（每帧的 `GameRenderTickEvent`、方块实体的加载 / 卸载）和 `@AllowCall`（`OnPotLook`、`OnPanLook`、`OnStoveLook`、`OnBoardLook`）也都不存在
  （`tests/test_presence_standalone.py` 核对 `sys.modules` 和假加载器记下的监听 / 端点；`tests/test_architecture.py` 规则表里的 `only` 清单守着入口、判定和步骤表不导入站点模块）。
  核心（`Server/`、`Client/`）里和 HoD 沾边的几处也不再看配置：`HandsOnOptions` 的取值函数没联动时一律说 HoD 不在（站点开关假、不要搅拌、没有食谱书、三个倍率 1.0），所以厨锅按配方自己的时间煮、
  不看 `cooking_pot_time`，手放的厨锅料（存档里留着的）不等勺子，存档里留着手放的煎锅 / 炉灶（以前装过前置包）交还给农夫乐事原样煎 / 烤；`HandCooking.addMade` 没联动时不往玩家数据里写
  "做过几份"。四个世界外观广播（`PotLook` 等）本来就默认关着、由步骤打开。砧板 / 煎锅 / 炉灶上东西的世界展示（`Shared/Rules/BlockDisplay` + `Client/BlockItems`）没联动时是 FD 自己的渲染器（`CuttingBoardRenderer` / `SkilletRenderer` / `DefaultStoveRenderer`：位置、高度、大小、错开、朝向、一叠几张逐项对过 Java，
  `tests/test_classic_block_display.py`），联动着但配置里关了砧板站点时一样；只有砧板站点在场（`HandsOnOptions.cuttingBoard()`）时板上的东西才摆成站点里的样子（HoD 的 `BoardScene`），开站、关站不跳。
  朝哪一侧也照 HoD：它关了站还是自己的场景在画（`cutting_board.json` 的 `idle_visible`；FD 的 `CuttingBoardRenderer` 只剩插着的工具，`StationRenderersMixin`），停在最后一次开站的人
  那一侧（`ClientStations` 关站只清 `inSession`，`facing` 留着）。这里服务端在开站后的头一刻把这一侧随 `OnBlockItems` 广播（`side`，`BoardLogic.tick`），各客户端记到方块没了为止
  （`Client/BlockItems.show`）。没人开过的板，HoD 一律朝北（`Orientation.PLAYER` 拿不到人时的缺省），这里照 FD 跟板的朝向。2026-12-20 以前写死朝北：从南边用完一关站，板上的东西倒过来。
  煎锅、炉灶不分模式：站点在场时场景接管、这份展示收起来。
- **前置包太旧的提醒**（`ClientBoot`）：客户端的模式是 `outdated` 时，本地玩家进了世界（`OnLocalPlayerStopLoading`）在左上角（`CreateTextNotifyClient(levelId).SetLeftCornerNotify`，文字是 `str`）
  提醒"前置模组沉浸式交互前置版本过旧，亲手做菜的站点不会启用，请更新"，隔 8 秒再提醒，共三次。没装前置包（`standalone`）不提醒、不打扰玩家；服务端没有这个提醒（日志里有一行）。
- **看现在的状况**：每次判定在日志里留一行（`[arrisFarmersDelight] 联动（server 端）：linked，前置包接口 3，board=ok，pot=ok，pan=ok，grill=ok`）；游戏里用 `execute_code`
  （`is_client` 为假是服务端、为真是客户端）：`from arrisFarmersDelightScripts.Compat.Diegesis import Presence as P; return P.report("server")`（客户端写 `"client"`），
  返回本端的模式、`linked`（整个进程）、前置包接口版本和每一步的 `[步骤名, 状态, 说明]`（状态是 `ok` / `skipped` / `failed`）。
- **QuModLibs 的监听对晚导入的模块照常生效**：`@Listen` → `LoaderSystem.REG_STATIC_LISTEN_FUNC` → `nativeStaticListen`，只是把"向引擎挂监听"排进加载器系统的 `_callQueue`，系统每个 tick 的 `Update` 清一遍队列
  （两端相同；`@AllowCall` 是立刻写进 `_QCustomAPI` 的），所以步骤在 `LoadClientAddonScriptsAfter` 里才导入的场景模块，监听最迟下一个 tick 挂上。监听按"模块名.函数名"去重，
  所以 `Presence` 两端的事件处理函数是两个不同名字的函数（`onServerLoaded` / `onClientLoaded`）。
- **前置包格子里砧板的摆法**（客户端 `drops` 一步，只有客户端有，排在 `settings` 前面；`Compat/Diegesis/DropPoseClientLink.py`，条件是接口的 `BOARD_DROPS`）：
  用前置包的 `registerDropPose` 给 `arris:cutting_board` 重登一次摆法，不看哪个站点登上了（格子在前置包自己的界面里）；为什么要登见「引擎坑」里方块物品在背包里画成什么那一条。
  老的前置包（1.0.14 以前）没有 `BOARD_DROPS`，格子里也不画掉落物：这一步 `skipped`、什么都不登。
- **玩家自己的站点开关**（客户端最后一步 `settings`，只有客户端有；`Compat/Diegesis/SettingsClientLink.py`，规则 `Shared/Rules/StationSwitches.py`，条件是接口的 `SETTINGS`）：
  往前置包的设置界面（站点上的齿轮）和网易"通用设置"页里登一组 `farmersdelight`（页签"农夫乐事"）：总开关"全部厨具" + 这一端登记成功的站点各一项（厨锅、砧板、煎锅、炉灶；
  配置里关了的、没登上的不出现，四个都没登上不登、记 `skipped`），每项管着那个站点登记用的站点 id（各站点 `*Station.STATION_ID`）。关了的站点内核在右键时说不开站、不取消，
  方块照农夫乐事原样用（厨锅是经典界面）；开关存在这个玩家的客户端，服务端不知道。字是 `rp/texts` 两份语言文件里的 `arris_fd.settings.*`。
  老的前置包没有 `SETTINGS`：这一步 `skipped`，什么都不登、不报，一切照旧。
- **砧板那一项要告诉服务端**：联动着、`remove_crafting_recipes` 开着时，工作台上的砧板菜对所有人否决（`DishCrafts`、`TableHooksLink.dishVeto`），前置包工作台的配方书里也藏掉
  （`TableClientLink`）；关了砧板（或总开关）的玩家开不了砧板站点，这些菜就没处做。照 HoD 的"没有砧板站点就不拿掉合成"（`HandsOnOptions.removeCraftingRecipes`）按玩家延伸：
  "砧板站点对我开不开" = 总开关 and 砧板那一项（`StationSwitches.boardOn`）。客户端登记完自己算一遍、报一次（登记时内核不调 `onChange`；设置存在本机、哪个存档都一样，
  所以每次进世界都报），之后总开关或砧板那一项改了再报，本地玩家进了世界（`OnLocalPlayerStopLoading`）再报一次同样的值；同一个值管书里藏不藏（`TableClientLink.hidden` 现读）。
  服务端 `Compat/Diegesis/BoardSwitch.py`：端点 `BoardSwitchReport`（`@AllowCall` + `@InjectHttpPlayerId`，值只当布尔用），按玩家只记关着的（`StationSwitches.Choices`），
  缺省开着（刚进服还没报到、前置包太旧没有设置时否决照旧），玩家下线清掉（`DelServerPlayerEvent`，`ModServer` 为它多挂了这一个监听）；跟着否决在 `board` 那一步开（`BoardSwitch.enable`），
  没登否决时不收。已知的一瞬间：拨开关那一下客户端已经不藏、服务端还没收到，这时点"照配方做"会被否决一次。
  测试：`tests/test_station_switches.py`（规则、两份语言文件）、`test_settings_link.py`（客户端登了什么、什么时候报）、`test_board_switch.py`（服务端两处否决、下线）、`test_settings_kernel.py`（放进前置包真的设置表：内核拦的和报给服务端的是同一个答案）。

## 厨锅界面（dolorContainer）

右键厨锅开的是 dolorContainer 的界面，不是 `netease:block_container` 的原生界面（阶段 A：只换界面，存储和烹饪逻辑不动）。

- 存储不变：8 个引擎容器格（`netease:block_container`，0-5 食材、6 容器、7 成品）；烹饪、热源、预览槽仍由 `Server/CookingPot.py` 在
  方块实体数据里推进，dolor 只接管界面、格子操作和食谱书。
- 打开：`Server/CookingPotHost.py` 登记容器类型 `arris:cooking_pot` 与方块宿主（库的 `Std/Block/Server.Host`）。宿主自己监听
  `ServerBlockUseEvent` / `ServerItemUseOnEvent`：对着厨锅使用时打开界面（潜行并拿着东西时放过；潜行空手右键是切吊把手、不开界面，见"厨锅的支架"；按住不重复开）。登记时库在运行期
  让引擎报厨锅的移除，所以方块 JSON 里**不能**再写 `netease:listen_block_remove`（两处同时开，方块和物品图标都不画）；
  `OnCookingPotRemove` 照常经 `BlockRemoveServerEvent` 收到事件。客户端那一半（`Std/Block/Client.py`）在 `Client/CookingPotUi.py` 里导入。
- 界面模型 `Shared/Menus/CookingPot.py` 两端各建一份：格子类型、Shift 点击的去向、界面数据、动作；服务端权威，客户端只预测。
  热源 / 进度 / 预览由 `CookingPotHost.readState` 从方块实体数据读，开着界面时每 4 刻重读（`dataEvery`）。手动放东西什么格子都收（与旧界面一致，
  成品格除外）；Shift 点击照 JE 的 `CookingPotMenu.quickMoveStack`（对照表 B-079，`CookingPotBook.goesToVessel`）：标签 `farmersdelight:serving_containers`
  里的（碗、玻璃瓶、桶）和锅里煮好的那道菜要的容器（读界面数据 `preview`：锅里是填馅南瓜时的南瓜）进容器格，别的都进食材格，两种格子各挑自己收的；
  容器格放不下时不往食材格落（JE 也不落），照箱子的规矩换到背包的另一半（JE 的厨锅界面不换，留在原处——这一处没改）。原来认的是"食谱表里写着的容器"：
  桶进了食材格，锅里没有填馅南瓜时的南瓜也进了容器格。联机时客户端按自己的食谱表预测 Shift 点击；下游模组只在服务端追加的配方，经 `Server/TableSync` 进服时发给客户端、并进它的表
  （见"联动契约与客户端的表"），预测用的是同一批，没同步到的（条目传不了被跳过、消息还没到）仍以服务端为准。
- 进度箭头没热源时照样画（对照表 B-080，JE 的 `getCookProgressionScaled` 只看 `cookTime`，没热源时每刻退 2，箭头一点点缩回去）：`stateFrom` 按计时算，不看热源。
- 悬停（对照表 B-081、B-082、C-265，JE `CookingPotScreen` 的 `renderHeatIndicatorTooltip` / `renderMealDisplayTooltip`）：火焰图标上盖两块库的提示区域
  （`dc.tooltip`，按 `heated` 显示一块），写"已受热" / "下方需要热源"；预览框上盖一块，写菜名，要容器盛的再加一行灰色的"需盛装于: 碗"
  （格式串 `{preview:name}{servedOn}{vessel:name}`：界面数据 `servedOn` 是换行、灰色和 JE 那一句 `需盛装于: %s`——`%s` 没给参数时填空——容器名 `vessel`
  由库按玩家的语言写在后面；菜不要容器时 `servedOn` 是空的），预览框自己的悬停关掉（`$dc_tip: false`）。字是 JE 的键（`container.farmersdelight.cooking_pot.*`），
  中英文照 JE 的 zh_cn / en_us（冒号换成英文的）。触屏上提示区域照库的样子（引擎按钮的悬停态：点一下显示），没另做详情牌。JE 的"仅显示可烹饪"是原版配方书的开关，
  这边没有原版配方书（有意差异 B-083），不用。没在游戏里看过。
- 样子照旧原生界面（`rp/ui/arrisCookingPot.json`，2026-11-22 照它重做）：三块并排、顶对齐、都高 175，整体在屏幕正中——
  左边**食谱选择**（83 宽，底图 `tutorial_book_screen_ui` 原样拉伸：浅色边框 + 深色凹槽）：顶上搜索框（74 × 20，提示字是键，
  右边一个放大镜图），下面是**食谱格**：4 列、一格 18、一格一道菜的成品，照食谱表的顺序；
  中间是厨锅本体与玩家物品栏（176 宽，原样没动）；右边**选中食谱的详情**（83 宽，原版对话框的底，摆法照旧界面的 `cookbook_bg`）：
  标题（22 高的一条，长名字折成两行，裁在这一条里、压不到下面）、3 × 2 食材格、朝下的白箭头、勺子 + 容器格、锅形预览框里的成品
  （框底的小三角裁掉）、常亮的火焰示意、"+"按钮和下面一行"添加食材"（后两样选了食谱才有）。背后垫一张 `recipe_back_panel`
  （196 × 168，比中间那块左右各多 10），侧栏各压进去 7，三块之间露出 3 宽的深色折缝；折缝和侧栏的空白处吃掉点击，不算点在界面外面。
- **食谱格**是算出的格子：集合 `recipes`（`Shared/Menus/PotRecipes.py`：库的 `Std/Slots.Choice`，原版切石机的配方按钮），落在 4096 格的
  虚拟容器上（`RECIPE_CAPACITY`），内容由部件 `RecipeGrid` 在看界面的那一端按这位查看者的搜索词算（`Shared/Rules/PotSearch.cells` / `count`）：
  客户端的格子是客户端自己算的（库的 `Client/Mirror` 用本端的查看者状态调部件），服务端那一份给空——联机时两端问到的显示名可以不一样，
  它不知道客户端过滤出了什么，也用不到（点格子是动作，不是格子操作）。
- **选中按配方的身份**（2026-11-26 起；以前是"过滤后的第几格"，所以搜索只能按两端同步过来的 `text` 比）：点一格，`TapToPick._select`
  把这一格换成它在本端过滤结果里是表里的哪一行，发可预测的 `pick(行号)`；服务端只查这一行活着、形状对（`CookingPotBook.recipeAt`），
  不按搜索词判断任何事。`picked` 记行号（行只打墓碑、不删，站点和 `matchIndex` 也拿它当身份）；选中的那格的底格按"这一格的行是不是选中的
  那一行"画（`RecipeChoice.decorate`），那一行被过滤掉时哪格都不亮；换搜索词不清选中，详情和"添加食材"照旧。手势：键鼠左右键、Shift、
  手柄照 Choice 按下就选；触屏改成抬起才选（`TapToPick`：手指拖动过、被滚动视图接走、松开在别的格子上都不算，不然拖着滚食谱格时会把开始
  按到的那道选上；旧界面的配方按钮也是抬起才算）。选中的那格底格换成 `recipe_book_touch_cell_selected`、一直留着，
  别的是 `recipe_book_item_bg`（旧界面配方按钮平时与按下的两张）；悬停写成品的悬停文本。布局用按行回收的 `scroll_grid_classic`
  （12 个行控件 × 4 格，控件数不随食谱数变；客户端导入库的 `Std/Windowed/Client`），列数固定 4，放不下才出现滚动条（格子右边、压在侧栏的
  边框上），不画滚动面板的底；28 道正好 7 行，不用滚。
- **搜索**（`Shared/Rules/PotSearch.py`，照 arrisJei 的 `core/search.py`）：空格分开的条件全部满足；`@模组`（成品或食材的命名空间）、
  `#标签`（某格写的标签名，或成品 / 食材带的标签，`ItemTags`）、`&` 或 `/`（物品 ID）；`%` 照 arrisJei 关掉的前缀当普通文本。普通文本逐件比：
  写了的 `text` 标题，或者某一件物品（成品、某个食材，不算盛菜的容器）自己的显示名 / 物品 ID 比得上——不拼成一串（"牛肉"不配分在两件东西上的
  牛和肉），几个条件可以由不同的物品满足。比法 `FUZZY` 三档：`SUBSTRING`（arrisJei 的缺省）、`CJK`（缺省：含中文的词每个字都在显示名或标题里
  出现过也算，"牛炖"配得上牛肉炖；字母数字的词、物品 ID 只认子串）、`ALL`（字母也模糊）。和 arrisJei 的差别：它的模糊是设置里的开关、缺省关，
  开了对字母也生效、拿悬停文本加物品 ID 比，还按拼音比；这里没有设置，不搬拼音（码表 68 KB，它公开的 `api/jei.py` 里也没有匹配函数）。
  显示名问 `ItemNames`（这一端装的引擎口，问不到时这件物品只比物品 ID）。界面每画一格都问一遍内容，所以每行的记录按表的版本和标签的代数记着，
  每个词的结果按表的长度 / 版本、标签的代数、显示名的版本（`ItemNames.version`：装卸口、新问到名字时变）和比法记着（同一个词同一个字典）。
  显示名是界面开着时才问到的话，结果要到下一次重算（再打一个字、表变了）才跟上。没核实：专用服务器上详情的标题（服务端算的 `titleOf`）给什么。
- 动作：`search(字)`（边打边提交，可预测：客户端的食谱格当场跟着字变；服务端只记着——客户端的预测靠它，应答会盖掉预测）、
  `pick(行号)`（记下选中的时刻 `pickedAt`）、`addFood`。搜索词上限 32 个字（`PotSearch.SEARCH_LIMIT`；搜索框的上限从这个动作参数取，不用改布局）。
  搜索词、选中的行、选中的时刻是每位查看者的状态。
  客户端不传位置、玩家、背包下标；`addFood` 在会话的工作副本上从玩家背包搬运，整体成功或整体不做。
- **写法轮换**（照旧界面的 `FoodRecipeTimerSwitch`）：选中的食谱有几种写法时，详情的食材格每 `CookingPotBook.VARIANT_SECONDS`（1 秒）
  换下一种，从第一种开始（刚选中先完整显示第一种一个周期，再点一次从头来）。服务端在 `viewerValues` 里按钟算（`shownVariant`；
  钟是 `CookingPot.setClock` 注入的，缺省 `time.time`），开着的界面每 `dataEvery`（4 刻）重算一次，变了才发；只有一种写法的一条更新都不多发。
  详情的数据：`book`（0-5 食材、6 容器，`BOOK_CELLS` = 7）、`bookResult`（成品，画在预览框里）、`bookTitle`。
- **"添加食材"挑写法**（`Shared/Menus/PotFill.py`）：不认正在显示的那一种，而是把这道食谱的各种写法按"锅里 6 个食材格已经放着的、这种写法
  要的件数"从多到少排（一样多的照表里的先后）依次试：空格不够的跳过，必须放进空格的食材在背包里找不齐的跳过，第一种排得出来的就用它；
  它一件都挪不了（锅里已经齐了、背包里也没有可再加的）就拒绝 `nothing`，不再往后试（不把另一种写法的料混进锅）。全都不行时：
  有因为缺食材跳过的拒绝 `missing`，否则 `no_room`。格子里已经有配方要的食材时只在放得下时再加一个（反复点就是备多份料，`planFill`）。
- 布局：仓库根的 `layouts/cooking_pot.json`（手写）经 `tools/vendor.py` 编译成 `rp/ui/dolor_layout_*.json` 与 `dolorLayouts.py`。
  经典版与携带版**共用一个内容模板**（`content`），携带版只多一个 `$dc_dim`（照原版压暗背后；携带版的底座缺省不画背景）。
  携带版的物品栏同样是快捷栏 + 主背包两个格子区（`player_inventory_classic`），所以界面模型两种界面档的去向表、收集顺序一样
  （`routes()`；原来携带版那份按合并背包写）。触屏的物品详情照库的缺省离底边 16（面板在屏幕正中，详情在面板下面）。
  "添加食材"那一行和搜索框的提示写语言文件的键（`arris_fd.pot_screen.*`，见「砧板和站点的几处补齐」），不写字；"+"按钮没有字（画在贴图上）。
- 退回旧界面：`CookingPotHost.DOLOR_SCREEN = False` 时宿主放行，引擎照旧开 `screen_name` 的原生界面。旧代理（`Client/Ui/CookingPotProxy.py`、
  `CookingPotScreen.py`）、`rp/ui/arrisCookingPot.json`、`CookingPotAddFood` 端点、`PlayerSession.py` 推食谱表的 ModAttr 都还在。
  实机验证通过后一并删：上面这些，加 `ModClient.py` 的导入、`rp/ui/_ui_defs.json` 里的登记、`tests/test_architecture.py` 里的
  `allowLong` 与 `endpoints` 的 `CookingPotAddFood`、`tests/test_dotted_paths.py` 的代理路径用例；方块 JSON 的 `screen_name` 能不能省要看引擎。

升级库或改布局：在 dolorContainer 仓库（工作区要干净）运行 `py -3 tools/vendor.py <本仓库>`，把 `dolor.lock`、`dolorContainer/`、
`dolorLayouts.py`、`rp/ui/dolor_*.json` 一起提交，提交信息写上库的提交号。改了 `layouts/*.json`、`dolor.json`、界面模型里导入的库模块
也要重新运行（`tests/test_dolor_vendor.py` 会报）。

待实机验证（写完这一版时没进过游戏）：

1. 右键厨锅只出 dolor 界面、不出原生界面（`ServerBlockUseEvent` 的取消能不能压住 `netease_container` 的 `screen_name`）。
   2026-11-26 第十一轮：不带前置包右键厨锅，最上层是 dolor 的 `pot_classic`；底下有没有也开了原生界面没看。
2. `ENGINE_CONTAINER` 在 `netease:block_container` 上：放、拿、Shift、双击、数字键；烹饪 tick 改格子时界面跟得上（成品最多晚 1 秒到）。
3. 去掉 `netease:listen_block_remove` 后方块和物品图标照常画，拆厨锅时 `OnCookingPotRemove` 照常把预览格里的成品掉出来。
4. 热源、进度箭头、预览框随烹饪变化；写法每秒轮换、"添加食材"（食材或空格不够时什么都不动）。食谱的搜索、选中 2026-11-26 在游戏里核过（见下面的自检）。
5. 携带版（压暗的背景、物品栏两个格子区的 Shift 与双击）与手柄焦点；`/setblock` 出来的厨锅、断热源、成品格满了。
6. 2026-11-22 照旧界面重做之后（只在 Strata 里出过图）：食谱格选中的底格（2026-11-26 第十一轮的截图里认得出高亮的那一格；脚本换底格对带九宫格说明的
   `recipe_book_*` 贴图是不是照样九宫格没细看）、滚动条压在侧栏边框上的样子、标题折成两行时的高度、`rotate_angle` 转的箭头、触屏下食谱格的滑动；
   携带版里拿放时飞的那一下（0.3 秒）会不会被别的格子的图标盖住：库的携带版根把物品飞行渲染器放在第 12 层（经典版 21），
   共用的经典样式内容里格子图标累计的层数比 12 高（面板 1、body 5、图标 9 起）。

游戏内自检（搜索和选中，不靠投递的指针）：客户端线程 `Client/Debug/McdkPotSearchTest.mcdk_test_pot_screen_flow(查询词, 格号)`——经典界面开着时
照引擎报给搜索框的输入交给库的文本框、照食谱格的按下抬起交给手势识别（`TapToPick` 同一条路），报出发的动作、换算出的行号、画成选中的格；
不带参数再调一次读应答回来之后的样子；服务端线程 `Server/Debug/McdkPotSearchTest.mcdk_test_pot_screen_state()` 读会话里的 `picked`、配方和详情的成品。
同一个文件里的 `mcdk_test_pot_search_probe` 只看过滤（先客户端线程、后服务端线程）。

实机（2026-11-26）：过滤（第十轮，`mcdk_test_pot_search_probe`）两个线程结果一样——"番茄" 13 道、"牛炖" 1 道（牛肉炖）、`#common:tomato` 13、
`@fdprobe` 9（标签格里有探针包番茄的菜 + 探针包自己的两条）、`&arris:cook` 2、`tomato` 16，客户端线程第一次搜 6 ms、之后记着的 0 ms。
界面里（第十一轮，不带前置包，放一口锅右键打开，最上层是 `pot_classic`）：搜索框打"牛炖" → 本端过滤出 [16]，点第 0 格发 `pick(16)`，服务端会话
`picked` = 16、配方 `farmersdelight:cooking/beef_stew`、详情标题"牛肉炖"；换成"番茄" → 13 行，`picked` 还是 16、没有格子亮、详情还在；
点第 1 格发 `pick(7)`，服务端 `picked` = 7（肉丸意面），高亮在第 1 格；截图里搜索框、高亮的那一格、右边详情都对。
没量：触屏 / 手柄的点法、32 个字的搜索框、`DOLOR_SCREEN = False` 的旧界面、英文客户端、第二个客户端。

## 厨锅物品带着菜（对照 JE）

JE 的厨锅拆下来菜还在锅里：战利品表的 `copy_meal` 把"盛出格里那叠菜"写进厨锅物品的 `BlockEntityTag`，放回去照样在；食材格、容器格、
成品格里的东西照常掉出来；创造模式拆不出物品；物品堆叠 1；方块 `strength(0.5F, 6.0F)`。这边（`Server/CookingPotItem.py` + `Shared/Rules/PotItem.py`）：

- 方块的战利品表是空的（`air_loot.json`），厨锅物品由脚本在 `BlockRemoveServerEvent` 里掉：预览槽里煮好还没装碗的那叠菜记进物品字典的 `extraId`
  （`arris_pot_meal|物品名|aux|份数`），悬停文字写进 `customTips`（JE 的"装有 N 份:" + 菜名，冒号换成了英文的（见「引擎坑」），前面留着 `%name%%category%…` 那几个占位符）。
  玩家是创造模式时（`ServerPlayerTryDestroyBlockEvent` 记一笔）不掉。活塞推不动厨锅（见「活塞推不动带方块实体的方块」），方块没了就是拆了。
  和煎锅一样，命令 / 脚本把厨锅换掉也会掉一口锅（方块没了的事件里分不出是谁拆的）。精准采集不查战利品表，引擎照样再掉一口空锅（2026-12-19 实机：一口挖出两口），
  `OnPotMined`（`DestroyBlockEvent`）经 `Helpers/ScriptDrops` 把它拿走，见「战利品、刀与喂养」。
- 拆锅时煮过几份还没领的经验在锅心（方块中心）弹出来（`OnCookingPotRemove` -> `PotContainer.awardExperience`，FD 的 `onRemove` 里 `getUsedRecipesAndPopExperience`）：
  不看是谁拆的，创造模式拆也弹。
- 经验按哪条配方（2026-12-16，JE 的 `usedRecipeTracker` 按配方 id 记）：`Server/HandCooking` 煮的时候把这一份按的配方表行号（`PotRecipeMemory` 记着的
  `memory.last`，和 `matchRecipe` 给的成品同一行）交给 `PotContainer.cookOnce`，`Server/Helpers/PotUsed` 按那一行的 id（`RecipeIds.cookingIds`：
  写着的 `Id`，兼容入口追加、没写的派生 `legacy:`）记进 `potUsedRecipes`（`{配方 id: 份数}`，键 str、值 int，整份赋值回去）；给经验时按 id 找那一行
  （覆盖是原地换，按新的；墓碑照它自己的；找不到照 JE 给 0），用它自己的 `Experience`。旧存档的 `potUsed`（`{成品名: 份数}`）照旧按同成品第一条活配方，
  不知道行号时也还记在它下面；两个键一起清。只在服务端读，不跟着锅的物品走（拆锅就地给）。锅里存的是菜，所以容器、煮的时间还是按同成品的第一条活配方
  （和 JE 的出入只剩这两样）。`tests/test_pot_used.py`、`test_pot_cooking_server.py` 守着。
- 经验什么时候给（对照表 B-076，照 JE：`CookingPotResultSlot.onTake` -> `awardUsedRecipes`、`CookingPotBlock.onRemove`）：煮了几份记在方块实体数据 `potUsedRecipes`（旧存档 `potUsed`）里，
  玩家从成品格取走（经典界面 `PotServe.takenFromMenu`，站点的取走和盛出）时把记着的全给他、球在他脚下，拆锅时在锅心；菜装碗转进成品格（`PotContainer.MoveFinishedMeals`）、
  漏斗把成品抽走、右键拿容器盛都不给，记着的留着。原来菜一转进成品格就在锅上方弹球，拿漏斗自动化时球堆在锅上。
- 放置：引擎放方块的时候看不到物品，所以放置前（`ServerEntityTryPlaceBlockEvent`，`ModServer` 新挂的监听）读手里那口锅的 `extraId` 记一笔，
  方块实体建好（`ServerPlaceBlockEntityEvent`）时写进预览槽；记录按位置、5 秒过期（放置被取消就作废）。
- 改过名的锅（对照表 B-084，JE `CookingPotBlock.setPlacedBy` + 战利品表 `copy_name` + `CookingPotBlockEntity.getName`）：放置前同一笔记录里还记着
  官方接口 `GetCustomName` 读到的名字，方块实体建好时写进 `customName`（str；py2 的 unicode 换成 utf-8，引擎不存 unicode），拆锅时 `SetCustomName` 写回
  掉出来的那口（`CookingPotItem.dropPot`）；界面标题是容器类型的标题函数 `CookingPotHost.titleOf`：有 `customName` 时给 `[名字]`（可本地化的文字的列表，
  原样显示），没有时是 JE 的容器标题键。`GetCustomName` 没名字时给什么、`CreateEngineItemEntity` 带不带着 `userData` 生成掉落物都没量过：
  游戏内自检 `Server/Debug/McdkPotNameTest`（`PlayerUseItemToPos` 放一口改了名的锅，带掉落地拆，读方块实体、标题和掉出来的锅的名字；
  顺便量改了名的橱柜、篮子）。
- 实机核对过（3.10）：装着 3 份番茄酱的厨锅拆掉，背包里是一口带 `extraId` 和"装有3份:番茄酱"的厨锅，没有散落的番茄酱、没有多掉一口锅；
  右键放回去预览槽里还是 3 份。没核对的：爆炸、悬停文字在界面里的样子。活塞推厨锅原来是复制（被推走的同时原地多掉一口锅），现在推不动了（「活塞推不动带方块实体的方块」）。
- 空锅的悬停文字"空"（对照表 C-270，JE `CookingPotTooltip` 的 `tooltip.farmersdelight.cooking_pot.empty`，灰色）：写在方块 JSON 的 `netease:custom_tips`
  （`PotItem.EMPTY_TIPS`，同样留着 `%name%…` 那几个占位符），所以合成的、创造栏拿的、拆下来的空锅都有；带菜的锅物品自己的 `customTips` 盖过它
  （官方文档："修改该内容后会覆盖实例的组件 netease:customtips 的内容"）。中文写死，和"装有 N 份:"一样。没在游戏里看过：客户端自检
  `Client/Debug/McdkPotClientTest.mcdk_test_pot_item_tips` 读悬停文字。
- 没做：JE 的 `FoodServingRecipe`（带着菜的厨锅和碗一起放进合成格直接盛出一份）——基岩版的合成结果由客户端按配方 JSON 算，按物品数据变的配方写不出来；
  物品上的份数条（`isBarVisible`）。

## 厨锅接漏斗（对照 JE）

JE（`CookingPotBlockEntity.getCapability` + `CookingPotItemHandler`）：上面给"输入"那一份，只往原料格放、只从原料格取；别的五个面给"输出"那一份，
只往容器格放（什么都收：`ItemStackHandler` 没改写 `isItemValid`）、只从成品格取。所以上面的漏斗往原料格放，侧面的漏斗往容器格放，下面的漏斗只抽成品。
这边写在方块 JSON 的 `netease:block_container.hopper` 里（对照表 B-097），不用脚本：

- `input_slot`：面 1（上）→ 0-5 号格，面 0（下）和 2-5（四个侧面）→ 6 号格（容器）；`output_slot`：[7]（成品）。没写 `hopper` 时引擎当全通
  （2026-12-07 实机：上、侧的漏斗往哪一格都放，下面的漏斗把食材、碗、成品全抽走，锅下面放了漏斗就留不住食材）。
- JE 的"从上面取原料格"在这边没有：引擎的拉出不分面（见「引擎坑」），而原版没有从容器顶上往外抽的东西，漏斗只抽它上面那个容器。
- JE 的展示格（煮好、还没装碗的菜）在这边是方块实体数据里的预览槽，不在引擎容器里，漏斗碰不到，和 JE 一样（JE 的两份都不认 6 号格）。
- `tests/test_pot_hopper.py` 守着字段，旁边有 `.refs` 时从 `CookingPotItemHandler.java` 重新推一遍表。面的编号还没在游戏里量过：
  游戏内自检 `Server/Debug/McdkPotHopperTest`（上面、两侧、6 号格被占着的侧面、下面各一口锅；上面那口的 `face_reading` 说引擎给的面是哪一种；
  `xp_kept` 那口看漏斗抽走成品时不弹经验、按配方 id 记的份数（`potUsedRecipes`）留着，读完照玩家取走结算一次、两个键都清空，见「厨锅物品带着菜」的经验一条）。

## 厨锅 / 煎锅下面的热源（对照 JE）

JE 的厨锅和煎锅都是 `HeatableBlockEntity`（FD 的 `isHeated`，java:15-36）：正下方一格是热源就热——标签 `heat_sources` = 岩浆块、熔岩炼药锅、炉灶、`tray_heat_sources`（熔岩、营火、火），
带 `LIT` 状态的要点着；正下方是 `heat_conductors`（漏斗；`create:chute` 是可选项，这个引擎上没有对应的方块名）时改看再下面一格，只往下看一格。
托盘（`SUPPORT = TRAY`，这边是方块实体模型的 `variable.mod_shelf`）只看正下方是不是 `tray_heat_sources`（`CookingPotBlock.getTrayState`、`SkilletBlock`），所以漏斗下面的火烧得热锅、不画托盘；
厨锅挂着吊把手时下面是什么都不画托盘（见"厨锅的支架"）。
这边（`Server/Helpers/Heat.py`，厨锅和煎锅经典 / 站点共用，`RefreshHeat` 把结果存进方块实体数据 `heatEnable`，站点和世界外观都读那份存着的）：

- **托盘和热各看各的标签**（2026-12-17 起；下界乐事做火盆时查到）：托盘是 `ShelfBlockSet` ∪ `tray_heat_sources`，热是下面几条（`HeatSources.heats`），
  热的规则里不看托盘标签。JE 的 `heat_sources` 用 `#` 引 `tray_heat_sources`，熄着的火盆（在托盘标签里、`LIT` 为假）靠 `LIT` 才"画托盘、不热"；
  基岩版熄着的是另一个方块、没有点燃状态，原来照 JE 写的 `#` 让它也成了热源。现在农夫乐事的 `heat_sources` 文件不引 `#farmersdelight:tray_heat_sources`，
  托盘那几样（熔岩、流动的熔岩、营火、灵魂营火、火、灵魂火）逐个写进去（`Shared/Data/Tags.BLOCK_TAG_FILES`，展开后的成员和原来一样）：
  农夫乐事自己的方块不变，别的模组只登记进 `tray_heat_sources` 的方块画托盘、不加热，要热的两个都登记。
  `tests/test_heat_tags.py` 的口照引擎的样子读行为包里真的 `netease_tags` 文件（同名合并、`#` 展开），谁把 `#` 加回去就红；`tests/test_netease_tags.py`
  照 JE 查 `#` 的那一条把这一对列成有意展开的（`WRITTEN_OUT`）。
- 热源表还是对外联动契约的 `CanProvideHeatBlockList`（一个字没改：岩浆块是 `minecraft:magma`，营火看 `extinguished` 状态，点着的 `arris:stove` 在表里、熄着的孪生方块不在）；
  传热方块表 `HeatConductorList`（`Shared/Data/Cooking.py`，只有 `minecraft:hopper`）是新的，不在联动白名单里。
- **热源按状态条件判**（2026-11-26，用户："热源标签可以支持一下方块状态判定"）：状态条件表 `Shared/Data/Cooking.HeatSourceStateDict`
  （`{方块名: {状态名: 条件}}`，几条都满足才算；条件写一个值、一组值或 `{"min": n}` / `{"max": n}`，判法和登记时的写法在 `Shared/Rules/HeatStates`）。
  "这一格算不算热源"只有一处规则 `Shared/Rules/HeatSources.heats`：方块写了条件就只按条件判，处处都判——锅 / 煎锅下面（`Heat.IsHeatSource`，`lit=True`）、
  手持煎锅身边（服务端 `SkilletHand` 一格一格问 `Heat.IsNearHeat`，`lit=False`；JE 的手持煎锅不看 LIT，可熔岩炼药锅在 JE 是另一个方块，所以写明的条件要判）；
  状态读不到、缺这个状态都算不满足；名单、标签里的方块写了条件也按条件判，不在名单、标签里的满足条件就算。没写条件的照旧：名单、标签，锅下面看 LIT，手持煎锅不看。
  别的模组登记条件用新联动接口 `ext.registerHeatSource(方块名, states={...})`（`Api/ExtensionApi/Registries`，能力 `heat_source_states`，EXTENSION-API.md §6.1）：
  只写条件表、不进 `CanProvideHeatBlockList`（那张是旧契约"不看状态的热源"，读它的下游会以为一直热）。条件表不在联动契约白名单里。
- 熔岩炼药锅是条件表自带的一条：引擎里没有 `lava_cauldron` 这个方块（2026-11-26 实机：`SetBlockNew("minecraft:lava_cauldron")` 返回 True，放出来的是盛水、0 级的
  `minecraft:cauldron`；`SetBlockStates({"cauldron_liquid": "lava", "fill_level": 6})` 之后 aux 14），熔岩炼药锅是炼药锅的状态。所以标签
  `farmersdelight:heat_sources` 里写 `minecraft:cauldron`（不进 `CanProvideHeatBlockList`），条件 `{"cauldron_liquid": "lava", "fill_level": {"min": 1}}`（倒空了的不算）。
- 客户端读不到方块状态（官方文档：`GetBlockStates` / `GetBlockStatesFromAuxValue` 只有服务端有；客户端只有 `GetBlock` 给 (名字, aux)，别的办法没找到）：
  `Input._nearHeat` 一格一格按 aux 查 `HeatSourceAuxDict`（`HeatSources.heatsByAux`；写了条件、这里却没有这个方块的当不热）。
  这张表由服务端 `Server/HeatAux` 算：对条件表里每个方块从 aux 0 往上问 `GetBlockStatesFromAuxValue`，满足条件的 aux 写进去（`HeatStates.auxSet`），
  `Server/TableSync` 每次算差异之前先让它跟上（条件变了的才重算），条件表和它随表同步一起到客户端（契约之外的两张，见「联动契约与客户端的表」）。
  aux 是各状态按位拼的（Strata 引擎研究 `states_permutations.md` §2：每个状态占 ⌈log₂(值个数)⌉ 位，值个数不是 2 的幂时有空号——炼药锅的 aux 7、15、23），
  所以问到空号不停，问到"最大的有效 aux 加一的两倍"（至少 16、最多 1024）还没有新的才停；空号、越界给 None、`{}`、抛异常、和前面重复的状态都当没有方块。
  3.10 实机（2026-11-26，单机）：`GetBlockStatesFromAuxValue("minecraft:cauldron", aux)` 给 0–6 水 0–6 级、8–14 熔岩 0–6 级、16–22 细雪 0–6 级；
  空号（7、15）和越界（23 以上，问到 40）给的都是缺省状态 `{"cauldron_liquid": "water", "fill_level": 0}`——不是 None、不是空、不抛异常，
  所以"和前面重复的状态当没有方块"这一条是必须的；照它算出来正是 9–14（问 46 次、最大的有效 aux 22），写表成功；进服时问这 46 次，错误日志是空的。
  炼药锅那一条有静态初值（熔岩 1–6 级 = aux 9–14：aux = `fill_level` + 8 × `cauldron_liquid` 的序号，熔岩是 1），同步到之前客户端也能判；
  引擎一个状态也问不出来时表不动、打一行日志。两边对同一个炼药锅答得一样（`tests/test_heat_sources.py`；3.10 实机：客户端 `GetBlock` 给空的、盛水 6 级、
  熔岩 1 级、熔岩 6 级四个炼药锅的 aux 是 0 / 6 / 9 / 14，和服务端 `GetBlockNew` 的一样，两端的判断四格一致）。
- 状态变了怎么知道：邻居事件只来自相邻的方块，正下方变了（放漏斗、拆漏斗、点着 / 熄灭正下方的营火）有原来的处理函数（`OnCookingPotNeighborChanged`、`OnSkilletNeighborChanged`）；
  热源在漏斗再下面一格时那一格变了没有事件，`Server/HeatConduct.py` 对"正下方是漏斗"的锅 / 煎锅每 0.5 秒（真实时间，`Pacer`）重算一次，
  和存着的不一样就把一个"正下方变了"的 `BlockNeighborChangedServerEvent` 交给那两个处理函数（存状态、同步客户端，一个字不抄；煎锅断了热进度慢慢退，见「煎锅」）。下面不是漏斗的什么都不查。
- 测试：`tests/test_heat_sources.py`（JE 标签里每一种热源、看着像但不热的、漏斗传热、托盘只看正下方、三个入口对炼药锅答得一样）、
  `tests/test_heat_states.py`（三种条件写法、登记时的写法、按 aux 列出满足条件的 aux：空号不停、越界怎么答都停得下）、`tests/test_heat_tags.py`（标签、
  名单 / 标签里的方块写了条件、客户端没拿到 aux 集合当不热）、`tests/test_heat_aux.py`（服务端照假引擎算 aux）、`tests/test_heat_conduct.py`（真的 `Skillet` / `CookingPot`
  处理函数 + 假引擎）；两张表到客户端在 `test_table_sync.py` / `test_table_sync_server.py`，登记口在 `test_extension_registries.py`。

实机核对过（3.10 单机，2026-11-26；自检 `Server/Debug/McdkHeatTest.mcdk_test_heat_cauldron_place / read / clear` + `Client/Debug/McdkHeatTest.mcdk_test_heat_cauldron_client`：
摆空的、盛水 6 级、熔岩 1 级、熔岩 6 级四个炼药锅，先客户端、后服务端各读一遍，文件开头写着怎么调）：引擎对空号、越界 aux 的返回和算出的 aux 集合（见上）；
四格的 aux 两端一样；锅下面（`IsHeatSource`）和手持煎锅身边（两端的 `nearHeat`）的判断两端一致，空的、盛水的不算，熔岩 1 级、6 级算；
真的厨锅（`SetBlockNew` 放的 `arris:cooking_pot`）放在熔岩 6 级的炼药锅上 3 秒后 `heatEnable` 为真，放在盛水 6 级的上面为假，
把那个熔岩炼药锅用 `SetBlockStates` 改成 `fill_level` 0，3 秒后锅凉了。

待实机验证（离线 + 假引擎核对过，没进过游戏）：

1. 熔岩炼药锅：用桶真去倒、真去舀（上面是直接改状态），站在旁边真按住右键手持煎锅煎一回（上面量的是两端的判断）；加了炼药锅以后
   `farmersdelight:heat_sources` 的反查、`GetBlockTags("minecraft:cauldron")`；别的模组用 `ext.registerHeatSource(…, states=…)` 登记的方块，
   客户端约 5 秒内拿到 aux 集合（探针包里没有带状态的方块）；第二个客户端。
2. 漏斗：营火 / 炉灶 / 熔岩 / 岩浆块 / 熔岩炼药锅 → 漏斗 → 厨锅（再换煎锅），锅热、没有托盘；用水浇灭营火、铲子熄炉灶、拆掉火，约半秒内锅凉；再点着又热。
   一格一格读的自检：`Server/Debug/McdkHeatTest.mcdk_test_heat_probe(x, y, z)`（方块名、状态、`IsHeatSource`、`IsHeated`；锅 / 煎锅那一格再给存着的 `heatEnable` / `shelfEnable`，
   和 `Heat.IsHeated` 现算的对照），用法在文件开头的说明里。

## 厨锅的支架：吊把手、托盘（对照 JE）

JE 的 `CookingPotBlock` 有方块状态 `support`：`none` / `tray` / `handle`（`CookingPotSupport`）。
- 放下时（`getStateForPlacement`，java:117-120）：点的是方块的**下面**（锅挂在天花板下面）是吊把手，否则正下方是托盘热源（`tray_heat_sources`：熔岩、营火类、火）是托盘，不是就没有；
- 邻居变了（`updateShape`，java:128-130）：吊把手不动，别的按正下方重算（所以挂着的锅下面有火也不画托盘，但照样被烧热：`isHeated` 不看支架）；
- 潜行 + **空手**右键（`use`，java:71-74）：吊把手切回按正下方算的托盘 / 没有，别的切成吊把手，响一声挂灯（`LANTERN_PLACE` 0.7 / 1.0）；不开界面、不盛菜。
  原版潜行时任何一只手拿着东西，方块的 `use` 根本不调（`ServerPlayerGameMode.useItemOn` 的 `isSecondaryUseActive && 手里有东西`），手里的东西照常用出去；
  HoD 的 `CookingPotStation.opens` 对潜行一律返回假（"Sneaking keeps the pot's handle toggle"），所以装了 HoD 潜行右键也只是切把手。

**玩家看到的变化**：厨锅挂在天花板下面放（点方块的下面）会带吊把手；潜行空手右键锅，吊把手和托盘 / 没有来回切（响挂灯声）。**潜行空手右键不再开经典界面**
（原来前置包在场时是那样开的）：装了前置包，经典界面只剩 HoD 配置里关了 `cooking_pot` 站点一条路，和 JE + HoD 一样；没装前置包时普通右键照旧开它。
潜行并拿着东西（含副手）右键没有变：手里的东西照常用（放方块……），不盛、不开界面。

这边（规则 `Shared/Rules/PotSupport.py`，服务端 `Server/PotSupport.py`）：
- **状态**存在方块实体数据：`handleEnable`（1.0 挂着 / 0.0 没挂；没有这个键 = 没有吊把手：`/setblock`、结构放出的锅没有放置事件）和 `shelfEnable`（托盘，`Helpers/Heat.RefreshHeat` 按正下方和 `handleEnable` 算，
  挂着时恒为 0）。没有新的方块状态，方块 JSON 没动。
- **放置**：`ServerEntityTryPlaceBlockEvent` 的 `face`（`Facing.Down` = 0 = 点的是方块的下面）在放置前由 `OnTryPlacePotAgainst` 按位置记一笔（5 秒过期；同一格放置失败又换个面再放，用最后一次的），
  方块实体建好（`ServerPlaceBlockEntityEvent`，`CookingPot.OnServerCookingPotCreate`）时 `PotSupport.attach` 取走；没有记录的（不是玩家放下的）不改数据里已有的旗，没有这个键就是没有吊把手（活塞推不动厨锅，不会带着旗挪过来）。
- **切换**：`Server/CookingPotHost.use`（dolorContainer 方块宿主，库在 `ServerBlockUseEvent` 里先问宿主）：潜行时调 `PotSupport.toggle`，主手副手都空着才切（库的缺省规则 `sneakPasses` 已经把主手有东西的放过，
  副手有东西的 JE 也不调 `use`，这里返回放过）；共用 0.2 秒的交互冷却（JE 按住右键也是每 4 刻一次），创造模式也切。
- **模型**（`rp/models/entity/cooking_pot.geo.json` 的 `handle` 骨骼）：FD 的 `cooking_pot_handle.json` 那一组（hoop、两片侧面、顶上一条，贴图 `cooking_pot_handle.png` 贴在 `cooking_pot.png` 的 (0, 40) 起 16 x 16 处），
  `variable.mod_handle > 0.5` 才画（渲染控制器的 `part_visibility`），实体 JSON 初始化为 0。托盘 `shelf` 骨骼和 `mod_shelf` 不变。
- **同步给客户端**：变的时候 `RefreshHeat` 直接推 `mod_shelf` / `mod_heat` / `mod_handle`（有 `handleEnable` 这个键才推，煎锅没有）；方块实体加载时 `Client/BlockEntityRestore` 按存档补；
  世界外观广播（`Server/PotLook`，前置包在场时）带 `support`（`PotSupport.NONE / TRAY / HANDLE` = 0 / 1 / 2，进 `potLook` 镜像时 0 不写），客户端 `PotScene` 每帧交给 `PotModel.support`，
  所以方块实体被引擎无事件重建（进世界十来秒后会有一次，变量回到初始值）时，`PotModel.check()` 发现后吊把手和托盘跟着别的值一起重推。没有前置包时没有场景，重建后要等下一次邻居事件 / 加载才补。
- **测试**：`tests/test_pot_support.py`（放置、邻居、切换、冷却、手里有东西、世界外观）、`tests/test_pot_support_model.py`（模型文件、场景推给模型、重建后重推、加载时补）、
  `tests/test_pot_support_open.py`（站点登记保留潜行不开站）。
- **没做**：JE 托盘状态的碰撞盒（`SHAPE_WITH_TRAY`：方块下面多一块 1 像素的板）——自定义方块的碰撞盒不能伸到方块外面，托盘只是画出来；吊把手的描边（悬停描边只有勺子有）。
  锅本身的选取框 / 碰撞箱照 JE 的 `SHAPE`（2..14 × 0..10；2026-12-07 之前每边宽 1 像素）。

待实机验证（离线 + 假引擎核对过，没进过游戏；改了几何 / 实体 / 渲染控制器 / 贴图，要完整重启）：

1. 对着天花板（方块下面）放厨锅：长出吊把手（一个 14 像素宽的框、顶上一条横梁，穿过锅口中间）；对着地面 / 侧面放没有。
2. 潜行空手右键：把手出现 / 消失，响挂灯声，不开界面；锅放在营火 / 熔岩 / 火上：切回来是托盘，再切又是把手（把手盖着托盘）；拿着东西潜行右键什么都不切、手里的东西照常用。
3. 站点开着时（前置包在场）把手也在，镜头看锅口不被它挡得太多；别的玩家从远处走近、重进世界、进世界十来秒后都还有把手（`PotModel.check` 重推）。
4. 创造模式、按住右键（每 0.2 秒切一次）。

## 合成与合成剩余物（对照 JE）

JE 里原料自带"合成剩余物"（`Item.getCraftingRemainingItem`）：奶桶 / 水桶剩空桶，蜂蜜瓶、FD 的饮料剩玻璃瓶，FD 的碗装食物和番茄酱剩碗。
表只有一份：`Shared/Data/Remainders.py`（`CRAFT`；厨锅另认 `POT_OVERRIDES`，即 JE 的 `INGREDIENT_REMAINDER_OVERRIDES`）。三处都按它还。
`tests/test_remainders.py` 有 `.refs` 时逐条对 JE：`ModItems` 里 `bowlFoodItem`（剩碗）、`drinkItem`（剩玻璃瓶）、写了 `craftRemainder` 的 36 样加原版自带剩余物的 5 样，
厨锅的 14 条覆盖照 `CookingPotBlockEntity`（对照表 B-073：原来漏了闪亮沙拉，JE 是 `bowlFoodItem`；现在没有配方拿它当料，补的是表）：

- **厨锅**：`Shared/Rules/CookingPot.pushItemsOf`，出一份吐出配料剩下的容器（番茄酱进锅会吐碗）。没人接时照 JE 的 `ejectIngredientRemainder`
  从锅的侧面弹出去（对照表 B-074；`Helpers/PotContainer.spill` → `Helpers/Drops.PopFromPot`，位置和初速在 `Shared/Rules/ItemDrops.potPop`）：锅的朝向（JE 的 FACING，
  和砧板一样朝着放它的玩家）逆时针那一边、离锅心 0.25、离底 0.7，初速往那边 0.08、往上 0.25。原来是锅上方 1 格、没有初速。和砧板、煎锅弹出同一个 `PopItem`
  （掉落物生成后 `SetMotion`；2026-12-09 实机量过刀切蛋糕片走这条路，位置、初速都对）；厨锅这一条没在游戏里看过。
- **工作台**（`Server/CraftReturns.py`）：照 JE 的 `ResultSlot.onTake`——做完一份，每格原料的剩余物放回原来那格（那格空了才放得回，同种就叠上去），
  否则进背包，背包满了掉在脚下。
  - 有序配方把剩余物写进 `result` 数组，引擎自己给（原版蛋糕就是这样还桶的）。
  - 无序配方的 `result` 数组引擎只认第一项，由脚本补：`CraftItemOutputChangeServerEvent` 时读合成格（`GetPlayerUIItem`，2×2 是槽位 28..31、3×3 是 32..40），
    对上 `Shared/Data/CraftReturns.py`（`tools/gen_crafts.py` 从 `bp/recipes` 生成：成品 -> 每格的选项（物品名或 `#标签`）、一份几个、原样留下的选项；
    只收做完可能还东西的无序配方），下一刻再读一遍格子，按每格真的少了几件算做了几份（`Shared/Rules/Crafting.craftsDone`：被取消、请求被拒都是 0 份；
    同一刻玩家又挪走别的格子也不会多算，上限是取出个数 ÷ 一份个数）。认配方时标签格按标签现问（`Crafting.entryFor`，`ItemTags`：别的模组并进标签的东西也认），
    还什么按格子里**实际放的物品**查 `Remainders`（和 JE 一样按物品算；别的模组并进来的、表里没有的物品不留东西）。两条不变式：每格每份最多还一次；
    认不出是哪条配方（一条都对不上，或者对上了不止一条）什么都不还。
  - JE 的面团配方（`DoughRecipe`）把水桶原样留下：表里它的 `keeps` 是水桶，做完水桶回到原来那格。
  - `Food.shapedRecipeContainerDict` 是 linkage 的旧接口（下游包按成品名登记"还一个容器"），生成的表里没有的成品才走它；表不能清空——
    `Interface` / `Obtain` 对空容器返回 `False`。本包留在里面的条目由 `tests/test_recipe_rules.py` 核对和生成的表一致。
- **砧板摆盘**（前置包在场）：`tools/gen_dishes.py` 给每道菜算 `extras`（换成了别的东西的容器）和 `keeps`（原样留下的配料，即面团的水桶）。
  照 HoD 的 `Assembling.make`：`keeps` 的那层每轮都放回去，不限做几份（一桶水揉完一整叠小麦），做完整层还给厨师（`DishStation.roundsOf / leftOf`）。

配方的写法也照 JE：JE 是无序的这边也是无序（面团、牛奶瓶倒回桶、蜂蜜火腿、牧羊人派、填馅马铃薯……）。JE 写标签的格子这边也写标签
（`{"tag": ...}`，词表 `Shared/Data/Tags.py` 的名字，2026-11-26 起；3.10 实机：有序的 key、无序的 ingredients 都认，别的包并进同一标签的物品也做得出），
一份 JE 配方一份文件（烤串那一格 JE 是"熟牛 / 猪 / 鸡 / 羊 / 鱼 / 熟兔肉"任一，基岩版一格只能写一个标签：`common:cooked_meat`、`common:cooked_fish` 两份）。
无序配方一格一个原料、物品写在前标签写在后（引擎的无序配方是贪心匹配；count 大于 1 的标签格里有堆叠不够的成员整份作废——Strata 引擎研究，3.9 反编译）。
有序配方里会剩容器的格子写具体物品：奶桶 / 奶瓶每种摆法各写一份（左右镜像引擎自己认，只写一边），厨锅的水桶也写物品——容器写在 `result` 数组里，
和放进去的是什么无关，不给有序配方开脚本还容器的路。铁锭照团队的写法写物品。`tests/test_recipe_tags.py` 对着 `.refs` 逐格复算"哪格是哪个标签"，
`tests/test_recipe_parity.py` 按词表展开后逐条对照 JE 的做法、摆法、剩余物。
原版物品写 3.10 现在的名字：六种木头的橱柜原来写扁平化以前的 `minecraft:wooden_slab` + 附加值（3.10 的原版里已经没有这样东西，创造目录、资源包的 `blocks.json` 都没有，
只剩引擎的别名表认；原版自己的配方写 `minecraft:acacia_slab` 这样一种一个的名字，或者 `minecraft:wooden_slabs` 标签），2026-12-17 照 JE 改成 `minecraft:acacia_slab` 这样的名字。
`tests/test_recipe_rules.py` 守着：扁平化以前的老名字（`tests/recipekit.SPLIT_NAMES`，2026-12-17 对着本机 3.10.0.467018 查过都不在了）一个都不许写，
装着游戏时原料和解锁条件里的原版名字还要在本机最新的创造目录里。

配方书的解锁条件（配方 JSON 的 `unlock`）也照 JE（2026-12-17 用户定）：JE 有这份配方的解锁进度（`advancements/recipes/**.json`，FD 1.3.4 的是 datagen 生成的），
就把它 `inventory_changed` 条件里的物品写进 `unlock`，一样东西一项 `{"item": 名字}`（名字换成这边的，橡木活板门是 `minecraft:trapdoor`；这些进度只写物品、没写标签）；
JE 没有解锁进度的不写，一直显示：水桶揉面团（JE 的特殊配方 `farmersdelight:dough`）、三份迷之炖菜（原版的特殊配方 `crafting_special_suspiciousstew`）在 JE 里根本不进配方书，
农夫乐事说明书是本包自己的。126 份工作台配方里照 JE 写的 121 份、不写的 5 份（以前只有 64 份有序配方写了，写的是全部原料、带 `data`，43 份和 JE 对不上；
62 份无序配方都没写）。`tests/test_recipe_unlock.py` 有 `.refs` 时逐份对 JE（文件 → JE 配方名、JE 物品名 → 这边的名字，两张表在里面），没有 `.refs` 也查名字都在、
没写的是不是一直解锁、新加的配方归没归类；附属包照它做，换表不换测试。引擎怎么读（Strata 引擎知识库 `kb/engine/bp/08_recipes/types/unlock.md`、`LOADING.md` §3.1，3.9 反编译）：
- 只有工作台的有序、无序配方读 `unlock`，熔炉、锻造台不读（JE 熔炼、锻造配方的解锁进度这边不抄）。
- 数组的每一项和配方原料走同一个解析（`item`，可带 `data` / `count`；或者 `tag`），**任一项无效（名字写错……）整条解锁要求作废**：这份配方永远解锁不了，
  配方书里永远看不到。对象写法 `{"context": "AlwaysUnlocked" | "PlayerInWater" | "PlayerHasManyItems" | "None"}`（区分大小写）。
  没写 `data` 是通配（任何附加值，方块物品是任何方块状态），这边一律不写（JE 的物品条件也只看是哪样东西）；写了 `data` 的方块物品比的是那个附加值对应的方块状态。
- 不写 `unlock`：`format_version` 低于 1.20.10、又不是原版包的配方一直解锁；1.20.10 起不写的整份作废（"1.20+ Recipes require unlock data"），
  要一直显示得写 `{"context": "AlwaysUnlocked"}`（原版的工作台配方就这么写）。本包的工作台配方都是 1.12。
- 背包里新来的东西命中任一项（不看数量），或者就是这份配方的成品，这份就解锁；解锁表存在玩家身上。
- 只管配方书：游戏规则 `doLimitedCrafting` 缺省关着，没解锁的照样做得出（和 JE 一样，JE 的配方书也只列解锁了的）。

3.10 实机（2026-12-17 第十三轮，玉米乐事的探针 `McdkRecipeUnlockProbe`；网易没有读解锁表的接口，用 `/recipe take`、`/recipe give` 成不成读，读完放回去）：
锁着的配方在配方书里藏起来，不是灰着；往背包塞一个金合欢木活板门，一秒内金合欢木橱柜解锁、右上角弹"新配方已解锁！在工作台查看"（提示上画的是活板门：
原版活板门的配方成品就是它，跟着解锁了）；1.12 格式、没写 `unlock` 的配方新玩家就是解锁的；`GetGameRulesInfoServer()` 只给 `recipes_unlock`（True），没有 `doLimitedCrafting`。
那一局解锁了的金合欢木橱柜，配方书里搜「橱柜」搜不到（搜「木棍」搜得到）。第十五轮（同一天晚上，照 JE 改完的这一版）：配方的报错干净；
橡木、金合欢木橱柜在工作台上真合成出来了；配方书的搜索只按名字开头匹配，搜「金合欢」搜得到金合欢木橱柜、搜「橱柜」搜不到——是配方书本身的行为。
游戏内自检 `Server/Debug/McdkRecipeUnlockTest`：读得准的只有每份配方登记上了没有、`unlock` 里每样东西引擎认不认得（`mcdk_test_unlock_items`，
认不出一样整条解锁作废）；锁没锁脚本读不到——`/recipe take`、`/recipe give` 的返回值不可靠（第十三轮单条命令报的和前后对不上，
第十五轮同一份配方连着读两次会翻过来，锁着的从 40 份变成 81 份；引擎把这两条命令交给解锁系统、下一刻才做），自检不拿它判断，
`scene_lock` / `scene_give` / `scene_clear` 三步只摆样本（旧格式的粗布、新格式带方块状态的草捆、原版的橡木活板门、蜂蜜瓶、苹果），
解没解锁看配方书和右上角的提示（截图）；塞进去、收回来读背包核对。它只认本包自己的配方：`Server/Debug/UnlockCases.py`（`tools/gen_crafts.py`
从 bp/recipes 生成，不进发布包）；第十五轮它还按 `arris_` 开头的文件名取，把农夫暇事的 23 份也读了进来（一直显示的读到 28 份，应该是 5 份）。

前置包在场时工作台不再出砧板菜（`Compat/Diegesis/DishCrafts.py`）：拦的是"配方"不是"成品"——取结果时读合成格，格子里的原料正好是这道菜在砧板上的某条配方才取消
（`DishStation.isDishCraft`）。切片拼回整个派（一种原料）、原版自己的南瓜派配方、创造模式从物品栏拿东西（合成格对不上）都不拦。

前置包的原版工作台站点（它的内容包 `Vanilla/`：桌上摆料、脚本合成）不发引擎的合成事件，上面两条（补还剩余物、拦砧板菜）挂不上去，所以登到它的接口上
（`Compat/Diegesis/TableHooksLink.py`，经 `Compat/OtherMods.find` 取 `serverApi.ImportModule("arrisDiegesisScripts.Vanilla.Server.TableHooks")`，接口说明在前置包的那个模块里，`API_VERSION` 1）：
- `table` 步骤（`TableServerLink`）登 `addRemainder(returns)`。前置包每做一份问一次（Shift 连做每份都问；背包场景的 2×2 也问，那时"九格"是四格），
  只给（玩家, 成品, 九格），不给配上的是哪条配方。三条按先后只走一条，不重复：
  1. 成品对上 `Shared/Data/CraftReturns.py` 的无序配方就按 `Crafting.entryFor / returnsOf` 每份每格还一件、放回原格（前置包那边放不回进背包、再掉脚下；
     面团的水桶原样留下），和 `Server/CraftReturns.py` 同一份规则；
  2. 下游包在 `Food.shapedRecipeContainerDict` 登记的成品（生成的表里没有的）每份还一个（进背包）；
  3. 别的配方（2026-12-17 用户定："补，由主包统一做"：附属包挂在 `CraftItemOutputChangeServerEvent` 上的补还在站点上不起作用，蜂蜜瓶、奶瓶这类用掉的容器被吞掉，
     五个附属包不用各自接前置包）：九格里每格用掉的原料查 `Remainders`（`ext.registerRemainder` 登的也在），每份每格还一件、放回原格——只在这一份对上的是
     无序配方时（`Shared/Rules/TableReturns`）。前置包自己只还配方产物表第二项起的附带产物（它的 `Vanilla/Shared/Rules/Crafting.craftOnce` 放 `match.extras()`，
     和引擎的原版工作台一样）：有序配方写进 `result` 数组的容器它照给，无序配方引擎加载时只留 `result` 的第一项（Strata 引擎知识库 `08_recipes/types/shaped_shapeless.md` §4），
     什么都不给；原料自己不带剩余物，引擎、前置包都不按原料还。所以要问这一份是不是无序：问引擎 `GetRecipesByInput(九格里第一件, "crafting_table", aux, -1)`
     （前置包配配方也是这样问的），产物是这件成品、原料和九格里的东西一件对一件对得上的（不看摆放，标签格是引擎展开的名字列表）全是无序、产物表只有一项才补；
     对得上的有一条有序（容器归它的 `result` 数组，和原版工作台一样不给有序配方开脚本还容器的路；没写 `result` 数组的有序配方两边都不还）、带附带产物、
     产物对上了却读不懂、一条都对不上（前置包自己判断的多重配方）都不补——宁可少还，不重复。答案按（成品, 九格里的东西）记着、最多 64 种，引擎答不了的不记；
     九格里没有带剩余物的东西不问引擎。3.10 的原版行为包里带容器原料的工作台配方只有三份（蛋糕、蜂蜜块、蜂蜜瓶换糖），都是有序、容器写在 `result` 数组里，站点照它给。
- `board` 步骤在登 `DishCrafts` 的同一个条件下（砧板站点登上了、`remove_crafting_recipes` 开着）登 `addVeto(dishVeto)`：九格是砧板菜的某条配方就拒，
  给玩家看的话是 `Tips.DISH_ON_BOARD`（语言键 + 中文，前置包的客户端按玩家的语言查本包语言文件里的键；`rp/texts` 的中、英两份都有这个键）。
- 那张工作台的配方书在客户端，不知道服务端拦了什么（前置包第 6 轮实机：砧板菜照样列出来，点了做才被拒）：客户端的 `table` 步骤（`TableClientLink`）
  用同一个条件——这一端 `board` 那一步登上了（步骤执行器的 `ctx.done`）、`remove_crafting_recipes` 开着——给它客户端的登记口
  （经 `OtherMods.find` 取 `clientApi.ImportModule("arrisDiegesisScripts.Vanilla.Client.TableBookHooks")`，`API_VERSION` 1）登 `addHidden(hidden)`：书给每条配方的成品 + 每格能放的几种，
  `DishStation.isDishRecipe` 判是不是砧板菜的某条配方（料一件对一格、只看名字，和 `isDishCraft` 同一张表；拦配方不拦成品，切片拼回整个派照列）。
- 登记口取不到或版本不够：都不登，那一端的 `table` 记成 `skipped`；接口在、条件不满足：什么都不登，记 `ok`。取不到有两种：前置包旧得还没有这个模块
  （还没有 `Vanilla/` 的版本：引擎抛 `ImportError: No module named Vanilla.Server.TableHooks`；有 `Vanilla/`、没有这个模块是 `No module named TableHooks`；客户端一样），
  经 `OtherMods` 安静地当没有，这是正常配置；这个模块自己导入出错，`OtherMods` 打一次日志（见「引擎坑」里 `ImportModule` 那一条）。
  九格是前置包给的配方朝向的物品字典或 `None`，这两条规则只看有哪些原料。
  测试：`tests/test_table_hooks_link.py`、`tests/test_table_client_link.py`、`tests/test_table_returns.py`（规则）、`tests/test_presence_boots.py`（哪一步登什么）、
  `tests/test_other_mods_links.py`（登记口取不到的几种）、`tests/test_table_returns_station.py`（和前置包真的合成连起来数一份还了几个容器：有序配方站点给、无序配方本包补，正好一次）。

实机核对过的引擎事实（3.10，`Server/Debug/McdkCraftTest.py`）：
- `CraftItemOutputChangeServerEvent` 一次合成请求只发一次，这时 `GetPlayerUIItem` 读到的还是合成前的格子；下一刻每格已经扣掉。
- 潜行点结果格一次做多份时 `itemDict.count` 是总数（做 3 份、一份 1 个就是 3）；成品堆叠是 1 的（奶桶）会拆成几次请求、各发一次事件。
- 开着工作台界面时 `SetPlayerUIItem(playerId, 32..40, …, False, False)` 摆格子（没开界面时返回 False）；槽位 0 是鼠标上拿着的东西。
  服务端摆的格子，开界面后第一次摆客户端不出结果，摆第二遍才出（玩家自己放的没有这个问题）。
- `CreateBlockInfo(playerId).OpenWorkBench()`：2026-11-16 记的是不靠方块就开得了工作台；2026-11-26（3.10.0.467018）返回 True、界面却没开
  （1 秒后最上层还是 `hud_screen`），自检改成放一个工作台方块、投递右键打开。后台游戏里投递点结果格要先连发三步 move（间隔 120 ms），
  悬停才落到结果格上；只发一步时悬停留在界面当前选中的格子上。
- 写了标签的 31 份配方逐份做过（2026-11-26 第十一轮，`McdkCraftTest` 的 62 例：每份先放标签的第一个成员，能换的再换一个成员；
  探针包往 `common:tomato`、`minecraft:egg` 里各并了一个番茄）：
  不带前置包 54 例全过（另 8 例标签只有一个成员，跳过）——成品个数、还回来的容器（桶、玻璃瓶、碗）都对，没有多还少还；有序、无序、`format_version` 1.12
  的配方都认，物品写在前、标签写在后的写法没出问题。带前置包时 36 例被拦（砧板菜：料都在、合成事件来了一次、被取消），标签格换成探针包番茄的照常做出来，
  就是「和 JE 的出入」里留着的那个口子。

## 世界生成：野生作物、蘑菇菌落（对照 JE）

JE（FD 1.3.4）：九个 biome modifier（`forge/biome_modifier/*.json`）把 `WildCropGeneration` 的地物加在 `vegetal_decoration` 阶段的最后；一丛是
`farmersdelight:wild_crop`（先撒砂土地面、再撒主作物、最后撒伴生植物，各试 64 次）或野生稻的 `wild_rice`（96 次）。这边是 `bp/netease_feature_rules/` 的 9 条规则
和 `bp/netease_features/` 的地物（`aggregate_feature` → `scatter_feature` → `single_block_feature`），稀有度、区块里的落点、三角分布的撒法和 JE 一样
（对照表 W-020 – W-035）。规则的位置只由世界种子、区块和规则的 identifier 决定（Strata 知识库 FEATURE_ENGINE.md §5），所以规则文件名、identifier 里的
`after_surface` 不跟着阶段改。
- 群系（`tests/test_worldgen_biomes.py`）：JE 写"群系标签 + 基础温度区间"，基岩只能按群系标签筛，规则用标签把 JE 那一组群系拼出来；测试从 FD 的条件
  （`.refs` 在场时逐个核）+ JE 1.20.1 的群系温度和标签推出每个群系该长哪几种，换到对应的基岩群系上，拿它的标签（本机原版行为包在场时逐个核）去算规则。
  温度 0.5 的海洋群系（冰冻海洋是 0.0，不算）也长野生胡萝卜、洋葱，暖水海洋另长番茄灌木：海里露出水面的小岛、沙洲上（地物的地面条件不变）。
  深暗之域、溶洞只是 JE 名义上允许：落点先取地表高度再查群系，地表不会是洞穴群系，规则里不写。基岩独有的苍白之园不长（移植基线是 JE 1.20.1）。
- 地面（`tests/test_worldgen_grounds.py`）：JE 全用方块标签，这边的 `may_attach_to` / `may_replace` 写 JE 1.20.1 标签的成员换成基岩名字
  （加上 FD 放进去的沃土、沙生灌木），一个不多不少：主作物和伴生植物脚下 `#dirt` / `#sand` / `farmersdelight:terrain`，砂土地面替换 `#dirt`、
  上面一格是 JE 方块属性 replaceable 的那些（雪层、藤蔓、海草、发光地衣、光源方块……）；野生稻这一格是满的水源——`may_replace` 写名字加状态
  `{"name": "minecraft:water", "states": {"liquid_depth": 0}}`（流动的水源 `flowing_water` 也是 0），上面空气、脚下 `#dirt` 或 `#sand`。
  可疑的沙子、沃土、光源方块世界生成时碰不到，照标签写；Strata 离线同一个种子比过沼泽、红树林沼泽、平原三处 11×11 个区块，改前改后野生稻、野生胡萝卜、砂土的格数一样。
- 树冠下不起丛（W-022，`tests/test_worldgen_canopy.py`）：JE 的原点取 MOTION_BLOCKING 高度图（树叶、原木都算，放地物时跟着已经放下的树更新），
  头顶最高的挡移动方块比地面高 3 格以上时原点落在树冠顶上，上下 3 格里撒不到地面，整丛落空。基岩的 `query.heightmap` 放地物时不含本区块刚放下的树
  （2026-12-07 实机：黑森林里树冠下照样满额起丛），原点总在地面上一格。所以六种野生作物、两种菌落的一丛最前面加一道探测 `arris:clear_above_feature`：
  `search_feature` 在原点正上方第 3 到第 32 格逐格试放 `arris:clear_above_cell_feature`（空气换空气，`may_replace` 只有空气，别的方块那格试不成），
  30 格全成了才提交（写回去的还是空气），差一格就整个失败；丛的 `aggregate_feature` 写 `early_out: first_failure`，第一项失败就停，整丛不放。
  引擎的这两样照 Strata 知识库（`kb/engine/bp/01_feature/types/search_feature.md`、`aggregate_feature.md`，反编译读的）：试放写进事务目标、数够了才提交、
  不够整个丢弃；`first_failure` 是"到目前一个成功都没有"时停。Strata 离线（同一个种子，规则临时改成每个区块都试，18 个落点各 9×9 个区块）：
  探测通过的丛占试的比例黑森林 15%、桦木林 54%、针叶林 58%、繁花森林 67%、沼泽 69%，平原、草甸、沙漠、蘑菇岛 100%，
  和实机抽样数的"头顶有 3 格以上挡移动方块的陆地列"占比（黑森林 83%、桦木林 51%、针叶林 49%、繁花森林 34%、沼泽 29%、平原 1%）对得上。
  一丛的落点不变（规则的位置），丛里每株落在哪会变：探测的 30 次试放在一丛共用的随机数上各抽了一次（`single_block_feature` 挑方块那一下）。
  没进游戏核过：探测提交时把空气写回空气有没有副作用（邻居更新、区块变脏），游戏里树冠下是不是真的不起丛（自检没有，要拿新世界数，同对照表 2.5 节的量法）。
  野生稻照 JE 取没算树的水底高度（W-023），不探。
- 放置阶段（W-024）：九条规则写 `before_sky_pass`（原版一条规则都没用这个阶段，小地物的阶段按引擎写死的顺序一个接一个跑，Strata 知识库 FEATURE_ENGINE.md §2.1），
  排在原版全部树、草、花之后，和 JE 的"加在 vegetal_decoration 最后"一样。原来写 `after_surface_pass`：原版的一百多条规则（樱花树、高草、花……）也在这个阶段，
  同一阶段里的先后是引擎哈希表的遍历顺序。照 Strata 的模拟（MSVC unordered_map，插入顺序按读文件的顺序，Strata 自己标着待核），野生胡萝卜、马铃薯、棕色菌落排在
  平原 / 森林 / 针叶林的高草、花前面，能占到本来长草的格子：规则临时改成每个区块都试，平原那片 9×9 个区块的野生胡萝卜改前 925 株、改后 785 株
  （洋葱本来就排在后面，736 / 735）。没进游戏核过（换阶段以后规则照常跑、位置不变）。
- 野生作物、野生稻能放在哪、站得住（对照表 A-082、A-095，`Shared/Data/Farming.WildCropDict`，`Server/WildCrops.py`）：六种野生作物（JE `WildCropBlock`，
  `FlowerBlock`）放下和存活走 Forge 的 canSustainPlant——`#minecraft:dirt` / `#minecraft:sand`（含可疑的沙子），再加上原版耕地和沃土耕地（干、湿）；
  野生稻（`WildRiceBlock.canSurvive`）还要它自己的 mayPlaceOn，只认 dirt / sand 两个标签，放的时候这一格要是满的水源（读 `GetBlockStates` 的 `liquid_depth`，
  水源是 0；`minecraft:water`、`minecraft:flowing_water` 都算，和种稻同一个函数 `CropPlanting.waterSource`），上面一格要是空气。
  测试 `tests/test_farm_data_tables.py`、`tests/test_wild_crops_server.py`；`McdkGroundTest` 在游戏里放一遍、读水的状态。

## 作物生长与耕地（对照 JE）

JE 的作物、番茄、稻、蘑菇菌落、有机肥、沃土 / 沃土耕地都在随机刻里按概率变（`CropBlock.randomTick` 这些）。这边的方块开 `netease:random_tick`，
`BlockRandomTickServerEvent` 进 `Server/CropTicks.py`（作物）、`OrganicCompost`、`MushroomColony`、`RichSoil`；规则在 `Shared/Rules/CropGrowth`（阶段表）、
`CropTick`（一次随机刻长不长）、`GrowthRates`（JE 的公式和换算）。

- 随机刻的换算只在 `GrowthRates.bedrockChance` / `bedrockChanceOf` 里做，别处写 JE 的概率：JE 的随机刻速度 3 是一格方块每刻轮到 3 / 4096 次；
  Bedrock（规则值 `randomtickspeed` 1）实测一格每刻轮到约 2.35 / 4096 次（`BEDROCK_RANDOM_TICKS_PER_4096`，见「引擎坑」），
  所以 JE 一次随机刻的概率乘 `TICK_RATIO` = 3 / 2.35 ≈ 1.28、封顶 1；Bedrock 一级方块合了 JE 几次转变的（洋葱 8 个年龄只有 4 个方块），各次的平均等待加起来再换。
  没封顶的（作物、菌落、有机肥、沃土催熟、沃土耕地变干）平均时间和 JE 一样；JE 一次随机刻里必定发生的事（番茄爬绳、沃土把蘑菇变成菌落、沃土耕地吸水）
  封顶 1 以后平均要等 JE 的 1.28 倍（见「和 JE 的出入」）。2026-12-07 以前按"Bedrock 一格每刻 1 / 4096"乘 3，没封顶的那些长得是 JE 的约 2.35 倍快。
- 生长公式（JE 的 `CropBlock.getGrowthSpeed`，`CropTick.cropSpeed`）：脚下 3×3 能养它的格子记 1、湿的记 3。稻穗脚下那一层的稻苗记 1，
  同一层的原版耕地、沃土耕地也记（JE 的稻穗是 CROP 类，`Block.canSustainPlant` 认耕地；对照表 A-068）。
  四边四角有没有"同种作物"照 JE 的 `is(block)`：认这一族的方块，长到头在 JE 变成另一种方块的只认前面那几级（`CropGrowth` 的 `rowStages`：budding 番茄的第 0–3 级、
  火把花苗的第 0–1 级，开了花的火把花在 JE 是 `TORCHFLOWER`）；沃土耕地上的原版作物在 JE 就是原版作物方块，所以旁边普通耕地上的原版作物
  （`minecraft:wheat`、`carrots`、`potatoes`、`beetroot`、`torchflower_crop`）也算同种（`kin`；对照表 A-076）。反过来，原版作物自己怎么长是引擎算的，这边不管。
- 亮度（`Shared/Rules/RawLight`，服务端 `FarmWorld.rawLight` / `rawLightAt`）：JE 看 `getRawBrightness(pos, 0)`——方块光和天空光取大的，天空光不随昼夜、天气变，
  露天的作物夜里照长。引擎给的亮度（随机刻事件的 `brightness`，`GetBlockLightLevel` 读到的是同一个数）是 max(方块光, 天空光 − 变暗量)，
  没有单独读天空光的接口（见「引擎坑」）。所以 JE 的原始亮度估成 min(15, 引擎给的 + 变暗量)：变暗量照 Java 的 `Level.updateSkyBrightness`
  由时刻（`CreateTime.GetTime`，从建档起的总刻数）、下雨、打雷（`CreateWeather.IsRaining` / `IsThunder`）算，只在有天空光的维度加（下界、末地不加，别的维度按主世界）。
  `CropTicks` 交给规则之前估一次（亮度已经是 15 时不读时刻和天气）；稻苗照 JE（`RiceBlock.tick`：`getRawBrightness(pos.above(), 0) >= 6`，稻苗那一格泡在水里）
  看上面一格，读那一格的 `GetBlockLightLevel` 再估（`CropGrowth` 里稻苗那一族的 `lightAbove`）。估法的边界：天空光占上风的格子（露天、玻璃顶、树叶顶下面、屋檐下）正好；
  变暗量是 0（白天、不下雨）时就是引擎给的数；别的格子会估高、最多高出变暗量，不会估低——夜里完全黑的格子估成 11、只有火把照着的地窖估成 15，
  这些格子里的作物夜里照长（JE 不长），见「和 JE 的出入」。天气刚变的几秒里引擎的雨量是渐变的，`IsRaining` / `IsThunder` 只有真假，变暗量可能差一两级。
- 种下和存活要有光（对照表 A-005、A-044、A-050、A-062、A-064；`Shared/Rules/CropTick.tooDark`）：JE 的 `CropBlock`（卷心菜、洋葱、沃土耕地上的原版作物、
  地上那株番茄）、`BuddingBushBlock`（番茄苗）、`TomatoBlock` / `HangingTomatoBlock`（绳上的番茄藤）、`RicePaniclesBlock`（稻穗）的 `canSurvive` 要
  "原始亮度 ≥ 8 或者看得到天"——看得到天是天空光满 15，那时原始亮度也是 15，所以就是原始亮度 ≥ 8（`GrowthRates.SURVIVE_LIGHT`，`CropGrowth` 每族的 `survive`）；
  `RiceBlock`（稻苗）不看光，开了花的火把花（JE 的 `TORCHFLOWER` 是 `FlowerBlock`）不看光（`surviveStages`）。这边：
  种下时——引擎拿种子种的（卷心菜种子、番茄种子、洋葱：物品 JSON 的 `minecraft:seed`，`Crops.SEED_CROPS`）在 `ServerItemUseOnEvent` 里（`Crops.OnServerItemUse`）、
  沃土耕地上的原版种子在 `RichSoil.OnPlantOnRichFarmland` 里，要种的那一格估出来不到 8 就不种（前者置 `ret` 取消这次使用、想的是引擎就不种也不扣种子——`ret` 拦不拦得住引擎的 `minecraft:seed`
  没在游戏里核过，`McdkGrowthTest` 的 `real_inside` 量它；后者是脚本自己种，不种就是不种）；
  活着时——随机刻里估出来不到 8 就带掉落打掉（`FarmEdits.destroy`：`SetBlockNew` 空气、旧方块处理 1、通知邻居，上面的藤、下面撑着的稻苗跟着变）；
  稻苗长穗、骨粉催出稻穗（`CropTick._riceHead`、`BoneMealRules._rice`）要稻穗那一格（稻苗上面一格）估出来 ≥ 8，不然不长（骨粉照扣）。
  估法只会估高（见上一条），所以只在确定不够时才判不行；夜里只有方块光（或者完全黑）的格子估得太高，那里的作物夜里种得下、活得住，
  要等白天的随机刻才掉。和 JE 不一样的地方：JE 在种下时和邻居更新时判（`updateShape` → `canSurvive`），这边是种下时和随机刻里判，
  所以熟了不再开随机刻的作物（卷心菜第 7 级，方块 JSON 里 `netease:random_tick` 关着）不会因为暗掉；下游往 `cropsDict` 里登记的作物不判光（见「和 JE 的出入」）。
- 干耕地（对照表 A-008，`Server/FarmlandKeep.py`）：JE（Forge 的 `FarmBlock.randomTick` / `shouldMaintainFarmland`）湿度到 0 时上面有作物就保持耕地，
  只是长得慢；生物踩坏（`fallOn` → `turnToDirt`）照样变泥土，作物跟着掉。引擎不把自定义作物当作"上面有作物"，干透的原版耕地照样退成泥土，
  原来 `Crops.OnCropNeighborChanged` 见脚下不是耕地就把作物拆了（2026-12-07 实机：干耕地上 64 株卷心菜 6 分钟全没，原版小麦全在）。
  `FarmBlockToDirtBlockServerEvent` 的 `setBlockType` 是官方枚举 `SetBlockType`：玩家踩坏是 0（`MAN_MADE`），**生物踩坏和自然干掉都是 1**（`NATURE`；
  2026-12-09 实机，见「引擎坑」），所以光看它分不开，分开靠两条（`Shared/Rules/FarmlandTrample`）：
  ① 耕地原来的湿度（邻居事件的 `fromBlockAuxValue`）：原版没水时随机刻里湿度减 1、到 0 之后才退成泥土，所以不是 0 的一定是踩坏的；
  ② 事件那一刻耕地上面那一格里的生物（`FarmlandKeep.creaturesAbove`：`GetEntitiesInSquareArea` 读耕地那一格起往上 3 格，只算 `IsLiving` 的、不算玩家——
  JE 只有 `LivingEntity` 踩得坏耕地（`Entity.canTrample`），玩家踩的事件是 0；掉落物、经验球不是生物）：踩的那只刚落地，脚在耕地顶面（15/16）、
  竖直速度（`GetMotion` 的第二项）正好是 0；一直站着的竖直速度是 -0.078。
  做法：脚下的原版耕地变成泥土（邻居事件的 `fromBlockName` 是耕地、`toBlockName` 是泥土）时，原来湿的照旧当场拆（带掉落）；原来干的先不拆，
  记下这一格、排一个 0 秒的定时器，等同一趟里紧跟着来的 `FarmBlockToDirtBlockServerEvent`：1 而且上面没有刚落地的生物（自然干掉）就在这个事件里
  把耕地放回去（干的，aux 0），作物留着；0（玩家踩的）、上面有刚落地的生物、别的值照旧拆作物、带掉落；定时器到了还没等来
  （指令、接口改成泥土的不发这个事件）、作物还在、脚下还站不住就拆。记录只活到下一刻。2026-12-07 那一版把 1 当成"自然干掉"，
  生物踩坏的也放回去了（2026-12-09 实机：湿耕地 + 卷心菜 + 36 只猪，23 个事件全是 1，36 格耕地都被放回去、一株没掉）。
  放回去的耕地还是干的，下一次随机刻引擎还会把它退成泥土、这里再放回去，一直这样（JE 是一直保持湿度 0 的耕地）。别的地面变化（变成空气、石头）照旧当场拆；
  稻苗本来就站得住泥土，绳上的番茄藤看的是下面那一节，都不经这里。
- 测试：`tests/test_growth_rates.py`（换算常数、封顶、合并几次转变）、`test_crop_tick.py`（每族每一级的概率、长熟的总时间对 JE、同种作物认哪些方块）、
  `test_farm_misc_rules.py`（有机肥、沃土、菌落的概率和总时间）、`test_farm_server_glue.py` / `test_farm_block_tags.py`（假引擎里随机数落在概率两边；
  夜里、傍晚、下雨、打雷、下界的亮度）、`test_raw_light.py`（变暗量的公式对着 2026-12-07 实机的整张表：七块地 × 十六个时刻 / 天气的随机刻亮度）。
  游戏内自检 `Server/Debug/McdkGrowthTest.py`（调法写在文件头；`tests/test_growth_selftest.py` 离线跑一遍）：`mcdk_test_growth_light()` 报此刻的时刻、天气、
  变暗量和玩家头顶露天一格读到的亮度，露天处"读到的 + 变暗量"该是 15。
  干耕地：`tests/test_farmland_trample.py`（分开的规则对着实测的数），`tests/test_farmland_keep.py`（假引擎照实测的先后：自然干掉、玩家踩坏、
  湿耕地被踩、干耕地上刚落地的 / 站着的生物、掉落物和玩家不算、没有事件、晚来的事件、两格两个维度、下游的作物、稻苗），
  `test_tomato_vine.py`（别的地面变化照旧当场拆）；游戏内自检 `Server/Debug/McdkFarmlandTest.py`（干耕地放 60 秒；围着玻璃墙的湿、干两块地，
  猪从 5 格高掉下来踩；站着的猪不算踩——顺带量站着的猪的竖直速度；场景工具 `Debug/GrowthScene.py`，`tests/test_farmland_selftest.py` 离线跑一遍）。
  种下和存活要有光：`tests/test_crop_light.py`（每族哪几级看光、有 `.refs` 时对着 JE 源码核哪些类的 `canSurvive` 看光、随机刻打掉、夜里估高不掉、
  稻苗长穗和骨粉要稻穗那一格的光、种子和沃土耕地上的种下、种子表对着物品 JSON）；游戏内自检 `McdkGrowthTest.mcdk_test_growth_dark_start` / `_check` / `_collect`
  （封死的石盒和盒顶的对照，白天调；摆好以后等盒里读到 0 才判，引擎多久算好光没量过；`tests/test_growth_selftest.py` 离线跑一遍）。
  量生长速度：`Server/Debug/McdkCropFieldTest.py` 在玩家西边的上空摆一片 N×N 的作物（作物方块、干 / 湿、原版耕地 / 沃土耕地可选），随时数各阶段几株
  （`tests/test_crop_field_selftest.py` 离线跑一遍）。
- 番茄这几族的贴图都是 JE 的原图（`tests/test_tomato_textures.py` 有 `.refs` 时逐像素比）：番茄苗那一族每一级照它覆盖的 JE 年龄（`CropGrowth.ageRange`）
  用 `budding_tomatoes_stage0..3`、地上那株番茄藤用 `tomatoes_stage0..3`（JE blockstate 里 `ropelogged = false` 的那一套）；绳上的番茄藤是
  `tomatoes_on_rope_stage0..3`（中间那根绳子另有一张 `tomatoes_coiled_rope_shade`，见「引擎坑」里按面变暗那条）。2026-12-10 之前地上那株 0 龄（`budding_tomatoes_stage3.png`）
  用的是 `tomatoes_on_rope_stage0` 那张（和绑在旧绳子上的 `tomatoes_old_stage0` 一个轮廓），对照表 L-003，换成了 `tomatoes_stage0`。
- 番茄苗 JE 年龄 3 那张外观（对照表 A-030）：JE 的 `budding_tomatoes` 年龄 0-3 有 4 张模型，这边原来只有 `arris:budding_tomatoes_stage0..2` 三个方块，
  stage2 顶着年龄 2 和 3（一级合两次转变）；`stage3..6` 早就是地上那株番茄藤的四级，名字不能挪，所以年龄 3 用一个新名字的方块 `arris:budding_tomatoes_age3`
  （贴图 JE 的 `budding_tomatoes_stage3.png`，选取框 14 像素高；stage2 的选取框改成 JE 年龄 2 的 10 像素）。`CropGrowth` 里这一族改成一个年龄一级、
  带一张名字表（`names`：第 3 级是 `age3`，第 4..7 级是 `stage3..6`，`splitStage` / `stageName` 按表认），同种作物认苗的四级（`rowStages` 0–3）、第 4 级起爬绳；
  骨粉（`BoneMealRules.BASE_FIRST_TOMATO_STAGE` 4）、`cropsDict`（stage2 → age3 → stage3）跟着改。原来 stage2 一级两次 CropBlock 转变，拆成两级各一次，
  种下到长成番茄藤的平均时间不变（`tests/test_crop_tick.py` 用平均随机刻数盯着）；旧存档里的 stage2 还是年龄 2、接着长到 age3。新方块要完整重启才有。
  游戏内自检 `Server/Debug/McdkBuddingTest`（湿耕地上并排摆 stage2、age3、地上 0 龄那株，读选取框，对另一格 age3 用骨粉看长成番茄藤；`tests/test_budding_selftest.py` 核它的期望）。
  2026-12-10 实机（3.10.0.467018，单机，没装前置包，完整重启后）：新方块、新贴图都在，启动没报错；stage2 的选取框 16 × 10 × 16、age3 16 × 14 × 16，
  age3 骨粉以后变成了 `arris:budding_tomatoes_stage5`；截图里 stage2、age3、地上 0 龄三株并排，age3 比 stage2 高。
- 拿骨粉点方块（`Server/Crops.OnServerItemUse`，`ServerItemUseOnEvent` 不分方块）：农夫乐事的骨粉认这个方块（`BoneMealRules.handles`：本包的作物、茎、
  番茄、稻、菌落、野生作物，熟了的也算）才占交互冷却、交给 `Server/BoneMeal.ApplyBoneMeal`；原版的、下游模组的方块这一下不归这里，不占冷却、不挥手
  （2026-12-16 玉米线报的：以前对什么方块都先占冷却，下游自己的骨粉处理要是也认 `arrisUsedCD` 就拿不到这一下）。`tests/test_farm_server_glue.py`、
  `test_bone_meal_rules.py`（凡是骨粉有一次说合法的本包方块，`handles` 都得认）守着。

## 蘑菇菌落（对照 JE）

JE 的 `MushroomColonyBlock` 有 4 个年龄（0–3）；我们的方块状态 `arris:growth` 有 0–7，对应写在 `Shared/Rules/ColonyRules.py` 的文件头：growth 2–3、4–5、6、7 是 JE 的
年龄 0、1、2、3（每个年龄的"标准状态" `GROWTH_OF_AGE` = 2 / 4 / 6 / 7，生长、骨粉、收获都落在它上面），growth 0–1 是 JE 没有的一档：单个蘑菇的样子、打掉掉 1 个。
菌落从哪来、是几龄：
- 放下菌落物品（剪刀剪下的满龄菌落、创造栏拿的）：满龄，growth 7（JE `MushroomColonyItem.getPlacementState`）。引擎放下的是方块的缺省状态 growth 0，物品的 aux 不管用
  （3.10 实机：aux 0 和 7 放下都是 0，剪刀剪下的菌落物品 aux 是 0），`Server/MushroomColony.OnMushroomColonyPlaced` 在 `EntityPlaceBlockAfterServerEvent`
  （实体拿方块物品放下方块之后来，`fullName` 是菌落；3.10 实机：玩家放下时来，脚本 `SetBlockNew` 放的不来）里把那一格改成 `ColonyRules.PLACED_GROWTH`。
- 沃土把上面的蘑菇变成菌落（沃土的随机刻）、玩家拿蘑菇点沃土的顶面（`Server/Crops`）：`PlaceColony`，年龄 0（growth 2）。都是脚本放的，不会被改成满龄。
- 玩家拿蘑菇点有机肥的顶面（`Server/Crops`）：growth 0，单个蘑菇那一档（JE 有机肥上一直是一颗原版蘑菇，见「沃土与沃土耕地」）。
- 世界生成（`bp/netease_features/*_mushroom_colony_feature.json`）：growth 2–7 按权重放，四个年龄各占四分之一（JE 是 0–3 均匀取）。
- growth 0–1 是有机肥上的蘑菇、旧存档里放下的（改成满龄以前放下的菌落物品都是它）和不带状态的 `/setblock`、`/fill` 放出来的：脚下是沃土时第一次随机刻
  （菌落自己的、或者沃土的）换成年龄 0 的样子，别的地面上不长、一直是单个蘑菇（骨粉催得动）。
测试：`tests/test_farm_server_glue.py`（放置事件 → growth 7，两种菌落、物品 aux 0 / 7；拿蘑菇点沃土仍是 growth 2；沃土的随机刻、生长、收获）、
`tests/test_rich_soil_glue.py`（拿蘑菇点有机肥是 growth 0、上面不是空气不放、沃土的随机刻把它换成年龄 0）、
`tests/test_farm_misc_rules.py`（`PLACED_GROWTH`、世界生成四个年龄一样多、没有 growth 0–1）、`tests/test_colony_selftest.py`；
游戏内自检 `Server/Debug/McdkColonyTest.py`（真的拿菌落物品放、`PlaceColony`、拿蘑菇点沃土，start 当场读、collect 过几秒再读）。
右键收获（剪刀 / 刀）飞的碎屑见「盛菜、吃派、切派、收菌落的碎屑」（对照表 A-114）。
背包图标照 JE 的物品模型画 stage3 那张平图（满的一丛）：`minecraft:item_visual` 指一份平图几何（`rp/models/blocks/farmersdelight_flat_items.geo.json`，两种各一份），
不写时画的是缺省状态——一颗小蘑菇（2026-12-19 实机）。它要方块文件 1.21.50 以上，所以这两份从 1.20.10 升到 1.21.90：`properties` 改叫 `states`，
方块态的名字、取值没变（引擎读旧文件时自己也这样改名），存档照样读。`item_visual` 连手里、掉落物一起管，那里现在也是这张平图（JE 也是）。`tests/test_block_icons.py`。
平图几何由 `py -3 tools/gen_flat_items.py` 照贴图写：引擎画普通平面物品是把贴图挤出 1 像素厚，这里照样挤——正面、背面只盖不透明的像素，侧面只朝透明的邻居出，连着的合成一条。
先前只有一张没有厚度的面片，第三人称从正面看只剩一条线，掉在地上转到侧面会消失一下（2026-12-20 实机）。`tests/test_flat_items.py`（轮廓、侧面条数、贴的是自己那一排像素、图标多大）。
背包图标引擎分两步算：照 `gui` 槽摆，再取全部顶点的外框，缩放到撑满一格、居中（`fit_to_frame`，不写是开的）。平图四边有空，会被放大（第二十一轮实机）；
写 false 又停在第一步，那一步横向的中心是写死的，格子里画物品的边长不是 16 时图标会横着偏（第二十四轮实机；原版经典背包正好是 16，看不出来）。
所以几何里另有两个零尺寸的小方块（骨骼 `frame`），把外框撑成引擎要缩放到的那一块：图标和 JE 一样大，多大的格子都在正中，小方块自己从哪边看都画不出东西。
怎么算的写在 `tools/gen_flat_items.py` 开头，`tests/iconbox.py` 照引擎的算法按三种边长核对。
拿在手里、挂在展示框里的摆法写在几何的 `item_display_transforms` 里，数是照引擎画普通平面物品（苹果）那条矩阵链反解出来的，八个角重合；不写的槽引擎用给立体方块的缺省值，
平图会拿歪。展示框要转 180°，不然露出来的是背面、左右反着。`tests/test_held_icons.py` 两条链各算一遍再比。
- 放得下、站得住（对照表 A-110，规则 `Shared/Rules/ColonyGround.py`）：JE 的 `MushroomColonyBlock.canSurvive`——脚下在 `#minecraft:mushroom_grow_block`
  （菌丝、灰化土、两种菌岩，FD 加了沃土和有机肥）什么光都行；否则这一格的原始亮度 < 13，并且脚下 canSustainPlant（菌落是 Forge 的 PLAINS 植物：
  实心渲染的整块、`#minecraft:dirt`、原版耕地、沃土耕地）。JE 放下时（BlockItem）和邻居一变（`updateShape`）都问它，这边 `Server/MushroomColony`
  在 `ServerEntityTryPlaceBlockEvent` 里问（不行就 `cancel`，物品留在手里）、`BlockNeighborChangedServerEvent` 里再问（任何一个邻居变了；不行就带掉落拆掉。
  原来在 `Server/Crops` 里，只要脚下变了就拆）。"实心渲染的整块"问引擎的 `GetBlockBasicInfo`：`solid` 是真、`blockLightAbsorption` 是 15——
  Strata 的原版方块表（从 3.9 的单元测试 DLL 读的）里这两项和 JE 的 isSolidRender 对得上：石头、泥巴、工作台、灵魂沙是，玻璃、树叶、耕地、台阶、
  楼梯、黏液块、蜂蜜块不是；游戏里接口读回来是不是这样没量过（`McdkGroundTest` 的 basic 一项读）。亮度用引擎给的 `GetBlockLightLevel`
  （max(方块光, 天空光 − 变暗量)，不会比 JE 的原始亮度高），只在确定太亮时判不行：白天就是 JE 的数，夜里露天的地方会放得下（见「和 JE 的出入」）。
  旁边放了火把的那一下引擎算没算好光没量过（算好之前读到的是旧的，菌落要等下一次邻居变化才掉）。
  测试 `tests/test_colony_ground.py`（规则、假引擎里放下 / 邻居变了），`tests/test_rich_soil_glue.py`（有机肥四个阶段、沃土上大白天放得下；
  有机肥上的单个蘑菇在有机肥一阶一阶堆成沃土、旁边变了的时候都不拆）；游戏内自检 `Server/Debug/McdkGroundTest.py`（封死的石盒里的石头、露天的石头、石盒里的玻璃，`start` / `collect`）。

## 沃土与沃土耕地（对照 JE）

JE 的 `RichSoilBlock` / `RichSoilFarmlandBlock`。湿度、催熟的概率和随机刻的换算见「作物生长与耕地」；服务端在 `Server/RichSoil.py`，规则在 `Shared/Rules/RichSoilRules.py`。

- 锄沃土（对照表 A-131）：JE 的 `getToolModifiedState`（锄头的 HOE_TILL，上面那一格是空气才变沃土耕地，点哪一面都行——Forge 的 `HoeItem` 只问方块、不看面），
  不然 `HoeItem` 返回 PASS：不响、不掉耐久。这边在 `ItemUseOnAfterServerEvent` 里（`RichSoil.OnHoeRichSoil`）：引擎给的物品类型是 `hoe`、上面是空气才锄；
  锄成了响 `use.gravel`（基岩版没有 JE 锄地的采样，见「声音」），锄头照 JE 的 `hurtAndBreak(1)` 掉一点（`Helpers/Player.SetCarriedDurability`：
  `Shared/Rules/KnifeWear.hurt`——创造模式、不会坏的不扣，"耐久"魔咒每级有 `nextInt(level + 1) > 0` 的概率免掉，剩余耐久降到 0 以下才碎、碎了在方块中心响 `random.break`）。
  测试 `tests/test_rich_soil_glue.py`（假引擎 `farmengine`）。
- 上面压了东西变回沃土（对照表 A-143）：JE 的 `RichSoilFarmlandBlock.canSurvive` = `FarmBlock.canSurvive`（上面那一格 `!isSolid()`、或者是栅栏门、移动中的活塞）
  或者上面是南瓜 / 西瓜（`StemGrownBlock`）；上面那一格变了、活不住就排一个 1 刻后的 tick，那时还活不住就 `turnToRichSoil`。这边两块沃土耕地开
  `netease:neighborchanged_sendto_script`，`RichSoil.OnRichFarmlandNeighborChanged` 只看上面那一格的变化，排一个 0 秒的定时器（下一刻），那时还是沃土耕地、
  上面压住了（`RichSoilRules.covers`）就换成沃土（不通知邻居）。`isSolid` 照 `BlockStateBase.calculateSolid` 算：引擎的 `GetBlockCollision`
  （`BoardSupport.boxOf` 换成格内坐标）三边平均 ≥ 0.7291666… 或者高 ≥ 1 就算；JE `forceSolidOff` 的（梯子、雪层、末地烛、紫颂植物、两种杜鹃丛、大型垂滴叶）
  怎样都不算，`forceSolidOn` 的按名字算（派、盛宴、蛋糕和插蜡烛的蛋糕、灯笼、钟、蜘蛛网、锁链、海龟蛋、潮涌核心、竹子、避雷针、滴水石锥、幽匿脉络、
  告示牌、失活的珊瑚——基岩版碰撞盒不够的那些；栅栏、墙按碰撞盒就够）。不算压住的：基岩版的 `fence_gate` / `*_fence_gate`、农夫乐事的绳栅栏门（开、关两个方块）、
  `minecraft:moving_block`、`minecraft:pumpkin`、`minecraft:melon_block`。测试 `tests/test_rich_soil_rules.py`、`test_rich_soil_glue.py`。
- 下游模组的作物、树苗（2026-12-16，能力 `rich_soil_boost`；玉米乐事的两格高玉米、蟹农乐事的棕榈树苗）：JE 的 `boostPlant` 对任何 `BonemealableBlock`
  都 `performBonemeal`，基岩版各模组的作物是各自的脚本，所以 `Server/BoneMeal.BoostPlant` 碰到农夫乐事的骨粉不认的方块（`BoneMealRules.handles` 为假、
  不是空气、不在 unaffected 里）就问登记进 `ext.crops` 的处理者可选的 `boneMeal(方块名, 那一格, 维度)`（`Api/ExtensionApi/CropBoost.askHandlers`：按登记先后，
  `True` 催熟了、`False` 认它没长、`None` 问下一个；出错、答错打一次），答 `True` 才冒粒子。概率、湿度照旧在 `RichSoil._tryBoost` 掷，下游不再掷。
  下面倒挂的那一支（`_boostHanging`）对不是洞穴藤蔓的同样问。`tests/test_extension_crops.py` 守着。
- 反过来，下游的土催熟农夫乐事自己的植物（2026-12-17，能力 `crop_boost`，EXTENSION-API.md §12.3；下界乐事的复生土照 JE 的 `boostConnectedPlant` 催上面的植物）：
  `ext.crops.boost(那一格, 维度)` → 农夫乐事自己的处理者的 `boost` = `Server/BoneMeal.BoostOwnPlant`，就是 `BoostPlant` 里农夫乐事自己的那一支：
  骨粉不认的（原版的、下游的、空气）、不受沃土影响的（`unaffected_by_rich_soil`：菌落、野生作物、沙地灌木——JE 的复生土也跳过这个标签）答 False，
  不然照 `BoneMealRules.boneMeal` 长一下、冒骨粉的粒子；不掷概率、不问下游的处理者。两条路共用 `_growOwn`：合法目标、改动都写进世界了才算长了
  （原来沃土那一支不看 `FarmWorld.apply` 的回答，写方块没写上也冒粒子、算催熟了；随机刻里的区块是加载着的，实际碰不到）。
  菌落在下游的土上长不长看 `farmersdelight:mushroom_colony_growable_on`（菌落自己的随机刻，`Server/MushroomColony`），不走这里。`tests/test_extension_crops.py` 守着。
- 下面倒挂的洞穴藤蔓（对照表 A-129、C-295）：JE 的 `tryBoostingPlantsAboveAndBelow`（沃土的随机刻、湿度 7 又有水的沃土耕地的随机刻）掷一次 0.2：上面那一格
  不在 `#farmersdelight:planted_from_below` 里、催得动就到此为止，不然下面那一格在这个标签里就催它。这边 `RichSoil._tryBoost` 照这个先后，下面那一格认
  "名单 ∪ 标签"（`Farming.PLANTED_FROM_BELOW` ∪ 方块标签 `farmersdelight:planted_from_below`，成员是基岩版洞穴藤蔓的三个方块：没结果的 `cave_vines`——
  头、身都是它——和结了果的 `cave_vines_body_with_berries` / `cave_vines_head_with_berries`）。催洞穴藤蔓就是结上发光浆果（JE `CaveVines.performBonemeal`），
  原版的藤蔓没有可调用的骨粉接口，照基岩版的 `CaveVinesBlock::onFertilized`（Strata 知识库的 3.9 反编译）直接换方块：下面一格还是洞穴藤蔓的换成结了果的身，
  不然换成结了果的头，`growing_plant_age` 带过去（`RichSoilRules.berriedVine`），只冒骨粉的粒子；已经结了果的不是合法目标。别的模组登记进这个标签的倒挂植物
  问它登记进 `ext.crops` 的处理者可选的 `boneMeal`（下一条）。没在游戏里核过的：换成的两个方块名对不对得上头 / 身、粒子在不在那一格（`McdkRichSoilTest` 的 `vines` 一项量）。
- 蘑菇放在沃土 / 有机肥上（对照表 A-125）：JE 放下的是原版蘑菇（两种地面都在 `mushroom_grow_block` 里，什么光照都放得下），沃土的下一次随机刻才把它变成
  年龄 0 的菌落，有机肥上一直是一颗蘑菇。基岩版的原版蘑菇站不住自定义方块（2026-12-07 实机，见「和 JE 的出入」），所以 `Server/Crops._putMushroom` 自己放：
  沃土上当场放年龄 0 的菌落；有机肥上放菌落"单个蘑菇"那一档（growth 0：样子是一颗蘑菇、打掉掉 1 个、不在沃土上不长，见「蘑菇菌落」），有机肥堆成沃土以后
  沃土的随机刻照 JE 的 `convertMushroomToColony` 把它换成年龄 0、这一刻不再催熟（`RichSoil.OnRichSoilRandomTick`）。上面那一格得是空气（原来不看，
  野生作物、菌落这些会被换掉还扣一个蘑菇）。测试 `tests/test_rich_soil_glue.py`。
- 沃土耕地上的南瓜茎、西瓜茎（对照表 A-074）：JE 的沃土耕地认 CROP 类植物（`RichSoilFarmlandBlock.canSustainPlant`），Forge 的 `StemBlock.getPlantType` 是 CROP，
  所以南瓜 / 西瓜种子种得上。基岩版的原版茎只认引擎写死的耕地，照另外五种（小麦……）的做法做成自定义方块：茎每个年龄一个方块 `arris:rich_soil_<瓜>_stem0..7`
  （在 `cropsDict` 里，满龄的是空字符串），结了瓜的茎四个朝向各一个方块 `arris:rich_soil_attached_<瓜>_stem_<朝向>`（朝向是瓜在哪边，不在 `cropsDict` 里）。
  种子在 `RichSoil.SEEDS`，规则在 `Shared/Rules/Stems.py`：
  - 长：族表 `CropGrowth.FAMILIES`（kind / bone 是 `stem`），和小麦同一个公式；同种作物认这一种茎和旁边普通耕地上的原版茎（基岩版结了瓜的原版茎也叫
    `pumpkin_stem` / `melon_stem`，也算进去了，JE 不算）。满龄以后同一个概率掷中就在四个水平方向里随机挑一个（`CropTick._stemFruit` → `Stems.fruitEdits`）：
    那一格是空气、下面是 JE 的 PLAINS 地面（`#minecraft:dirt`、耕地、沃土、沃土耕地：`Stems.PLAINS_GROUND`）就放瓜（`minecraft:pumpkin` / `minecraft:melon_block`）、
    茎换成朝着它的结了瓜的茎；挑中的放不下这一刻就什么都不做。长要原始亮度 ≥ 9，种下、活着不看光（`StemBlock` 是 `BushBlock`）。
  - 骨粉 / 沃土催熟：没满龄才是合法目标，年龄 +2..5 封顶 7；到 7 当场照 JE 再跑一次随机刻（看光、按 JE 的概率掷——这是 JE 的一次随机刻，不换算——、结瓜；
    `BoneMealRules._stem`）。
  - 结了瓜的茎（`Server/RichSoilStems.py`，邻居事件）：朝着的那一格不再是瓜就变回满龄的茎（JE `AttachedStemBlock.updateShape`）；脚下不是 PLAINS 地面就带掉落打掉
    （它在 JE 是 PLAINS 类，泥土上也站得住）。它没有随机刻（JE 也没有）。
  - 掉落照 JE、不照基岩版：茎掉 binomial(3, (年龄 + 1) / 15) 颗种子，结了瓜的 binomial(3, 8/15)，拆成三个各按概率掉 1 颗的池（`loot_tables/crops/<瓜>_stem<年龄>.json`、
    `attached_<瓜>_stem.json`）；没有时运（JE 也没有）。
  - 方块属性照原版：没有碰撞、选取框照 `StemBlock.SHAPE_BY_AGE` / `AttachedStemBlock.AABBS`、瞬间破坏、被推就碎、被流水冲掉、挡光 0（`tests/blockkit.VANILLA_CROPS` 里登记，
    `test_block_*.py` 守着）；声音照基岩版原版茎写 `wood`（JE 的茎是 HARD_CROP，结了瓜的是 WOOD）。名字照 JE 的中文（南瓜茎、结果的南瓜茎、西瓜茎、结果的西瓜茎）。
  - 样子：`tools/gen_stems.py` 生成方块 JSON、战利品表、网易方块模型、贴图和 `rp/blocks.json` / `terrain_texture.json` 的登记（改了就重跑，`tests/test_stems_files.py`
    核对是最新的；贴图要本机的原版资源包）。模型照 JE 的 `stem_growth0..7`、`stem_fruit` 用 `tools/je_model_to_netease.py` 转（rescale 先换成拉长 √2 倍的元素，
    结了瓜的照 blockstate 的 y 先转好），两种瓜共用；网易方块不能按年龄染色，每个年龄一张染好色的图——原图是本机原版资源包的 `<瓜>_stem_disconnected` / `_connected`
    （和旁边普通耕地上的原版茎同一张），颜色照 JE 的 `BlockColors`：茎 (年龄 × 32, 255 − 年龄 × 8, 年龄 × 4)，结了瓜的 0xE0C71C。
  - 测试 `tests/test_stems_rules.py`、`test_stems_glue.py`、`test_stems_files.py`；游戏内自检 `Server/Debug/McdkStemTest.py`（`test_stem_selftest.py` 离线跑一遍）。
    Strata 离线画过 2 龄、7 龄的茎和朝北、朝东的结了瓜的茎；游戏里的样子、引擎真的发不发这几个方块的邻居事件、种子对沃土耕地用时
    `ItemUseOnAfterServerEvent` 来不来都还没在游戏里看过。瓶子草（JE 里也是 CROP 类，两格高）没做。
- 游戏内自检 `Server/Debug/McdkRichSoilTest.py`（`start` / 约 3 秒后 `collect`，调法和各项写在文件头；`tests/test_rich_soil_selftest.py` 离线跑一遍）：
  锄沃土（直接调处理函数：脚本发不出 `ItemUseOnAfterServerEvent`）、沃土耕地上放五样东西（读回下面是什么和各自的碰撞盒）、两种挂法的洞穴藤蔓
  （另拿引擎自己的骨粉催一遍对照头 / 身）、拿蘑菇点有机肥 / 沃土 / 上面压着玻璃的有机肥。
- 有机肥顶上冒菌丝（对照表 A-155）：JE 的 `OrganicCompostBlock.animateTick` 是客户端的动画刻（`ClientLevel.animateTick` 每刻在玩家周围随机抽位置，
  抽到哪一格调哪一格的），轮到有机肥时 `random.nextInt(10) == 0` 才在顶上 (x + 随机, y + 1.1, z + 随机) 放一颗 `MYCELIUM`。这边四个有机肥方块的 JSON 写
  `netease:block_animate_random_tick`（`trigger_rate` 0.1、`send_event` 真；官方文档：和原版樱花树叶 / 末地烛同一套逻辑，客户端轮到这一格时按这个概率发
  `BlockAnimateRandomTickEvent`，16 格以内轮得勤、越远越少，32 ~ 40 格外不发，帧耗时超了的刻不发；闪亮沙拉、炉灶、煎锅也是这么做的），
  `Client/CompostDust.py` 收到就在 `Shared/Rules/CompostDust.dustSpot` 放一颗 `arris:mycelium`（`rp/particles/arris_mycelium.json`）：原版
  `minecraft:mycelium_dust_particle` 的样子（大小、深灰的颜色、1 ~ 5 秒的寿命、几乎不动），原版的是 `emitter_rate_manual`（和「引擎坑」里火焰 / 烟那几种一样，
  那几种量过 `Create` 出来一颗也不发），改成放一次出一颗；颜色的 alpha 原版写 0、这边写 1（`particles_alpha` 下这一项看不出来，Strata 知识库）。"轮到"的频率两边都是引擎在玩家周围
  随机抽格子、抽法不一样，1/10 这一步一样；2026-12-10 实机（3.10.0.467018，单机，没装前置包）：玩家脚边 5 × 5 一共 25 格，22.2 秒里客户端收到 92 条
  `BlockAnimateRandomTickEvent`，25 格都来过，每格每秒 0.166 条，最远的一条离玩家 9.2 格；JE 在这个距离上按 `ClientLevel.animateTick` 的抽法算下来
  每格每秒约 0.2 颗，同一个量级，`trigger_rate` 0.1 不动。同一次 `Create("arris:mycelium", …)` 返回了编号，放出来的对着天看和原版
  `minecraft:mycelium_dust_particle` 一样是深色小点。测试 `tests/test_compost_dust.py`（概率、位置、四个方块 JSON、粒子文件对原版、客户端处理），
  游戏内自检 `Server/Debug/McdkCompostDustTest`（铺 5 × 5 有机肥）+ `Client/Debug/McdkCompostDustTest`（数事件、截图用的一阵），`tests/test_compost_dust_selftest.py` 离线跑一遍。

## 战利品、刀与喂养（对照 JE）

- 刀杀死生物的额外掉落、玩家（和车万女仆的女仆）杀僵尸 / 灾厄村民掉洋葱：`Server/Tools.py` 在 `EntityDieLoottableServerEvent` 里把物品接在列表后面并置 `dirty`；
  表在 `Shared/Data/MobLoot.py`，概率照 JE 的 `random_chance_with_looting`（基础 + 手持物抢夺等级 × 每级加成），着火读 `CreateAttr.IsEntityOnFire`。
  幼年的动物刀杀不多掉（JE 的 `LivingEntity.shouldDropLoot` 是 `!isBaby()`，`Monster` 一系才照掷：小僵尸还会掉洋葱）。同一张表经 `ext.knifeDrops` 给下游问（能力 `knife_drops`）。
  刀的那几样 JE（`scavenging_*`）只看击杀者（`killer`）的主手，不要求是玩家：女仆、捡了刀的僵尸打死的也多掉，箭、三叉戟算射它的那个；主手用
  `GetEntityItem(CARRIED, 0, True)` 读（玩家、生物都读得到，`GetPlayerItem` 对玩家以外的给 `None`）。
  洋葱（`add_onion_to_*`）JE 写着 `killed_by_player`：玩家打死的，或者驯服的动物打死的（`LivingEntity.hurt` 把它的主人记成 `lastHurtByPlayer`；原版只有狼，
  Forge 1.20.1 改成所有 `TamableAnimal`，车万女仆的 `EntityMaid` 就是）。这边给玩家和 `ysm_maid:maid`（`Tools.ONION_KILLERS`），别的非玩家没有（JE 里驯服的狼也算，这边没做）。
  1.0.7 及以前刀的那几样也只给玩家，自己替非玩家补过的下游（下界乐事的盗猎）看能力 `knife_drops_any_killer` 决定还补不补（EXTENSION-API.md §6.8）。
- 玩家挖掉一块以后地上有什么（`Helpers/MinedDrops`，规则 `Shared/Rules/MinedDrops`）。引擎的两件事（2026-12-19 第十九、二十轮实机）：精准采集掉方块自己一个、带着它的 aux，
  **不查战利品表**，写空表拦不住；**脚本**造的掉落物当场并进身边半格以内同样的那一叠（同名、同 aux、数据一样、加起来不超过一叠），返回的是那一叠的 ID，
  引擎挖方块掉的当场不并（地上先躺着同样的 3 个，挖 60 次都是两堆分开）。`DestroyBlockEvent` 的 `dropEntityIds` 里还有邻格跟着碎掉的，也可能有脚本刚并进去的、
  地上原有的一叠，不能整单删。`ReplaceDrops(args, wanted, what, given)` 把引擎替这一格掉的（`given`，不写就是精准采集掉的方块自己）换成该掉的：一样的留下，多的从那一叠里
  拿走正好那么多个（基岩版改不了掉落物的数量：整叠拿掉，剩下的连数据放回原处），差的补上；该补的造不出来、地上找不到引擎掉的都照旧，不让东西凭空没了。引擎掉的
  并进了哪一叠、没并都算得对。刀拆南瓜（`KnifeSlicing.OnBrokePumpkin`）、刀收稻穗（`Straw.OnDestroyRipePanicle`）也经它，不再把 `dropEntityIds` 删光。
- 战利品表是空的、东西由脚本在 `BlockRemoveServerEvent` 里掉的方块（厨锅、煎锅）：精准采集时引擎在脚本后面再掉一份，一口锅挖出两口，煎锅挖出一件煎锅加一个方块物品
  （2026-12-19 实机）。`Helpers/ScriptDrops` 管这件事，**新写这样的方块三处都要调**：`ServerPlayerTryDestroyBlockEvent` 里 `aim` 记下是不是拿着精准采集（最后一下把工具挖坏了的话，
  `DestroyBlockEvent` 时手上已经空了），脚本掉出来时 `made` 记下那一份的 ID，`DestroyBlockEvent` 里 `settle` 把引擎那一份拿走；带着菜的、改过名的同名物品
  （锅里放着的一口锅）不是它。脚本那一份没造出来就留着引擎的。`ServerPlayerTryDestroyBlockEvent` 的 `spawnResources` 没有用：置成 False 时精准采集掉不掉、
  容器里的东西还掉不掉没量过。爆炸、活塞、水冲、命令拆的不来 `DestroyBlockEvent`，没有第二份。`tests/test_mined_drops.py` 在假引擎上（掉落物一律当场合堆，
  引擎掉的也并，比实机难：`tests/dropkit.py`）四个朝向、空手 / 镐 / 精准采集各挖一遍。游戏内自检 `Server/Debug/McdkMinedTest.mcdk_test_mined()` 一次调用挖 104 次：厨锅（空的、带着菜、改过名、
  格子里有东西）、煎锅（新的、附魔磨损改过名的、煎着东西的）、派、每个年龄的蘑菇菌落，地上先躺着南瓜 / 稻穗时拿刀拆；同一个测试文件先离线把它跑一遍。
  搭场景、换工具、挖、数、还原在 `Server/Debug/MinedScene`，再有"挖掉以后掉什么"的方块往 `McdkMinedTest` 的用例里加。
- 精准采集挖爬绳番茄藤（`Crops.OnVineMined`）：藤没了绳子会放回原地（JE `HangingTomatoBlock`，`OnVineRemoved`），引擎再掉一节藤自己的话，放下再挖，绳子能一直刷。
  换成战利品表该掉的（`TomatoVine.drops`，和 `mature_tomato_vines.json` 一样；没熟的什么都不掉）。自检 `McdkMinedTest.mcdk_test_mined_vine()` / `_collect()`。
- 精准采集挖蘑菇菌落（`MushroomColony.OnMushroomColonyMined`）：几龄的都掉菌落自己，而菌落物品放下就是满龄（JE `MushroomColonyItem`），一个蘑菇种下、挖起来、再放下就是
  五个。换成战利品表该掉的（`ColonyRules.drops`：照年龄掉蘑菇，剪刀剪满龄的照样掉菌落），几龄从事件的 `auxData` 经 `GetBlockStatesFromAuxValue` 换算。
- 别的方块拿精准采集挖，照自己的战利品表掉（`Server/MinedBlocks`）：JE 农夫乐事的方块战利品表没有一张看精准采集，引擎却掉方块自己，没熟的作物、吃剩的大菜、
  湿的沃土耕地、野生作物都能挖成物品（2026-12-19 实机扫出 112 个）。`Shared/Data/MinedDrops` 是方块 -> 战利品表的表，**改了方块的 `minecraft:loot` 或
  `bp/loot_tables` 就重跑 `tools/gen_mined_drops.py`**。骰子让引擎掷：`CreateLoot(玩家).GetLootItems`（拿 `levelId` 建的总是回空），掷的时候手里当作没有工具，
  所以剪刀剪的沙地灌木、野生作物另外放过，还是它自己。熟的稻穗在 `Straw.OnDestroyRipePanicle`（刀收的是稻米）；时运、稻草是另外往上加的，不会换两遍。
  本来就掉自己的：有自定义方块态的（橱柜、两种捆、榻榻米）也在表里，把带着状态的 aux 归 0，不然和合成的叠不到一起；只有朝向的（炉灶、砧板、篮子、米袋……）
  不换，捡起来和合成的叠得到一起（对照表 L-002；没动过的大菜本来就一叠一个）。`tests/test_mined_blocks.py` 把本包每一种方块各挖一遍；游戏内自检
  `Server/Debug/McdkMinedBlocksTest.mcdk_test_mined_blocks()` 一次调用挖 195 次，该掉什么在同一个工具生成的 `Server/Debug/MinedCases`。
- 刀切：手里拿刀右键派在 `FoodBlocks.py`；蛋糕与"用刀拆方块"在 `KnifeSlicing.py`。原版蛋糕要 `AddBlockItemListenForUseEvent` 登记才有
  `ServerBlockUseEvent`；`DestroyBlockEvent` 读不到派的口数和蛋糕的状态，所以先在 `ServerPlayerTryDestroyBlockEvent`（方块还在）记一张切片单，
  方块真的没了才兑现（`Shared/Rules/Slicing.SliceTickets`，认玩家、会过期）。派的战利品表照 JE 是空的；精准采集时引擎照样掉方块自己、不记得吃过几口（吃剩一口的
  挖回一整个），`OnBrokeSliceable` 经 `MinedDrops` 拿走。
- 刀切下的那一片怎么出来（对照表 B-250、B-238；`Shared/Rules/Slicing.cakeSliceDrop / pieSliceDrop`，数在 `Shared/Data/Slicing`，经 `Helpers/Drops.PopItem` 带初速生成）：
  蛋糕照 `KnifeItem.onCakeInteraction`——`(x + 已吃口数 × 0.1, y + 0.2, z + 0.5)`、初速 `(-0.05, 0, 0)`，从切口那边往西飞（JE 的蛋糕从西边吃起）；
  插蜡烛的蛋糕写的是 `pos.getX()`，当已吃 0 口；派照 `PieBlock.cutSlice`——方块中心往上 0.3、初速朝玩家那边 0.15（玩家面朝方向的反方向，
  `Placement.facingOfYaw` 读服务端的 `GetRot`）、向上 0.05。2026-12-09 之前两样都在方块里、没有初速。2026-12-09 实机（`Server/Debug/McdkSliceTest`）：
  基岩版的蛋糕也从西边吃起（吃了 3 口的选取框 minX 0.4375），四片的 x、z、初速都和 JE 的一样；`GetPos` 读掉落物实体的中心，比生成的位置（脚下）高 0.125。
- 潜行拿刀右键蛋糕（对照表 B-251）：JE 的 `onCakeInteraction` 挂在 `RightClickBlock` 事件上，在"潜行拿着东西不调方块的 use"之前，潜行照样切；
  这边潜行拿着东西时引擎不发方块使用，`KnifeSlicing.OnSneakKnifeOnCake`（`ServerItemUseOnEvent` 优先级 60，只认蛋糕和插蜡烛的蛋糕）在物品使用里切、置 `ret`；
  不潜行时照旧在方块使用里切，物品使用这里不管。潜行时这个事件对原版蛋糕照样来（2026-12-09 实机，`McdkSliceTest` 的潜行两步：拿铁刀投递 Shift + 右键，
  `bite_counter` 1、掉 1 片）。
  `tests/test_knife_slicing.py`、`tests/test_food_blocks.py`、`tests/test_slicing_rules.py` 守着。
- 南瓜派（JE 1.3 的 PieBlock + PlacePumpkinPieMixin）：方块 `arris:pumpkin_pie` 和另三个派走同一套（`Food.pieList` 吃一口、`Slicing.pieSliceItems` 刀切 / 刀拆），
  但它的物品是**原版的** `minecraft:pumpkin_pie`，没有自己的 `*_item`：`Food.itemChangeBlockDict` 里挂着它，`ItemToBlock.py` 对方块使用时放成方块，
  并置 `ret` 取消物品使用（JE 的 `BlockItem.useOn` 放得下放不下都不落到"吃"，所以对着方块的南瓜派吃不到，对着空气才吃）；
  JE 配置 `enablePumpkinPieSneakToPlace`（缺省关）是 `Food.PUMPKIN_PIE_SNEAK_TO_PLACE`，改成 `True` 就要潜行才放、不潜行照常吃。
  合成配方的成品、砧板配方的原料也是原版名（`tools/gen_dishes.py` 的 `DISH_RESULTS` 里写 `minecraft:pumpkin_pie`）。派方块吃一口照 JE 要饥饿值没满或创造模式
  （`Rules.Eating.canEat`），拿刀切不受限。
- 喂食（马饲料、狗粮）：`Livestock.OnFeedTamedAnimal` 接 `PlayerDoInteractServerEvent`（参数 `playerId`、`interactEntityId`、`itemDict` = 点之前手里的东西；
  手里是什么照服务端当场读的）：生物的 `minecraft:interact` 里有一条对上了、玩家**真点了**才来。那一条是 `Server/AnimalFood.py` 运行时并进去的
  "玩家 + 手里是狗粮 / 马饲料"（`Shared/Data/Mobs.FEED_INTERACTIONS`，规则 `Shared/Rules/FeedInteract.py`；`use_item` 为假、引擎不扣东西，扣一份 / 还碗 /
  创造模式不扣由脚本照 JE 做；按钮字是原版的 `action.interact.feed` "喂养"）；马、驴、骡、骷髅马、僵尸马、羊驼、狼，驯服没驯服都并：
  没驯服的点了这里什么都不做（和 JE 不一样，见「和 JE 的出入」的 C-041 一条），但这一下被这条交互接走，玩家不会开始吃狗粮。
  2026-12-10 实机（3.10 单机，没装前置包，键鼠；主会话的探针）量到的：
  - **2026-12-10 以前的毛病**：喂食接的是 `PlayerInteractServerEvent`，靠马、狼身上的 `minecraft:bribeable` 记号让引擎把饲料当成"能对它用"。
    这个事件在准星对上实体的那一刻就来、不用点（官方文档也是这么写的："玩家可以与实体交互时：鼠标模式下准心对着实体时触发，触屏模式下出现交互按钮时触发"），
    真点时也来、参数一样，服务端分不出来：生存模式手里 16 个马饲料，脚本把视角转过去对准驯服的马、不点，0.05 秒后来一次、16 -> 15；转开再对准又少一个。
    去掉处理函数看引擎自己：对准只来这个事件、不扣；点一下引擎按 bribeable 的"贿赂"自己扣一个，`PlayerFeedEntityServerEvent` 不来。
  - 给实体 `AddActorComponent("minecraft:interact", …)`（值要是 JSON 串：传字典不报错，之后 `GetComponents()` 会抛 `TypeError`）以后，真点才来
    `PlayerDoInteractServerEvent`、对准不来，每点一下正好一次（连点两下两次）；`on_interact` 里写不写 `event` 一样；`use_item` 为真引擎自己扣一个、
    为假不扣、事件照来；带不带 bribeable 都来。`AddActorComponent` 是整个换掉这个组件：驯服的马（`action.interact.equiphorsearmor` 那一组）、
    驯服的狼（`action.interact.equipwolfarmor`）原版就有它，要把本包那一条并进现有的 `interactions` 列表（排最前、原来的照留，读回条数对）；没驯服的狼读回没有它。
  - 在 `PlayerInteractServerEvent` 里置 `cancel` 会把真交互挡掉（之后来的是 `ServerItemTryUseEvent` + `ItemUseAfterServerEvent`，当成对着空气用东西），
    所以那个事件这边不再接（`Server/ModServer` 的事件表里也去掉了）。
  - 没驯服的成年狼、没有我们那一条、手里狗粮：点一下来的是 `ServerItemTryUseEvent` + `ItemUseAfterServerEvent` + `ItemReleaseUsingServerEvent`，玩家开始吃狗粮；
    加了那一条（不带"驯服"的过滤）：点一下来 `PlayerDoInteractServerEvent`，玩家不吃。
  - 脚本生成的马有两成是幼年的（`spawn_wild_baby`）；`SetBlockControlAi(False, False)` + `SetEntityTamed` + `TriggerCustomEvent("minecraft:on_tame")` 以后成年马 `IsTamed()` 为真。
  并在哪（`FeedInteract.send`）：照定义栈折出 `minecraft:interact` 现在由谁提供——定义里的顶层 / 某个组件组：那一处在定义里写的条目原样留着（不拿 `GetComponents`
  读回的规整写法打回去），本包那一条排最前；栈上的 `+##netease::minecraft:interact`（我们或别的模组打的）：读回的就是打下去的写法，本包那一条在了就不发，
  不然把旧版的换掉、别的照留；谁都不提供（野马、野狼、骷髅马）：只有本包那一条。按栈认出处：出处是定义里的一处时用定义原样写的条目、不把引擎读回的规整写法
  打回去，只有出处是打过的那一份时读回的才是打下去的写法。2026-12-10 主会话实机（狼、马）量到的栈和这个折法对得上：加一个带 `interact` 的组件组
  （驯服时的 `minecraft:wolf_armorable`、`minecraft:horse_tamed`），栈上的 `+##netease::minecraft:interact` 随之没了、读回的就是那一组写的条目
  （驯服以后 0.137 秒读到的，更早的那一拍没量）；我们打上去以后，只带这一个组件的组（狼的 `+minecraft:wolf_armorable`）不在 `GetEntityDefinitions()`
  的列表里了，带很多组件的组（马的 `+minecraft:horse_tamed`）照旧列着，两种都是"出处是打过的那一份、本包那一条在了"，再 apply 一次什么都不发。
  什么时候并和"原版动物认农夫乐事的东西"
  是同一套调度（出现以后、换带 `interact` 的组件组的事件以后，都晚两拍；事件从定义里读：马 `minecraft:on_tame`，驴 / 骡 / 羊驼还有 `minecraft:on_chest`，
  狼是驯服以后环境感应器触发的 `minecraft:become_armorable`）。旧存档、上一局留下的实体身上要是还挂着本包原来的 bribeable 记号（`AddActorComponent` 加的组件随实体存盘：
  2026-12-10 主会话实机，区块卸载再加载以后狼、马身上的 `interact` 条数、顺序、定义栈都没变，整局重启没量），顺手 `RemoveActorComponent` 掉
  （`FeedInteract.stale`：只认读回的 `bribe_items` 里有狗粮 / 马饲料的——2026-12-10 实机读回 `{u'bribe_items': [u'arris:horse_feed'], u'bribe_cooldown': 0}`，
  去掉以后栈上多一项 `-##netease::minecraft:bribeable`；别的模组给这些生物加的 bribeable（`bribe_items` 是别的东西）、读回看不懂的不动——
  原来不分是谁的，`bribe_items` 是苹果的那种也被去掉了，同一天实机；只在读回里有它时去：Strata 引擎研究 ENTITY_ENGINE §8.2 说每去一次往栈上压一项）。
  驴（2026-12-10 主会话实机，干净重启的一局）：野驴只有本包这一条；驯服以后栈上 `-donkey_wild`、`+donkey_tamed`、`+donkey_unchested`，读回鞍 / 卸鞍 / 装箱子三条；
  并过以后本包那条在最前、`+donkey_unchested` 不在列表里了；装箱子（`on_chest`）以后栈上 `+donkey_chested`（没有 `-donkey_unchested` 那一项，打过的那一项也没了），
  读回鞍 / 卸鞍两条；再并过以后本包那条 + 那两条，再 apply 一次不变——被盖住、不在列表里的组之后被事件换掉，引擎和这边的折法照样一致。
  `minecraft:interact` 排在原版的喂食 / 驯服 / 骑乘前面（Strata 引擎研究 interact.md §4），所以拿着饲料点驯服的马不会骑上去；
  同一篇说交互成功以后引擎把这只设成不会消失（`setPersistent`），拿饲料点过的野狼、野马也就不会自然消失了（没量）。只量了键鼠：触屏的交互按钮、手柄没量。
  游戏内自检 `Server/Debug/McdkFeedTest`（对准不喂、真点一下喂一次、没驯服的狼不喂也不吃，可选一步点马铠 / 狼铠看原版那几条还管用）；
  离线 `tests/test_livestock.py`、`tests/test_feed_interact.py`、`tests/test_feed_selftest.py`。
  2026-12-10 主会话实机（`McdkFeedTest` 三组，3.10 单机，没装前置包，键鼠投递）：对准 3 秒不点手里还是 16；真点一下 15、喂 1 次、一撮 5 颗星；
  没驯服的狼不喂、玩家没开始吃；驯服的马 5 条（本包 1 + 原版 4）、驯服的狼 4 条（本包 1 + 装 / 卸 / 修狼铠 3），本包那条都在第 0 个；
  手里换成马铠 / 狼铠再点，`PlayerDoInteractServerEvent` 照来、没喂——原版那几条并过以后还管用。`PlayerInteractServerEvent` 照旧在准星对上时来，没人接它。
  喂成功时在它身上冒 5 颗 FD 的星星（对照表 C-039 / C-257，JE `DogFoodItem` / `HorseFeedItem` 的 `addParticle(STAR, …)` + `StarParticle`）：
  位置照 JE 由服务端算（`Shared/Rules/UseBursts.starPositions`：x、z 在生物位置 ± 碰撞箱的整个宽、y 从脚下往上 碰撞箱高 × 随机 再 + 0.5 + Factory 的 0.3），
  经 `Helpers/Fx.ToAllPlayerBurst` 广播，客户端 `Client/UseBursts.PlayUseBurst` 每处放一颗 `arris:star`（`rp/particles/arris_star.json`，贴图取 JE 的 `star.png`：
  往上 0.1 格每刻、每刻乘 0.86——连续写法初速 2.155、阻力 3.016，每一刻末的位置和 JE 对上；活 16 刻、半边长 0.15 ~ 0.3、头半刻里从 0 长到满、跟着光照）。
  和 JE 不一样的地方：JE 的这个事件两端都跑、服务端的 `addParticle` 什么都不做，只有喂的那个人自己的客户端冒星星；这边广播给附近的人，大家都看得见。
  JE 粒子初速里的高斯随机乘了 0.01，一生横向走不到 0.02 格，没做。2026-12-10 实机（主会话投递真右键喂驯服的狼、马，截图）：`PlayUseBurst` 发了，身上冒出 JE 的黄色四角星。
  星星也由 `Server/Debug/McdkFeedTest` 记（要人投递一下右键：`PlayerUseItemToEntity` 对狼、马都返回 False、也不来 `PlayerInteractServerEvent`，2026-12-10 实机）。
  脚本驯服要触发原版的 `minecraft:on_tame`：`SetEntityTamed` 对马返回 False，
  对狼返回 True、主人也对，但 `IsTamed()` 还是 False（定义栈里还是 `+minecraft:wolf_wild`），`Livestock` 就当它没驯服（同一天实机）。
- 原版堆肥桶收本包的东西（JE `CommonSetup.registerCompostables` + 原版 `ComposterBlock`；`Server/Storage.py`，规则 `Shared/Rules/Composter.py`，表 `Shared/Data/Farming.ComposterItemDict`）：
  右键由脚本做（概率、层数、7 层不收、声音照 JE）。每收一件冒 JE `handleFill` 的 10 颗堆肥粒子（对照表 C-121，原来放的是骨粉的 `crop_growth_emitter`）：
  位置照 JE 由服务端算（`UseBursts.composterPositions`：x、z 从方块边往里 0.13125、宽 0.7375，y 从收完以后那一层的堆肥面往上 1/32 到桶口），
  客户端每处一颗 `arris:composter_fill`（`rp/particles/arris_composter_fill.json`）：贴图是原版 `particles.png` 的 (16, 40)，和 JE 的 `glint.png` 逐像素一样
  （JE 的 composter / happy_villager 都用它），看得见 4 ~ 8 刻、半边长 0.05 ~ 0.22、不染色（贴图本身是绿的）、跟着光照；JE 的初速乘了 0.02，一生走不到 0.04 格，没做。
  基岩原版的粒子包里没有堆肥桶的粒子，原版堆肥桶的 `ComposterBlock::addItems`（Strata 反编译）里只看到放声音。演示：`McdkUseBurstsTest.mcdk_test_composter_fill_show`（要人看；
  2026-12-10 完整重启以后实机截图：堆肥面上方是绿色的小亮点）。
  漏斗往里送（对照表 C-122，JE `ComposterBlock.InputContainer`）：引擎的堆肥桶认一件东西的概率，按先后看组件式物品的 `minecraft:compostable`、
  写死的原版表、旧格式物品的 `netease:compostable`（官方文档「自定义基础物品」；Strata 引擎研究 09_items legacy_format.md §5.2、placers.md §4，
  3.9 反编译的 `addItems` 和只查概率的那个函数都是这三处）。所以有物品 JSON 的 26 样都写了 `netease:compostable`（`tests/test_composter.py` 守着）。
  引擎判"成"是 `nextInt(100) <= 写的数`，真实概率比写的数多 1%（Strata 实测：组件式写 1 是 1.9%），所以写 JE 的百分数减 1、100% 写 100
  （`Composter.engineChance`；以前番茄种子的物品 JSON 写过和表里不一样的 50，那时就禁了这个键，现在只许写表里那个数换成的引擎写法，
  `tests/test_farm_data_tables.py` 守着）。漏斗那一支走不走这个概率是推断（代码没读到，也没量），右键照旧由脚本做：方块使用里置了 `cancel`，引擎自己那一份不再收
  ——游戏内自检 `Server/Debug/McdkComposterTest`：`mcdk_test_composter_hopper_*`（卷心菜、小麦种子作对照、野生胡萝卜三个漏斗）、
  `mcdk_test_composter_click`（点 6 下，每下正好扣一个、最多涨一层）。2026-12-10 主会话实机两个都 ok：卷心菜那格漏斗 8 个全送进去、堆肥桶到了 8 层（满、能取），
  小麦种子 8 个全进、1 层，野生胡萝卜（方块物品）8 个一个没进、0 层；右键 6 下每下正好少 1 个、层数涨 `[0, 1, 0, 0, 1, 0]`（`PlayerUseItemToPos` 每下返回 False，
  脚本的处理照跑）。做不到的（见「和 JE 的出入」）：12 样方块物品（沙地灌木、七种野生作物、稻米捆、
  填馅南瓜、两种菌落）没有物品 JSON，写不了这个键；下游往 `ComposterItemDict` 或 `ext.registerCompostable` 登记的也只有右键认；漏斗往原版容器送东西
  没有能接的事件（`HopperTryPullOutServerEvent` 只在接上时来一次、只能开关）。引擎收漏斗送来的东西时冒不冒粒子是引擎的事（JE 这时也放 `levelEvent 1500`）。
- 烂番茄（JE `RottenTomatoItem` / `RottenTomatoEntity`；`bp/entities/rotten_tomato.json`、`Server/Tools.py`、规则 `Shared/Rules/RottenTomato.py`）：
  打中实体是 `hurt(thrown, 0)`：生物照常挨这一下、被击退（`LivingEntity.hurt` 的 `knockback(0.4, …)`，方向背着扔的人），玩家不被击退（`Player.hurt` 对 0 伤害直接返回 false）。
  基岩的投掷物组件 `impact_damage.knockback` 分不了目标（`filter` 只管伤害，Strata 引擎研究 projectile.md §2.1），所以 JSON 照旧开着击退，
  打中玩家的那一下由 `Tools.OnRottenTomatoKnock` 在 `DamageEvent` 里把 `knock` 关掉（对照表 C-086）；伤害 0、不击退、不点火的一下引擎整个不算（COMBAT_ENGINE §2.1）。
  生物被击退的方向和大小是引擎的（基岩的投掷物顺着飞的方向推），没照 JE 的"背着扔的人、0.4"改。游戏内自检 `Server/Debug/McdkRottenTomatoTest.py`（`mcdk_test_tomato_knock_*`；
  2026-12-10 实机：探针读到打中玩家那一下 `knock` 是 False、打中猪那一下是 True，玩家没动，猪被推开 1.78 格）。
  砸中东西冒的碎块照 JE 的 12 颗（`handleEntityEvent(3)` 的 `ItemParticleOption`；JSON 的 `particle_on_hit.num_particles`，原来 6 颗，对照表 C-088）：
  基岩的 `iconcrack` 也是这件物品图标的碎块，往哪儿飞、飞多快是引擎的（JE 是各向 ±0.1、往上再 +0.1），没对。
  发射器射不出烂番茄（对照表 C-090），见「和 JE 的出入」。
- 原版动物认农夫乐事的东西（JE `CommonSetup` / `RabbitsEatCabbageMixin` / 猫的 `TEMPT_INGREDIENT` / 狼吃 isMeat）：猫（两种鱼片）的吸引 / 驯服 / 繁殖 /
  喂小崽 / 治疗（一片回 1 点），鸡（两种种子、稻米）、猪（卷心菜、番茄）、兔子（卷心菜、卷心菜叶）的吸引 / 繁殖 / 喂小崽，鹦鹉（三种种子）的驯服，
  狼（十种肉）的繁殖 / 喂小崽 / 治疗（治疗量照原版狼 = 饱食度 × 2）。2026-11-26 起**不覆盖原版实体文件**，照森罗物语（厨房）的做法运行时加组件
  （`Server/AnimalFood.py`，规则 `Shared/Rules/AnimalFood.py`，数据 `Shared/Data/Mobs.ANIMAL_FOOD`；离线 `tests/test_animal_food.py`，实机 `Server/Debug/McdkAnimalsTest.py`）：
  - 读哪份定义：经 `Server/Helpers/PackJson.read`（引擎内部的 `server_resource`）读 `entities/<短名>.json`（2026-11-26 实机：单机开发版里六种都读到了）；
    几个包都有这个路径时是包栈里优先级最高的那份 [推断：照 `LoadServerFile` 的反编译，没实测两份同路径]；identifier 对不上（别的包在这个路径放了别的实体）时
    退一步列 `entities/`（子目录也进）找。第一次碰到这种动物时读、按类型记着，读不到 / 看不懂这只动物不做，记一次日志不再试。去掉注释和对象 / 数组末尾多余的逗号再解析。
  - 补什么：定义里凡是带这个组件的地方（顶层 `components` 或哪个组件组）都在列表末尾追加本包的条目（已经有的不重复加），别的字段原样；
    组件在哪、哪些事件会加减这些组件组（连 `trigger` 转过去的）都从定义里读，不写死。原版定义里的列表也可能是单个字符串（牛的 `breed_items` 是 `"wheat"`），当一项的列表。
  - 什么时候打：实体出现（`AddEntityServerEvent`，读档、区块加载也来）之后、定义里那些换组事件（`EntityDefinitionsEventServerEvent`：出生、长大、驯服……）之后，
    都晚两拍（0.1 秒，`Server/AnimalFood.DELAY`）——加减组件组下一帧才生效，换组以后组件回到定义里的值（森罗物语实机复现过）。打的时候读 `GetEntityDefinitions` 的定义栈
    （实机：`["+minecraft:cat", "+minecraft:cat_adult", "-minecraft:cat_wild", "+minecraft:cat_tame", "+##netease::minecraft:behavior.tempt", …]`，
    `AddActorComponent` 加的每个组件是栈上一项 `+##netease::组件名`），照引擎的折法（后加的组盖掉同名组件；减组拿掉组里有的组件，连顶层同名的一起）
    只下发实体**现在真有**的组件、用它现在那个出处的值：给成年的加 `ageable` 会让它重新能长大，野猫的 `tempt` 用驯服猫那组的值也不对。定义栈读不懂时只下发顶层的。
    实机（`McdkAnimalsTest`）：成年喂本包的食物进求爱、幼年喂了能用、野猫 / 鹦鹉驯服、驯服的猫 / 狼回血、幼年长大以后 `breedable` 带本包的物品、`ageable` 没了；
    第十一轮改过的自检里猫、狼关了 AI 也驯服得了、回血。
  - 发之前对着现值（`Shared/Rules/AnimalFood.merged`，`GetComponents` 读回）：实机读回时，我们（或别的模组）打过的组件是照发下去的写法（鸡的 tempt：一串名字），
    没人打过的原版组件是引擎规整过的写法（牛的 breedable：`[{'item': 'wheat'}]`）。现值里本包的条目都在了就**不发**（读档、区块加载不再每次重建 AI 目标、清组件状态）；
    要发的，在拼好的列表末尾接上现值里有、我们没有的条目（别的模组加的：`{"item": 名字}` 接成名字，带别的键的原样接，`minecraft:` 前缀不算外来）；现值读不懂照拼好的发。
  - 和别的模组共存：别的包整份覆盖了这只动物（同路径），我们读到的就是它那份，在它上面追加；别的包用别的文件名覆盖同一个 identifier 时，
    我们读到的还是 `entities/<短名>.json`（多半是原版），下发的几个组件会盖掉那个包对这几个组件的改动。同样运行时 `AddActorComponent` 的模组：引擎按组件名替换
    （官方文档："重复添加会覆盖原有的值"），所以我们晚两拍、读回它打的值合并再打——森罗物语厨房在下一帧照定义整份打鸡的 tempt / ageable / breedable，
    排在它后面两家的种子鸡都认（2026-11-26 第十一轮实机：先手工把成年鸡的 tempt 打成只多一个 `minecraft:apple` 的值再 apply，
    读回是原版 6 样 + 本包 3 样 + 苹果，两家都在；和森罗物语一起装着实测还没做）；比我们更晚、又不合并的模组会盖掉我们的。
  - 代价：真下发 `behavior.tempt` 这种 AI 目标组件时，实体的 AI 目标整套重建（Strata 引擎研究 GOAL_ENGINE §7）；重新加上的组件状态清零（ENT-04）。
    `AddActorComponent` 加的组件随实体存着：2026-12-10 主会话实机（狼、马的 `minecraft:interact`，玩家传到 1900 格外 10 秒、那片区域查不到它们了再传回），
    区块卸载再加载以后条数、顺序、定义栈都没变，手动再 apply 一次条数不变（2026-11-26 那次传到 2000 格外 6 秒区块没卸，没量成）；读档时现值里本包的都在、不再发。
    还没量的：整局重启以后的存盘；专用服务器、打包发布以后 `server_resource` 读不读得到定义；触屏下拿着本包的食物对着动物交互按钮出不出（引擎研究说按钮文字是服务端每刻
    用同一段判定算好、经玩家同步数据 #100 发给客户端的，INTERACTION_ENGINE §2.1，3.9 读的代码）。
  马、驴、骡被马饲料吸引、狼的讨食还是 `Shared/Data/Mobs.py` 里写死的 JSON 串、在实体出现时加（`horseComponentsDict` / `wolfComponentsDict` 是联动契约；
  2026-12-10 起两张表里没有 `minecraft:bribeable` 那一项了，那是 2026-11-16 自己加的喂食记号，换成了并进 `minecraft:interact` 的一条，见上面"喂食"）。
  狗粮 / 马饲料的喂食交互走这一套的调度（`Server/AnimalFood` 的 `_feeds`，规则 `Shared/Rules/FeedInteract.py`）。
- 村民、猪灵、蜜蜂（对照表 C-109、C-111 / C-292、C-061 / C-293、C-291，2026-12-09）：同一套（`Shared/Data/Mobs.ANIMAL_FOOD`），条目写成"照着写"的
  `{"like": 原版的一项, "item": 本包的}`：照定义里那一项的写法换个名字，那一处没有它就不加，一项都没加的那一处不下发（`Rules.patched` / `plan`）。
  - 村民（`minecraft:villager_v2`）：JE 把卷心菜、番茄、洋葱、稻米、卷心菜种子、番茄种子、稻穗加进 `Villager.WANTED_ITEMS`（会捡），前四样加进 `FOOD_POINTS`。
    基岩村民捡什么、分什么给别的村民是 `minecraft:shareables`（务农的 `behavior_peasant`、不务农的 `behavior_non_peasant`、农民上班的 `work_schedule_farmer` 三处）：
    吃的照胡萝卜那一项写（想要几个、多出几个分出去，三处的数量不一样），种子、稻穗照小麦种子那一项（只捡不分；不务农的那一处原版就没有种子，也不加——
    JE 所有村民都捡种子，这边照基岩原版对小麦种子的分法）。换日程的事件（上班、回家……）一天好几次，每次照旧晚两拍再看要不要补。
    繁殖要的食物、农民种哪些种子在基岩的引擎里：`behavior.make_love` 没有字段，`behavior.harvest_farm_block` 的字段里没有物品（Strata 引擎研究的 AI 目标总表），
    JE 的 `FOOD_POINTS`（够 12 点才愿意繁殖）和 `minecraft:villager_plantable_seeds` 这边管不到；农民背包里有卷心菜种子时会不会种到耕地上
    （引擎认不认旧格式物品的 `minecraft:seed`）没量过。
    下游模组经新接口 `ext.registerVillagerFood`（能力 `villager_food`，2026-12-16）把自己的作物照胡萝卜那一项接进这一行（`Api/ExtensionApi/Registries`
    整行换成新的元组），`Server/AnimalFood.planOf` 见 `ANIMAL_FOOD` 里那一行换了（`_rows` 记着算补丁时的那一个对象）就重读定义、重算。
  - 猪灵：JE 的 `minecraft:piglin_loved` 加金刀；基岩猪灵的 `shareables` 照金剑那一项写（拿去欣赏、只捡一把、放进背包）。
  - 蜜蜂：JE 把六种野生作物加进 `minecraft:small_flowers`、野生稻加进 `tall_flowers`（方块、物品都加）：蜜蜂会被吸引、能拿来繁殖、喂小蜜蜂、去采蜜。
    基岩蜜蜂的这四样都是名单：顶层的 `behavior.tempt`、成年的 `breedable`、小蜜蜂的 `ageable`、找花那一组（`look_for_food`）的 `behavior.move_to_block`，
    都照虞美人那一项加；找蜂巢那一组（`find_hive`）也是 `move_to_block`，里面没有虞美人，不加、不下发。找花的过滤器是"这一格没含水"：野生稻在水里，
    算不算含水没量过。蜜蜂给作物催熟（`minecraft:grows_crop`）只有次数和概率两个字段，催哪些方块在引擎里（Strata 知识库没读到这段），农夫乐事的作物算不算没量过。
    下游模组经新接口 `ext.registerBeeFlower(方块名, 物品名=None)`（能力 `bee_flowers`，2026-12-16；玉米乐事的野生玉米）把自己的花照虞美人接进这一行：
    方块进 `move_to_block` 的 `target_blocks`，物品进另外三处（`Shared/Data/Mobs.BEE_BLOCK_ROWS` / `BEE_ITEM_ROWS`），重算同村民；
    物品名给 `False` 只进方块那一处（JE 玉米乐事 1.2.11 的野生玉米只在方块标签 `small_flowers` 里，物品不吸引蜜蜂、不能繁殖）。
  - 游戏内自检 `Server/Debug/McdkMobFoodTest.py`：生成农民、图书管理员、猪灵、两只蜜蜂，读回组件里有没有本包的东西；扔几样东西、喂蜜蜂，记下谁捡了什么、喂没喂上
    （捡不捡看 AI，几秒里不一定捡；真去种、真去采要人看）。
- 覆盖原版文件（农民与流浪商人的交易表）：附加包里同路径的文件整份替换原版、不合并，所以是"原版整份拷来，只在列表末尾追加"，
  由 `tools/gen_vanilla_overrides.py` 生成；`tests/test_vanilla_overrides.py` 找得到本机原版行为包时逐字比对，游戏升级后原版变了就失败，重新生成即可。
  整份覆盖的两个风险：玩家的游戏比开发机新时，原版的改动被旧拷贝盖住，要等农夫乐事重新生成、重新出包；别的包也覆盖同一个原版文件时只有一份生效（按包的先后）。
  不覆盖文件给村民加交易的路没找到：网易没有加交易的接口；`AddActorComponent("minecraft:economy_trade_table", …)` 引擎会当场加载那张表
  （Strata 引擎研究 11_entities §8.2），但那是换整张表（还得是我们自己的一整份拷贝）、换职业的组件组时又被盖回去，不比覆盖文件好。
- 时运（`Server/FortuneDrops.py`，规则 `Shared/Rules/FortuneBonus.py`）：基岩的战利品表没有时运，方块被玩家打掉（`DestroyBlockEvent`）时按手上工具的时运等级
  （`enchantData` 编号 18）在方块中心补掉。JE 那 11 张表照搬：熟卷心菜的种子、熟洋葱 binomial（补"等级"次、每次 4/7），熟番茄 / 番茄藤 0..等级 个，
  六种野生作物和沙地灌木 0..2×等级 个；剪刀（原版剪刀或引擎说 itemType 是 shears 的）打野生作物不补，沙地灌木只在真掉了种子时补，创造模式不补。
  沃土上的原版作物照基岩原版作物的时运——2026-11-26 实机量的，不是 JE 的公式：小麦种子、甜菜种子每级多掷 1 次，胡萝卜、土豆每级多掷 2 次，每次 8/15。
- 战利品箱：JE 的 `add_loot_table` 在基岩版没有对应物，同路径文件又是整份替换，所以 `ChestLoot.py` 在 `OnContainerFillLoottableServerEvent` 里追加；
  表名是基岩版原版文件名（`shipwrecksupply` 不是 `shipwreck_supply`）。JE 里菜刀和煎锅的 `set_damage` 没搬（掉出来是满耐久）。
  2026-12-07 用疣猪兽厩那张表在游戏里核过：箱子第一次被打开或被漏斗抽时才生成（`GetContainerItem` 读不触发），事件给的 `loottable` 是
  `loot_tables/chests/bastion_hoglin_stable.json`（`Rules.ChestLoot.tableKey` 抹成键），追加的物品进了箱子，物品字典带的 `enchantData`、`modEnchantData` 都留着。
- 箱子里刀的附魔照 JE（`Shared/Data/ChestLoot.KNIFE_ENCHANTS`，编号对着 ModAPI 的 `EnchantType`）：JE 表里刀的 `enchant_randomly` 没列魔咒，
  就从注册表里 `isDiscoverable`、`canEnchant(这把刀)` 的魔咒里均匀抽一个、等级在 1 到最高之间均匀取；Forge 1.20.1 的 `canEnchant` 走
  `KnifeItem.canApplyAtEnchantingTable`：明确许锋利、亡灵杀手、节肢杀手、击退、火焰附加、抢夺，明确不许时运，别的看魔咒的类别（刀是 `DiggerItem`：
  挖掘、可损坏、可消失；背刺的类别就是刀），JE 是 12 种——上面六种加效率、精准采集、耐久、经验修补、消失诅咒、背刺。我们的池子是其中 10 种：
  **效率、精准采集上不了我们的刀**（引擎限制，见「和 JE 的出入」：刀的附魔槽位是 sword（见「刀」），引擎按槽位验魔咒，剑类物品带不了挖掘类魔咒）。
  背刺是自定义魔咒，写进物品的 `modEnchantData`（`Rules.ChestLoot.enchantFields`），原版的进 `enchantData`。末地城的 `enchant_with_levels`
  （20–39 级、`treasure: true`）是近似，见「和 JE 的出入」：同一个池子（宝藏魔咒也在），一次抽一到三种，抽到一种就把和它互斥的拿掉
  （JE 的 `checkCompatibility`：池里碰得到的只有锋利 / 亡灵杀手 / 节肢杀手三选一，`KNIFE_EXCLUSIVE`；JE 的抢夺 / 精准采集互斥，精准采集不在池里）。
  原来的池子是效率、精准采集、时运、耐久、经验修补、消失诅咒，前三种引擎都上不了刀：抽到就是一把白刀，开出来的刀一半不带魔咒（2026-12-07 实机）。
  测试 `tests/test_chest_loot.py`（池子 = 照 JE 的魔咒表和 `KnifeItem` 的规则推出来的 12 种减去引擎上不了剑类的两种；`.refs` 在场时对着 `KnifeItem.java`、
  `ModEnchantments.java`、JE 的箱子表核）、`tests/test_chest_loot_selftest.py`；游戏内自检 `Server/Debug/McdkChestLootTest.py`（池里每一种各做一把刀发进背包
  再读回来，引擎不让刀带的效率、精准采集、时运各发一把、该发不出来——哪天引擎放开了它会报出来；放箱子、设表、放漏斗走一遍整条路）。
- 离线测试服务端模块：`tests/fakeengine.py` 把 `Server/Helpers/Engine.py` 换成假的，真正的 Helpers 和玩法模块跑在它上面。

待实机验证（写完这一版时没进过游戏）：

1. 驯服的骡 / 羊驼 / 骷髅马 / 僵尸马拿马饲料：回满血、状态效果各 5 分钟、扣一个，骡 / 羊驼的鞍、箱子、地毯并过以后照旧能上；驴拿马饲料点一下的效果、
   点着装鞍 / 箱子；触屏下交互按钮写不写"喂养"。（驯服的马、狼和没驯服的狼 2026-12-10 实机核过；驴并交互前后、装箱子前后的条目和折法也量过，见上面"喂食"。）
2. 用刀右键原版蛋糕：不再吃蛋糕、掉一片蛋糕片，`bite_counter` 读写正常；插蜡烛的蛋糕变成少一片的蛋糕并掉出蜡烛。用刀拆派 / 蛋糕 / 南瓜掉的切片数。
3. 用刀杀着火的猪 / 疣猪兽掉烟熏火腿；抢夺等级是否读得到。
4. 引擎采用了两张交易表（农民收洋葱、流浪商人卖种子）。（六种动物运行时加的组件 2026-11-26 用 `Server/Debug/McdkAnimalsTest.py` 实机核过，
   读现值合并、只带外来物品的 tempt 那一例第十一轮也跑过、两家都在，见上面"原版动物"那一条。战利品箱的 `loottable` 和追加 2026-12-07 核过，见上面"战利品箱"。）
5. 南瓜派：对着方块（含潜行）按住右键拿原版南瓜派，只放下一个、不开始吃（`ServerItemUseOnEvent` 的 `ret` 压不压得住"吃"；压不住要再在
   `ServerItemTryUseEvent` / `ClientItemTryUseEvent` 里拦）；对着空气右键照常吃。放下的方块图集、四口动画、拿刀切 / 拆掉的切片数、饥饿值满时点派没反应、
   创造模式中键拾取给什么（JE 是原版南瓜派，这边多半给 `arris:pumpkin_pie` 方块物品）。

- 背刺魔咒（JE 的 `BackstabbingEnchantment`）：`bp/netease_enchants/` 和 `rp/netease_enchants/` 各放一份 `arris_backstabbing.json`
  （最高 3 级、稀有度 uncommon、`cost` = JE 的 `getMinCost`：15 / 24 / 33），规则在 `Shared/Rules/Backstabbing.py`，`Server/Backstabbing.py` 在 `DamageEvent` 里
  把伤害乘 级 × 0.2 + 1.2：伤害来源是玩家（另认车万女仆的女仆，见「和 JE 的出入」）、主手物品的 `modEnchantData` 里有它、伤害来的位置（近战是攻击者，弹射物是弹射物）在目标视线背后
  （来袭方向归一化后去掉竖直分量，和视线的点积 < -0.5）。JE 的魔咒类别是"刀"；网易的自定义魔咒只能从固定槽位里选，刀的附魔槽位是 sword，
  所以原版的剑在附魔台上也可能出背刺（效果和 JE 一样只看主手物品上有没有它）。实机：`Server/Debug/McdkBackstabTest.py`（背后 5 → 9，正面 5 → 5）。

## 刀：组件式物品、挖掘、磨损（对照 JE）

JE 的刀是 `KnifeItem extends DiggerItem`（材质档 `ModMaterials.FLINT` 和原版 `Tiers`：耐久、速度、攻击加成、附魔能力、修复材料）。2026-12-09 起五把刀
（`arris:flint_knife` / `iron_knife` / `golden_knife` / `diamond_knife` / `netherite_knife`，名字没变）是行为包 `bp/items/` 里的**组件式物品**，
不再是 `netease_items_beh` 的旧格式 `netease:weapon`（对照表 C-048、C-050）。为什么换（主会话 2026-12-09 实机，3.10.0.467018）：

- 旧格式的修复材料由 `level` 定（0 金锭、2 铁锭、3 钻石、4 下界合金锭；官方文档说"大于 3 不能修"是错的），写不出燧石；旧格式里加
  `minecraft:repairable`、`minecraft:digger` 都不起作用；旧格式的刀挖什么都和原版铁剑一样快。
- 组件式物品（`format_version` 1.20.50 起；放进 `netease_items_beh/` 注册不上）的 `minecraft:repairable` 指定燧石管用，`minecraft:digger` 按方块名、
  按 netease_tags 的方块标签（`q.any_tag`）都生效，本包的方块也认；伤害、能带的魔咒和旧格式一样；存档里的旧格式刀换成组件式定义后还在，耐久、魔咒原样。

每个组件照 JE 的什么（`tests/test_knife_items.py` 守着，有 `.refs` 时从 `ModItems.java`、`ModMaterials.java` 重新推）：

- `format_version`：四把是实机量过的 1.20.50；下界合金刀写 1.21.90——它要防火（JE `fireResistant()`），组件式的 `minecraft:fire_resistant` 1.21.90 才有，
  低于它静默丢掉（Strata 知识库 LOADING.md §5.2）。1.21.60 起分组名必须带命名空间、1.20.60 起图标只认 `textures.default`，这一份照这个写；
  1.21.90 这一档 2026-12-09 实机注册上了（最大耐久 2031、堆叠 1）；防火管不管用还没量。
- 耐久 `minecraft:durability.max_durability` = JE 的 uses（131 / 250 / 32 / 1561 / 2031；基岩"损伤 > 最大耐久才坏"，能用 N + 1 次，和原版基岩工具同一约定）；
  `damage_chance` 写 0..100：缺省 100..100 时"耐久"魔咒对组件式物品无效，0..100 是 100 / (级 + 1) %，和 JE 一样（Strata 知识库 durability.md §1.1）。
- 伤害 `minecraft:damage` 2 / 3 / 1 / 4 / 5：加在玩家基础 1 点上，= JE 总伤害（1 + 刀的 0.5 + 材质加成）向上取整（只能写整数，对照表 C-045）。
- 附魔 `minecraft:enchantable`：槽位 sword、附魔能力 = 材质的 enchantmentValue（5 / 14 / 22 / 10 / 15）。组件只能写一个槽位，JE 的刀是 DiggerItem
  （效率、精准采集、耐久都能上），这边是 sword：见「和 JE 的出入」。
- 修复 `minecraft:repairable`：材料照 JE 的材质档（燧石、铁锭、金锭、钻石、下界合金锭），一个修 `query.max_durability * 0.25`（JE `AnvilMenu` 的
  `getMaxDamage() / 4`；这里的 `query` 是被修的刀，探针实测 4 个燧石用掉 3 个、修满）；两把同种刀合并修 `context.other->query.remaining_durability +
  0.12 * context.other->query.max_durability`（`context.other` 是另一把，JE 的剩余相加再加最大耐久的 12%）。
  **同件合并实际不照这条算**（2026-12-17 第三轮实机，核对员量的）：网易的组件式物品在铁砧上同件合并，右边那件的剩余耐久按 1.7 倍算；
  原版物品（钻石剑这些）照 JE 的「左 + 右 + 0.12 × 上限」。主包的五把刀都是组件式，所以两把刀合并修出来的和 JE、和刀 JSON 里写的表达式都对不上（引擎算的，脚本管不到）。
  用专属材料（燧石、铁锭、金锭、钻石、下界合金锭）修照常：一个修上限的 25%。
- 挖掘 `minecraft:digger`：方块标签 `farmersdelight:mineable/knife`（JE 同名标签展开，`Shared/Data/Tags.py`，TAGS.md）按材质速度（4 / 6 / 12 / 8 / 9，
  JE `DiggerItem.getDestroySpeed`）；竹子、竹笋速度 30（JE 的 `SWORD_DIG`：`BambooStalkBlock` / `BambooSaplingBlock.getDestroyProgress` 给 1.0，一下断；
  基岩两种的硬度都是 1，每刻进度 = 速度 / 硬度 / 30）。别的方块是空手的速度：JE 的刀不是剑，没有剑对树叶、藤蔓、可可、南瓜、西瓜的 1.5 倍
  （旧格式的刀有，那是剑的；南瓜、西瓜在刀的标签里，按材质速度更快）；蜘蛛网也在标签里，按材质速度（不是剑的 15）。刀带不了效率，不写 `use_efficiency`。
- 拿在手里像工具（`hand_equipped`）、一格一把、创造模式拿着拆不了方块（`can_destroy_in_creative` false，JE `KnifeItem.canAttackBlock`，对照表 C-054）。
- 图标 `minecraft:icon` 是资源包物品图集里的同名键（`rp/textures/item_texture.json`）；资源包 `netease_items_res/` 里旧格式的那份删了。
- 名字 `minecraft:display_name` 写 `{"value": "item.<identifier>.name"}`，指回旧格式一直用的语言键（`rp/texts/zh_CN.lang`）。组件式物品缺省的名字键是
  `item.<identifier>`（不带 `.name`），语言文件里没有：2026-12-09 实机，没写这个组件时 `GetItemBasicInfo` 的 `itemName` 两端都读出 `item.arris:diamond_knife`，
  铁砧的名字栏、悬浮提示显示的也是它；写上以后读出"钻石刀"（探针）。`en_US.lang` 只有界面用字，物品名都没翻，和旧格式时一样。
  `tests/test_knife_items.py` 守着 `bp/items` 里每件物品都写了、键在 `zh_CN.lang` 里。
- 创造栏：写的是原版装备页 + 刀的分组 `minecraft:itemGroup.name.farmer_knife`（"小刀"），不在"农夫乐事"那一页了——组件式物品进不了网易的自定义页签。
  2026-12-09 主会话实机（3.10.0.467018，探针包）：`menu_category.category` 写自定义页名（`arris_farmers_delight`、`itemCategory.name.arris_farmers_delight`）、
  `description.category` 写自定义页名（带不带 `register_to_create_menu`、带不带 `menu_category`），物品都注册得上，`GetItemBasicInfo` 的 `itemCategory`
  都读出 `items`（引擎不认，退回缺省页）；写 `equipment` 的读出 `equipment`（五把刀就是）；旧格式写 `category: arris_farmers_delight` 的读出 `custom`。
  官方文档《自定义物品分页》也只说页签认自定义物品 JSON 里 `category` 的值。`bp/netease_group` 里刀那一组原样留着：Strata 知识库（3.9 的反汇编）说它
  只改物品进哪个组、改不了分类，挪不回农夫乐事页；它对组件式物品起不起作用、组名该不该带 `minecraft:` 前缀（那里登记的是不带前缀的
  `itemGroup.name.farmer_knife`），知识库没有确定的说法。装备页里这个组显示成什么、是不是折成"小刀"一组、图标对不对，没核，要人看。

磨损（JE：打一下、挖掉硬度不是 0 的方块各 1 点，创造模式不掉，"耐久"魔咒按 1 / (级 + 1) 才掉；对照表 C-052、C-053）：

- 打一下：组件式的刀引擎扣 2 点（实机；知识库 durability.md §1.3：自定义物品被玩家拿着打实体扣 2，耐久魔咒按 `damage_chance` 一次判这 2 点），
  `ItemDurabilityChangedServerEvent` 里退回 1 点（`Server/Tools.OnKnifeDurability`，和煎锅同一条规则）。旧格式的刀（下游登记的）打一下本来就是 1 点。
- 挖方块：组件式的刀引擎一点不扣，`Server/Tools.OnKnifeMinesBlock` 在 `DestroyBlockEvent` 里扣：只认农夫乐事自己的五把（`Shared/Rules/KnifeWear.OWN_KNIVES`），
  硬度看 `GetBlockBasicInfo(方块名)["destroyTime"]`（方块已经没了，按事件给的名字问），不是 0 才扣；创造模式、耐久魔咒免掉的不扣（`KnifeWear.hurt`，随机数由调用方给）；
  剩余耐久降到 0 以下才碎（引擎自己扣的那一下也是这个约定），碎了在玩家那里响 `random.break`。下游的旧格式刀挖一块引擎扣 2 点，同一条 `OnKnifeDurability` 退成 1。
- 脚本扣的那一点都走 `Server/Helpers/Player.SetCarriedDurability`：经典砧板切一件、菌落收割、锄沃土、打火石点炉灶、铲子灭火（碎了在方块那里响），刀挖方块、雕南瓜
  （`Tools.WearHeldKnife`，碎了在玩家那里响）。JE 这几处都是 `hurtAndBreak(1)`，所以一律照 `KnifeWear.hurt`：创造模式、不会坏的不扣，耐久魔咒按概率免掉
  （每扣一点只掷一次），剩余耐久降到 0 以下才碎。"会不会坏"按最大耐久认、不按物品类型（组件式的刀类型是 `""`）。
- 砧板站点一刀切一批也是这个约定（`CuttingStation.wearFor`、`BoardTools.worn`）：剩 0 的刀还能切一件，切完碎，一刀切一批和经典玩法一件一件切结果一样（测试拿同样的骰子对过）；
  2026-12-20 以前站点里剩 0 就碎，别处用到剩 0 的刀拿进站点一件也切不了。客户端不预演耐久：够不够切、碎没碎只有服务端判，客户端照背包和手上的东西画。
  剩 0 的刀写回背包还是剩 0：引擎读物品字典时 `durability` 写了 0（或更小）就是损耗到顶，盖过 `userData` 里的 `Damage`；没写这个键、或写的不小于最大耐久，才照 `Damage`
  （2026-12-20 读 3.9.0.401155 和 3.10.0.467018 的 DLL：`NeteaseItemHelper::addItemStackByPyDict`、`addItemStackByObjectDict` 都是这样；没有在游戏里另外量）。

代码里认刀的地方都不看物品类型：`Knives.isKnife`（knifeList、`arris:knife`、`common:knife`，五把刀在 knifeList 里）；`GetItemBasicInfo` 对组件式的刀给
`itemType` 空串、`itemTierLevel` −1、`weaponDamage` 0、`enchant_slot_type` 仍是 16。砧板上插着的刀怎么画按物品类型挑转角（`BoardScene.carvedRoll`），
`sword` 和空串都落在"别的"那一档（180 度），画法不变；能不能插进板（`BoardStation.canStick`）看 isKnife。下游的刀是旧格式的剑，两种都认。

拿刀雕南瓜（`Server/PumpkinCarving.py`，规则 `Shared/Rules/PumpkinCarve.py`；对照表 C-056）：JE 的刀带 `SHEARS_CARVE`，原版 `PumpkinBlock.use` 对它和对剪刀一样——
点侧面朝那一面、点顶面 / 底面朝着玩家（`player.getDirection().getOpposite()`），换成雕刻南瓜，响 `pumpkin.carve`（1.0 / 1.0，方块中心），从脸那面弹出 4 颗南瓜种子
（离中心 0.65、离底 0.1，初速 0.05 × 朝向 + 0..0.02、往上 0.05），刀磨 1 点（`Tools.WearHeldKnife`，同挖方块那一点）。潜行拿着东西右键 JE 不调方块的 use，不雕。
基岩的雕刻南瓜朝向是方块状态 `minecraft:cardinal_direction`（south / west / north / east，Strata 知识库的原版方块表）：先放雕刻南瓜、再 `SetBlockStates` 写朝向；
值是脸朝的方向、玩家朝向从偏航角算（偏航 0 朝南、90 朝西），2026-12-09 实机自检读回来五个面都对。在 `ServerItemUseOnEvent` 里做（优先级 60），刀本身对方块没有用法，`ret` 取消。
是不是刀照 `IsKnife`（下游的刀也雕）。

2026-12-09 主会话实机（3.10.0.467018；`Server/Debug/McdkKnifeTest.py` 的 `mcdk_test_knife_info` / `mcdk_test_knife_wear` / `mcdk_test_knife_carve` 都过）：
五把刀都注册上了，物品标签 `arris:knife` / `common:knife` 在，`GetBlockTags` 认带 `/` 的 `farmersdelight:mineable/knife`；挖掘时间 = 空手时间 ÷ 材质速度
（燧石刀：羊毛 0.3 秒、蛋糕 0.19、蜘蛛网 1.5，竹子 0.05，树叶 0.3 同空手）；锋利 / 抢夺 / 耐久 / 背刺发得出来，效率 / 精准采集 / 时运发不出来；
生存模式下燧石刀、下界合金刀打猪一下各掉 1 点（伤害 3、6），挖羊毛 1 点、虞美人 0 点、蜘蛛网 1 点并掉一根线（`DestroyBlockEvent` 和 `PlayerDestoryBlock` 是同步的）；
雕南瓜五个面朝向都对、各 4 颗种子、刀磨 1 点，`PlayerUseItemToPos` 会发 `ServerItemUseOnEvent`。铁砧：燧石刀 + 燧石、铁刀 + 铁锭、金刀 + 金锭、
下界合金刀 + 下界合金锭修得好，配错的材料（燧石刀 + 金锭、钻石刀 + 下界合金锭、下界合金刀 + 钻石……）修不了；钻石刀 + 钻石出了修复结果，取下来没核。
存档里旧格式的燧石刀（耐久值 100，锋利 II、耐久 III、背刺 II）换成组件式定义后原样还在。
还没量的：名字（`mcdk_test_knife_info` 的 itemName 和客户端的 `Client/Debug/McdkKnifeTest.mcdk_test_knife_names`）、防火（扔进岩浆不烧掉）、
锻造台把钻石刀升成下界合金刀（魔咒、磨损跟着走）、附魔台出什么、打一下时耐久魔咒的效果、创造栏的样子和图标、真人右键雕南瓜的手感。
自检 wear / carve 量完把动过的格子换回原来的方块、删掉这次新掉的掉落物（开始前就在的不动）、手里的东西 / 游戏模式 / 朝向放回原样，
`tests/test_knife_selftest.py` 在假引擎里把这两项整条跑一遍。

## 闪亮沙拉（JE 1.3 盛宴，对照 JE）

- 方块 `arris:gleaming_salad_block_stage0..3` + `_leftover`（`bp/netease_blocks/gleaming_salad_block/`）= JE `GleamingSaladBlock` 的 servings 4..1 与 0。
  盛菜走 `platePackagedFoodDict` 的通用流程（拿碗右键盛一碗 `arris:gleaming_salad`，4 份盛完留空盘，空盘再点一下收走），战利品整份掉自己、其余掉一个碗，
  整份方块物品堆叠 1（`minecraft:max_stack_size`）、被活塞推时破坏（`netease:redstone_property: break_on_push` = `PushReaction.DESTROY`，官方只认这一个值）。
  硬度 / 抗爆 0.5（抗爆在 JSON 里写 2.5：JE × 5，见「引擎坑」）、声音木头；发光 = 份数 × 3；轮廓和碰撞是 JE 写死的两个盒子（`Block.box(3,0,3,13,2,13)` 与 `(2,2,2,14,6,14)`，不随份数变）。
- 配方是 JE 的 9 格无序配方（发光浆果 ×2、蜂蜜瓶、番茄、金胡萝卜、甜菜根、卷心菜 ×2、碗），蜂蜜瓶的玻璃瓶由 `Server/CraftReturns.py` 按生成的表补还（见“合成与合成剩余物”）；
  前置包在场时和别的盛宴一样改在砧板上摆（`tools/gen_dishes.py` 的 `DISH_RESULTS`，碗打底、9 层）。
- 模型：JE 的 `models/block/gleaming_salad_block_stage0..3 / leftovers.json` 用 `tools/je_model_to_netease.py` 转成网易方块模型
  （`py -3 tools/je_model_to_netease.py --je <JE 模型> --id arris:xxx [--icon arris:xxx_icon] --map JE贴图名=terrain_texture短名 … --out <输出>`）；
  会发光的 stage0..3 由 `py -3 tools/gen_salad_shades.py` 写：转过来以后再把明暗乘进贴图（发光的方块引擎不按面变暗，见「引擎坑」）。换算依据是 Strata 知识库 `rp/16_netease_block_model`：文件里 x 取反，
  元素旋转 x / y 轴写 `-angle`、z 轴写 `+angle`，顶面的 UV 角另排（写负的 `uv_size`）；`tests/test_je_model_convert.py` 一边按 JE 的 FaceBakery、
  一边按引擎的面表逐顶点逐 UV 对照。找得到 JE 资源时（环境变量 `FD_JE_ASSETS` 指到 `…/assets/farmersdelight`，缺省 `.refs/FarmersDelight/src/main/resources/assets/farmersdelight`），
  `test_gleaming_salad.py` 把空盘的模型重转一遍逐项比对，`test_lit_shades.py` 把四个发光的逐面和 JE 比（位置、UV、多暗；`shade: false` 的发光浆果不变暗）。
  `forge_data` 的浆果自发光、`cullface` 网易模型没有对应物，没搬。
- 闪光粒子：JE 的 `animateTick` 在客户端按 `0.05 × 份数` 的概率放 `SparkleParticle`（4 张 8×8、满亮度、4 刻寿命、不动）。基岩版 stage0..3 写
  `netease:block_animate_random_tick`（`trigger_rate` = 0.2 / 0.15 / 0.1 / 0.05，引擎按概率给客户端发 `BlockAnimateRandomTickEvent`，不用服务端参与），
  `Client/BlockSparkle.py` 收到就在 `Shared/Rules/Sparkle.sparkleSpot`（JE 的位置公式）放 `arris:sparkle`（`rp/particles/sparkle.json`，4 张贴图竖着拼成
  `textures/particle/arris_sparkle.png`，帧号 `floor(floor(age × 20) × 0.75)` 复现 JE 的 `SpriteSet`，寿命 0.25 秒，不写 lighting 即满亮度）。
- 下面要撑着（JE 的 `canSurvive`）、寻路当障碍（`isPathfindable = false`）2026-12-09 起和别的盛宴、派一起做了，见「盛宴和派的放置条件」。
- 没搬的：红石比较器输出、`BLOCK_FOOD_TAKE_PORTION` 音效（统一用
  `FoodBlocks` 里的声音）、成就。盛菜时的碎屑 2026-12-10 补上了，见「盛菜、吃派、切派、收菌落的碎屑」。别的五种盛宴原来被活塞推着走，2026-12-07 起也写了 `break_on_push`；各阶段的形状、斧头挖得快
  也照 JE 补了（见「方块 JSON 照 JE 的方块属性」）。
- 六种盛宴的整份方块物品都照 JE（`ModItems` 的 `stacksTo(1)`）堆叠 1：玩家拿到手的整份就是 stage0 的方块物品（只有它进创造栏，工作台配方、厨锅的成品、
  它自己的战利品表给的都是它），六个 stage0 都写 `minecraft:max_stack_size` 1（2026-12-07 之前只有闪亮沙拉写了，别的五种叠 64）；别的阶段和空盘正常玩拿不到
  （不进创造栏，拆了只掉碗、骨头 / 骨粉或什么都不掉），不写。`tests/test_feast_stacks.py` 守着，有 `.refs` 时从 ModBlocks / ModItems 重推一遍对账。
- 悬停提示"可放置"（JE `PlaceableItem`：三种派、六种盛宴，深灰斜体，`tooltip.farmersdelight.placeable`）：派的物品写在物品 JSON 的 `netease:customtips`，
  盛宴的整份是方块物品，写在 stage0 方块 JSON 的 `netease:custom_tips`（官方文档：给自定义方块的物品加描述，作用同物品的 `netease:customtips`；
  对照表 C-013 / B-200 / C-268，2026-12-09 补上），值都是 `§8§o可放置`；别的阶段、空盘不写。`tests/test_placeable_tips.py` 守着（有 `.refs` 时从
  ModItems 重推登记表、和 JE 的 `zh_cn.json` 对字）。引擎读回来的 `customTips` 由游戏内自检 `Server/Debug/McdkTipsTest.mcdk_test_tips_placeable` 读；
  悬停框里画成什么样还没人看过。

待实机验证（写完这一版时没进过游戏）：

1. 朝向：官方文档说 `netease:face_directional` 放置时 north 贴图面向玩家（与 JE 的 `FACING = 玩家朝向的反方向` 一致），所以模型没有预先转 180°；
   实机看第一份是不是从靠玩家的一侧盛走（stage1 少的是 JE 模型的 north 侧叶子）。
2. 模型：叶子伸出方块边界（-1..17 像素）后在区块网格里不被裁掉、镂空边缘（alpha test）正常；`use_ao` 不把整块压得过暗。
3. 发光：四个阶段实际是 12 / 9 / 6 / 3 级、空盘 0（旧写法 ×15 取整的结果）。
4. 活塞推：整份掉方块、其余阶段掉碗（`netease:redstone_property` 只在服务端生效，不同步给客户端）。
5. 闪光：`BlockAnimateRandomTickEvent` 的 `blockPos` 是方块整数坐标；闪光出现的频率合不合手感（JE 的 `animateTick` 离得近的方块估算每秒有两次机会，
   官方文档说 `trigger_rate` = 1 时 16 格内几乎每秒触发一次），不合就只调四个方块 JSON 的 `trigger_rate`（`test_gleaming_sparkle.py` 里"概率等于 0.05 × 份数"那条跟着改）。
6. 无序配方做出整份方块后返回玻璃瓶；砧板一次做多份时 `BoardGive.give` 按堆叠 1 拆开给；创造栏和背包里的方块物品是平面图标（`item_texture`）。

## 贴图照 JE 1.3.4，盛宴的模型照 JE 1.3.4（对照 JE）

- 资源包里和 JE 同名的贴图都是 JE 1.3.4 的原图：`rp/textures/blocks`、`items`、`entity` 对 JE 的 `textures/block`、`item`、`entity`，整份盛宴、榻榻米垫的物品图
  JE 放在 `item/` 下、这边放在 `blocks/` 下的也算。2026-12-31 之前有 31 张同名的还是 JE 旧版的图（稻子四个阶段和下半截、砧板、安全网、托盘底 `tray_bottom`、
  寿司卷 `rice_roll_medley`、牧羊人派三张、酿南瓜四张，整份蜜汁火腿 / 寿司拼盘 / 酿南瓜的物品图，骨头汤、蛋糕片、粗布、鸡汤、炒饭、蜜汁火腿、南瓜汤、
  生意面、绳子、草秆、酿南瓜、蔬菜汤的物品图），换成了 1.3.4 的原图（许可见 `THIRD_PARTY_NOTICES.md`）。名字和 JE 不一样的也换了：稻穗
  `rice_upper_crop_stage0..3` 是 JE 的 `rice_panicles_stage0..3`，野生稻的物品图 `wild_rice_icon` 是 JE 的 `wild_rice_top`（JE 的物品图就是上半截），
  野生稻 `wild_rice.png` 是 32 × 32 的拼图（这边是一个两格高的十字模型，取第 8..24 列：上半截 JE 的 `wild_rice_top`、下半截 `wild_rice_bottom`）。
  `tests/test_je_textures.py` 有 `.refs` 时逐像素比（同名的、`RENAMED` 里换了名的、`ATLASES` 里的拼图）；同名而有意不是同一张的四张写在它的 `DIFFERENT` 里：
  `budding_tomatoes_stage3` 这边是地上那株番茄藤 0 龄（JE 的 `tomatoes_stage0`，JE 同名的那张是番茄苗 3 龄，这边叫 `budding_tomatoes_age3`，见「作物生长与耕地」）；
  `canvas_rug`、`rich_soil_farmland`、`rich_soil_farmland_moist` 是 32 × 32 的拼图（网易方块模型一个模型一张图，模型的 UV 照拼图写），拼图里每一块都是 JE 的原图。
- 蜜汁火腿、烤鸡、牧羊人派原来那套托盘和菜的 11 张图（`tray_top`、`tray_top_veggies`、`tray_top_leftover`、`tray_pie_leftover`、`tray_rice_berry_garnish`、
  `tray_rice_berry_leftover`、`honey_glazed_ham_body`、`honey_glazed_ham_bone`、`roast_chicken_body`、`roast_chicken_eaten`、`roast_chicken_gibs`）和它们在
  `terrain_texture.json` 里的登记留着，只为照顾可能引用它们的别的包，本包不再用（2026-12-31 用户定的）。
- 读贴图的生成表跟着重跑：`Shared/Data/FoodColors.py`（`tools/gen_food_colors.py`，物品图和野生稻）、`BrothColors.py`（汤色、碎料色、熟色，
  `tools/gen_broth_colors.py`），闪亮沙拉的 `tray_bottom_shade.png`（`tools/gen_salad_shades.py`）。砧板刀口的 `ItemMasks` 照重跑、没变（野生稻的实心像素
  和原来一样），方块碎屑的 `CrumbColors` 一直读 JE 的原图，也没变。
- 五种盛宴各阶段的网易方块模型都由 `py -3 tools/gen_feast_models.py` 从 JE 1.3.4 的方块模型转（`je_model_to_netease.convert`；`tests/test_feast_models.py` 用
  `--check` 核对）：酿南瓜 4 级，寿司拼盘 8 级和空盘，蜜汁火腿、烤鸡、牧羊人派各 4 级和空盘。JE 写的 particle 那张排第一（打碎方块时的碎屑用头一张），
  满份那一级写 `item_texture`。JE 1.3 换图时连形状也改了：
  - 酿南瓜满份 8 像素高（原来 10 像素，顶上斜插一根棍子），每吃一份矮 2 像素，馅只有 1 像素厚，前两级插一片甜浆果叶；
  - 寿司拼盘的托盘换成带两条腿的木盘（贴图 `platter.png`，登记成 `arris:platter`），寿司卷错开摆在盘面上，空盘就是木盘；
  - 蜜汁火腿、烤鸡、牧羊人派的托盘（贴图 `tray.png`）多了一圈 1 像素的边：满份的火腿、派托盘是实心的，吃过一份以后（烤鸡满份就是）托盘中间凹下 1 像素，
    盘底是各自的 `*_leftovers`；牧羊人派的派身跟着沉进凹槽（从 y 1 起、7 像素高）；配菜、骨头、浆果、叶子做成立体的小块（`*_side_dish`、`*_details`），
    烤鸡吃过以后露出脊骨和肋骨。
  没有厚度的面片（甜浆果叶、火腿边上的叶子、烤鸡的脊骨和肋骨）只贴一面（见「引擎坑」）；JE 写了 `shade: false` 的，这边照常按面变暗。
  碰撞盒原来就照 JE 1.3.4 的形状写（见「方块 JSON 照 JE 的方块属性」），份数、朝向也没动。
- 砧板（方块实体的几何 `rp/models/entity/cutting_board.geo.json`）：JE 1.3.4 的贴图多了第 15 行，板子四周的侧面都取这一行（旧图没有这一行，侧面取的是板面边上的几行）；
  `tests/test_cutting_board_model.py` 逐面对 JE 的 `cutting_board.json`。
- 待实机看（Strata 出图核过，没进过游戏；换了贴图、模型要完整重启）：五种盛宴的每一级（托盘的边和凹槽、立体的配菜和骨头、甜浆果叶和火腿的叶子从前后看、
  寿司拼盘的两条腿、卷子和派身有没有浮空或陷进去），砧板四个侧面，稻子四级、下半截和上半截的稻穗，野生稻，安全网，闪亮沙拉的底面，背包里的物品图。

## 盛宴和派的放置条件（对照 JE）

- 下面要撑着（对照表 B-202、B-231）：JE 的 `FeastBlock` / `PieBlock.canSurvive` 是 `canSupportRigidBlock(下面)`——下面那格的支撑形状贴着顶面的那一片要盖住
  外圈 2 像素宽的一圈（原版 `SupportType.RIGID`），比砧板（只看正中 2x2，`BoardSupport`）严：上半砖、倒着的楼梯、漏斗、炼药锅、合上的上半活板门行，
  下半砖、地毯、耕地、箱子、栅栏、墙、玻璃板、灯笼、砧板、厨锅不行。规则在 `Shared/Rules/RigidSupport.py`，和砧板一样拿引擎的 `GetBlockCollision`
  （碰撞盒的包围盒）判、包围盒说不准的按名字（BoardSupport 那几样，另加会和邻居连起来的栅栏 / 墙 / 玻璃板 / 铁栏杆 / 紫颂植株：连满四面时包围盒是整格）。
  - 盛宴的整份是方块物品、引擎放：`FoodBlocks.OnTryPlaceFeast`（`ServerEntityTryPlaceBlockEvent`，`cancel`）撑不住就放不下、物品留在手里；
  - 派是 `ItemToBlock` 用脚本放的：放之前问 `FoodBlocks.standsOn`，撑不住和那一格被占着一样什么都不动。放进哪一格和煎锅一样照 JE 的 `BlockItem`
    （FD 的 `PlaceableItem`、原版南瓜派借的 `DEBUG_PUMPKIN_PIE` 都是 `BlockItem`，走 `BlockPlaceContext`）：点到的方块能被替换就放进它那一格，不然放在点到的那一面外侧、
    那一格要能被替换——草丛、一层雪、水、熔岩里都放得下（`ItemToBlock.targetCell` → `Shared/Rules/Replaceable`，见「煎锅」的放置一条）；"撑不撑得住"看的是放进去的那一格下面
    （点草丛就是草那一格下面）。2026-12-10 之前派只放进空气。派不含水（JE 的 `PieBlock` 没有 `WATERLOGGED`，放进水源格那一格的水就没了）；
    这边脚本 `SetBlockNew` 换掉水以后液体层空不空没量过，`McdkSkilletPlaceTest` 的 `pie_water` 一格量（`pie_grass` 一格量放进草丛）。`tests/test_item_to_block.py` 守着；
  - 已经放着的：六种盛宴各级、空盘和四种派的方块 JSON 写 `netease:neighborchanged_sendto_script`，`FoodBlocks.OnFoodBlockNeighborChanged` 在正下面那格变了、
    撑不住时 `SetBlockNew(空气, 1)`——照战利品表掉（JE 的 `updateShape` 返回空气 → `destroyBlock(pos, true)`）：整份掉自己、吃过的掉碗（烤鸡 / 火腿另加骨粉 / 骨头），
    派的战利品表是空的什么都不掉（用刀拆派掉切片的是玩家拆，`KnifeSlicing` 只认玩家的破坏）。
  - `/setblock`、结构放出来的不问下面（JE 也不问，要等邻居变了才掉）。`tests/test_feast_support.py` 守着；游戏里拆掉下面那格的样子由 `Server/Debug/McdkFeastTest` 量（2026-12-09 实机：侧面放不下，
    下面没了就掉——整份的烤鸡掉它自己、吃过两份的火腿掉 1 根骨头 + 1 个碗、派什么都不掉，换成地毯也掉，换成泥土的还在）。
- 寻路当障碍（对照表 B-216、B-243）：JE 的 `isPathfindable` 一律假，原版 `WalkNodeEvaluator` 据此把这一格当 BLOCKED（不从这一格穿过去，上面那格算能站的地面）。
  同一批 37 个方块 JSON 写 `netease:pathable {"value": false}`（官方文档：false 寻路时当障碍物、可在上方行走；true 当空气）。不写时引擎按什么算没核实
  （Strata 知识库：和原版 `CakeBlock` / `CarpetBlock::checkIsPathable` 同一个判定点，原版这两样答的是可走），所以明着写上。`tests/test_block_pathable.py` 守着
  （有 `.refs` 时再核 JE 那几个类返回 false）；引擎读回来的值由 `McdkFeastTest.mcdk_test_feast_pathable` 读（2026-12-09 实机：37 个都读回 False），
  生物真的绕不绕没量。JE 的篮子（`BasketBlock`）也是 `isPathfindable` 假：两种篮子（`arris:basket` = JE 的 bamboo_basket，`arris:wooden_basket`）
  的 JSON 同样写上（同一张测试表、同一个自检读回；篮子写上以后还没进过游戏）。

## 盛菜、吃派、切派、收菌落的碎屑（对照 JE）

- JE 在这几处调 `ServerLevel.sendParticles(BLOCK(state), …)`（对照表 B-209、B-235、B-238、A-114）：盛一份盛宴（`FeastBlock.takeServing`，方块中心、3 颗、散 0.1；
  饭卷拼盘不放，空盘拆掉时不走这里）、吃一块派和刀切一块派（`PieBlock`，(0.5, 0.3, 0.5)、3 颗、散 0.1；最后一块没了也照样飞）、剪刀剪 / 刀割菌落
  （`MushroomColonyBlock.use`，方块中心，剪刀 3 颗散 0.1、刀 10 颗散 0.2）。`state` 是变之前的那块（盛之前的那一级、收之前的年龄）。
  碎屑是原版的 `TerrainParticle`：方块"粒子贴图"的一小块 × 0.6，速度是立方体里的随机方向归一到 1.2 ~ 3.6 格/秒、再加 2 格/秒向上，重力 16 格/秒²，
  每刻 × 0.98，活 0.2 ~ 2 秒，半边长 0.05 ~ 0.1 格（`sendParticles` 的 speed 只把方向歪一点，大小照样归一，这边不传）。
- 基岩版没有能带任意方块贴图的碎屑粒子（同砧板碎屑的 B-171）：本包的 `arris:block_crumbs`（`rp/particles/arris_block_crumbs.json`）是原版的白像素
  `textures/particle/pixel` 染成那块方块粒子贴图的颜色 × 0.6，速度、重力、阻力、寿命、大小照上面写（起点的高斯换成同样标准差的均匀分布，半宽 √3 σ），
  碰到方块停住用原版 `block_destruct` 的那组碰撞数，跟着所在那一格的光。每块方块用 JE 哪张粒子贴图在 `Shared/Data/CrumbArt`
  （盛宴各级、四种派；菌落按收之前的年龄取 `*_mushroom_colony_stage0..3`），颜色由 `tools/gen_crumb_colors.py` 读 JE 的原图、按 `FoodColors` 同一个算法
  （HoD 的 `FoodColors.sample`）生成在 `Shared/Data/CrumbColors.py`。下游往盛宴、派的表里追加的方块没有贴图记录，不飞（同煎锅上的熟色）。
- 服务端 `FoodBlocks` / `MushroomColony` 算好一阵（起点、个数、散布、颜色）经 `Fx.ToAllPlayerBlockCrumbs` 广播，客户端 `Endpoints.PlayBlockCrumbs`
  按维度过滤、建一个发射器、设变量。测试：`tests/test_block_crumbs.py`（规则、JE 方块模型的粒子贴图有 `.refs` 时重推、粒子文件逐项对 TerrainParticle、客户端端点）、
  `tests/test_crumb_colors.py`（表和 JE 的贴图一致）、`tests/test_food_blocks.py`、`tests/test_farm_server_glue.py`（菌落）、`tests/test_crumbs_selftest.py`；游戏内自检 `Server/Debug/McdkCrumbsTest.py`（真的拿碗 / 木棍 / 刀点，记下发出去的每一阵，
  `puff` 再发一遍好截图）。服务端广播给全体，客户端按维度和距离收（JE 只发给所在那一格的中心离起点不到 32 格的玩家，`BlockCrumbs.inReach`）。
  和 JE 不一样的：每颗是一种颜色的小方块，不是贴图的一小块。
- 2026-12-10 实机（3.10.0.467018，单机，没装前置包，完整重启后）：客户端 `Create("arris:block_crumbs", …)` 返回了编号；`McdkCrumbsTest` 的 use 五格各正好一阵，
  起点、个数、散布、颜色都和期望一样（五格的 `PlayerUseItemToPos` 都返回 False，处理函数照样跑了、碎屑照样发了）；截图里染色的小方块往上蹦、再落下
  （红菌落那一阵是红的）。经典砧板切一件的物品碎片是同一个 `Particle`，见「砧板和站点的几处补齐」。

## 煎锅（对照 JE，FD 1.3.4）

JE 数值（SkilletItem / SkilletBlock / SkilletBlockEntity）：铁档（Tiers.IRON）耐久 250、附魔能力 14、修复材料铁锭；攻击修饰符 5.0 + 2.0 = 7
（加在玩家基础 1 上，实际 8）、攻击速度 4.0 - 3.1 = 0.9、攻击击退 +1；打一下、挖一块磨损 1 点；只有潜行才放成方块；放下去的那件连耐久 / 附魔 / 名字
存在方块实体里（火焰附加缩短方块煎的时间），拆掉由战利品表原样掉出（创造模式不掉）。一件食物煎多久 = `SkilletBlock.getSkilletCookingTime(营火配方 600 刻, 火焰附加)`：
float 运算后 6 秒，火焰附加 I 4 秒、II 起 3 秒（下限 60 刻）。`Shared/Rules/SkilletRules.cookingTicks` 逐位照抄（含 Mth.clamp 的取法，`tests/test_skillet_rules.py`）。

- 物品 JSON（`netease_items_beh/arris_skillet_item.json`）：`custom_item_type: weapon` 才会读 `netease:weapon`（以前没写，攻击 / 附魔能力 / 修复都没生效），
  `max_damage` 250（基岩版"损伤 > 最大耐久才坏"，与小刀、原版基岩工具同一个约定，不再减一）、`enchantment` 14、`level` 2（网易文档：铁砧用铁锭修）、
  `attack_damage` 7（`netease:weapon.attack_damage` 加在玩家基础 1 点之上，实际 8 = JE；2026-11-26 实机：铁刀写 4 时打猪掉 5 点、空手掉 1 点，
  五把刀因此各减 1：燧石 2、铁 3、金 1、钻石 4、下界合金 5，总伤害是 JE 2.5 / 3.5 / 1.5 / 4.5 / 5.5 向上取整，`tests/test_knife_values.py` 钉着）、提示改成 JE 的"潜行可放置"
  （`netease:customtips` 是整段悬停文字的格式串，所以后面补了 `%enchanting%%attack_damage%`，不然附魔和攻击伤害两行可能被盖掉）。
- 放置：`SkilletItem.OnUseSkilletItem`（`ServerItemUseOnEvent`，优先级 98.5）只有潜行才放，不潜行直接拦下（不让 ItemToBlock 当普通方块物品放，也不取消引擎的 `ret`，
  右键箱子照样开箱）。放置本身仍调 `ItemToBlock.OnPlaceItemAsBlock`；放好后把那件煎锅（`SkilletRules.storeItem`：名字、附加值、耐久、附魔、提示、额外 ID、用户数据，
  元组换列表、py2 的 unicode 换 str）记进方块实体数据 `skilletItem`，方块实体还没建好就先挂在待办里，等 `ServerPlaceBlockEntityEvent` 再写。
  放进哪一格（`ItemToBlock.targetCell`，对照表 B-108）照 JE 的 `BlockItem`（`BlockPlaceContext`）：点到的方块能被替换就放进它那一格（点草丛放进草丛那一格），
  不然放在点到的那一面外侧，那一格要能被替换——原版 1.20.1 写了 `.replaceable()` 的 24 种（空气、水、熔岩、草、蕨、高草丛、火、藤蔓、光源方块……）加沙生灌木，
  雪只有一层的算（`SnowLayerBlock.canBeReplaced`；基岩版 `snow_layer` 的方块态 `height` 0），基岩版的名字和地物"上面一格可替换"那张名单是同一张
  （`Shared/Rules/Replaceable.py`，`tests/test_replaceable.py` 核两张一样）。2026-12-10 之前只放进空气（草丛里放不下）。被替换掉的草、雪不掉东西（`SetBlockNew` 的替换，
  JE 的 `BlockItem.place` 也不掉）。煎锅方块写了 `netease:water_source`：放进水源格时水留在液体层里，含水的锅照下一条处理（JE 的 WATERLOGGED）。
  派也走同一个 `targetCell`（JE 的派也照 `BlockItem` 放，2026-12-10 跟着改了，见「盛宴和派的放置条件」）。游戏内自检 `Server/Debug/McdkSkilletPlaceTest` 放进水、草、一层雪、两层雪、熔岩、花各读一次，
  2026-12-10 实机六格都对：水里放进去、液体层是水、拆完那一格是水；草、一层雪那一格放进去；两层雪放到雪上面、雪还在；熔岩里放进去、熔岩没了；虞美人放不进、花还在。
- 拆掉：方块的战利品表改成空的（`air_loot.json`），`Skillet.OnSkilletRemove`（`BlockRemoveServerEvent`）调 `SkilletItem.dropStored` 掉出存着的那件；
  精准采集时引擎照样再掉一个煎锅的方块物品，`SkilletItem.OnSkilletMined` 经 `Helpers/ScriptDrops` 拿走（见「战利品、刀与喂养」）；
  创造模式在 `ServerPlayerTryDestroyBlockEvent` 记一笔（`SkilletRules.BreakMarks`，按位置、5 秒过期），方块真没了时认这笔记录不掉煎锅；
  没存过的（/setblock、旧存档）掉一把新的。方块的火焰附加读 `skilletItem`，`Skillet._timerStart` 换成倒计时起点（秒数 + 1）。
- 含水的煎锅（液体层 `GetLiquidBlock` 有水）：放食物提示"被水泡着可没法烹饪啊……"，锅里已有的东西浮出来（JE `cookingTick`）；
  放非食物仍是"这东西可不能被烹饪……"（JE 先查配方，所以泡着水也先报这句；锅里有东西时同样报）。
- 右键放下的煎锅时手里的东西用不用出去（对照表 B-117）：JE 的 `SkilletBlock.use`（java:64-88）放进去了是 SUCCESS，煎不了（提示）、泡着水（提示）、
  放不进去（同种满了、别的东西）都是 PASS，服务端照常 `useOn`——方块放到锅旁边、打火石在锅边点火、刷怪蛋出怪；锅、砧板、煎锅物品也照提示"不能被烹饪"。
  桶（水 / 岩浆 / 空桶 / 鱼桶 / 奶桶）只有 `use`：JE 的客户端那一侧 `use` 先回 CONSUME，`Minecraft.startUseItem` 就不再发 `useItem`，倒不出来（细雪桶是方块物品，照放）。
  这边引擎先发方块使用（`OnServerSkilletBlockUse` 放食物、提示，放进去了在 `Shared/Rules/UseClaims` 记一笔），再发物品使用（`OnUseItemOnPlacedSkillet`，
  优先级 100）：记过一笔或手里是桶才置 `ret`，别的放过、交给后面的处理和引擎（2026-12-09 之前一律置 `ret`，石头放不到锅旁边）。
  "方块使用先到"是 2026-11-21 实机看到的（拿石头右键煎锅，先弹提示、石头才放上去）；2026-12-09 实机重量过（主会话投递的真右键，没装前置包）：
  拿石头点锅，石头放在锅上面那格；3 块生牛肉进锅；水桶没倒出来；打火石没点着火；空手没反应。装了前置包的一局同样五种都开了站点，
  石头没放出去、水没倒、火没点，牛肉被站点收进锅。`tests/test_classic_skillet_use.py`、`tests/test_use_claims.py` 守着；
  游戏内自检 `Server/Debug/McdkClassicUseTest`（石头、生牛肉、水桶各点一口锅，2026-12-09 实机三项都过了）。
- 断了热（对照表 B-121）：JE 的 `cookingTick`（`SkilletBlockEntity.java:65-67`）不在热源上时进度每刻 -2、不低于 0，热了接着煎；这边 `Skillet._cool` 每一步（0.25 秒）
  把倒数的计时往起点退 2 × 0.25 秒（和熄着的炉灶同一条式子，`GrillBlocks.cooledTimer`），邻居事件刷新热不热时不再动计时（2026-12-09 之前断热那一刻计时直接回到满）。
  `tests/test_skillet_block.py` 守着、游戏内自检 `McdkClassicUseTest` 的 skillet_cool 一项量（2026-12-09 实机：断热后计时 3.5 -> 7.0 用了 1.76 秒，
  和 `cooledTimer` 对得上）。站点手放的那一批（`HandFrying`）照 HoD，不在这一条里。
- 放下的煎锅（经典玩法）自己的嗞嗞声、蒸汽、火焰附加的星星（`Client/SkilletSteam.py`，概率和位置在 `Shared/Rules/SkilletSteam.py`，和炉灶的火同一种做法）：
  JE 的 `SkilletBlock.animateTick` 只有 `isCooking()`（加热着**而且锅里有东西**）才每次 1/10 响一声 `block.skillet.sizzle`（音量 0.4、音调 0.9~1.1），
  `SkilletBlockEntity.animationTick` 同样条件下每刻 20% 放一颗 FD 的蒸汽、带火焰附加每刻 `level * 5%` 放一颗 `ENCHANTED_HIT`（x、z 在方块中心 ±0.2，y + 0.1）。
  基岩版：方块 JSON 写 `netease:block_animate_random_tick`（trigger_rate 1，嗞嗞声）和 `netease:block_entity.client_tick`（每秒 20 次，蒸汽 / 星星；
  client_tick 是方块实体的标志，**这一版之前放下的煎锅要重新放才有蒸汽**，嗞嗞声是方块级的组件、旧锅也有）；"加热着"读方块实体模型的 `mod_heat`、
  "锅里有东西"读 `Client/BlockItems` 记着的内容、火焰附加读方块实体数据里记着的那件煎锅；场景接管（`mod_scene` 为 1）时不放，声音和烟是煎锅场景画的。
  粒子 `arris:skillet_steam`（FD 的 `SteamParticle`：半边长 0.2~0.4、活 4~6.45 秒、每秒升 0.1~0.34 格、alpha 0.6 最后 1.5 秒淡掉）和 `arris:skillet_spark`
  （`CritParticle` 的附魔色：速度 0.4 倍、摩擦 0.7 每刻、重力 0.02 格每二次方刻）是本包自己的（经典厨锅的蒸汽 `arris:steam` 是同一个 `SteamParticle`，见下一条）。
  原来实体定义里的嗞嗞动画（只要在热源上就每 15 秒响一声，空锅也响、没有蒸汽）删了。
- 经典厨锅（没有站点）的蒸汽：实体动画 `animation.cooking_pot.smoke` 每秒（JE `CookingPotBlockEntity.animationTick` 每刻 5%，平均每秒一颗）在模型的 `steam` 定位点（方块中心、离底面 8 像素 = JE 的 `pos.y + 0.5`）放一颗 `arris:steam`。
  它和煎锅的蒸汽是同一个 FD `SteamParticle`（速度、寿命、大小、渐隐、重力、挑图、光照一样，`tests/test_pot_steam.py` 逐项对），只有起点不同：锅的 x、z ±0.2 和 Factory 的 +0.3 写在粒子里，煎锅的 x、z 由脚本掷。
  JE 在 `steam.json` 的 12 张图里每颗随机挑一张（`pickSprite`）：十二张图叠成一张 `rp/textures/particle/arris_steam.png`（16 x 192，和 JE 的 `steam_0` 到 `steam_11` 逐像素一样），
  UV 的纵向写 `math.floor(variable.particle_random_2 * 12) * 16`（原版营火烟也这么挑图；大小用随机数 1，两个量各掷各的，和 JE 一样）。JE 的蒸汽有碰撞（`Particle.move`，`hasPhysics` 缺省为真，`setSize(0.25, 0.25)`）：顶到方块就停在下面、到寿命才淡掉。
  2026-11-19 起两种蒸汽（`arris:steam`、`arris:skillet_steam`）用引擎的粒子碰撞 `minecraft:particle_motion_collision`（半径 0.125、不弹、`collision_drag` 10 即碰上很快停住、不因为碰到而消失），
  原来是「离开锅和空气就消失」（`particle_expire_if_not_in_blocks`）：锅上面盖着方块时蒸汽一进去就没了。起点减去半径在锅的碰撞盒顶上面，不会一出来就卡住（`tests/test_pot_steam.py`）。
  没做的：横向每刻的随机游走（走完一生约 0.07 格）。实机（2026-11-19，3.10.0.467018）只核过改完的两个粒子建得出来、日志没有报错；停在方块下面的样子没看。
- 经典厨锅（没有站点）的气泡：同一个 `animationTick`（`CookingPotBlockEntity.java:244-251`）只看加热着，每刻 20% 的概率在方块中心 x、z 各 ±0.3、`pos.y + 0.7` 放一颗原版的 `ParticleTypes.BUBBLE_POP`、初速 0。
  实体动画 `animation.cooking_pot.bubble` 每 0.25 秒（每秒 4 颗 = 每秒 20 刻 x 20%）在定位点 `blister`（11.2 像素 = `y + 0.7`）放一颗 `arris:bubble_pop`（`rp/particles/arris_bubble_pop.json`），
  x、z 的 ±0.3 在粒子里每颗各掷。基岩版的粒子没有按刻掷骰的办法，所以和 JE 差在节奏：平均一样，这里间隔是匀的；条件同蒸汽（`mod_heat` 加盖着、没有站点场景接管，站点里的气泡是它自己的）。
  粒子是原版 `BubblePopParticle` 的样子（1.20.1 的字节码核对过）：活 4 刻、看得见 5 刻，五张图各一刻（原版 `bubble_pop_0` 到 `4`，叠成 `rp/textures/particle/arris_bubble_pop.png` 16 x 80，
  `tests/test_pot_bubble.py` 在有 JE 客户端 jar 时逐像素对），每刻先加重力 0.008 再动、没有摩擦（连续写法：初速 0.08 向下、加速度 3.2，每一刻的位置和 JE 对上），
  半边长 0.1~0.2（`SingleQuadParticle` 的构造）、不透明（`PARTICLE_SHEET_OPAQUE`，所以材质是 `particles_alpha`）、跟着方块所在的光照。原来的 `arris:bubble`（老贴图集里的水泡，飘 2~3 秒、
  每两秒放一秒、一秒 5 颗）和它独占的贴图集删了。没做的：气泡碰到方块停住（`Particle.move` 的碰撞；它从锅沿上方 0.075 格放、只落 0.08 格，看不出）。粒子、实体动画、模型、贴图都改了，没进过游戏，要完整重启后看。
- 手持烹饪（`SkilletHand`）：JE 的 `SkilletItem.use` 两只手都认（煎锅在哪只手，原料就在另一只手）。**基岩版的副手只收引擎允许的那几种物品，生肉放不进去**（实测 `SetEntityItem(OFFHAND, 生牛肉)` 返回 False），所以这边常用的是反过来拿：煎锅放副手（物品 JSON 开了 `netease:allow_offhand`）、原料拿主手，这时在热源旁按住右键是煎不是吃——客户端在 `ClientItemTryUseEvent` 里取消"吃"（`SkilletHandRules.cooksInsteadOfEating`：副手煎锅、主手有营火配方、身边 3x3x3 有热源；JE 里饿着的时候主手的食物会先被吃掉，这里改成有热源就煎，不然基岩版饿着就没法手持煎东西了）。下面说的"副手食物"换成这种拿法就是主手的那件。
  基岩版没有"按住使用"的服务端事件，由客户端在主手或副手拿着煎锅时报告右键：`RightClickBeforeClientEvent` 报一次，按住期间 `OnScriptTickClient`
  每 0.2 秒报一次，`RightClickReleaseClientEvent` 报松开（`Client/Input.py` + `SkilletHandRules.HoldReporter`，RPC `SkilletUseHeld`）；服务端按最后一次"按着"的时间判断还按不按着
  （超过 0.8 秒没消息就当松手）。每次"按着"没有在煎的话就是 JE 的 `use()`：主手煎锅，着火或脚下 3x3x3 有热源（只看方块名，不看营火 / 炉灶点没点着，与 JE 一致），
  副手食物在 `CanCookedFoodDict`（= JE 营火配方 16 条，补上了海带），头没泡在水里（脚 + 1.62 那一格的液体层）→ 开始；副手没食物 / 不能煎提示"用另一只手拿着原料！"，
  泡在水里提示"在水里可没法煎啊……"，没热源什么都不说。潜行右键方块是放煎锅（JE 的 `useOn` 吃掉这一下、不走 `use()`）：不提示、不开始煎；潜行对着空气右键照样走 `use()`，照样提示、照样能煎（对照表 B-141；2026-12-10 之前潜行一律不提示）。服务端分不出"按着"的报告是点了方块还是点了空气，靠 `SkilletItem.OnUseSkilletItem`（潜行拿煎锅右键方块时引擎发的 `ServerItemUseOnEvent`）报一声 `SkilletHand.onUsedOnBlock`：它可能比"按着"的报告早到也可能晚到，所以潜行时要提示的话等 0.2 秒、看按下前后 0.3 秒以内有没有点到方块；晚到的那种这一下可能已经开始煎了（生存模式下煎锅随即放下、手里没了，下一步就停）。游戏内自检 `Server/Debug/McdkSkilletTipTest`（要投递 Shift + 右键，对着空气一次、对着方块一次）2026-12-10 实机：朝天那一下提示了"用另一只手拿着原料！"，看着脚边地面那一下一句没说、放下了一口煎锅；两个事件的先后和间隔没量过。按满 6 / 4 / 3 秒做好：副手少 1 件（创造模式也扣，JE 就是这样）、
  成品进背包（`GiveOrDropItem`，满了掉脚下）、不磨损煎锅；中途松手、换主手物品、掉线什么都不做——食物到做好那一刻才从副手拿走，所以不会丢东西
  （JE 是开始就拿走、松手放回背包）。按住不放，下一次"按着"的报告接着煎下一件（JE 按住右键每 4 刻重新使用）。滋滋声每刻 1/50（每 0.25 步 9.6%），音量 0.4、音调 0.9~1.1、
  位置是脚下 x / z 各加 0.5（`SkilletHandRules.SIZZLE_VOLUME / sizzlePitch / soundSpot`），经 `Fx.ToAllPlayerPlaySound` 广播：JE 是 `playLocalSound`，
  可每个正在 tick 这个玩家的客户端都走 `onUseTick`（别人的客户端里的 `RemotePlayer` 也跑 `LivingEntity.tick` → `updatingUsingItem` → `updateUsingItem`，
  原版 1.20.1 `LivingEntity.java:2321-2322`、`2959-2980`），附近的人各自听得到。JE 是各个客户端各掷各的 1/50，这边服务端掷一次、大家听同一声，
  每个人听到的平均次数一样。
  **翻面**（`SkilletItem` 的 `FLIP_TIME = 12`、`FlipSkilletMessage`、`KeybindEvents`）：按住右键煎的时候点一下左键，客户端（`Client/Input.OnLeftClickDown`，只在右键按着、手里拿着煎锅时）报一个
  `SkilletFlip`（`Server/SkilletHold`，玩家是注入的），服务端（`SkilletHand.onFlip`）核对真在煎、不在翻（JE 的 `FlipTimeStamp` 记着时再点不算），13 刻（0.65 秒）后
  响一声下料（`ambient.skillet.addfood`，音量 0.4、音调 0.9~1.1、位置是玩家脚下 x / z 各加 0.5、`Call(*)` 所有人听得到，JE 是服务端放的声音）；翻的过程中松手、做好了就不响（JE 的 `onUseTick` 只在使用中才走）。
  JE 的 `Flipped` 记号只管手里那只锅的画面，这里没有对应的东西，不记。
- 耐久：`ItemDurabilityChangedServerEvent`（`ModServer` 新挂的监听）里 `SkilletRules.wearAfter`：一次磨损超过 1 点就改回 1（基岩版自定义武器打一下磨损 2 点，原版剑 1 点），
  修复不动，引擎说不能改（`canChange` 假）时不动。**挖方块不另外扣**：引擎对自定义物品挖方块是扣 0 点还是 2 点这里没法核实，加一道脚本扣可能重复，
  所以交给引擎（扣 2 点时上面的夹取会把它压成 1 点）。
- 打人：JE 的攻击速度 0.9 次 / 秒、冷却不够伤害变小、击退 +1，基岩版都没有（没有攻击冷却；`DamageEvent` 只能开关击退，`SetMobKnockback` 的方向约定离线核不了，所以没做击退）。
  只保留 JE 的声音分档：`PlayerAttackEntityEvent` 里按距上次挥煎锅的时间挑 `attack_strong`（够 0.8 × 22.2 刻 ≈ 0.89 秒，音量 1.0、音调 0.9~1.1）或 `attack_weak`
  （音量 0.8、音调 0.9；`SkilletRules.attackSound`，经 Fx 把定义自带的 2.0 / 1.6、0.9 除掉）。JE 里切物品也会重置冷却，这里不管；
  JE 里怪拿着煎锅打人也响一声重击，这边只管玩家。
- 没做：JE 的进度条（客户端物品装饰，基岩版画不了）、翻面的画面（手里的锅翻一下，物品模型是静态的；翻面的**声音**做了，见上）、煎锅里的食物在手上的渲染、同种食物往锅里叠加（`ItemStackHandler.insertItem`，现在锅里有东西就不收了）、
  手持煎锅身边的熔岩炼药锅（基岩版是 `cauldron` 加 `cauldron_liquid` 状态）认得：服务端读状态、客户端读 aux，见"厨锅 / 煎锅下面的热源"。

待实机验证（写完这一版时没进过游戏）：

实机核对过（3.10，MCDK 后台模式的 mc_input）：不潜行右键不放、潜行右键放出煎锅；带火焰附加 II、耐久 200 的煎锅放下再拆，拿回的还是那一把（附魔、耐久都在）；副手煎锅、主手 3 块生牛肉站在点燃的炉灶旁按住右键 6.9 秒：生牛肉剩 2、背包多 1 块熟牛肉、饥饿值没变（没吃）；按 3 秒松手什么都没变；右键的按下 / 每 0.2 秒 / 松开上报都到了服务端。下面是还没核对的：

1. 火焰附加 I / II 手持是 4 / 3 秒；煎锅在主手、能进副手的原料在副手的那种拿法；
   `RightClickBeforeClientEvent` / `RightClickReleaseClientEvent` / 每 0.2 秒的上报确实到服务端（手柄、触屏"新交互键"也算，经典触屏的长按可能要另外接 `HoldBeforeClientEvent` / `TapOrHoldReleaseClientEvent`）。
2. 潜行右键方块放出煎锅，不潜行右键不放；放完不会在炉灶边冒"用另一只手拿着原料！"；站在炉灶 / 营火旁右键箱子仍然开箱。
3. 带附魔、磨损过的煎锅放下再拆，掉出来的还是那一把（耐久、附魔、改名都在）；创造模式拆不掉煎锅；爆炸 / 命令拆会掉。
4. 煎锅物品的数值：新煎锅打僵尸一下掉 8 点血（`attack_damage` 7 加玩家基础 1；若掉 7 点就改成 8）；打一下耐久只少 1；铁砧用铁锭能修；附魔台能出火焰附加 / 锋利等；
   3D 手持模型（`attachables/skillet_item.json`）在变成武器类物品后姿势没变；悬停文字：潜行可放置 / 附魔 / 攻击伤害各一行、没有重复
   （重复了就去掉 `%enchanting%%attack_damage%`，缺了就说明格式串是替换式的、现在的写法对）。
5. 放下的煎锅：火焰附加 I / II 煎一件 4 / 3 秒；水能不能流进煎锅所在的格（`GetLiquidBlock` 读到水）——能的话放食物提示、锅里的东西浮出来。
6. 打人音效：连点是轻击、隔 1 秒再打是重击。

## 煎锅 / 炉灶上东西朝上那面的熟色（联动时，对照 HoD）

JE 依据：Hands-On Delight 的 `SkilletBehavior.drawPiece`（327 行）/ `StoveBehavior.draw`（206 行）给整件 `node.setTint(KitchenLooks.fryingTint(shown, cooked(shown), shownUp, SEARED, SEAR))`，
Diegesis 的 `TintedConsumer` 把整件体素模型每个顶点的颜色乘上它；朝上那面每 1/12 才重画（`look`）。朝上那面没熟时画生的图、从白往"熟的主色 / 生的主色"走
（逐通道相除、封顶 1），肉和鱼（`food.isMeat() || ItemTags.FISHES`）先往焦色 `0xB8875C` 走 4 成，最多走到七成（`SEAR` 0.7）；熟了（up >= 1）换成熟的图、不染。
两面食材只有厨师没等贴锅 / 贴灶那面熟透就翻过来时，朝上那面才是半熟；蛋（HoD 的 `cracked`，`PanStation.isCracked` 认 `PotSunk.CRACKED`）是从透亮清成白，
这边早就做成了预染色的显示物品（`Shared/Rules/EggLook`），不归这一节。只煎一面（`one_sided`，`OneSidedList`）的不一定是蛋：下游追加进去的从下往上煎透，朝上那面跟着熟，照这一节染。

这边（只在联动时，场景模块本来就只在联动时导入）：
- 颜色：`Shared/Rules/FryingTint.tintOf`——生熟两张图的主色查 `Shared/Data/BrothColors.MainColors`（JE 的 `FoodColors.main`：色相分 12 份取最大一族，
  不是砧板碎屑 / 汤色用的 `FoodColors.sample` 加权平均；`tools/gen_broth_colors.py` 把营火配方的每件和它煎熟的样子都收进来，原来缺海带），
  肉是 `Shared/Data/PotPieceTraits.MEAT`（JE 的 isMeat），鱼是新表 `Shared/Data/Fishes`（JE 1.20.1 原版标签 `minecraft:fishes`：生熟鳕鱼、生熟鲑鱼、河豚、热带鱼；
  农夫乐事的鱼片不是肉也不在这个标签里，所以 JE 里鱼片不带焦色，这边一样）。下游经联动契约往 `CanCookedFoodDict` 追加的东西 JE 运行时从图标现算，这边没有贴图、
  表里没有：不染。
- 画法：客户端掉落物本身染不了色。每件要染的、躺着不动的食物，在它朝上那面上叠一颗粒子 `arris:fry_tint`（`rp/particles/arris_fry_tint.json`：平躺的
  `emitter_transform_xz`、`particles_blend`、贴图 `atlas.items`，图标在图集里的位置由 `GetIconInfo` 给，颜色 / 不透明度 / 半边长 / UV 是变量，带
  `particle_appearance_lighting` 跟环境光），一颗活到被删（前置包影子 `Client/Shade.py` 的做法）。整件乘上 c 用普通的 alpha 混合近似（`FryingTint.overlay`）：
  不透明度 a = 1 - min(c)、颜色 q = (c - min(c)) / a，叠出来 (1 - a) + a·q = c；c 是白时什么都不画，偏差只和染的深浅成正比。
- 摆法（`Shared/Rules/TopOverlay`）：粒子的轴和掉落物的轴一一对上（图标右 = 掉落物的 -X、图标上 = +Y、法线 = 正面 -Z，发射器朝向 E = M·P，SetRot 按
  `Rz·Ry·Rx` 分解；平躺朝上时只转 y），位置在贴图正中沿法线抬 `TOP_FACE`·缩放 + `LIFT_MARGIN`，半边长 = 7.2 像素·缩放 / 2。掉落物的厚度照 Strata 引擎知识库
  ITEM_RENDER_ENGINE §3–§4：逐像素挤出一个贴图像素厚、从轴心平面往正面那边挤，所以平躺朝上时顶面在中心平面上方 7.2 / 16 像素·缩放；`LIFT_MARGIN` 0.1 像素
  （不能是 0，见下面的实机）。受光：物品材质按法线算明暗，朝上的面系数正好是 1（实体着色器的 `_lightIntensity`），和带 `particle_appearance_lighting` 的粒子
  乘的是同一处的光。只给平躺朝上的件：锅里、烤架上停着的件都平躺朝上，斜着的只在半路上（那时收着）。
- 什么时候亮（`TopOverlay.Stillness`、客户端 `Compat/Diegesis/FryTints`）：掉落物的位置按游戏刻插值、晚到一两帧，粒子不晚，所以掉落物的样子一变（落下、颠起、
  翻面、挪位、换大小）粒子就收着（不透明度 0），连着 0.1 秒（两个游戏刻）没变才摆好、亮出来；熟了换成熟的图、朝上那面还生、件拿走、换了东西、场景收掉
  （方块没了、重建、炉灶转向、换维度）就删。`PanScene.frame` / `StoveScene.frame` 每帧把要染的件交给 `FryTints.TopTints`；没变的不碰引擎（歇着的锅照样只剩核对）。
  进世界头几秒 `GetIconInfo` 回 None、`Create` 回 0：那时不画，之后再试；老引擎没有 `GetIconInfo` 一件都不染；物品类型是方块的不叠。
- 和 JE 不一样的：只染朝上那面的顶面（JE 连底面、四边一起乘）——染得深的档看得出来：鸡肉朝上 11/12（a ≈ 0.42）时挤出来的侧面还是生肉的粉色；
  动着的时候不染（JE 飞着、翻着也染着）；斜着看时叠层远边比顶面多出一圈很细的视差边（那 0.1 像素的余量）。
  `tests/test_frying_tint.py`（颜色）、`tests/test_top_overlay.py`（摆法、停稳、余量不为 0）、`tests/test_fry_tints.py`（接线、假引擎）守着。
- 实机（2026-11-22，自己的会话 tint，3.10.0.467018；检查脚本 `d:/tmp/mcdk-multi/checks/tint_*.py`，截图 `shots-1122/tint_*.jpg`）：
  - 引擎认 `arris:fry_tint`（`Create` 回非 0）；营火配方 32 件（生的、熟的）`GetIconInfo` 都有（宽高 1/64）；`itemType` 食物是 `food`，蛋和海带是空串
    （海带不是方块物品，掉落物就是普通的平面贴图，照染）。
  - 对齐：凉锅里的生牛肉、黑叠层（a 0.6）俯视、斜 30° 看都和顶面严丝合缝；斜 30° 时叠层远边比顶面多出 6 像素，按机位换算正好高出 0.10 像素 = `LIFT_MARGIN`，
    顶面就在 `TOP_FACE` 上（知识库推的挤出方向实测成立）。余量 0 不行：一块翻过面的牛肉上叠层整块被顶面吃掉；0.1 在试过的姿态都不被吃；视差边宽度和余量成正比
    （1.4 格外俯 30°、夸张的黑叠层：0.1 约 7 像素、0.05 约 4、0.02 约 2），真实颜色下几乎看不出，远处的深度精度没量成（`SetFov` 最小 30°），所以不往下压。
    炉灶四个朝向（aux 0–3，场景朝向 180 / 270 / 0 / 90）都盖得严；斜 30°、60° 的牛肉上按 `emitterEuler` 转的叠层盖住 99.1% / 96.5%：带俯仰 / 侧倾的 `SetRot` 就是 `Rz·Ry·Rx`。
  - 颜色和受光：生牛肉朝上 1/2 顶面被压到 (0.917, 0.938, 0.902)（c = 0.914, 0.933, 0.910），鸡肉 11/12 (0.878, 0.740, 0.583)（c = 0.874, 0.737, 0.577）：
    `particles_blend` 是普通的 alpha 混合。白叠层（q = 1、a = 0.6）叠上去的比值，白天、夜里只有天光（光照 4）、两座点着的炉灶照着、火把旁都是 1.000：粒子和掉落物顶面受一样的光。
  - 动：颠锅那一刻两颗一起收起（不透明度 0），落回去、停稳 0.1 秒后同一颗粒子按翻上来那面（0.6）的颜色再亮，转角跟着贴图转了 180°（`ItemPose.steadied`）；
    炉灶翻一件只收那一件，0.4 秒后按翻上来那面再亮。热锅里叠层和烟、油星一起画没有杂像；错误日志一条都没有。

## 篮子、绳子、安全网、炉灶（对照 JE）

JE 依据：FD 1.3.4 的 BasketBlock / BasketBlockEntity / Basket、RopeBlock、SafetyNetBlock、AbstractStoveBlock、ModDamageTypes、ModBlocks、Configuration。

- 木篮 `arris:wooden_basket`（JE wooden_basket）：方块 JSON 与竹篮一份（27 格箱子、碰撞盒、斧挖、`on_entity_inside`；战利品表各掉各的自己，aux 0），模型是竹篮模型整份拷贝、只改 description 的标识与贴图名，
  贴图是 JE 木篮四张拼成的 32×32 图集（左上 handle、右上 side、左下 bottom、右下 top，和 `basket.png` 的格子用法一致）。
  不用"两个方块共用一个 `netease_model` 再各写 `model_textures`"：那会改写全局模型对象，还会让竹篮的物品图标也变成平面图（NM §3.4）。
  配方（木棍 + 帆布，摆法同竹篮）与砧板（斧 -> 帆布 + 木棍）照 JE。两种篮子的硬度、爆炸抗性都是 JE 的 1.5（爆炸抗性在 JSON 里写 7.5：JE × 5，见「引擎坑」）。
- 橱柜的开门 / 关门声（对照表 A-194、C-232），照 JE 的 `CabinetBlockEntity`（`ContainerOpenersCounter`）：第一个人打开响开门声、最后一个人离开响关门声
  （木桶的开 / 关声 `block.barrel.open` / `close`，0.5 / 0.9 ~ 1.0），在柜门那一面的中心（方块中心沿正面走半格，`JeSounds.cabinetDoor`）。
  柜门朝哪（`CabinetLook.doorFront`）：本包的 11 种橱柜按自己的方块态 `arris:facing` 读（见下一条：2026-12-10 起是新格式，aux 是几个方块态拼起来的，不再等于朝向）；
  下游加进 `cabinetList` 的旧格式橱柜照旧按 aux 读（`Placement.chestFrontOfAux`：旧格式的 `netease:block_chest` 引擎给的是原版箱子那一套 `facing_direction`
  （0 下 1 上 2 北 3 南 4 西 5 东），aux 就等于它，不是 `netease:face_directional` 的 direction）。
  2026-12-09 实机（旧格式的橡木橱柜）：玩家面朝南 / 北 / 东 / 西放出来 aux 是 2 / 3 / 4 / 5，柜门在北 / 南 / 西 / 东面、朝着玩家；`SetBlockNew` 给 aux 2..5 读回来就是它，
  不给是 0、四个侧面都没有柜门。服务端没有容器开 / 关的事件，
  客户端的 `ClientChestOpenEvent` / `ClientChestCloseEvent` 对橱柜、篮子都来（2026-12-09 实机，`Client/Debug/McdkChestEventsTest`；载荷 playerId、x、y、z、fullName、dimensionId）：
  `Client/CabinetDoors.py` 是橱柜（`cabinetList` ∪ 方块标签 `farmersdelight:cabinets`）就报开和坐标、关的时候报关（不带坐标，一个玩家同一时间只开着一个界面）；
  `Server/CabinetDoors.py` 的端点 `CabinetDoorReport` 只信框架注入的玩家 id，开的那一格要在他现在的维度里真是橱柜、离方块中心不超过 8 格（原版 `stillValidBlockEntity`），
  按格子数人头（`Shared/Rules/CabinetOpeners`）；每 0.25 秒（JE 每 5 刻）重数一遍：下线、换维度、走出方块往外扩 5 格的盒子的不算了（到 0 响关门声），
  橱柜被拆了的不算、不响（JE `stopOpen` 先看 `!this.remove`）；下线另外在 `DelServerPlayerEvent` 里马上清掉。右键橱柜这一下（`Storage.OnOpenCabinet`）只占交互冷却、
  不再响（2026-12-09 之前每次右键都在方块中心响开门声、没有关门声）。JE 的篮子没有开 / 关声，不报。`tests/test_cabinet_doors.py`、`tests/test_cabinet_doors_client.py` 守着。
  2026-12-09 实机真开真关过（`PlayerUseItemToPos` 打开、Esc 关上，橱柜在玩家 3 格内）：开、关各只发一次木桶的开 / 关声，人头记上又清空，连做两轮一样；声音还没有人听过。
- 橱柜的朝向和开着门的样子（对照表 A-193），照 JE 的 `CabinetBlock`：`FACING` 水平四向，放下时是放的人水平朝向的反面（柜门朝着他）；`OPEN` 在开门 / 关门声的那两个时刻
  置真 / 置假（`onOpen` / `onClose`：先放声音再 `setBlock`）；模型是原版 `orientable`（front / side / top，下面也是 top，面都不转），blockstate 按 FACING 转 y
  （north 0、east 90、south 180、west 270），开着时 front 换成 `<木头>_cabinet_front_open`。2026-12-10 起 11 种橱柜是新格式（1.21.90）的 `netease:block_chest`
  （用户："橱柜可以不考虑向下兼容，换成方块状态"），方块态 `arris:facing`（north / south / west / east，缺省 north）、`arris:open`（0 / 1）选 permutation
  （规则 `Shared/Rules/CabinetLook`）。旧格式（1.10）加的自定义状态引擎不注册（T 波量过），所以只能换新格式。
  - 样子：`tools/gen_cabinets.py` 整份写 11 个方块 JSON（components 手写在工具里，属性和旧格式时一样：挖掘、抗爆、挡光、斧、燃料、掉落表、箱子 3 行、实心；
    旧格式里引擎自己按红石导体算——1.21.30 以下、没写 `material_instances` 的方块，Strata 引擎研究 behavior_components §12——新格式写明 `redstone_conductor`），
    每个状态一条 `material_instances`：柜门那张图贴到朝向那一面，顶面 / 底面用转好的 top（`<木头>_cabinet_top_cw90 / 180 / 270`，换算是 `gen_tatami.turnedLook`，
    基岩 full_block 的底面和 JE 差 180° 也在里面）。`tests/test_cabinet_look.py` 不走生成器，把每个状态六个面的每个像素对回 JE 模型上那一点再比 JE 的贴图。
    没用 `minecraft:transformation` 整块转（柜门写在 north、按朝向转 y）：2026-12-10 实机照 JE 的度数转（east 90、west 270）南北对、东西反了，
    改成 360 − y 是推断、没核过；而且基岩 full_block 的底面和 JE 差 180°，整块转也得给底面一张转好的图，省不下贴图。换面这条路实机四个朝向开 / 关都对，
    转顶面的换算榻榻米（2026-11-18）、两种捆（2026-12-10）都实机核过。
  - 背包图标：方块物品画缺省状态（朝北），引擎缺省的图标转角 (30, 45, 0) 露的是南面和西面，看不到柜门（2026-12-19 实机）；JE 的 `block/block` 是 (30, 225, 0)，柜门在右边。
    写 `minecraft:item_visual` 指一份整格的几何 `geometry.farmersdelight.cabinet_item`（UV 同 full_block，材质是缺省状态的），只把它 `item_display_transforms` 的 `gui`
    写成 JE 的；`item_visual` 连手里、掉落物、展示框一起管，那几个场合不写就是引擎的缺省摆法，和以前一样。`tests/test_block_icons.py` 照两边的规则各算一遍屏幕上看得见的面再比。
  - 朝向：引擎给箱子式方块的 `facing_direction` 在新格式里照样有（玩家面朝南 / 北 / 东 / 西放下是 2 / 3 / 4 / 5，和旧格式一样），但不按它转新格式的模型
    （柜门写在 north 的探针四个方向放下柜门都在北面），permutation 的条件里也读不到它（引擎日志 `query.block_state is making use of non-registered block state`）；
    放置特性 `minecraft:placement_direction`（`minecraft:cardinal_direction`、`y_rotation_offset` 180）注册得上、条件里读得到，可对 block_chest 不起作用
    （四个方向放下来都是缺省的 south）。所以玩家放下时（`EntityPlaceBlockAfterServerEvent`）照 `facing_direction` 写 `arris:facing`（`Server/CabinetStates.OnCabinetPlaced`）。
    命令、结构、脚本 `SetBlockNew` 摆的不来这个事件，是缺省的朝北（柜门画在北面、声音也在北面）。2026-12-10 主会话实机（`McdkCabinetTest`）：玩家面朝南 / 北 / 东 / 西
    放的读回 `arris:facing` north / south / west / east、`facing_direction` 2 / 3 / 4 / 5；`/setblock`、`SetBlockNew` 摆的读回 north、`arris:open` 0、`facing_direction` 0。
  - 开 / 关：`Server/CabinetDoors` 放开门 / 关门声的那两个时刻（第一个人打开、最后一个人离开；重数时走远 / 换维度 / 下线到 0 也算）把 `arris:open` 置 1 / 0，
    先放声音再换样子（照 JE）。服务器停掉、崩掉时有人开着，存档里就留着开门的样子：`netease:random_tick` 的随机刻来时（`OnCabinetRandomTick`），
    人头里这一格没人就换回关门、不响（JE 没有这一步，那里要等下一个人开、关一回）。默认的随机刻速度下一格平均约 87 秒轮到一次（2.35 / 4096 每刻，见「作物生长与耕地」）。
  - 改方块态的唯一一处是 `CabinetStates.apply`：新格式的 block_chest `SetBlockStates` 改任何一个方块态，柜里的东西当场全掉成掉落物（2026-12-10 实机，T 波也量到过：
    0 号格的 5 个苹果成了掉落物），所以同一次调用里先把 27 格读出来（`GetContainerItem` 带 userData）、有东西的清空（`SpawnItemToContainer` 放 `minecraft:air` 0 个）、
    `SetBlockStates`、原样放回；放回某一格返回 False（实机没碰到过）的那件照原样掉在橱柜上面、打一行日志。只动"是橱柜、有要改的那几个方块态、值不一样"的：
    下游加进 `cabinetList` 的旧格式橱柜没有这两个方块态，只响声音、样子归引擎。放下时写朝向也走它（空柜子一样）。`tests/test_cabinet_states.py`（假引擎照实机把东西倒出来）、
    `tests/test_cabinet_doors.py` 守着。
  - 下游的柜子（2026-12-16，新联动接口的能力 `cabinets`；蟹农乐事的棕榈木橱柜照本包做成新格式）：认橱柜一律问 `Shared/Rules/CabinetLook.isCabinet`
    （`cabinetList` ∪ 方块标签 `farmersdelight:cabinets`，JE 的 cabinets 只 `#` 引 cabinets/wooden，下游登记进哪个都行）——开 / 关的报告和数人头、
    放下写朝向（`CabinetStates.OnCabinetPlaced`）、随机刻关门（`CabinetDoors.OnCabinetRandomTick`，两个都是 `match=isCabinet`）、右键占交互冷却
    （`Storage.OnOpenCabinet`）、活塞（`PistonPush`）、拿着榻榻米点它不放榻榻米（`TatamiMat.usesTheClick`）。以前放下、随机刻只认本包的 11 种（`CabinetLook.CABINETS`），
    活塞、交互冷却、榻榻米只认 `cabinetList`。带 `arris:facing` / `arris:open` 的才换样子（`toChange`），规矩同本包的；没有的只响声音。
    随机刻要方块 JSON 自己写 `netease:random_tick`。没进游戏核过（下游的柜子还没做出来）。
  - 2026-12-10 实机（3.10.0.467018，单机；主会话照橱柜写的新格式 block_chest 探针，format 1.21.90、`minecraft:geometry.full_block` + `material_instances`）：
    取出—清空—改—放回做了几十次，逐格一模一样（附魔、耐久、改过的名字、装着 5 个钻石的潜影盒），旁边没有掉落物，一次约 2 毫秒，中间不来 `BlockRemoveServerEvent` /
    `DestroyBlockEvent` / `ServerPlaceBlockEntityEvent`；玩家开着箱子界面时这样改，界面不关（`GetTopUI()` 还是 `netease_custom_chest_screen`），之后服务端往柜里放的东西
    客户端界面上当场看得到，玩家在界面里 Shift 点出 64 个苹果、服务端读到柜里那一格空了、背包多了 64 个，关界面照来 `ClientChestCloseEvent`，`ClientChestOpenEvent` 也照来；
    漏斗改状态前后都照送；拆一个开着门的（`SetBlockNew` 换空气、照销毁）掉 aux 0 的方块物品（掉落表 `set_data 0`）、柜里的东西照掉；新格式方块在"农夫乐事"页签里
    （`itemCategory` custom，两种捆也是）；`netease:fuel` 照样管用（漏斗送一个新格式的稻草捆进熔炉，点着了）；`netease:random_tick` 照来 `BlockRandomTickServerEvent`。
    aux 是方块态按位拼起来的（一个自定义状态的探针 aux = 那个状态 + 2 × `facing_direction`；自定义状态按名字降序从低位排，`facing_direction` 在最上面）。
    本包的橱柜 2026-12-10 主会话实机（`McdkCabinetTest` 的 collect）：aux = `arris:open` + 2 × `arris:facing` 的序号（north 0、south 1、west 2、east 3）+ 8 × `facing_direction`——
    `GetBlockAuxValueFromStates` 给 north/0 16、north/1 17、south/0 26、south/1 27、west/0 36、west/1 37、east/0 46、east/1 47（`facing_direction` 照柜门那一面取 2 / 3 / 4 / 5），
    `GetBlockStatesFromAuxValue` 把 aux 0..7 拆成 north/0、north/1、south/0、south/1、west/0、west/1、east/0、east/1（`facing_direction` 0）。
  - 游戏内自检：`Server/Debug/McdkCabinetTest`（`start` / `run` / `collect`：玩家面朝四个方向各放一个读 `arris:facing`，命令、脚本摆的读缺省；
    放进五样东西以后一步一步开 / 关，每步读 `arris:open`、柜里的东西、场地里的掉落物、放声调用；两个人开着的先后；随机刻；拆开着门的；记下 aux 的拼法）、
    `McdkCabinetRealTest`（真的打开、关上：客户端报开 / 关；摆开着门的样子给人截图）、`McdkCabinetOldTest`（旧存档里的橱柜换版本以后读回来：要两个版本各跑一步）。
    `tests/test_cabinet_selftest.py` 离线把它们整条跑一遍。2026-12-10 主会话实机（单机，3.10.0.467018）都过：
    - `McdkCabinetTest` 的 16 步每步对（声音、`arris:open`，柜里的东西没变、没有掉落物）；拆掉开着门的那一口掉 aux 0 的橱柜 ×1 加放进去的五样，别处没有掉落物；
    - `McdkCabinetRealTest`：要先站到柜门正前方——玩家在 5 格外、背对着它时 `PlayerUseItemToPos` 返回 True、界面不弹（客户端还是 `hud_screen`、人头里没人），
      站到柜门前面看着它（朝西、俯 25°）就弹出 `netease_custom_chest_screen`；开着时 `arris:open` 1、在人头里、东西没变，投递 Esc 关上以后 0、不在人头里、东西都在；
    - `McdkCabinetOldTest` 见「和 JE 的出入」的旧存档那一条；`McdkBlockPropsTest` 里橱柜两行（拆下来掉 aux 0、斧子挖的时间）照过；
    - 11 种的 `itemCategory` 都是 custom（在"农夫乐事"页签里）；引擎日志里各 48 个排列、没有 Molang 报错，报错日志是空的；
    - 样子（橡木、云杉、绯红 × 四个方向，玩家放的，截图核过）：关着、开着柜门都在朝着放的人那一面，开着是 `_front_open`；从正上方看顶面的木纹跟着柜门转
      （朝北、朝南竖纹，朝东、朝西横纹），和 JE 的 orientable 一致。截"开着门"的图时直接 `apply` 设成开着（人头里没人），随机刻一两分钟里就把几个换回了关门。
    声音还没有人亲耳听过；两个真人同时开没量过（自检里第二个开着的人是假的玩家 id，直接记进人头）。
- 篮子吸掉落物（`Server/Basket.py`，规则在 `Shared/Rules/Basket.py`），照 JE BasketBlockEntity：
  - 收集区 = 篮子自己那一格 + 朝向那一格（JE 六种朝向的盒子都写在 `AREAS` 里）。本模组的篮子 `face_directional` 只有水平四向、碰撞盒也只朝上开口，所以取朝上：身体加上面一格，1×2×1。
    判断用掉落物碰撞盒（0.25）与收集区严格相交（边贴边不算）。
  - 往 27 格里塞照 `putStackInInventoryAllSlots`：从 0 号格往后逐格试，遇到空格整堆放进去、遇到同种没满的补满，哪一格先遇到用哪一格——
    **不是**先补同种再找空格（0 号格空着、5 号格有半堆同种时，整堆进 0 号格）。同种 = 名字、aux、userData、附魔、tips、extraId 都一样。
    27 格全是满堆不吸；吸一半的，剩下的在原处重新放一个掉落物（基岩版改不了掉落物的数量）。原来的实现没传 `getUserData`，带数据的物品会丢数据，现在带上。
  - 冷却：吸进一整个掉落物之后 8 刻（0.4 秒）不再吸（`transferCooldown`）；没吸成（满了、被红石锁住）每 0.2 秒再试（JE 每刻都试，这边每次试要读 27 格）。
  - 红石：邻居有信号（`CreateRedStone.GetBlockPoweredState` 非 0）时不吸，对应 JE 的 ENABLED 状态。
  - 篮子是 `netease:block_chest`，没有方块实体 tick（`netease:block_entity` 要网易的 ModBlockActor，箱子是原版 ChestBlockActor，一个方块只能有一种方块实体 [推断，没在游戏里试过两个组件并用]），所以两条路共用 `pull` 和一份冷却：
    掉落物进了篮子这一格走 `OnEntityInsideBlockServerEvent`；上面那一格靠每 0.25 秒一次的轮询——`GetEngineActor()` 一次拿到全部已加载实体（带维度和类型名），挑出掉落物，
    用 `basketCells` 找收集区碰得到它的篮子。不登记篮子的坐标，`/setblock`、结构放出来的篮子照样吸。定时器在第一个玩家进服（或第一次有东西落进篮子）时开。
    JE 的 `onEntityCollision` 是死代码（BasketBlock 没覆盖 `entityInside`），篮子只靠 `pushItemsTick`。
- 卷绳子（`RopeAndNet.OnUseRope`，`Shared/Rules/RopeReel.py`），照 RopeBlock.use：手里空着；配置 `enableRopeReeling`（JE 缺省开，`Shared/Data/Blocks.enableRopeReeling`）且潜行时，
  从被点的绳子往下数、一路都是 `arris:rope`，拆**最下面**那一节（`destroyBlock(pos, false)`：不掉落，所以用 `SetBlockNew(…, 0)` 而不是 1），给玩家背包放一根绳子；
  创造模式不给；没有建造权限（`GetPlayerAbilities()["build"]`，对应 mayBuild）或背包放不下什么都不做，也不会转去敲钟。
  不潜行（或配置关了）时才敲钟，一路连着往上最多 24 格的钟；敲钟也要空手（原来拿着东西也敲）。
- 拿绳子点绳子（`RopeAndNet.OnPlaceRopeOnRope`，`Shared/Rules/RopeExtend.py`，ServerItemUseOnEvent 优先级 98），照 RopeItem.updatePlacementContext：
  点到的格子（点到绳子就是它；点到实心方块是外侧那一格，草、水这些能顶替的就是它自己、和绳子无关）是绳子时，不潜行一律顺着绳子往下，
  第一格能顶替的（空气、水、草）放下，碰到岩浆或实心方块不放；潜行照点到的面放一格（朝下的面也顺着往下走，别的方向碰到绳子不放）。
  "点到实心方块、外侧那一格是绳子"只在潜行时认：JE 不潜行时先调点到的方块的 `use`（箱子、门、按钮……），这边没有"哪些方块自己会处理右键"的表，
  不潜行就照引擎原样；潜行时 JE 本来就不调方块的 `use`。认了的时候引擎自己那一格（点到的面外侧）一律取消；放下响 `dig.cloth`。
- 绳上的番茄藤（`Crops.OnCropNeighborChanged` / `OnVineRemoved`，`Shared/Rules/TomatoVine.py`），照 HangingTomatoBlock：下面是地上那株第 3 级起或另一节藤才撑得住；
  藤没了在原地放回绳子——四个藤方块带 `netease:listen_block_remove`，`BlockRemoveServerEvent` 来了下一刻看那一格，空气 / 水才放（长一级、摘果子是换成另一节藤，不放）。
  JE 的亮度条件（原始亮度 ≥ 8 或看得见天）在随机刻里判（`CropTick.tooDark`，见「作物生长与耕地」）。
- 安全网（`RopeAndNet.OnFallOnSafetyNet`，`Shared/Rules/NetBounce.py`），照 SafetyNetBlock：不潜行时 `causeFallDamage(fallDistance, 0.0F)`，没有任何摔落伤害；
  竖直速度反过来：生物（LivingEntity，`IsLiving` 看 `EntityType.Mob`）乘 0.6，其它实体（掉落物、船、矿车……）乘 0.8；潜行（`isSuppressingBounce`）照常摔、不弹。
  引擎事件只给摔落距离，撞上去的速度用自由落体推回来（每刻先按当前速度走一步，再 v = (v + 0.08) × 0.98，末速度 3.92 格/刻；10 格落差约 1.14 格/刻），
  所以弹起的速度是 0.6（或 0.8）× 撞击速度，原来自拟的曲线（10 格落差给 1.0 格/刻）作废。落差不到 0.5 格不弹（JE 站在网上会一直微微颠，这里不跟，也省得事件连发）。
  网的选取框和碰撞照 JE 是 7..9 像素高的一层（2026-12-07 之前是 2..9，从下面往上跳会早碰头）。
- 爬绳子（`RopeAndNet.OnEntityInsideClimbable`，`Shared/Rules/RopeClimb.py`；对照表 A-209）：JE 的绳子和绳上的番茄在 `#minecraft:climbable` 里（`canClimbList` 是同一张），
  原版 1.20.1 `LivingEntity.handleOnClimbable`（java:2278-2292）移动之前把水平速度夹在 ±0.15、竖直速度不低于 -0.15，玩家潜行时往下的竖直速度改成 0（停住）；
  移动之后按着跳（或水平撞了墙）竖直速度设成 0.2（java:2256-2258），再减重力 0.08、乘 0.98，下一刻实际往上走 0.1176 格（每秒 2.35 格），往下滑每秒 3 格。
  网易没有"这个方块能爬"的方块组件（官方文档的方块组件、Strata 知识库的引擎研究里都没找到：原版的梯子、藤蔓是引擎写死的，`minecraft:can_climb` 是实体组件），
  所以照旧由脚本做：`netease:on_entity_inside` 的事件每次来，读玩家的速度（`GetMotion`）、"按着跳"（客户端报的 `isJump`）、潜行，算出下一刻该走的那一步，
  和现在的不一样才 `SetPlayerMotion`（按着跳给 0.1176，别的给夹过的速度；水平速度留着）。原来按着跳给 +0.15、不按给 -0.15（潜行也往下滑）、水平速度清零。
  飞着的玩家不管（JE 飞着时水平照样夹、竖直保留原来的 0.6 倍，没跟）；撞墙往上爬（服务端不知道撞没撞墙）、别的生物爬绳都没做。
  游戏内自检 `Server/Debug/McdkRopeTest` 的 climb 两步量三种情况的竖直速度：2026-12-10 实机（没装前置包）往下滑 -2.958 格 / 秒、按着跳 +2.332、
  投递按住 Shift 0.0，和 JE 的 -3 / +2.352 / 0 对得上（`SetPlayerMotion` 给的就是下一刻走的那一步）。手感没人试过。
- 绳子横向连什么（`arris_rope.json` 的 `netease:connection`，对照表 A-206）：JE 的 `RopeBlock` 继承原版 `IronBarsBlock`，点侧面放下的那一刻连实心的面、
  铁栏杆一类、墙；点顶面 / 底面放下，或者之后那一侧的邻居一变，就只认 `tieToRopeAndWalls`——`instanceof IronBarsBlock`（原版的铁栏杆、玻璃板、16 种染色玻璃板，
  和绳子自己）或者在 `#minecraft:walls` 里（`RopeBlock.java:95-122,140-153`）。这边的名单是绳子、铁栏杆、玻璃板、16 种染色玻璃板、26 种墙（和绳栅栏门那张一样；另有钟，见下一条），
  模型的四条臂、选取框的四条臂都按 `query.is_connect` 开关（2026-12-10 之前名单里只有绳子）。"连实心的面"做不到，见「和 JE 的出入」。
  `tests/test_rope_block.py` 守着；`McdkRopeTest.mcdk_test_rope_connect` 摆铁栏杆、玻璃板、墙、石头读选取框：2026-12-10 实机挨着铁栏杆、玻璃板、墙的那根
  读回 (0, 0, 0, 9, 16, 16)（往北、南、西伸臂），只挨着石头的 (7, 0, 7, 9, 16, 9)，服务端算选取框认 `is_connect`。截图里挨着铁栏杆 / 玻璃板 / 圆石墙的绳子往三边伸了臂，没有人凑近看过。
- 绳子系在钟上（对照表 A-207）：JE 上面是钟时 `TIED_TO_BELL`，多画 `rope_bell_tie`（中间那根往上伸进钟那一格 6 像素）。绳子的样子是网易方块模型，骨骼的 `enable`
  只有 `query.is_connect`（Strata 知识库：引擎求 `enable` 时只给邻居、位置和朝向，语料里全是 `is_connect`），读不到"上面是钟"这种方块态，也分不出上面是钟还是绳子。
  做法：钟进名单，模型多一段 `bell_tie`（JE 的那一段，x、z 各收进 1/16 像素），`enable` 是 `query.is_connect(1)`——上面是钟时露出来；上面是绳子时整个藏在那一节绳子
  中间那根柱子里（柱子用的贴图第 7、8 列每一行都不透明，收进去的 1/16 像素让两个面不重合、不闪）。代价：上面是玻璃板、铁栏杆这些名单里的方块时这一段伸进它们那一格
  （玻璃板透明，看得见）；旁边挨着钟时也往钟那边伸臂、选取框也伸过去（JE 不伸）——2026-12-10 主会话接受了，记在「和 JE 的出入」。
  2026-12-10 实机截图：钟下面挂的绳子顶上那一节接上了钟；没有人凑近看过。
- 稻草捆、稻米捆的朝向（`Straw.OnBalePlaced`，`Shared/Rules/BaleFacing.py`；对照表 A-161）：JE 的稻草捆是原版 `RotatedPillarBlock`（axis = 点的那一面的轴：
  点顶 / 底竖着、点侧面横着），稻米捆 `FACING` = 点的那一面（六个朝向）。这边原来两个都是 `netease:face_directional`（四个水平朝向、按玩家朝向定，样子只有顶面 /
  底面的贴图跟着转），2026-12-10 换成新管线（1.21.90 格式、`minecraft:geometry.full_block` + 每个状态一条 permutation 的 `material_instances`，和榻榻米一样）：
  方块态 `arris:axis`（`y` / `x` / `z`）、`arris:facing`（`up` / `down` / `north` / `south` / `west` / `east`），取值表的头一个是缺省（竖着 / 朝上）；放下以后
  `EntityPlaceBlockAfterServerEvent`（`face` 是被点的那一面）照它写。样子由 `tools/gen_bales.py` 照 JE 的方块状态和原版的 `cube_column` / `cube_column_horizontal` /
  `cube_bottom_top` 生成（换算和 `gen_tatami.turnedLook` 是同一套，转好的贴图 `*_cw90 / 180 / 270`），`tests/test_bale_look.py` 不走生成器、把每个状态六个面的每个像素
  对回 JE 模型上那一点再比 JE 的贴图。别的属性换成新写法、数不变（摔落减伤的 `netease:on_before_fall_on`、挡光 15、抗爆、锄、可燃 60 / 20、燃料、掉落 `set_data 0`），
  `blocks.json` 只留声音。旧存档：存档里的捆记着方块态 `direction` 和 val（aux 0..3），**引擎读档按 aux 拆进新方块态**——自定义状态按名字降序从低位排，
  多出来的 `arris:legacy_direction`（名字最大、四个值，占 aux 最低两位；样子不看它，新放的一直是 0）接住旧的 0..3，`arris:axis` / `arris:facing` 那几位是 0，
  也就是竖着 / 朝上；只是旧的捆顶面 / 底面的贴图不再跟着原来的朝向转。2026-12-10 实机（`McdkBaleTest.mcdk_test_bale_old_read`：改之前的版本摆两种捆各 aux 0..3、
  存盘，换这一版完整重启）：8 块都竖着 / 朝上，`legacy_direction` 读到 0, 1, 2, 3, 0, 1, 2, 3，aux 还是 0..3。所以 `arris:legacy_direction` **不能去掉**，
  名字也不能改得比另外两个小：没有它，旧的 aux 1..3 落进 `arris:axis` / `arris:facing` 的位，旧捆一进世界就躺倒、侧过去
  （`tests/test_bale_facing.py` 的 `testOldSavesStayUprightThroughTheLegacyState` 守着；见 `BaleFacing` 的说明）。
  游戏内自检 `Server/Debug/McdkBaleTest` 2026-12-10 实机：引擎放下点六个面读回来的方块态都对（稻草捆点上下 y、南北 z、东西 x，稻米捆朝着点的面）；
  挖掘时间空手 0.75、铁锄 0.12，`solid` True、挡光 15，和旧写法一样（新格式里 `netease:tier` 管用）；`GetBlockAuxValueFromStates` 给"稻草捆横着 x"4、"稻米捆朝北"8。
  同一天 `McdkBaleFallTest`（简单难度）10 格高摔在石头上 7 点、两种捆上各 2 点：新格式里 `netease:on_before_fall_on` 照样起作用。
  截图里稻草捆三种、稻米捆六种朝向的样子各不相同、端面在对的那一面；没有人凑近看过。
- 稻草捆、稻米捆的摔落减伤（`RopeAndNet.OnFallOnBale`，`Shared/Rules/BaleFall.py`；对照表 A-159），照 HayBlock / RiceBaleBlock.fallOn：`causeFallDamage(距离, 0.2F)`，
  伤害 = ceil((距离 − 3 − 跳跃提升) × 0.2)（float 运算；跳跃提升 = 效果的 amplifier + 1）。两个方块的 JSON 开 `netease:on_before_fall_on`，
  事件里把 `fallDistance` 换成"引擎照它算出来正好是 JE 那个伤害"的距离（3 + 跳跃提升 + 伤害 − 0.5；伤害不到 1 的原样给）：引擎自己按 ceil(距离 − 3 − 跳跃提升) 算
  （Strata 知识库读的 `Player::causeFallDamageToActor`，式子里还乘着一个没认出来的数，当它是 1）。不学原版干草块的"距离 × 0.2"：那样算出来是 ceil(0.2 × 距离 − 3)，
  摔 10 格 JE 掉 2 点、它 0 点。2026-12-09 主会话实机（`Server/Debug/McdkBaleFallTest.py`：玩家生存模式从 10 格高摔下）：石头掉 7 点（= ceil(10 − 3)），
  稻草捆、稻米捆各 2 点。跳跃提升那一项（引擎减的是等级还是 amplifier）没量。
- 炉灶右键放食物（`Stove.OnServerStoveItemUse`，`ServerItemUseOnEvent` 优先级 10），照 AbstractStoveBlock.tryToPlaceFoodItem（java:130-142）：上面盖住了、
  手里的东西没有营火配方都是安静地 PASS——不提示、不置 `ret`、不占交互冷却，手里的东西照常用出去（往灶顶搭方块、倒水；2026-12-09 之前两种都弹一句提示，
  对照表 B-022、B-023，那两句也删了）；潜行拿着东西时原版不调方块的 use（`ServerPlayerGameMode.useItemOn`），不放（对照表 B-016；点火 / 灭火原来就判了潜行）。
  `tests/test_classic_stove_use.py`、`tests/test_stove_unlit.py` 守着。
- 炉灶上面盖没盖住（`Stove.covered` → `Shared/Rules/StoveCover.covers`；对照表 B-024）：JE 的 isStoveTopCovered（java:206-211）看上面那格的形状（`getShape`，选取框那一套）
  和烤架区 `box(3, 0, 3, 13, 1, 13)` 有没有交集。这边读引擎的 `GetBlockClip`（选取框的包围盒，世界坐标，`BoardSupport.boxOf` 换成相对那一格）：上半砖、合着的上半活板门、
  开着的活板门（贴在一边的薄板）、门碰不到，烤架上的东西留着、照样放得上去；下半砖、地毯、一层雪、火把、锅、煎锅、砧板碰得到。名字就说不盖的（空气、液体、光源方块、
  结构空位）不去问选取框；火按名字算盖住（JE 的火是贴地一层，基岩版火的选取框没量过）。游戏内自检 `Server/Debug/McdkStoveCoverTest` 在炉灶上摆一排读回来
  （2026-12-09 实机：上半砖 0.5 ~ 1、合着的上半活板门 0.8175 ~ 1、开着的活板门 x 0 ~ 0.1825、结构空位不算盖住，下半砖、地毯、铁轨、火把、厨锅算，各自的盒子都读得回来，
  和 JE 的判断都对得上；点着的炉灶上摆火、摆一层雪，摆上去立刻就没了，这两样量不了，自检里标成跳过）。前置包的炉灶站点（`Compat/Diegesis/GrillView`、`GrillOpen`、`GrillLogic`）
  这一版没动、只传名字，仍是"除了空气、液体都算"：上半砖底下的炉灶经典玩法能放、站点不开（见「和 JE 的出入」）。`tests/test_stove_cover.py` 守着。
- 炉灶烫伤（`Stove.OnStandOnStove`，`Shared/Rules/StoveBurn.py`），照 AbstractStoveBlock.burnEntitySteppingOnStove：站在点燃的炉灶上，
  碰撞盒碰到烤架区（`Block.box(3,0,3,13,1,13)` 平移到炉灶上面一格）、没潜行、是生物、脚上没有冰霜行者（鞋子附魔里没有 `EnchantType.FrostWalker`）就受 1.0 点伤害（半颗心），
  之后照无敌帧（10 刻，和 JE 的 invulnerableTime 一样）每 0.5 秒扎一下：事件每刻都来、每刻都判，可只按这个周期才真调引擎的 `Hurt`
  （`StoveBurn.HurtPacer`：每个实体距上一次调满 10 次站立事件，或者墙上时间满 0.5 秒；记录按实体存，`EntityRemoveEvent` 来了丢掉）。
  站立事件一刻两次（第八轮实机），数满 10 次是第 5 刻：那一次真调被引擎自己的无敌帧挡掉，第 10 刻那次才扎得进去，掉血照旧 10 刻一下
  （真调 `Hurt` 2 秒 8 ~ 9 次）；没改成数满 20 次，免得正好第 10 刻才调、撞上引擎的无敌帧还没过，成了 20 刻一下。
  每次站立事件只判便宜的几条（`StoveBurn.hotFloor`：烤架区、潜行、防火），冰霜行者到真要扎的那一刻才读脚上那件（`Stove._frostWalker`：
  `GetEntityItem(ARMOR, 3)`，看物品字典的 `enchantData`）：以前每个踩炉事件都调 `GetEquItemEnchant(3)`，脚上没东西时引擎每调一次往调试日志写一行
  `get_item_damaged_value_by_equ armor item none`（2026-12-17 第七轮 A 局、第八轮：4 秒 322 / 328 行，正好是玩家、猪的踩炉事件数；先以为是 `Hurt` 写的，第八轮对上了数才认出来）。
  `GetEntityItem` 和别的读法（`GetPlayerItem`、`GetPlayerAllItems`）空脚时写不写这一行还没量：探针 `Server/Debug/McdkBootsReadTest`（每种连读 50 次，
  前后数 Debug_Log 里的行数）。点燃的炉灶 JSON 带 `netease:on_stand_on`（熄灭的 `arris:stove_extinguish` 是另一个方块，不带），
  事件 `OnStandOnBlockServerEvent` 在 `ModServer.py` 里挂了监听（第 31 个）。点燃亮度 13、硬度 2.0（copy BRICKS）也照 JE 改了。
  - 伤害类型：JE 的 `stove_burn`（死亡信息 `death.attack.farmersdelight.stove`：%1$s被烤的酥脆）基岩版给不出。引擎的死亡信息是 `ActorDamageSource::getDeathMessage` 按 cause 查固定的表，
    `magma`、`custom` 等表外的 cause 一律落到 `death.attack.generic`（"死了"），网易的 `Hurt(…, "custom", customTag)` 只是给伤害事件打个标记、不改消息，也没有找到换死亡消息的接口。
    JE 的 stove_burn 不在 `is_fire` 标签里（FD 的 `damage_type/stove_burn.json` 一个标签都没有）：抗火药水挡不住、火焰保护不加成，护甲、普通保护照常减伤，没有攻击者、不击退。
    2026-12-10 之前取的是 `magma`（JE 里岩浆块的 hot_floor 正是这个脚感），主会话实机量过：有抗火效果时一点不掉（对照表 B-032）。现在是 `campfire`（`Stove.BURN_CAUSE`）：
    引擎的"火焰伤害"（`fire_immune` 的免疫、抗火、火焰保护都按它）只认 `fire`、`fire_tick`、`lava`、`magma`（Strata 引擎研究 `17_entity_combat/damage.md` §1.1，读的 3.9 的代码；
    `StoveBurn.FIRE_CAUSES`），`campfire` 不在里面，所以 JE 的 `fireImmune()` 那一条换成自己判：实体现在的组件（`CreateEntityEvent(id).GetComponents()`）里有没有
    `minecraft:fire_immune`，按实体类型记一次（`StoveBurn.FireImmunity`）。2026-12-10 主会话实机（游戏内自检 `Server/Debug/McdkStoveBurnTest`，ok）：
    不带抗火站 2 秒玩家掉 4、猪掉 5、炽足兽 0，带着抗火再站 2 秒玩家 4、猪 4、炽足兽 0，伤害探针记到的 cause 全是 `campfire`、每次 1.0——抗火挡不住 `campfire`，
    `GetComponents` 读得到炽足兽的 `minecraft:fire_immune`，`Hurt` 认 `"campfire"`。没量的：盔甲减不减它（那次没穿盔甲）、`campfire` 致死时引擎给哪句死亡信息（照引擎的）。
- 炉灶顶面的图转了半圈（`rp/textures/blocks/stove_top_cw180.png`、`stove_top_on_cw180.png`，`tools/gen_stove_tops.py` 照 JE 的图转的，会动的每帧各转各的；
  没转的原图不进包）：JE 的炉灶顶面那张图的上沿朝炉口，引擎给带朝向的旧格式整格方块贴顶面时朝背面，四个朝向都差半圈，见「引擎坑」。底面、侧面两边一样。
  `tests/test_stove_tops.py` 把四个朝向六个面每一帧逐像素和 JE 比。会动的两张照 JE 的 `.mcmeta`（`rp/textures/flipbook_textures.json`）：灶面 8 刻一帧、往下一帧混，
  火口 3 刻一帧、不混——`blend_frames` 引擎缺省是混的，不混要写 `false`（原版的 `flipbook_textures.json` 有 18 项这样写）。
- 点着的炉灶自己的火（`Client/StoveFlame.py`，概率和位置在 `Shared/Rules/StoveFlame.py`），照 FD 的两段客户端代码：`StoveBlock.animateTick`（java:38-55）点着时每次在正面
  （FACING 那一侧 0.52 处）随机高度 0 ~ 6/16、另一个水平方向 ±0.3 放一颗烟一颗火，1/10 的概率响 `block.stove.crackle`（FD 的 `sounds.json` 指到原版 `block.campfire.crackle`，音量音调 1）；
  `StoveBlockEntity.addSmokeParticles`（java:24-46，客户端方块实体每刻）灶上每件东西每刻 20% 的概率在头上（y + 1，位置同 `DefaultStoveRenderer` 画它的）冒 3 颗烟，
  HoD 的 `StoveSmokeMixin` 在炉灶站点显示时取消这一段。基岩版：点着的 `arris_stove.json` 写 `netease:block_animate_random_tick`（`trigger_rate` 1.0：动画刻每次轮到这座炉灶都发
  `BlockAnimateRandomTickEvent`，JE 也是每次轮到都放）和 `netease:block_entity.client_tick`（`ModBlockEntityTickClientEvent` 每秒 20 次，对上 JE 每刻一次）；熄着的孪生方块两样都不写（JE 都只在 LIT 时）。
  正面朝哪读 `Shared/Rules/StoveFacing`（aux 只经 `Placement.directionOfAux` 读），灶上哪几格有东西读 `Client/BlockItems.itemsAt`（经典展示记着的最后一份内容），
  炉灶站点登记了（`GrillClientLink` 这一步调 `StoveFlame.muteItemSmoke`，和 `StoveScenes.enable` 同一处）就不放灶上东西的烟，火口的火星和噼啪照放（`animateTick` HoD 不碰）；粒子离玩家超过 32 格不放（JE 的 `addParticleInternal`）。
  粒子是自带的 `arris:stove_flame` / `arris:stove_smoke`（`rp/particles`，照原版 `basic_flame` / `basic_smoke` 的外观，改成放一次出一颗）。
  JE 的 `animateTick` 离得近的方块每秒大约被轮到两三次，引擎的 `trigger_rate` 最高 1.0 时官方文档说 16 格内"几乎每秒触发一次"，所以火口的火星和噼啪的频率可能比 JE 低，实机看了再定（要加密只能一次事件放几对，`trigger_rate` 已经是上限）。
- 外加 `tests/test_event_wiring.py`：服务端每个 `registerHandler` 的事件在 `ModServer.py` 里都要有人监听（把 ModServer 照着跑一遍看，`tests/modserverkit.py`）；需要触发组件的事件，方块 JSON 里要带那个组件。

待实机验证（写完这一版时没进过游戏）：

1. 篮子：扔进篮子的掉落物被吸进 0 号格、附魔 / 命名物品数据不丢；同种补满再进下一格；两个篮子上下叠放时一个掉落物只进一个；
   接红石（拉杆贴着篮子，或旁边放红石块）停吸、断开 0.2 秒内恢复；篮子上面一格里的掉落物（比如放块地毯 / 半砖挡着让它浮在那）被轮询吸走；
   27 格满堆不吸；只剩一格半堆时吸一半、剩下的原地留一个掉落物；`/setblock` 出来的篮子也吸（活塞推不动篮子，见「活塞推不动带方块实体的方块」）；`GetBlockPoweredState` 对非实心的篮子是否如实回答。
2. 卷绳子：潜行空手右键绳子卷掉最下面一节、背包 +1、不掉落、有拆绳子的声音；点中间一节也是拆最下面；背包满了什么都不发生；创造模式不给；冒险模式不行；不潜行空手敲钟，手里拿东西不敲；
   潜行时 `ServerBlockUseEvent` 是否照来（原版容器潜行空手能开，绳子应同理）。
3. 安全网：从 10 / 30 格落下不掉血、弹起约落差的三分之一（玩家）；潜行落下照常摔且不弹；牛 / 掉落物也弹（掉落物更高）；
   `SetPlayerMotion` 的单位按"格/刻"用，弹得过高或过低就要重标定 `NetBounce`。
4. 炉灶：`netease:on_stand_on` 让 `OnStandOnBlockServerEvent` 每刻来两次（对玩家和怪都来；2026-12-17 第八轮实机：2 秒 80 ~ 84 次）；站在点燃的炉灶中央每 0.5 秒掉半颗心，潜行不掉，穿冰霜行者不掉，站在熄灭的炉灶上不掉，
   烈焰人 / 岩浆怪不掉；死亡信息是引擎的"死了"；点燃后亮度 13。
5. 炉灶的火（要完整重启游戏：`arris_stove.json`、两个新粒子）：站在新放的点着的炉灶旁，火口那一侧（四个朝向都试，包括从背面看）有火星和烟往上飘、偶尔营火噼啪声，熄着的炉灶什么都没有；
   `BlockAnimateRandomTickEvent` 的 `auxData` 是不是方块的朝向状态；火口火星的疏密合不合手感（对照 JE）。没装前置包（或 HoD 配置里关了炉灶站点）时灶上放生肉，每件头上一阵阵黑烟；
   装了前置包时那圈黑烟没有。`client_tick` 要新放的炉灶才有（旧存档里的炉灶没有灶上东西的烟，点火 / 灭火换一次方块后有）。

## 榻榻米垫与绳栅栏（对照 JE）

- 长榻榻米垫（JE `TatamiMatBlock`，像床的两格方块）是两个方块：`arris:tatami_full_mat`（脚，物品就是它）和 `arris:tatami_full_mat_head`
  （头，技术方块，不进创造栏），模型和 JE 的 `tatami_mat_foot` / `tatami_mat_head` 一一对应（odd / even 顶面、inner 接头面）。
  放置在 `Server/TatamiMats.py`：`ServerItemUseOnEvent` 里自己放两格并取消引擎的放置（`ret`，同 `WildCrops` 的做法），朝向用玩家的 yaw
  （`Placement.facingOfYaw` -> `directionOfFacing`，direction 的编号见官方文档：south 0、west 1、north 2、east 3，方块前面朝向玩家），
  头在放置者面朝的方向；头那格要能被顶替（空气、草、水……）、两格下面都不是空气，放不下什么都不做。点到砧板、厨锅、煎锅、炉灶、橱柜、篮子、
  展示框这些自己会处理右键的方块时不放、不抢交互冷却，潜行才放（JE：方块的 use 优先；短垫子由引擎放，这个先后引擎自己会排）。
  拆：不挂拆除事件，两个方块都开 `netease:neighborchanged_sendto_script`，一半变成别的方块，另一半在邻居变化里静默清掉（不掉落、不通知邻居）；
  掉落全交给被拆那一半的战利品表（两半共用 `loot_tables/tatami_full_mat.json`，掉一个 aux 0 的长垫子；2026-12-07 之前脚没写表、掉自己，物品带着朝向的 aux），
  所以整张只掉一个、创造模式一个不掉。两半和短垫子都会被流水冲掉（`netease:water_destory`，JE 2 像素高不算实心；短垫 2026-12-09 实机被冲掉、掉出自己，长垫没量）。脚下变空气时先静默清掉另一半，
  再把这一半以"销毁"（`SetBlockNew` 第三个参数 1）清掉，同样只掉一个；短垫子也走这一条（JE 的 `canSurvive`），放置时下面是空气会被取消。
  与 JE 的差别：两半都 `break_on_push`（被活塞推会碎成一个掉落物；JE 里长垫子能被推，推一半会留下一个孤零零的头）。
- 榻榻米方块（JE `TatamiBlock`）像床一样**两两配对**，不是连成一片的连接纹理：一对拼成一张两格长的榻榻米（接缝没有边框、席纹接得上），两头是正方形的单块，
  没配对的六面都是单块；每块只看 FACING 那一格，没有对角、也不看别的邻格。方块态 `arris:tatami_facing`（网易 Facing 枚举 0 下 1 上 2 北 3 南 4 西 5 东，
  缺省 0 = JE 的缺省 DOWN）+ `arris:paired`，规则在 `Shared/Rules/TatamiPair.py`。放下（`Server/TatamiPairs.py`；`EntityPlaceBlockAfterServerEvent` 的 `face`
  是点的那一面）：FACING = 点的面的反方向；玩家没潜行、点的是没配对的榻榻米时两块配对、FACING 互指；另一半不再是榻榻米时剩下那块拆开（邻格变化，
  FACING 不变；活塞推着走、还在路上的 `minecraft:moving_block` 不算没了——JE 推一整对时先落地的那块会把自己拆开，是 JE 的毛病）。
  样子全靠 permutations：`tools/gen_tatami.py` 照抄 JE 的方块状态和模型（顶点 UV、面的 rotation、方块状态的 x / y 转动）算出 12 个状态六个面各贴哪张图、
  转几个直角，换到基岩 `full_block` 的面坐标（底面和 JE 差 180°），写 12 条互斥的 permutation、转出 9 张转角图（3 张原图的 4 个转角都用得到）；
  改了 JE 数据或贴图就重跑，`tests/test_tatami_gen.py` 查生成物是不是最新的、抄的 JE 数据和 `.refs` 里的原文件对不对，`tests/test_tatami_block_look.py`
  把一对两块同一面的图按基岩的面坐标拼起来逐像素比 JE 的整张长垫。方块 JSON 是 1.21.90 格式（几何 + 材质实例的新管线），`blocks.json` 只留声音；
  战利品表 `loot_tables/tatami.json` 掉一个 data 0 的榻榻米（不写时掉的物品带着方块态的 aux）。
  旧存档：自定义方块态按名字降序从低位排进 aux，`arris:tatami_facing` 占低 3 位、`arris:paired` 第 4 位（实机 `GetBlockAuxValueFromStates`：aux = 朝向 + 8 × 配对），
  改成方块态之前放下的榻榻米（aux 是 direction 0..3）读出来都是没配对的；假日创造者实验玩法的存档里 aux 8 / 12 的会读成"配了对"，旁边一有方块变化就理顺。
  /setblock、结构放出来的是缺省状态（朝下、没配对）。实机核过（2026-11-18）：竖着、南北、东西三种配对的样子（接缝处没有线）、真右键放置配对、潜行放置不配、
  第三块配不走已经配了对的、拆一半另一半拆开、掉落、创造模式中键取方块（都是 aux 0 的榻榻米）、重启后方块态原样。
- 榻榻米合成照 JE 四条无序配方（方块 -> 2 长垫、2 短垫 -> 1 长垫、1 长垫 -> 2 短垫、2 长垫 -> 1 方块），原来基岩版自加的"方块 -> 4 短垫"去掉了。
- 绳栅栏（JE `RopeFenceBlock`）没有脚本：连不连邻居靠方块 JSON 的 `netease:connection`（按标识符列名单）和模型 / 碰撞盒里的
  `query.is_connect(面)`（2 北 3 南 4 西 5 东）。名单 = 实心整格的原版方块（引擎方块表里形状是整格的，去掉树叶、屏障、南瓜、西瓜、潜影盒这些
  JE `isExceptionForConnection` 的例外，约 490 个）+ 本模组的整格方块（箱子、橱柜、草垛、榻榻米、沃土、炉灶……）+ 绳栅栏自己和它的门。
  所以不连原版栅栏 / 墙 / 玻璃板（JE 里它们的面不是实心的，原版栅栏还被 mixin 明着拒绝），别的模组的实心方块也不连（名单是静态的）。
  碰撞盒是 JE `CrossCollisionBlock(1, 1, 16, 16, 24)`：中间柱 + 四条臂，选取框高 1、碰撞高 1.5（`netease:aabb` 的 `max` 能写到 2）。
- 绳栅栏门（JE `RopeFenceGateBlock`）是两个方块：`arris:rope_fence_gate`（关着）和 `arris:rope_fence_gate_open`（开着，不进创造栏，
  没有碰撞、`netease:pathable`），右键由 `Server/RopeFences.py` 换成另一个并写回朝向（`Shared/Rules/RopeFence.toggleGate`：从门背面开会先转向，
  和 JE `FenceGateBlock.use` 一致），声音是 `leashknot.break`（打开）/ `leashknot.place`（关上），即 JE 的 `entity.leash_knot.*`，
  在方块中心、音量 1.0、音调 0.9~1.0 随机（`RopeFence.soundPitch`）。
  两个都用 `loot_tables/rope_fence_gate.json`（掉 aux 0 的关着的门；关着的 2026-12-07 之前没写表，物品带着朝向的 aux）。
  两侧都是墙时模型换成"在墙里"的样子（JE `in_wall`，这里按"两侧都是墙"，名单是原版的 26 种墙）。门的碰撞 / 选取框写在 `direction`
  未旋转的坐标里，引擎随朝向转（2026-12-09 实机，`Server/Debug/McdkBlockPropsTest` 的 shapes 一项：aux 0 / 2 读回来选取框 0..16 × 0..14 × 7..9、
  碰撞 0..16 × 0..24 × 7..9，和 JSON 一样；aux 1 / 3 转成 7..9 × 0..16）。
- 模型里的零厚度片（栅栏的臂、门的布）用一个面双面渲染：栅栏臂贴图左右镜像对称，所以背面和 JE 的另一个面完全一样；门的布两面颜色略有差别，
  所以北、南各出一片并错开 1/16 像素（网易模型坐标的最小刻度）。
- 背包里：JE 两样都是立体的。门不写 `item_texture`，引擎画缩小的模型，和 JE 一样（2026-12-20 以前画的是正面那张图，左下角还带着柱子顶面用的那一小块）。
  栅栏当物品画时四面都算没连上，只剩中间一根细柱子，所以留着照 JE `rope_fence_inventory` 的正面拼的那张图。
- 含水：绳栅栏 2026-12-10 写上了 `netease:water_source`（JE `RopeFenceBlock` 是 `CrossCollisionBlock`，会含水），门不含水（原版 `FenceGateBlock`），
  见「方块 JSON 照 JE 的方块属性」的含水一条。
- 没做的：拴绳（JE 的 `use` 里 `LeadItem.bindPlayerMobs`）、红石开关门、栅栏只连"门轴向对得上"的门（现在连所有朝向）、
  JE 放置门时"任一侧是墙就画墙里的样子"（现在只认两侧都是墙）、`fences` / `fence_gates` 标签、`combination_step_sound_blocks` 标签。

待实机验证（写完这一版时没进过游戏；Strata 沙箱已把放置、邻居变化、开关门的脚本跑过一遍，模型也出过图）：

1. 长垫子：右键地面两格一起出现，头在面朝方向；四个朝向下头的位置对、两个接头面贴在一起、顶面 odd / even 接得上（若头出现在反方向，改
   `Placement.directionOfFacing`）；引擎自己没有多放一个脚（`ret` 取消了方块物品的放置）。
2. 头那格被占 / 下面是空气 / 点的是草 / 冒险模式 / 按住右键：分别什么都不放 / 放进草那格 / 不能放 / 不连放；拿着长垫子点橱柜、厨锅
   这些：开界面而不是放垫子，潜行才放。
3. 拆脚、拆头（生存、创造）、活塞推、爆炸、`/setblock air`：另一半跟着没，生存只掉一个；脚下方块被拆整张碎、掉一个；短垫子同理，
   也不能放在悬空的格子。创造模式中键点头方块拿到的物品能当长垫子放。
4. 栅栏：`netease:connection` 里写 `minecraft:` 开头的名字能连上（碰撞盒的 `enable` 也能）；碰撞高 1.5 挡得住跳；相邻原版栅栏 / 墙 / 玻璃板
   不连；两个栅栏、栅栏和门相连；栅栏物品图标。
5. 门：东西向的门碰撞盒 / 选取框跟着转（若不转，门要拆成东西两个方块）；两侧是墙时的样子；开关的模型、朝向、声音；开着的门能走过去、能点中关上；
   关着的门 1.5 高挡得住；门布的两片没有闪烁。
6. `netease:fuel`（长垫子 / 栅栏 / 门 10 秒，榻榻米 20 秒，短垫 5 秒，绳子 10 秒）在熔炉里的时长（200 刻 = 10 秒，榻榻米 400 刻）。

## 砧板和站点的几处补齐（2026-11-19，对照 JE）

- **板上插着的工具照 FD 的 `IsItemCarved` 认**（`CuttingBoardBlockEntity.isItemCarvingBoard`：只有 `carveToolOnBoard` 置真，`removeItem` 清掉）。原来靠推断（板上有、切不了、却是能插的工具），
  平常放上去的工具也会立起来。现在是方块实体数据里的 `isItemCarved`（`BoardStation.CARVED_DATA`）：1 插着 / 0 躺着 / 没有 = 不知道（板空着，或加这个标记之前的老存档——只有这时才照老办法推断，
  `BoardStation.Env.isCarving(item, flag)`）；读写在 `Server/Helpers/BoardDish.carvedOf / setCarved`。放上去写 0、插进去写 1、取回和切完最后一件清掉。站点的数据和世界展示的载荷里是 `carved`
  （`BoardLogic.setBoard(item, carved)`、`Helpers/BlockItems.PublishBoard(.., carved)`，客户端 `Client/BlockItems`；HoD 的 `BoardPlace.Placed.carved` 只有 `carve` 是真）。
  经典玩法补上了 JE 的 `ToolCarvingEvent`（`Server/CuttingBoard._carveWhenSneaking` / `carve`）：潜行着拿能插的工具（有材质等级的工具、三叉戟、剪刀）对着**空**板使用就插进去，响插工具的那一声，
  创造模式手里的留着；潜行拿着东西时引擎不发方块使用，所以挂在 `ServerItemUseOnEvent` 上。插着工具的板拿着东西点它什么都不做（放不上去、也切不了，JE 的 `canAddItem` / `processStoredItemUsingTool` 开头就返回），空手取回。
  实机（3.10.0.467018，`d:/tmp/mcdk-multi/checks/chk_batch1119.py carve`、`chk_carve_input.py`）：投递的 Shift 按住 + 右键，铁刀插进空板——标记 1、创造模式手里的刀还在、客户端画一件立着的、没有开站点；
  取回后标记清掉；平常放上去的铁剑躺着（标记 0）；区块卸载再加载标记还在、空板重新加载不报错。
- **空手取回进背包**（对照表 B-165）：JE 的 `CuttingBoardBlock.use`（java:63-74）`player.getInventory().add`——先叠到背包里同种的格子上，叠不上放第一个空格；
  2026-12-09 之前一律塞进主手。现在交给 `Helpers/Player.GiveOrDropItem`（引擎的 `SpawnItemToPlayerInv`，放不下掉在脚下；JE 放不下的那一部分就没了），
  整件还回去（`ItemData.restored`：附魔、耐久、改名）。引擎放进第一个空格（2026-12-09 实机：选中第 3 格、第 0 格空着时进了第 0 格；生存模式取回 5 个卷心菜、
  选中的第 0 格就是第一个空格，进了手上——和 JE 的 `getFreeSlot` 一样）；叠不叠到同种上没量，2026-12 实机写测试时撞见过它会把同名不同 aux 的并成一叠
  （砧板上很少有带 aux 的东西）。取回的声音照旧 `hit.wood` 0.25 / 0.5，创造模式不给。`tests/test_classic_cutting_board.py` 守着；
  进了背包哪几格由游戏内自检 `McdkClassicUseTest` 的 board 一项读（生存模式下点，选中的第 4 格空着、第 0 格是第一个空格；`tests/test_classic_use_selftest.py` 离线跑它）。
- **经典玩法切一件飞的碎片照 JE 的大小和运动**（2026-12-10，对照表 B-171 的那一半；贴图做不到，同 B-171）：JE 的 `CuttingBoardBlockEntity.spawnCuttingParticles`
  是 `sendParticles(ITEM(这件东西), 板中心 (0.5, 0.2, 0.5), 5 颗, 散 0.1, 速度 0.05)`——每颗起点加各轴高斯 σ 0.1、给的速度各轴高斯 σ 0.05 格/刻（1 格/秒）；
  碎片是原版的 `BreakingItemParticle`：`Particle` 自带的那一份速度（和方块碎屑一样的随机方向、1.2 ~ 3.6 格/秒、向上 2 格/秒）乘 0.1 再加给的速度，
  所以主要是各方向 1 格/秒的随机、向上只有 0.2 格/秒；重力、阻力、寿命（0.2 ~ 2 秒）、大小（半边长 0.05 ~ 0.1 格）和方块碎屑同一个 `Particle`，颜色不压暗。
  这边 `Shared/Rules/ItemCrumbs`（起点、个数、散布、给的速度）+ 粒子 `arris:item_crumbs`（`rp/particles/arris_item_crumbs.json`：除了速度乘的 0.1、加上给的速度，
  和「盛菜、吃派、切派、收菌落的碎屑」的 `arris:block_crumbs` 一样，高斯换成同样标准差的均匀分布），客户端 `Endpoints.PlayCrumbs` 按这件东西的颜色
  （`FoodColors`，没有记录的 `ItemCrumbs.DEFAULT_COLOR`）染，只给离起点不到 32 格的玩家放（JE 的 `sendParticles`，`BlockCrumbs.inReach`）。
  2026-12-10 之前借的是站点的细屑 `arris:board_dust`（半边长 0.0047 ~ 0.0094 格，JE 的十分之一；写死向上 1.2 格/秒、散布也小一半）；站点自己的碎屑照旧用它。
  `tests/test_board_crumbs.py`（JE 的数从 `.refs` 的源码读回来对、粒子文件对 JE、和方块碎屑同一套物理、客户端端点）；游戏内自检 `Server/Debug/McdkBoardCrumbsTest`
  （摆砧板、放 2 个卷心菜、拿铁刀真点一下，记下发出去的那一阵，`puff` 再发一遍好截图；`tests/test_board_crumbs_selftest.py` 离线跑一遍）。没进过游戏，新粒子要完整重启。
- **花、野生作物、蘑菇和菌、整盘的大菜这些方块物品在砧板上、手上照 JE 画成平着的图**（`Shared/Data/FlatBlockItems.FlatBlockItems`，39 件）：JE 看物品模型立不立体，它们是一张图（`item/generated`）；
  基岩版的物品类型却都是 `block`，没列的一律当方块立着。该列哪些从四个站点的配方推：砧板切的和切出来的、厨锅的料、煎锅 / 炉灶烤的、砧板摆盘的料和做出来的，逐件查 JE 的物品模型
  （`tests/test_board_flat_blocks.py`，多了、漏了都会红）。2026-12-19 以前只推砧板的，厨锅的两种蘑菇、骨头汤的发光地衣和垂根、下界沙拉的两种菌漏了，拿在手上直直立着
  （第二十轮实机，影子是图标的形状：引擎画的本来就是平面图）；切竹篮切出来的竹子、附属包的厨锅配方用到的 5 种原版东西（两种菌索、缠怨藤、海泡菜、海草）一起补上。
  2026-12-20 再收六种整盘的大菜（`arris:*_block_stage0`，五种砧板上摆出来的、厨锅的填馅南瓜）：网易方块模型写了 `item_texture`，引擎就画成那一张图（附属包同样写法的面包、蛋糕、派、
  头颅挂饰第二十轮实机看过）；以前关着站点立在板上，拿在手上也直直立着。**推得出来而不收的**只剩漏斗（拆漏斗矿车切出来的），引擎把它画成什么没看过，照旧。
  引擎照方块物品的规矩把它们抬高 0.2 格画，摆的时候扣掉（`ItemPose.raisedShift`，`BoardStation.Env.isRaised` 说是不是这一类）。大菜是盘装的，物品类型两端都按食物算
  （`GetItemType` / `BoardInv.typeOf`），引擎那儿照样是方块物品，`isRaised` 按名字认——以前没认，做好的大菜在开着的站点里浮在板上 0.2 格。没开站时还在摆的层（下界沙拉的两种菌）也扣
  （`BlockDisplay.boardDishLayout`）。砧板不切的这 18 种躺在板上什么样还没进游戏看过（`Server/Debug/McdkFlatDisplayTest` 会摆出来；开着站点的样子要自己开站看）。
- **蘑菇丛在砧板上、手上照 JE 平躺**：JE 里蘑菇丛的物品是一张平面图（`item/generated`，贴图是 stage3 那张方块贴图），这里它是自定义几何的方块，掉落物以前是缩小的立体小模型、
  2026-12-19 起是一张立着的平图（`item_visual`，见「蘑菇菌落」），直接拿来画都躺不平。另做了两件只用来显示的平面物品
  `arris:brown_mushroom_colony_look` / `arris:red_mushroom_colony_look`（图标就是 `textures/blocks/<颜色>_mushroom_colony_stage3`，不进创造栏；`Shared/Data/FlatBlockItems.ShownAs` 是对照表），
  砧板上的那一件画成它（`BoardStation.shownItem`：站点里 `BoardThing`、世界里 `Client/BlockItems._layoutOf`），手上的经前置包的可选钩子 `shownAs`（`Compat/Diegesis/FlatSprites`）。板上存的、取回的仍是蘑菇丛本身。
  实机：红蘑菇丛放上板，客户端画的是那件平面物品（平躺的两片），取回后没有残留。`tests/test_colony_looks.py`。
  下游的方块物品经 `ext.registerFlatDisplay`（能力 `flat_displays`，2026-12-19；EXTENSION-API.md §6.9）写进同一张 `ShownAs`：下界乐事的两种菌落、蟹农的椰子换成各自的平面物品；
  写它自己的（玉米乐事的野生玉米：网易方块模型写了 `item_texture`，引擎已经画成抬高 0.2 格的平面图）和花、野生作物同一类（`BoardStation.drawnFlat`），摆的时候扣掉抬高。
  没登记的照旧当方块立着。下游的没有图标掩码，刀口线按整格算。`tests/test_extension_flat_display.py`；游戏内自检 `Server/Debug/McdkFlatDisplayTest`
  （登记的每一件和三块对照排成一排）。还没进游戏看过。
- **JEI 里的"砧板摆盘"分类**（HoD 的 `HandsOnJeiPlugin` + `AssemblyCategory`；`Compat/Jei/BoardAssembly.py`，纯规则在 `Shared/Rules/DishJei.py`）：只在联动着、砧板站点开着时登记
  （`JeiClient` 用 `HandsOnMode.whenDecided("client", ...)` 等判定）。一道菜一页：打底的那一样躺在板上（提示多一行"先放在砧板上"），别的层三个一排，箭头，成品；只差一个位置的几行并成一页、那个位置轮着显示
  （JE 的 `Ingredient`；`Dishes.DishList` 的 86 行并成 48 页）。界面是 `rp/ui/jei_farmers_delight.json` 的 `jeiBoardAssemblyRecipe`，位置照 HoD 的 `AssemblyLayout`。
  被拦的工作台配方（`DishCrafts`，配置 `remove_crafting_recipes`）同时从 JEI 里藏起来：arrisJei 新加的 `hideRecipes(藏的人, 配方种类, 判断)`（能力标志 `HIDE_RECIPES`；那一版之前的 arrisJei 上只多出分类、工作台配方照旧显示）。
  实机：分类登记上了；鸡蛋三明治的工作台配方藏起来了（不藏时 1 条）；苹果派两条里留下派切片拼回去的那条；配方页的控件在 `AssemblyLayout` 的位置上。
  按成品、按配料查都是懒加载（2026-12-17 起，不缓存）：查的那一刻照现在的 `DishList` 算，联机时表同步晚到的、下游之后才追加的摆盘菜也在
  （以前登记只做一次，它们不在 JEI 里）。`tests/test_dish_jei.py`、`tests/test_jei_board_assembly.py`。
- **JEI 砧板页上有概率的产物**（2026-12-09，对照表 C-313；JE `CuttingRecipeCategory`）：概率不是 1 的产物那一格画 JE 的格子纹底（`cutting_board.png` 的 slotChance，
  剪成 `rp/textures/ui/jeiFarmersDelight/slot_chance.png`，灰底换透明；产物格平时不画底，`CuttingBoard._draw` 每次重设，格子会被别的配方复用），
  悬浮文字最后多一行金色的 `jei.farmersdelight.chance`（`%s%%的概率`：JE 的 `%1$s` 这边写 Python 的 `%s`；网易的 label 吞单个 `%`，填好以后 `%` 写成 `%%`；
  不到 1% 写 `<1`，其余取整，`chancePercent`）。`tests/test_jei_cutting_chance.py`（假 JEI 和控件在 `tests/jeikit.py`）。没进过游戏：格子纹、金色那一行画出来什么样要人看；
  语言文件里的 `%%` 引擎读回来是不是原样没量（`Client/Debug/McdkJeiTest.mcdk_test_jei_texts` 报读回的原样和填出来的那一行；要是被折成了 `%`，那一行退回代码里的中文）。
- **JEI 的"分解"分类**（2026-12-09，对照表 C-314；JE `JEIPlugin` 第 40、48、77 行 + `DecompositionRecipeCategory`）：`Compat/Jei/Decomposition.py`，界面 `jeiDecompositionRecipe`
  （三个悬停区是 `jeiHoverTip`）。一条配方有机肥 → 沃土，分类图标是沃土；按沃土查来源、按有机肥查用途都是它（JE 里有机肥是这一类的催化剂）。页面 118 × 80、各格的位置照 JE；
  图是 JE `decomposition.png` 剪的（有图的 118 × 58 和催化剂那一格的底，灰底换透明，底板用这边的配方页底图）。中间三个小图标悬停各一句
  （`jei.farmersdelight.decomposition.light / fluid / accelerators`，字照 JE），下面一格每秒轮一样堆肥催化剂：方块标签 `farmersdelight:compost_activators` 现在的成员
  （`ItemTags.blocksOf`），JE 的一个方块在这边是几个方块的（有机肥四个阶段、沃土耕地干湿）画成玩家拿得到的那一个，9 样和 JE 一样；JE 那一格只画不查（RENDER_ONLY），
  这边的格子是普通的物品格，点了照样去查。这边堆沤的规则（`CompostRules`：露天、旁边有水、每个催化剂都加快）和 JE 一样，三句说明照用。
  `tests/test_jei_decomposition.py`。没进过游戏：页面画成什么样、三个悬停区、轮播要人看；`McdkJeiTest` 报分类登记上没有、两个查询各几条。
- **JEI 的物品说明页**（2026-12-17，对照表 C-316；JE `JEIPlugin.java:52-68`）：`Compat/Jei/IngredientInfo.py` 照 JE 登 16 次——面团、草秆、火腿、烟熏火腿、五把刀
  各一页（火腿两件同一句、五把刀同一句，`addIngredientInfoEach`），七种野生作物各和它的作物共用一页（卷心菜另加卷心菜叶、稻米另加稻穗，`addIngredientInfo`）。
  字是 JE 的 11 个键 `jei.farmersdelight.info.*`，两份语言文件照 JE `zh_cn.json` / `en_us.json` 第 365–375 行的原文（JE 的 `\n` 照写：引擎读语言文件时把
  反斜杠加 n 换成换行，Strata 引擎研究 JSONUI_TEXT_ENGINE §5.1）。只在新的 arrisJei（`INGREDIENT_INFO`）上登，旧版没有说明页。`tests/test_jei_ingredient_info.py`
  （字对着 `.refs` 里 JE 的语言文件）。没进过游戏：「信息」页签画成什么样、两段之间的空行。
- **只用来显示的物品在 JEI 里藏起来**（2026-12-19）：两种蘑菇菌落的平面物品、蛋煎到一半的三档小图标不进创造栏、玩家拿不到，arrisJei 读的是引擎加载的全部物品，
  会把它们放进"显示隐藏物品"；`Compat/Jei/Hidden.py` 照各附属包的做法登成强制隐藏（`addForceHiddenItems`，更老的 arrisJei 没有这个口就不登）。名单正好是行为包里
  不进创造栏的物品（`tests/test_jei_hidden.py` 照定义反推，再加一件没登会红）。下游登记的显示用物品由下游自己藏。还没进游戏看过。
- **JEI 几类的游戏内自检**（2026-12-17）：`Client/Debug/McdkJeiTest.mcdk_test_jei_pages()` 只读注册表，报烹饪、砧板、煎锅、炉灶、分解（联动上、砧板站点开着时
  加砧板摆盘）各登记了没有、照农夫乐事现在的表数出来该有几页（从 Shared 的表直接数，不经 `Compat/Jei` 的查法）、在每个催化剂上按 U 有几页、
  按 U 打不开的催化剂、每页按成品查不查得到它自己，炉灶那一类的蛋（站点在时 0 页）。新的 arrisJei 上按正式的口查（`getRecipeCatalysts`、`getAllRecipes`），
  另报营火上挂没挂煎锅和炉灶、放下的煎锅方块和熄着的炉灶有没有混进催化剂栏、C-316 的说明页每件查不查得到、堆肥表每条的概率；
  旧版上照"按用途给全部页"查（煎锅两个名字、熄着的炉灶都算），那四样报 `available: False`。
  `mcdk_test_jei_open(物品名, 类名)` 照按 U 那样真开一次界面（截图看完按 Esc 关）。离线跑一遍：`tests/test_jei_pages_selftest.py`（照 arrisJei 查法的假注册表
  `tests/jeikit.Jei`，旧版、新版各一遍）。
- **站点界面上的字按玩家的语言给**（`Client/Texts.py`）：我们自己写的字——四个站点触屏长按轮盘的七条条目（`arris_fd.hold.*`，条目带 `"key"`，前置包替它查）、厨锅的提示（`arris_fd.pot.*` 和 HoD 的键
  `handson_delight.pot.ready / cooking`）、食谱书页脚的秒数（`handson_delight.book.seconds`）、JEI 分类的名字和提示（`handson_delight.assembly*`）——进了 `rp/texts/zh_CN.lang`，并新建 `rp/texts/en_US.lang`（只有这些界面字，
  物品和方块的英文名还没补）。`Texts.of(键, 缺省)` 用 `CreateGame(levelId).GetChinese` 查，查不到用代码里的缺省中文；`Texts.fill` 填占位（中文写 `%d` 的一格，数先换成整数：译文写 `%s` 也是同一个数，不会写成 6.0），译文的占位写坏了就退回缺省。
  实机（zh_CN）：这些键都查得到。`tests/test_station_texts.py`。服务端发的提示、经典厨锅界面和 JEI 另外四类上的字原来还是写死的中文，2026-11-21 也改了，见下面两条。
- **服务端的提示按玩家的语言给**（2026-11-21，`Shared/Data/Tips`、`Shared/Rules/TipWire`）：物品栏上方弹的那一行提示（砧板切不了 / 换工具 / 还剩几个、煎锅和炉灶放不进、手持煎锅、盘装菜要碗、稻米要种在水里……）
  原来是服务端拼好中文、`SetOneTipMessage` 发的，谁看都是中文：服务端不知道每个玩家用什么语言（服务端的 `GetChinese` 给的是服务端那边的语言），官方文档里 `SetOneTipMessage` 的 message 就是要显示的字、没有交值的地方。
  现在 `Server/Helpers/Engine.ShowTip(玩家, 句子, 值...)` 只把"哪一句、填什么"`Call` 给那一个玩家（载荷：键、那句中文、每个值包成一个字典——网易 Call 载荷的列表里只能有一种类型），
  客户端端点 `Client/Endpoints.OnTip` 用 `Texts.of / fill` 按自己的语言查出这一句和值里的词、填好，再用客户端的 `SetTipMessage` 弹（同一种提示）。中文跟着发过去：语言文件里没有这一句、
  或者那里的写法填不上值时显示中文，不丢、不露键名；客户端什么都不往回发。句子都在 `Shared/Data/Tips`：JE 有的用 JE 的键（`block.farmersdelight.*` / `item.farmersdelight.*`，英文照 JE 的 en_us.json，
  中文是我们原来的写法），移植加的用 `arris_fd.tip.*`；值可以是数、字，或者一个词 (键, 中文)——盘装菜那句照 JE 填盛菜容器的名字，传的是原版碗的键 `item.bowl.name`。
  **加一句提示**：在 `Shared/Data/Tips` 写 (键, 中文) 并列进 `SENTENCES`，`rp/texts/zh_CN.lang`（和代码里的中文一字不差）、`en_US.lang` 各加一行，调用处写 `ShowTip(玩家, Tips.某句, 值...)`；
  不在服务端拼字，不直接调 `SetOneTipMessage`。`tests/test_tips.py` 核对两个语言文件、JE 的键和英文、每一处 `ShowTip` 给的值和占位一样多、别处不再弹提示、载荷的规矩和客户端的回退。没进过游戏。
- **经典厨锅界面和 JEI 上的字**（2026-11-21）：厨锅界面的标题是 JE 的容器标题键 `container.farmersdelight.cooking_pot`（`CookingPotHost.TITLE`；原来的方块名键只有中文）；"+"按钮下面那一行"添加食材"和搜索框的提示
  在 `layouts/cooking_pot.json` 里写 `arris_fd.pot_screen.*` 的键（那一行由库在客户端查，搜索框的提示由引擎的文字控件查；改了要照「厨锅界面」一节重新 vendor）；食谱详情的标题 `bookTitle`
  是库的可本地化文字 `Data.Lang`，没选食谱时是键（`CookingPotBook.UNPICKED_TITLE`）。库和引擎查不到键时显示键名本身，所以这些键两个语言文件里都要有；英文挑了放得进的短写法
  （按默认字体估：那一行 79 宽、搜索框除去放大镜 53、标题 75）。2026-11-22 照旧界面重做时去掉了"换一种配方"和携带版的两个页签，它们的键两个语言文件里都删了。
  只在 `DOLOR_SCREEN` 关掉时用的旧原生界面换成同一组键。JEI 的厨锅、砧板、煎锅、炉灶四类的名字（`jei.farmersdelight.cooking / cutting`、`arris_fd.jei.skillet / stove`）和配方页的秒数
  （`handson_delight.book.seconds`；秒数和站点食谱书的页脚一样先经 `StationBooks.shownSeconds` 半数进位成整数）在客户端经 `Texts` 查。`tests/test_pot_screen_texts.py`、`tests/test_jei_texts.py`。没进过游戏。
- **触屏的数量档**（前置包的按钮，屏幕右下角 全部 / 单个）在场时，四个站点的长按轮盘不再给"放一个"：拿着一叠放多少归那个按钮管（`HoldMenu.tapMode(view)`：`view.tap` 不是 None）；
  炉灶的"只放这一格"在拿着不止一个时也让给它。老版本的前置包没有 `view.tap`，轮盘照旧。`tests/test_hold_tap_mode.py`。
- **按住直接做**（前置包的 `Protocol.HOLD_ACT`，2026-11-21）：这样一来四个站点的长按菜单处处只有一条，前置包不再为它弹一条臂的轮盘——按住到点当场在原落点补那一下右键 / Shift 点击，
  等的时候手指上方一个带进度的小标签写着条目的字，点一下这样的地方头几次在物品详情牌上教一句"按住：xx"（前置包仓库的 `docs/diegesis/DESIGN.md` §9）。
  条目和 `HoldMenu` 的写法一条没改（字本来就说这一下做什么），表现收到的还是平常的右键 / Shift 点击；老版本的前置包照旧弹一条臂的轮盘。
- **切开的缝**（`Compat/Diegesis/BoardSeams.py`）：HoD 每切一刀把食物沿刀口分开 0.8 像素（`ItemVoxels.build` 的 `gap`，0.12 秒张开），看得出切到哪了；这里板上的东西是掉落物、切不开，
  原来每一刀只有落刀、声音、碎屑和下一条虚线。现在每条切过的线上、食物顶面上方压一条 0.8 像素宽的黑色半透明细条（粒子 `arris:board_seam`，不透明度 0.4），只画在图标的实心像素那一段；
  切过几刀 = 服务端说的 + 本地刚落还没回话的；同一件东西又多切一刀，所有的缝从 0 重新张开（JE 的 `gap` 只有一个数）；方块类、插着的工具、摆着层的板不画。
  和 JE 不一样的：两半并不真的挪开，缝里是压暗的食物而不是板和切面；只有开着站点的人看得到。`tests/test_board_seams.py`。没进过游戏（新粒子要完整重启）。
- **借来的工具跟着环境光变暗**：砧板站点上借来的那把刀 / 工具（半透明粒子 `arris:board_tool`）加了 `minecraft:particle_appearance_lighting`——JE 是照物品画的（`SceneRenderer.java:848` 的 `renderStatic` 带着站点的光照），
  原来暗处也是满亮度。实机只核过粒子建得出来。

## 成就系统联动：JE 的 21 条进度（arrisAdvancements，可选依赖）

- 接上：`Compat/Advancements/AdvBoot`（`modMain.py` 里 `MOD.Server`）在导入时（引擎加载期）在本包的加载器系统上听成就系统的
  `("dolorAdvancements", "ExtensionApi", "ServerApiReady")`（它 README 的"方法一"），事件里的 `api` 就是它的 `dolorAdvancementsScripts.Api.Server`；
  它的系统已经在（热重载以后，或者它比本包先加载完）就 `ImportModule` 晚接一次（照 `Compat/Create/PotatoCannonAmmo`；经 `Compat/OtherMods`，它的接口导入出错时
  不漏出 AdvBoot 的导入，见「引擎坑」）。监听不挂在 `Server/ExtensionSystem`：那个系统只用来广播本包自己的 ready。
  没装成就系统：事件不来，只多了一个空监听；处理函数、`Deeds` 的订阅、背包事件的监听全是接上以后才挂的（`AdvBridge.attach`），平时零开销。
- 节点：`Shared/Data/Advancements.NODES`，ID 是 JE 的 `farmersdelight:main/<名字>`，父子、框、隐藏、弹窗、全服播报、经验奖励照 JE 的 json，标题和描述照抄 JE 官方中文
  （`zh_cn.json`），图标换成本包的物品；根节点的背景是基岩原版资源包的 `textures/blocks/brick`（JE 用砖块贴图，16x16，和成就系统自带的背景一样大）。
  `tests/test_advancements.py` 对着 `.refs` 的 21 个 json 和 `zh_cn.json` 复算。
- 推进：`Compat/Advancements/AdvTriggers`（纯逻辑）：JE 要求是 OR 的做到一个子条件就 `setFinish`（做到过的不再调），AND 的（轮作 19 种、厨神当道 27 道）
  每个子条件 `addProgressUnique` 一次，子键是 JE 的子条件名。条件表 `Shared/Data/Advancements.CRITERIA`。
- 核心模块里没有"成就"：玩法模块在脚本做成某件事的地方调 `Server/Helpers/Deeds.done(玩家, 事, 细节)`（没人订阅时就是一次字典查找），`AdvBridge` 订阅它。
  引擎自己报的事（放方块、吃、效果、弹射物）由 `AdvBridge` 接上以后在注册表上登记处理函数（ModServer 本来就转这几个），背包变化（ModServer 不转）接上以后动态监听。

| 进度 | JE 的条件 | 这里怎么算 |
| --- | --- | --- |
| 农夫乐事（root） | 背包有任何变化 | 玩家的进度装好时（成就系统的 `listenOnPlayerReady`）就给 |
| 刀耕火种 craft_knife | 背包里有五种刀之一 | `InventoryItemChangedServerEvent` 新那一格的物品；进度装好时再按背包补一遍（进服时的背包事件比进度早，那时加不上） |
| 救命稻草 / 植物肥料 / 狂野屠夫 / 没这金刚钻的话…… / 野生作物 / 我们当中出了内"菌" | 背包里有草秆 / 沃土 / 火腿或熏火腿 / 下界合金刀 / 四种种子之一 / 两种菌落之一 | 同上 |
| 先进堆肥 / 点燃营火 / 晚餐上桌喽！ / 一顿盛宴 | 放下有机堆肥 / 营火或灵魂营火 / 厨锅 / 六种盛宴之一 | `EntityPlaceBlockAfterServerEvent` 的 `fullName`（盛宴是各自的 `_stage0`） |
| 当心伤手…… use_cutting_board | 自定义触发器：砧板上切成一件 | `Deeds.CUT_ON_BOARD`：经典右键 `Server/CuttingBoard._cutOne`，砧板站点最后一刀 `Compat/Diegesis/BoardChop._cutTheStack`（HoD 也是走 FD 的切法给的） |
| 倾斜稻根 plant_rice | 放下稻米作物 | `Deeds.PLACED_BLOCK`（`Server/Crops._plantRice`，稻米是脚本种的） |
| 采田艹加 harvest_ropelogged_tomato | 对 0 级的绳上番茄用东西（= 右键摘熟了的） | `Deeds.HARVESTED`（`Server/Crops.OnTomatoUse`，摘的是 `arris:tomatoes_vine_stage3`） |
| 嘘！去！ hit_raider_with_rotten_tomato | 玩家扔的烂番茄（弹射物伤害）打到袭击者 | `ProjectileDoHitEffectEvent`：弹射物是 `arris:rotten_tomato`、打中实体、实体在 `Advancements.RAIDERS`（唤魔者、掠夺者、劫掠兽、卫道士、女巫），算扔的人 |
| 轮作 plant_all_crops | 19 种作物各放下一次 | `EntityPlaceBlockAfterServerEvent`；种子类再看 `ItemUseOnAfterServerEvent` 之后点的那一面外面那一格种上没有（`Advancements.PLANTERS`）；脚本种的（稻米、沃土耕地上的原版作物、蘑菇放在有机肥 / 沃土上直接成的菌落）走 `Deeds.PLACED_BLOCK` |
| 移动厨房 use_skillet | 用完一次手持煎锅 | `Deeds.SKILLET_COOKED`（`Server/SkilletHand._finish`）；放下的煎锅（经典右键、煎锅站点）照 JE 不算 |
| 滋滋火热！ place_skillet | 放下煎锅方块 | `Deeds.PLACED_BLOCK`（潜行放煎锅是 `Server/ItemToBlock` 脚本放的） |
| 服务周到 eat_nourishing_food | 身上有了滋养 | `AddEffectServerEvent` 的 `arris:nourishment` |
| 厨神当道 master_chef | 27 道菜各吃一次 | `PlayerEatFoodServerEvent`（牛肉炖菜是 `arris:cookbeef_stew`） |

实机（2026-11-26，带成就系统的包）：`Server/Debug/McdkAdvTest.py` 接上了、21 个节点都登记了，脚本把能触发的都触发一遍全部推进（轮作 3 / 19、厨神当道 1 / 27），
测完 revoke 掉了；真放营火、真放厨锅（`PlayerUseItemToPos`）进度完成，真种小麦种子轮作 +1（是放置事件还是种子那条兜底推进的没分开看），真往水里种稻米"倾斜稻根"完成。
还没在游戏里走真路的：放盛宴 / 有机堆肥 / 煎锅；`AddEffectServerEvent` 里自定义效果的名字（自检是直接调处理函数的）；`PlayerEatFoodServerEvent` 对骨头汤这种喝的来不来；
真扔烂番茄打袭击者；根节点的砖块背景显不显示。成就系统收 py2 里 utf-8 的中文标题（机械动力、森罗物语也是这么写的），不支持多语言：英文客户端里也是中文
（用户 2026-11-26 定了"成就仅支持中文即可"，不再是待定）。
`AdvBridge` 的处理函数只挂一次（attach 再来只换接口），效果事件按效果名匹配。

## 声音（对照 JE）

JE 的声音事件是个名字，音量音调由调用 `level.playSound` 的那一行给；FD 自己 `sounds.json` 里的事件大多指到原版事件（橱柜 = 木桶、切派 = 羊毛破坏、
摘番茄 = 甜浆果……），这边换成基岩版原版里同一套采样的声音名。各处的数和 JE 的出处写在各自规则的注释里（`Shared/Rules/JeSounds`、`GrillBlocks.fireSound`、
`SkilletRules`、`SkilletHandRules`、`RopeFence`、`TomatoVine`、`BoardSounds` / `CutMaterials`、`Shared/Data/Slicing`）。几条规矩：

- **听到的照 JE 听到的**（`Shared/Rules/SoundMix.engineArgs`）：两边放一声都是"调用给的 × 采样自带的"（JE 是 `AbstractSoundInstance.getVolume / getPitch`，
  引擎见 Strata 知识库 SOUND_ENGINE.md §0.2，调用给的音量先钳在 1）。所以交给引擎的 = JE 调用给的 × JE 的 `sounds.json` 里采样自带的（`JAVA_SAMPLES`）
  ÷ 这边定义里采样自带的（`BUILT_IN`）。`BUILT_IN`：本包的煎锅嗞嗞 20、汤沸 20、下料 2.0、煎锅打人 2.0 / 1.6（弱的音调 0.9）、砧板刀声 1.5，
  原版的挂灯放置声音调 1.1、暴击声 0.2。`JAVA_SAMPLES`：挂灯放置声音调 1.1（和基岩版抵掉）、下界砖破坏声 0.8、竹悬挂式告示牌破坏 0.8 / 被敲 0.7 且音调 1.1、
  下界木悬挂式告示牌被敲 0.8、削皮 0.9、暴击声 0.7。音调照 JE 的客户端先钳在 0.5 ~ 2（原版 1.20.1 `SoundEngine.calculatePitch`）：
  炉灶拿铲子灭火的 2.6 ± 0.8 听到的几乎都是 2，烂番茄扔出去的 0.33 ~ 0.5 听到的都是 0.5。
- 服务端经 `Server/Helpers/Fx` 放：`ToAllPlayerPlaySound` 广播，`ToPlayerPlaySound` 只给一个人；给了音量或音调才经 `engineArgs`，不给就按定义原值放，
  所以放 `BUILT_IN` / `JAVA_SAMPLES` 里的声音一定给 JE 的数。站点里砧板 / 煎锅 / 炉灶的客户端也经 `engineArgs`（规则改了站点跟着变）；
  厨锅站点（`Compat/Diegesis/PotSceneFx`）的声音表写死了除回去的倍数（沸腾、嗞嗞 0.05，下料 0.5），定义的音量改了它要跟着改。
- **随机音调**：规则给公式、调用方给 [0, 1) 的随机数（测试里换成定值）。**位置**：JE 的 `playSound(null, BlockPos, …)` 在方块中心（原版 `Level.java:419-421`），
  `entity.blockPosition()` 是实体所在那一格（向下取整）再取中心（`JeSounds.center` / `blockCenterOf`）；手持煎锅的两声在脚下 x、z 各加 0.5（FD 原样）。
- **方块实体模型的动画放的声音**传不了音量音调（Strata 知识库 ANIMATION_EFFECTS.md §5.1）：JE 的数直接写进定义，记在 `SoundMix.MODEL_ONLY`，脚本不放它们。
  现在是厨锅烧着时的水沸声 `ambient.cooking_pot.boil`（JE `CookingPotBlock.animateTick` 的 `block.cooking_pot.boil`，两段水沸声）和锅里有煮好的菜时换的
  汤沸声 `ambient.cooking_pot.boil_soup_classic`（JE 的 `block.cooking_pot.boil_soup`，三段汤沸声；对照表 C-234）：每个采样 0.5，
  JE 每声在 [0.9, 1.1) 里随机的音调拆成五档等概率的变体（0.92 / 0.96 / 1.00 / 1.04 / 1.08），动画 3 秒放一声。JE 是受热时每次 `animateTick` 1/10，
  `animateTick` 由客户端按 `ClientLevel.animateTick` 的抽法挑方块（每刻 667 × 2 次、每轴两个随机数相减），离玩家越远越稀：紧挨着的锅平均约 2.9 秒一声、
  隔 3 格约 3.3 秒；这边固定 3 秒、和距离无关。闸门（`rp/entity/cooking_pot.json`）：烧着，且没有站点场景（`mod_open` 0）或场景里锅是空的（`mod_food` 0）；
  `mod_meal` 0 放水沸声、1 放汤沸声。场景里锅里有东西时归场景放汤沸声（站点自己的 `ambient.cooking_pot.boil_soup`，采样自带 20，不动它）。
  `mod_meal` 是服务端推的：锅每一步（0.2 秒）看预览槽有没有菜，和存着的 `mealEnable` 不一样才广播（`Server/CookingPot.syncMealFlag`，谁改的预览槽都跟得上），
  客户端加载方块实体时照 `mealEnable` 补（`Client/BlockEntityRestore`，和 `mod_heat` 一样）。原来的 `ambient.cooking_pot.boil_water` 并进了水沸声那一条。
  声音没人听过；游戏内自检 `Server/Debug/McdkPotBoilTest` + `Client/Debug/McdkPotClientTest.mcdk_test_pot_model_flags` 核两口锅的旗。
- `tests/test_sound_call_sites.py` 一处一处扫脚本里放声音的地方：Fx 的调用没给音量音调的，声音名得是两边都不自带数的（认不出名字的写进它的例外表、带理由）；
  发 `OnPlaySound` 只经 Fx；客户端 `PlayCustomMusic` 所在的函数要么经了 `engineArgs`、要么写进例外表；厨锅站点的倍数表和 `BUILT_IN` 一致；
  模型动画放的本包定义都在 `MODEL_ONLY` 里。游戏内自检 `Server/Debug/McdkSoundTest.py` 核服务端发出去的是什么（声音要人听）。

| 什么时候 | 放的声音 | JE 调用给的音量 / 音调 | 在哪 |
|---|---|---|---|
| 手持煎锅按住煎，每刻 1/50 | `ambient.skillet.sizzle`（附近的人都听得到，见「煎锅」） | 0.4 / 0.9 ~ 1.1 | 脚下 + (0.5, 0, 0.5) |
| 煎锅打人（玩家） | `ambient.skillet.attack_strong` / `_weak` | 重 1.0 / 0.9 ~ 1.1，轻 0.8 / 0.9 | 玩家脚下 |
| 刀切派、切蛋糕 | `dig.cloth`（羊毛破坏） | 0.8 / 0.8 | 方块中心 |
| 吃一块派 | `random.eat` | 0.8 / 0.8 | 方块中心 |
| 放下一个派（四种派，含原版南瓜派） | `dig.cloth`（羊毛放置：基岩版羊毛一类的放置声就是它） | 1.0 / 0.8（`BlockItem.place`：(1 + 1) / 2、1 × 0.8） | 方块中心 |
| 橱柜：第一个人打开 / 最后一个人离开（客户端报开 / 关，`Server/CabinetDoors` 按人头） | `block.barrel.open` / `block.barrel.close` | 0.5 / 0.9 ~ 1.0 | 柜门那一面的中心 |
| 炉灶：打火石 / 火焰弹点着 | `fire.ignite` / `mob.ghast.fireball` | 1.0 / 0.8 ~ 1.2；1.0 / 1 ± 0.2 | 方块中心 |
| 炉灶：铲子 / 水桶灭 | `random.fizz` | 0.5 / 2.6 ± 0.8（钳到 2）；1.0 / 1.0 | 方块中心 |
| 煎锅放下来 | `block.lantern.place` | 1.0 / 0.8（听到 0.88：两边采样都 × 1.1） | 方块中心 |
| 喂驯服的狼狗粮 / 马马饲料 | `random.eat` / `mob.horse.eat` | 0.8 / 0.8 | 动物所在那一格的中心 |
| 背刺 | `game.player.attack.critical` | 1.0 / 1.0（JE 听到 0.7，这边 0.2） | 攻击者脚下 |
| 绳栅栏门开 / 关 | `leashknot.break` / `leashknot.place` | 1.0 / 0.9 ~ 1.0 | 方块中心 |
| 摘番茄 | `block.sweet_berry_bush.pick` | 1.0 / 0.8 ~ 1.2 | 方块中心 |
| 锄沃土 | `use.gravel`（基岩版没有 JE 锄地的采样） | 1.0 / 1.0 | 方块中心 |

砧板切一件的那一声（`Shared/Rules/BoardSounds.processed`，站点的最后一刀同一条；JE `CuttingBoardBlockEntity.playProcessingSound`）：配方自带的
（削皮 21 条 `use.wood` 1.0 / 1.0，拆运输 / 漏斗 / TNT 矿车 3 条 `dig.stone` 1.0 / 1.0——JE 的 `block.metal.break` 用的就是 `dig/stone1-4`；
本包配方表没有 sound 字段，前者按 stroke 是 strip 认，后者在 `CutMaterials.RECIPE_SOUNDS`）-> 剪刀 `mob.sheep.shear` 1.0 / 1.0 -> 刀 0.8 / 1.0
-> 被切的是方块物品就是它自己的方块的破坏声 1.0 / 0.8 -> 木头的破坏声 1.0 / 0.8。材质（`Shared/Rules/CutMaterials`）照 JE 的方块声音类型，名字是基岩版
`sounds.json` 的 `block_sounds` 的键，破坏 / 被敲的声音是那一项的 break / hit：竹 / 樱花 / 绯红 + 诡异木的家具和橱柜各是 bamboo_wood / cherry_wood /
nether_wood，悬挂式告示牌是 hanging_sign 一类，紫水晶块、深板岩、下界砖块各有各的，竹篮 bamboo_wood、木篮 wood。方块物品看它自己（基岩版门、告示牌的物品类型
不是 block，按名字认），不是方块物品的（船、筏、矿车）看切出来的第一件方块物品（站点的材质声用它），都认不出是木头。

## 和 JE 的出入（2026-11-26 审计）

对照 FD 1.3.4 逐类核过一遍（方块属性、掉落、食物、效果、声音、提示、绳子、番茄、烂番茄……）。改掉的在各自的"对照 JE"一节或提交说明里；
剩下的分两种，一条一行。

做不到（引擎 / 附加包的限制，或者没找到接口）：
- 滋养期间"总能吃"（JE `NourishmentAlwaysEatMixin`）：`can_always_eat` 只能写死在物品 JSON 里，没找到按身上的效果临时放开的接口。
- 原版汤（蘑菇煲、甜菜汤、兔肉煲）叠到 16（JE `SoupItemMixin`）：附加包覆盖不了原版物品的定义（网易有没有改原版堆叠的接口没核实）。
- 村庄里的堆肥堆、村庄农田种上农夫乐事的作物（JE `VillageStructures`）：附加包加不进原版村庄的拼图池（网易有没有替代接口没核实）。
- 村民把农夫乐事的作物当繁殖食物（JE `Villager.FOOD_POINTS`）、农民种农夫乐事的种子（JE `minecraft:villager_plantable_seeds`；对照表 C-110、C-111）：
  基岩村民的繁殖意愿和种地写在引擎里，组件没有物品字段（见「战利品、刀与喂养」的村民一条）；捡、分给别的村民做了。农民会不会种没量过。
- 蜜蜂给农夫乐事的作物催熟（JE 的 `minecraft:crops` → `bee_growables`；对照表 C-290）：基岩的 `minecraft:grows_crop` 只有次数、概率，催哪些方块在引擎里，没量过。
- 夜里露天的石头 / 泥土上放得下蘑菇菌落（JE 不行；对照表 A-110）：引擎只给带昼夜的亮度，没有原始亮度的接口，只在确定太亮（读到 ≥ 13）时才不让放；
  白天一样。见「蘑菇菌落」。
- 进度（JE 21 条 advancements）：原版的进度界面附加包加不进去；装了团队的成就系统（arrisAdvancements）时 21 条都在它那里（见「成就系统联动」），
  不装就没有。和 JE 不一样的几处：根节点进游戏就给（JE 是背包第一次变化，实际上也是进游戏就给）；"嘘！去！"的袭击者里没有幻术师（基岩版没有）；
  "采田艹加"只认右键摘熟了的绳子上的番茄（JE 是"对 0 级的绳上番茄用了东西"，摘完正好回 0 级，别的用法几乎碰不到）；标题和描述只有中文
  （用户 2026-11-26 定了"成就仅支持中文即可"）。
- 附魔台、铁砧给刀上什么魔咒（对照表 C-051）：JE 的刀照 `KnifeItem.canApplyAtEnchantingTable` 许锋利、亡灵杀手、节肢杀手、击退、火焰附加、抢夺，不许时运，
  别的看类别（刀是 DiggerItem：效率、精准采集、耐久、经验修补、消失诅咒、背刺）；组件式物品的 `minecraft:enchantable` 只能写一个槽位，写的是 sword，
  所以剑能上的都能上、效率和精准采集上不了（引擎按槽位验，见上一条）。写成 `g_digging` 之类挖掘槽位又上不了锋利、抢夺这些（JE 的刀主要用它们），没换。
- 创造栏里刀在原版装备页（分组 `minecraft:itemGroup.name.farmer_knife`），不在"农夫乐事"那一页（2026-12-09 刀改成组件式物品，见「刀」）：组件式物品
  进不了网易的自定义页签——2026-12-09 实机，自定义页名写进 `menu_category.category` 或 `description.category` 的几种写法物品都注册得上，`itemCategory`
  都读出 `items`；`netease_group` 只改组、改不了分类（Strata 知识库）。这个组在装备页里显示成什么、图标对不对没核。
- 拿狗粮 / 马饲料右键没驯服的狼、马类（对照表 C-041）：JE 的事件只处理驯服的，别的落到原版——野马、驴、骡、羊驼拿着不是它们食物的东西右键会发怒
  （`AbstractHorse.makeMad`：立起来叫一声、不吃；`Horse.mobInteract`、`AbstractChestedHorse.mobInteract`），成年野狼把狗粮当肉吃掉、进求爱、不还碗
  （`Wolf.isFood` 认 `isMeat`，狗粮是 meat；`Animal.mobInteract`），幼年的吃了长大一点。这边这两样东西对这几种生物的点击一律由并进 `minecraft:interact`
  的那一条接走（不带"驯服"的过滤，见「战利品、刀与喂养」的喂食一条），没驯服的 `Livestock` 什么都不做：没有那一条的话点没驯服的成年狼，
  玩家会自己开始吃狗粮（2026-12-10 实机），和 JE 也对不上；发怒（立起来的动画）、野狼吃掉进求爱都要另做，没做。
- 拿刀打人击退少 0.1（JE `KnifeItem`）：`DamageEvent` 只能开关击退，改不了大小（煎锅同一个问题，见"煎锅"一节）。
- JEI 的物品信息页（JE `JEIPlugin.addIngredientInfo`，对照表 C-316）只在旧版 arrisJei 上做不到（没有说明页的口，2026-12-09 读过它的 README 和 `api/jei.py`）；
  2026-12-17 起新的 arrisJei（能力标志 `INGREDIENT_INFO`）上做了，见「JEI 的物品说明页」一条。
- 配方书的解锁条件（2026-12-17，见「合成与合成剩余物」）：JE 的进度里一个条件列几样物品是"同时都有"才解锁（水果沙拉：西瓜片、甜浆果、苹果、南瓜片；
  寿司拼盘：鲑鱼寿司、鳕鱼寿司、海带寿司），基岩版的 `unlock` 只有"任一项"，这两份拿到其中一样就解锁，比 JE 早；引擎拿到成品也解锁这份配方，JE 没有这一条。
- 附属包的村民 / 流浪商人交易交给农夫乐事合并（2026-12-16 附属包重构时查的，蟹农乐事 JE 有渔夫 5 笔、流浪商人 3 笔）：做不到，没加接口。
  交易表只能是行为包里的整份文件——引擎只在进世界时读被实体定义（含组件组）引用的表（Strata 引擎研究 `06_loot/LOADING.md` §2.1，`ServerLevel::initialize`），
  同一路径取包栈最上面的一份、整份替换；网易 3.10 的 ModAPI 里跟交易有关的只有 `GetTradeLevel` / `SetTradeLevel`，没有加交易项、换交易列表的接口，
  也没有交易相关的事件（官方文档、Strata 的 ModAPI 索引都查过）；`AddActorComponent` 换 `minecraft:economy_trade_table` 的 `table` 只能指向另一张
  进世界时已经读过的整表，合并不了几家的交易。农夫乐事自己整份覆盖的是 `farmer_trades.json` 和 `wandering_trader_trades.json`（`tools/gen_vanilla_overrides.py`），
  附属包再覆盖这两张就把农夫乐事的交易整个换掉。写进了 EXTENSION-API.md 的常见问题。
- 帆布地毯不画挖掘裂纹（JE `HideBlockBreakProgressMixin`）：引擎没有按方块关掉裂纹的开关。
- 漏斗送不进堆肥桶的（对照表 C-122）：沙地灌木、七种野生作物、稻米捆、填馅南瓜、两种菌落是方块物品，没有物品 JSON，写不了 `netease:compostable`；
  下游往 `ComposterItemDict` / `ext.registerCompostable` 登记的东西也一样。这些只能右键放（脚本），漏斗往原版容器送东西没有能接的事件。
  有物品 JSON 的 26 样漏斗送得进（见「战利品、刀与喂养」的堆肥桶一条）。
- 发射器射不出烂番茄（JE `CommonSetup.registerDispenserBehaviors` 给它登记了投掷物的发射行为；对照表 C-090）：基岩的发射器只给组件式物品的
  `minecraft:projectile` 组件射投掷物（`ComponentItem::dispense` 的先后：projectile → entity_placer → wearable → 原样吐出，Strata 引擎研究 09_items projectiles.md §1.2）。
  本包的烂番茄是旧格式物品（`bp/netease_items_beh/`：`Item::initServer` 只读一小套键，没有这个组件），扔出去靠脚本（`ItemUseAfterServerEvent` 里 `CreateProjectileEntity`）。
  网易旧格式另有 `custom_item_type: projectile_item` + `netease:projectile`（官方文档「自定义远程武器」3.3.1，右键就射），3.9 的反编译里这个类只改写了 `use`，
  没看到发射器那一支，多半照样吐物品（没量）。改成组件式物品就进不了「农夫乐事」创造栏页签（刀就是因为这个去了原版装备页，见「刀」），这一波没改，等用户定。
  2026-12-10 实机（游戏内自检 `McdkRottenTomatoTest.mcdk_test_tomato_dispense_*`，带一台装雪球的作对照）：雪球那台射出了投掷物，
  烂番茄那台把它当物品吐出来（装着 `arris:rotten_tomato` 的掉落物）。
- 滋养时饥饿条镀金、舒适时生命条滚动（JE 两个客户端叠层）：原版 HUD 的饥饿条 / 生命条附加包改不了。
- 食物给的滋养、蛋糕片和四种派片给的速度不冒粒子、也不显示图标（JE `FoodValues` 的 `MobEffectInstance(…, ambient false, visible false)`，`showIcon` 跟着 `visible`；
  对照表 C-021、C-022）：食物 JSON 写不了"不冒粒子"，吃下的下一刻（JSON 的效果已经加上）按原来的时长、等级换成不冒粒子的（`Server/FoodEffects.py` 的
  `quietNourishment` / `quietSpeed`，名单 `Shared/Data/Effects.NOURISHING_FOODS` / `QUIET_SPEED_FOODS`）。`AddEffectToEntity` 只有冒不冒粒子一个开关，
  没找到单独关效果图标的接口，图标照常；吃下的那一刻到换掉之间冒不冒一下粒子没在游戏里看过。
- 原版汤 / 南瓜派的提示（滋养时长、"可放置"）：附加包改不了原版物品的提示（六种盛宴是本包的方块物品，"可放置"写在方块 JSON 的 `netease:custom_tips`，见「闪亮沙拉」一节末尾）。
- 野生卷心菜、野生胡萝卜、野生甜菜做不了迷之炖菜（对照表 A-092）：JE 的六种野生作物是小花（`WildCropBlock` 继承 `FlowerBlock`，在 `minecraft:small_flowers` 里），
  原版的迷之炖菜配方认它们（卷心菜力量 6 秒、洋葱抗火 6 秒、番茄中毒 10 秒、胡萝卜挖掘疲劳 6 秒、土豆反胃 8 秒、甜菜水下呼吸 8 秒；`ModBlocks`）。
  基岩的迷之炖菜给什么效果按附加值写死在引擎里（Strata 反编译 `SuspiciousStewItem::applyStewEffect`，0 ~ 12 共 13 种），没有力量、挖掘疲劳、水下呼吸。
  对得上的三种照原版给同一种效果的花加了配方（`bp/recipes/arris_suspicious_stew_from_wild_*.json`，写法照原版的 `suspicious_stew_from_<花>.json`）：
  洋葱 = 绒球葱的 7（抗火）、番茄 = 铃兰的 4（中毒）、土豆 = 闭合的眼眸花的 12（反胃；12 给反胃是 Bedrock 的说法，没在游戏里喝过）。
  时长是引擎按附加值给的那朵花的，和 JE 的 6 / 10 / 8 秒不一定一样（没量）。`tests/test_wild_crop_stews.py` 守着（对着原版配方核附加值、对着 JE 源码核效果），
  登记上了没有：游戏内自检 `Server/Debug/McdkStewTest`（2026-12-10 主会话实机：三条都登记上了，读回的成品附加值 7 / 4 / 12；喝下去的效果、几秒还没人试）。野生稻在 JE 是高花（`tall_flowers`），不做炖菜，蜜蜂认它见「战利品、刀与喂养」；
  末影人能搬六种野生作物（原版的 `enderman_holdable` 含 `#minecraft:small_flowers`）没做。
- 厨锅、煎锅被炸掉时锅本身总是掉（对照表 B-088）：JE 两张战利品表都带 `survives_explosion`，锅本身（带着菜和名字的厨锅、存着的那把煎锅）
  在会衰减的爆炸里按 1 / 爆炸半径掉——1.20.1 缺省的游戏规则下 TNT 不衰减（总掉），苦力怕 1/3（闪电苦力怕 1/6），床、重生锚 1/5，末影水晶 1/6；
  没掉的那口锅连菜一起没了。锅里的食材、容器格、成品格（`getDroppableInventory`，不含盛着菜的那一格）、煎锅上的那件东西是 `onRemove` 掉的，不看爆炸，经验照常给。
  这边锅本身由脚本在 `BlockRemoveServerEvent` 里掉（`CookingPot.OnCookingPotRemove`、`Skillet.py` → `SkilletItem.dropStored`），总是掉：`ExplosionServerEvent` 只给炸掉的方块
  （每格能单独取消）、爆炸的位置和创建者（官方文档：苦力怕的爆炸创建者是 None），没有半径，分不出是苦力怕还是 TNT，算不出 JE 的概率；
  ModAPI 里没找到别的能拿到半径的事件。
- 中键选取厨锅 / 煎锅（对照表 B-093、B-114；JE `CookingPotBlock.getCloneItemStack` 给带着菜和名字的锅，`SkilletBlock.getCloneItemStack` 给存着的那把煎锅）：
  ModAPI 里没有"选取方块"的事件，也没有改选到的物品的组件或接口（官方文档、Strata 的事件表都查过）；客户端只有 `OnMouseMiddleDownClientEvent`
  （官方文档：只给按下 / 弹起和屏幕坐标，没有 `cancel`，也不知道点的是哪个方块）。中键拿到的是引擎按方块给的那件，没在游戏里看过是什么（多半是空锅、没附魔的煎锅）。
- 刀的攻击伤害只能写整数（`netease:weapon.attack_damage` 是 int，加在玩家基础 1 点之上：总伤害取 JE 的向上取整）；发光浆果布丁的"发光"基岩没有；砧板拆解里的动力矿车基岩没有。
- 宝箱里的刀不出效率、精准采集（JE 的 `enchant_randomly` 对刀能抽 12 种，这两种在里面；对照表 C-154）：我们的刀附魔槽位是 sword（2026-12-09 起是组件式物品，
  之前是 `netease:weapon` 的 sword 型），引擎按槽位验魔咒，剑类物品带不了挖掘类魔咒（2026-12-07 实机：铁刀、铁剑带效率 / 精准采集 / 时运时 `SpawnItemToPlayerInv` 返回 False、物品没生成，
  铁镐带效率可以；战利品箱里追加的这种刀进了箱、魔咒被丢掉，是一把白刀；2026-12-09 的探针：组件式、槽位 sword 的刀也一样发不出来）。留在池里只会开出白刀（JE 抽出来的刀一定带一种），所以池子是另外 10 种
  （见「战利品、刀与喂养」）；游戏内自检 `McdkChestLootTest.mcdk_test_chest_knives` 每次都把这三种各发一把，哪天发得出来了就是引擎放开了。
- 粘液块带着走的方块里挨着厨锅、煎锅、炉灶、砧板、橱柜、篮子时（JE 的 `PistonStructureResolver.addBranchingBlocks`：粘着的方块推不动就留下、别的照推）：
  引擎把挨着的这些方块也算进 `blockList`，`PistonActionServerEvent` 只能整个取消（官方文档里能写回的只有 `cancel`），所以整个活塞都推不动
  （2026-12-07 实机，3.10.0.467018，游戏内自检的 `slime` 一项：朝上的活塞推粘液块、粘液块旁边挨着一口厨锅，事件的 `blockList` 是粘液块和厨锅，
  取消以后粘液块、厨锅都没动；蜂蜜块没量）。见「活塞推不动带方块实体的方块」。另外被挡住的活塞通着电每秒重试约 10 次（JE 只在邻居变了时再试），
  重试时出不出声音没量过。
- 派吃一块少四分之一的形状（JE `PieBlock.SHAPES`，跟着朝向转；对照表 B-241）：吃了几口记在方块实体里（`blockStatus`，画面靠 `mod_pie`），不是方块态；
  `netease:aabb` 的盒子能按 `enable` 开关，可官方文档写明 `enable` 只支持 `query.is_connect`，读不到方块实体。所以盒子只有一个：没吃过的整个派
  （2..14 × 0..4），吃了也不变。要照 JE 得把口数改成方块态（脚本那一侧），没做。
- 盛宴、饭卷拼盘的形状取外接盒（对照表 B-214）：JE 是托盘加菜几个盒子拼起来、菜跟着朝向转（`RotatedFeastBlock`），这边一个方块写一个盒子。
  烤鸡、火腿、牧羊人派取托盘和菜的外接盒（烤鸡满份 1..15 × 0..8 × 1..15 等）：托盘 1..15 见方、菜在它里面，所以哪个朝向外接盒都一样，不用转；差别是托盘上
  菜旁边的空处这边也点得中、撞得上。饭卷拼盘 JE 按朝向是底板加两条腿（外接盒 1..15 × 0..3 × 2..14 或 2..14 × 0..3 × 1..15，空盘一样），这边按朝向写外接盒：
  JSON 写 direction 0（正面朝南，JE 的 FACING 也朝南）的那个，引擎跟着 `direction` 转（2026-12-09 实机量的是绳栅栏门：aux 0 / 2 原样、1 / 3 转 90°；
  饭卷拼盘自己的读数还没量）；腿下面的空处算实的。`netease:aabb` 写成数组能拼几个盒子，数组里的盒子跟不跟着转没量，没照 JE 拆开写。
  闪亮沙拉的两个盒子不随朝向，照 JE 写了两个。
- JE 一次随机刻里必定发生的事——番茄藤爬上头顶的绳子（`TomatoBlock.climbRopeAbove`）、沃土把上面的蘑菇变成菌落（`RichSoilBlock`）、沃土耕地一有水就湿
  （`RichSoilFarmlandBlock`）——这边也是每次随机刻必成，但 Bedrock 一格方块轮到的随机刻只有 JE 的 2.35 / 3（见「作物生长与耕地」），概率封顶 1 补不回来，
  平均要等 JE 的 1.28 倍（对照表 A-039、A-124、A-141）。
- 夜里看不到天的格子亮度估高（对照表 A-003 的边界）：JE 的作物看不随昼夜变的原始亮度，引擎只给带昼夜的亮度、没有单独读天空光的接口，
  这边估成 min(15, 引擎给的 + 变暗量)（见「作物生长与耕地」）。天空光占上风的格子是准的；夜里只有方块光（或者什么光都没有）的格子估高，
  最多高出 11：完全黑的地窖夜里估成 11，作物夜里照长、种得下、活得住（JE 都不行），白天的随机刻才掉、白天才种不下。
- 沃土耕地上的南瓜 / 西瓜茎（对照表 A-074，见「沃土与沃土耕地」）是自定义方块：结瓜、变回满龄的茎都不通知邻居（JE 是 `setBlockAndUpdate`；
  JE 里瓜结在原版耕地上会把耕地变成泥土，这边不通知，基岩版的原版耕地上面有瓜时怎么做没量）；原版生物（蜜蜂催熟、村民）不认它们（和另外五种一样）；
  每个年龄的颜色照 JE 的公式染好在贴图里，基岩版原版茎自己的染色公式没查，旁边普通耕地上的原版茎颜色可能不完全一样。瓶子草没做。
- 蘑菇放在沃土 / 有机肥上（对照表 A-125，见「沃土与沃土耕地」）：JE 放下的是原版蘑菇，基岩版的原版蘑菇站不住自定义方块
  （2026-12-07 实机：脚本把蘑菇放在沃土 / 沃土耕地上，一有邻居更新就掉），所以放成菌落：沃土上当场就是年龄 0 的菌落（JE 要等沃土的下一次随机刻，
  平均 4096 / 3 刻、约 68 秒——这边少等这一段）；有机肥上是菌落"单个蘑菇"那一档，和 JE 的一颗蘑菇不一样的地方：骨粉把它催成菌落
  （JE 对原版蘑菇用骨粉是试着长成巨型蘑菇）；有机肥堆成沃土后菌落自己的随机刻也会把它换成年龄 0、同一刻还可能再长一龄（JE 只有沃土的随机刻变，这一刻不长）。
- 沃土耕地上面压了东西变回沃土（对照表 A-143，见「沃土与沃土耕地」）："实心"拿引擎的碰撞盒照 JE 的公式算，基岩版的碰撞盒和 Java 的不一样的方块照基岩版的算；
  JE `forceSolidOn` 的原版方块只按名字认了放得到耕地上面、碰撞盒又不够的那些，名单外的照碰撞盒算；
  变回沃土时 JE 把站在上面的实体往上推 1 像素（`pushEntitiesUp`），这边没做（上面压着实心方块，站不上去）。
- 站在干耕地上的生物某一刻竖直速度正好是 0 时（2026-12-09 的样本里没见到过，`McdkFarmlandTest` 的站立一项在量），耕地正好在那一刻自然干掉
  就会被当成踩坏：那一格变泥土、作物掉了（JE 保持耕地）。引擎把生物踩坏和自然干掉报成同一个原因（`FarmBlockToDirtBlockServerEvent` 的 1），
  这边靠耕地原来的湿度和上面生物刚落地时竖直速度是 0 分开（见「作物生长与耕地」的干耕地一条）。
- 写了 `netease:water_destory` 的方块放不进水源格（对照表 A-013、L-004 用它做流水冲掉）：官方文档说写了它的"无法摆放在水源和流水方块中"，
  2026-12-09 实机 `MayPlace` 对卷心菜 0 级、帆布地毯在水源格答不行、空气格答行（对照：原版小麦两格都行，稻苗 0 级只有水源格行）。由引擎替玩家放的
  （种子的 `minecraft:seed`、帆布地毯、短垫、野生作物和菌落的方块物品）照这个说法放不进水里，玩家真拿着往水里放没试过；脚本放的（长垫子、
  沃土上的原版作物）不问 `MayPlace`，不在这一条里。JE 能放：水是 `replaceable()`（`Blocks.WATER`），`BlockItem.place` 只看格子能不能替换
  （`BlockPlaceContext.canPlace`）、`canSurvive` 和有没有实体挡着，不看水（这些方块的 `getStateForPlacement` 也不看），放下去那格的水就没了。
  要被流水冲掉就得写这个组件，两件绑在一起。
- 改了名的橱柜、篮子拆下来不带名字、界面标题是不是名字没量（对照表 A-185、A-197；JE 的战利品表 `copy_name`，`BasketBlock` / `CabinetBlock.setPlacedBy`）：
  它们是 `netease:block_chest`，掉落归引擎 + 战利品表（基岩的战利品表没有 `copy_name`；2026-12-07 实机：改了名的拆下来不带名字，原版箱子、木桶带）。
  要照 JE 只能改成脚本掉（厨锅那样：战利品表换成空的、`BlockRemoveServerEvent` 里掉自己并 `SetCustomName`，名字放下时记进方块实体的自定义数据
  `SetBlockTileEntityCustomData`），要动 13 个方块 JSON、Q 波刚写的战利品表和测试，这一波没做（厨锅做了，见「厨锅物品带着菜」）。
  引擎放下改了名的箱子类方块时自己会不会把名字给方块实体、标题用不用它，`McdkPotNameTest` 顺便量。
- 绳子点侧面放下的那一刻连实心的面（JE `RopeBlock.getStateWithConnections` 的 `tieToAnythingValid`，对照表 A-206 的一半）：`netease:connection` 只能按方块名列名单
  （官方文档：枚举的方式配置、不支持附加值），连不连是引擎每次画、每次算选取框时看邻居在不在名单里，没有"放下那一刻"的记号；按名单常连实心方块，
  贴着墙从上往下挂的每一节绳子都会往墙里伸臂（JE 只有点侧面放的那一节，邻居一变也断开），所以只连铁栏杆一类和墙（见「篮子、绳子、安全网、炉灶」）。
  原版的铁栏杆、玻璃板、墙自己连不连过来是引擎的事（JE 里连，因为绳子是 `IronBarsBlock`），附加包改不了。
- 橱柜、篮子的比较器信号（对照表 A-198、A-186）：它们是 `netease:block_chest`，不是原版箱子那个类，反编译里一般方块 `hasComparatorSignal` 为假
  （只有 `base_block: netease_container` 的方块读自己的容器给信号，厨锅就是这么有信号的），官方文档里也没有给比较器信号的组件或接口（R 波查过）；
  2026-12-10 橱柜换成新格式以后还是箱子式方块，照旧没有（新格式下没在游戏里重量）。
- 绳子系在钟上的那一段（对照表 A-207）：网易方块模型的骨骼 `enable` 只认 `query.is_connect`，分不出上面是钟还是绳子，所以钟进了 `netease:connection` 的名单、
  那一段按"上面连着"露出来（见「篮子、绳子、安全网、炉灶」）。连带的两处 JE 没有：旁边挨着钟时绳子往钟那边伸臂、选取框也伸过去；上面是玻璃板、铁栏杆时
  那一段伸进它们那一格。2026-12-10 主会话定了：接受，不另做。
- 声音（见「声音（对照 JE）」）：
  - 厨锅烧着时的沸腾声是方块实体模型的动画放的，传不了音量音调：JE 每声在 0.9 ~ 1.1 里随机的音调只能拆成定义里五档等概率的变体，
    节拍是固定的 3 秒一声（JE 每次 `animateTick` 抽 1/10，离玩家越远越稀）。锅里有煮好的菜时换汤沸声照 JE 做了（2026-12-09，对照表 C-234：服务端推 `mod_meal`）。
    `mod_heat`、`mod_meal` 都是"变了才推 + 加载时补"：前置包那边量到方块实体进世界十来秒后会没有事件地重建一次（模型的变量全丢，站点的 `PotModel.check` 因此隔一会儿重推），
    经典玩法的这两个变量重建后丢不丢没量过。
  - 橱柜的开门 / 关门声靠客户端报（2026-12-09 起照 JE 按人头放，见「声音（对照 JE）」）：服务端没有容器打开 / 关上的事件，开着界面的人数是客户端报上来的；
    改过的客户端可以不报（少一个人头、声音早响 / 晚响），报假的开会被核（那一格得真是橱柜、离他 8 格以内）。玩家没报关就走远 / 换维度 / 下线，服务端每 0.25 秒重数时清掉。
    柜门那一面：本包的橱柜按方块态 `arris:facing`、下游的旧格式橱柜按 aux（原版箱子的 `facing_direction`）读（`CabinetLook.doorFront`），2026-12-09 实机核过旧格式的朝向；
    两声都还没有人听过。
  - 背刺的暴击声：基岩版原版 `game.player.attack.critical` 每个采样自带 0.2（JE 的 0.7），调用给的音量钳在 1，听到的比 JE 小。
  - JE 同一个事件里一部分采样另带音调的：削皮（`item.axe.strip` 一半采样音调 0.85）、倒桶（`item.bucket.empty` 一个采样 0.9），基岩版的定义里没有这几个变体，
    只照了音量。锄沃土：基岩版没有 JE 锄地的采样（`item/hoe/till`），用 `use.gravel`。JE 的字幕（`sounds.json` 的 `subtitle`）：引擎不读
    （Strata 知识库 3.9 的结论，3.10 没重核）。
  - 手持煎锅的嗞嗞声：JE 的 `playLocalSound` 在每个正在 tick 这个玩家的客户端上都走（`onUseTick` 对别人的客户端里的 `RemotePlayer` 也调），
    每个客户端各掷各的 1/50；这边服务端掷一次、广播给附近的人（见「煎锅」），大家同一时刻听到同一声，每个人听到的平均次数和 JE 一样。
  - 没做的：怪拿着煎锅打人的那一声（JE 也响重击）。

有意不做：
- 前置包的炉灶站点判"上面盖住了"只看名字（对照表 B-024 的站点那一半）：经典玩法 2026-12-09 起读选取框（见「篮子、绳子、安全网、炉灶」），站点那几处
  （`Compat/Diegesis/GrillView`、`GrillOpen`、`GrillLogic`）那一波不许动、仍只传名字，上半砖、开着的活板门底下的炉灶站点不开、经典玩法照放。
  要对齐就让它们也传 `GetBlockClip`（客户端的 `GetBlockClip(pos)` 也有）。
- 帆布告示牌整套（34 个物品、68 个方块、34 个配方、编辑界面）：量大，单独估工作量。
- 村庄结构（同上一节的限制以外，JE 的五种村庄房子也没搬）。
- 物品和方块的英文名（英文客户端里是中文）：等做英文版时一起补。
- 末地城宝箱里的刀（JE `enchant_with_levels`，20–39 级、`treasure: true`）：附魔台的算法（按刀的附魔能力和魔咒的稀有度挑、再出一种的概率随等级变、
  等级按花费区间取）没搬，近似成一到三种、等级取上半（`Shared/Rules/ChestLoot.enchantments`）；能出哪些魔咒照 JE（除了上一节说的效率、精准采集）、
  哪些互斥照 JE（见「战利品、刀与喂养」，2026-12-07 定的：保持近似）。
- 别的模组的工作台配方用到农夫乐事的东西时不还合成剩余物（2026-11-26，森罗的盖饭认农夫乐事的米饭以后，TAGS.md「森罗也认农夫乐事的东西」）：
  JE 里剩余物是物品自带的，农夫乐事的米饭（`bowlFoodItem`）做森罗的盖饭会还一个碗；这边的碗是脚本补的（`Server/CraftReturns.py` 按本包生成的无序配方表
  `Shared/Data/CraftReturns.py` 里的成品名查），别的模组配方的成品不在表里，所以不还。照代码读出来的，没在游戏里做过；要还就得改成按引擎里的配方读，这次没做。
  2026-12-16 起别的模组能问 `ext.remainderOf`（两端）自己还（玉米乐事原来把奶瓶、番茄酱写死在自己的表里），自己的物品经 `ext.registerRemainder` 写进
  `Shared/Data/Remainders.CRAFT`（随表同步，同步名 `RemainderDict`）：厨锅吐出、砧板摆盘还、本包无序配方还、之后登记的厨锅配方缺省要它当容器。
  2026-12-17 起沉浸式交互前置的工作台站点上按引擎里的配方读了：任何无序配方都按这张表还（见「合成与合成剩余物」最后一段）；原版工作台上照旧只还本包的。
- 作物暗了掉不掉（对照表 A-005 等，2026-12-07 主会话定的做法）：JE 在种下时和邻居更新时判 `canSurvive`（变暗以后要等旁边有方块变了才掉，
  没有邻居更新就一直留着、只是不长），这边在种下时和随机刻里判（见「作物生长与耕地」）：暗处的作物迟早会掉，熟了不再开随机刻的（卷心菜第 7 级）不会；
  下游往 `cropsDict` 里登记的作物照旧不判光（不知道它们在 JE 里看不看光）。
- 下游炉灶的盖住判定（2026-12-16，能力 `stove_twins`）：照 JE，只有农夫乐事自己的炉灶（`Shared/Data/Cooking.StoveCoverList`）上面盖住了放不上、东西掉出来、
  站点不开；JE 的 `AbstractStoveBlock.isStoveTopCovered` 开头是 `instanceof StoveBlock`，继承 `AbstractStoveBlock` 的下游炉灶（末地乐事 2.6.1 的末地炉灶）不判。
  下游自己判的（末影乐事 1.1.4 的末地石炉灶是另写的一份，有自己的 `isStoveBlockedAbove`）登记时写 `coverCheck=True`。判不判只看这座炉灶是谁
  （`GrillBlocks.checksCover`，熄着的跟着点着的）：经典的 `Server/Stove.covered`、设备接口、站点的 `GrillOpen` / `GrillView` 都先问它。
  火口的火、烟和噼啪声（`Client/StoveFlame`）对 `StoveList` 里点着的炉灶都放（`StoveFlame.fireMouth`；`flame=False` 登记的火口自己画，`StoveOwnFlameList`），
  灶上东西的烟对点着的都放（`StoveFlame.flames`）；方块 JSON 没写对应组件的引擎不发事件、也就没有。`unlitTicks=False` 登记的熄着时不冷却、不掉东西
  （`StoveStillList`，`GrillBlocks.ticksWhenUnlit`；JE 末影乐事的末地石炉灶熄着时没有 ticker）。
- 同一样原料几条砧板配方的先后（2026-12-16，能力 `cutting_by_tool`）：JE 的 `getMatchingRecipe` 把原料对得上的配方按成品的描述 ID 排、取第一条工具也对得上的，
  还记着上一次用的那条（`lastRecipeID`）。这边按登记的先后（精确的原料在前、标签的在后），不记上一次；新接口不收同一样原料工具重了的两条（`input_taken`），
  所以只有"一条要求某种物品类型、另一条列着这种类型的某件工具"时两种先后才会挑出不同的配方。站点里刀口计划和动作的样子按第一条（HoD 的 `plan` 也取第一条），
  这一刀的产物、声音按挑到的那条。
- JEI 的"炉灶"一类（2026-12-17）：JE 只有营火烹饪一类、炉灶是它的催化剂（`JEIPlugin.registerRecipeCatalysts`），HoD 的 JEI 插件不动它，
  所以 JE 装了 HoD 还能在炉灶下面看到煎蛋，可炉灶站点的烤架不收蛋（`NOT_ON_GRILL`）。这边跟着眼前的炉灶走：炉灶站点在（联动上、HoD 配置里开着，
  `HandsOnOptions.stove()`）时这一类不列蛋那一页（`Compat/Jei/Stove.grills`，和站点的书 `StationBooks.grillPages` 同一条），没有站点时农夫乐事自己的右键收蛋，
  照 JE 留着；玩家在设置里自己关了炉灶站点时也不列（客户端不按玩家读那个开关，砧板摆盘一类也只看配置）。催化剂按 `StoveList` 算（2026-12-17 定的：
  下游登记的炉灶都算）：末地乐事的末地炉灶在 JE 里不是哪一类的催化剂（它没有 JEI 插件），这边是"炉灶"一类的催化剂，新的 arrisJei 上还挂在营火上。
  催化剂栏照 JE 只列玩家拿得到的物品（JE 的 JEIPlugin 只登物品；2026-12-17 定的）：煎锅只列物品 `arris:skillet_item`，炉灶只列点着的，
  放下的煎锅方块 `arris:skillet`、熄着的孪生方块（下游的也一样）不列；旧版 arrisJei 上按用途近似的那条路照旧算它们（栏里看不见）。
- 同一个成品几条厨锅配方：锅里存的是菜（不是配方），盛的时候要的容器、煮的时间按这个成品的第一条活配方（JE 按用的那条配方）。
  经验 2026-12-16 起按煮的时候用的那条（`potUsedRecipes`，见「厨锅物品带着菜」的经验一条），不一样的只剩容器和时间。
- `farmersdelight:heat_sources` 不引 `#farmersdelight:tray_heat_sources`（2026-12-17）：JE 引着，熄着的火盆在托盘标签里、`LIT` 为假，画托盘不热；
  基岩版熄着的多半是另一个方块、没有点燃状态，引了就也成了热源。这边把托盘那几样逐个写进 `heat_sources`（成员和原来一样，农夫乐事自己的方块不变），
  只登记进 `tray_heat_sources` 的方块画托盘、不加热；JE 里只登记进托盘标签、又没有 `LIT` 的方块是热的，这边要热就两个标签都登记（见「厨锅 / 煎锅下面的热源」、TAGS.md「热源方块」）。
- 背刺另认车万女仆的女仆 `ysm_maid:maid`（2026-12-26）：JE 只认玩家（`BackstabbingEvent` 的 `attacker instanceof Player`）；这边她拿着带背刺的武器从背后打
  和玩家一样加伤害、响暴击声，别的生物照旧不加。`DamageEvent` 近战时 `projectileId` 给的是字符串 `"-1"`，不是空（`Helpers/Engine.NOBODY`）。

用户定了的：
- JE 没有解锁进度的工作台配方一直显示（2026-12-17 用户定；听说原版基岩把迷之炖菜藏起来以后又定了一次：照现在这样，不改 `context`；
  见「合成与合成剩余物」）：水桶揉面团、三份迷之炖菜这四份在 JE 是特殊配方（`farmersdelight:dough`、原版的 `crafting_special_suspiciousstew`），
  不进配方书；基岩版原版的迷之炖菜也写 `{"context": "None"}`，不进配方书。这边照用户的规则不写 `unlock`（1.12 格式不写就是一直解锁），
  配方书里看得到。本包自己的农夫乐事说明书 JE 没有，也一样不写、一直显示。
- 旧存档里摆着的橱柜朝向会乱（2026-12-10，用户："橱柜可以不考虑向下兼容，换成方块状态"；对照表 A-193）：橱柜换成新格式以后（见「篮子、绳子、安全网、炉灶」的橱柜一条），
  存档里旧格式的橱柜记着 aux = `facing_direction`（2..5），引擎读档按位重新拆成新的几个方块态（T 波一个自定义状态的探针实机是这样：旧的 aux 2 / 3 / 4 / 5 读成
  `facing_direction` 1 / 1 / 2 / 2、状态 0 / 1 / 0 / 1），柜门画在哪一面就不对了，有的读成开着门的（随机刻里没人开着就换回关门）。2026-12-10 主会话实机
  （`Server/Debug/McdkCabinetOldTest`：改之前的版本 2defadc 里摆四个、各放苹果、存盘，换这一版完整重启再读）：旧的 aux 2 / 3 / 4 / 5（柜门朝北 / 南 / 西 / 东）
  读成柜门朝南关着 / 朝南开着 / 朝西关着 / 朝西开着、`facing_direction` 都是 0；四个都还是橡木橱柜、苹果都在，调随机刻的处理以后都关着、苹果还在。不加旧存档的修正。
- 熔岩炼药锅 / 热源按方块状态判（2026-11-26，用户："热源标签可以支持一下方块状态判定"）：JE 的 `heat_sources` 里有 `minecraft:lava_cauldron`，
  基岩版没有这个方块（3.10 实机：`SetBlockNew("minecraft:lava_cauldron")` 放出来的是盛水、0 级的 `minecraft:cauldron`），它是炼药锅的状态 `cauldron_liquid` = lava。
  这边标签里写的是 `minecraft:cauldron`，另带状态条件（`cauldron_liquid` 是 lava、`fill_level` 至少 1；`Shared/Data/Cooking.HeatSourceStateDict`），
  锅 / 煎锅下面、手持煎锅身边处处按条件判，玩起来和 JE 一样（3.10 实机：厨锅放在熔岩 6 级的炼药锅上热、放在盛水的上面不热，熔岩改成 0 级后凉了；
  客户端按 aux 判和服务端一致，见「厨锅 / 煎锅下面的热源」）；按这个标签认热源的别的模组也要看这两个状态（TAGS.md「热源方块」）。
  别的模组自己的"一个方块 + 某个状态"的热源用新联动接口 `ext.registerHeatSource(方块名, states=...)` 登记（EXTENSION-API.md §6.1；见「厨锅 / 煎锅下面的热源」）。
  照 JE 往 `farmersdelight:heat_sources` 里写 `minecraft:lava_cauldron` 不起作用：世界里没有叫这个名字的方块（方块标签的成员名引擎不校验，
  3.10 实机；写了会不会往日志里记一条没量过）。
- 下界合金刀（2026-11-26）：和 JE 一样只有锻造台这一条，下界合金升级锻造模板 + 钻石刀 + 下界合金锭
  （`bp/recipes/arris_netherite_knife_smithing.json`，`minecraft:recipe_smithing_transform`）；原来工作台的"下界合金锭 + 木棍"删了。
  引擎收了这条锻造配方（按原料、按成品都查得到），在锻造台界面里真做过：第九轮用带锋利 III 的满耐久钻石刀做出了下界合金刀，附魔留着；
  第十轮只剩农夫乐事自己这一条配方，模板 + 钻石刀（锋利 II、耐久剩 100 / 1561）+ 下界合金锭 → 下界合金刀，附魔留着、耐久 570 / 2031
  （已损耗的 1461 跟着走，和 JE 一样）。
- 团队的烹饪原料标签以森罗物语厨房网易版的 18 个为准（2026-11-26，用户："森罗物语提交了 tag 相关的规范……可以开始做农夫乐事相关的 tag 联动适配了"；
  见「标签（netease_tags）」、TAGS.md「和森罗物语的标签对照」）。和 JE 不一样的几处：规范的粗标签生的熟的都算，JE 森罗的配方只收生的
  （`#forge:raw_beef` 这些），所以网易版森罗的牛肉菜也收农夫乐事的牛肉饼、熟鸡块这些熟的（网易版森罗自己定的口径，农夫乐事照它登记）。
- `common:` 物品标签一律单数（2026-11-26，用户："我们规定以后的模组物品tag都按单数设置"）：JE 写复数的标签（`forge:seeds` / `c:seeds`、`c:crops`、
  `minecraft:flowers`……）这边叫 `common:seed`、`common:crop`、`common:flower`，照 JE 写的配方 JSON 里的复数名照旧认（别名表 `Tags.JE_NAMES`）；
  照 JE 原名的 `farmersdelight:` 标签不改（见「标签（netease_tags）」）。
- 意面和面条不是一种（2026-11-26，用户："意面和面条不属于同一种"）：农夫乐事的生意面不进森罗的 `common:noodle`，森罗的生面条也不进 `common:pasta`，
  两边互不认，和 JE 一样（JE 里森罗的面条菜写死自己的生面条，两个兼容模组也没把两样当成一种）。原来主会话定过"生意面算面条"，这一条取代它。
- 工作台配方按标签（2026-11-26，见「合成与合成剩余物」）。和 JE 不一样的几处：有序配方里会剩容器的格子写具体物品（蛋糕、巧克力派、芝士蛋糕、
  派皮的奶，厨锅的水桶），所以别的模组的奶、水桶进不了这几样有序配方；铁锭写物品（`minecraft:iron_ingot`），别的模组的铁锭不认。
  前置包在场时工作台不出砧板菜，按砧板的菜谱表（`DishList`，写标签的配方按词表的静态成员展开）认：格子里有别的模组并进标签的东西时
  对不上，工作台照出这道菜（砧板也不收它），这个口子先留着（主会话定的，不动 `DishStation` / 前置包那一侧）。2026-11-26 第十一轮实测确实如此：
  带前置包时工作台自检里标签格换成探针包番茄的例子做出来了，农夫乐事自己的成员摆的被拦下。
- 贴图都换成 JE 1.3.4 的（2026-12-31 用户定，见「贴图照 JE 1.3.4」）：先换了和 JE 同名、还是旧版美术的 31 张，看了对照以后名字不一样的 17 张也换了
  （蜜汁火腿、烤鸡、牧羊人派的托盘和菜跟着照 JE 1.3.4 的模型重转，稻穗、野生稻只换图）；换下来不再用的 11 张旧图留在包里。

2026-11-26 四轮实机量过、照着改了或核过的：刀打一下掉 1 点耐久（和 JE 一样）、拆方块掉 2 点（改回 1 点）、`attack_damage` 加在基础 1 点之上（五把刀各减 1）；
原版堆肥桶空桶第一件必成、7 层不收不扣（脚本堆肥照做）；原版成熟作物的掉落分布和时运（沃土上的原版作物照它改）；番茄藤放回绳子、舒适回血、
滋养清消耗度、鸡 / 猪 / 兔子认本包的东西、沃土作物的分布、农夫乐事作物的时运也核过，五份覆盖的实体文件加载没报错
（这几份覆盖文件当天晚些时候删了，六种动物改成运行时加组件，同一天用 `McdkAnimalsTest` 重新量过：喂、驯服、回血、长大都对）。
第四轮又核了：狼和鹦鹉的喂食（脚本驯服的狼掉血后喂肉末、熟培根、火腿各扣 1 件、回了血，回多少被野狼 8 点的血量上限截住没量出来，野狼不收；
鹦鹉收番茄种子、卷心菜种子、稻米）；派、菌落、填馅南瓜、野生作物点堆肥桶（3 层入桶、不放成方块，7 层不扣不放，8 层取骨粉、不放）；
装了机械动力时七种土豆加农炮弹药两端都登记上了（没开炮）；锻造台配方引擎收了（后来第九、十轮在锻造台界面里做过，见上面"下界合金刀"）。
还要进游戏看的（写好了、离线测过）：真的右键驯服鹦鹉 / 喂狼、吃下的滋养不冒粒子、效果颜色、方块音效、提示、创造栏、可燃、真的右键（拿绳子点绳子、
熟番茄拿骨粉）、烂番茄的声音和飞行、土豆加农炮真的开炮；还有橱柜 / 篮子 / 厨锅拆下来留不留名字（厨锅 2026-12-09 照 JE 改了，橱柜、篮子见上面"做不到"那一条；`McdkPotNameTest`）。铁砧修刀、刀挖掘的速度 2026-12-09 量过（旧格式的刀：燧石刀只认金锭、
下界合金刀认钻石，挖什么都和铁剑一样快），同一天刀改成了组件式物品，见「刀」。

## 引擎坑（踩过的）

- 方块实体数据（`GetBlockEntityData`）是引擎对象，不是 dict：没有 `.get()`，缺键读出来是 `None`，用 `data["k"] or 缺省值`。
- `netease:face_directional` 的缺省状态 `direction = 0` 会把网易方块模型转 180°（Strata 的 `render --block` 不给状态就是这样），玩家放置时官方文档保证 north 贴图面向玩家；
  所以模型照 JE 的朝向原样转，和 JE 对照出图时要加 `--state direction=2`（不转）。
- 带 `netease:face_directional` 的旧格式整格方块（贴图写在 `blocks.json`），顶面那张图的上沿朝背面，JE 的 `orientable` 一族朝正面：四个朝向都差半圈，底面两边一样
  （Strata 引擎研究 BLOCK_LEGACY_ENGINE §3.3、§10.3；2026-12-19 在下界乐事的炉灶上实机量过）。JE 里跟着 `facing` 转、顶面图又分得出方向的，进包的图先转半圈（`*_cw180.png`），
  会动的每帧各转各的；本包只有两个炉灶方块是这样。
- 网易方块模型挂 alpha 层时两面都画（原版 `terrain.material` 里 `terrain_alpha` 关了剔背面，opaque、blend 没关；2026-12-19 在下界乐事里实机看到的），新格式几何的
  `alpha_test` 也是：没有厚度的面片只贴一面，另一面不写，或者写 `"uv_size": [0, 0]`（引擎不出这个面）。照 JE 两面都贴，左右不对称的图就是重影；开着 `use_ao` 时
  朝着实心方块的那面没有光，是黑的。本包的作物、绳子、沙生灌木、野生作物、闪亮沙拉的菜叶、酿南瓜的甜浆果叶、蜜汁火腿的叶子、烤鸡的脊骨和肋骨都只贴了一面（留哪一面见 `tools/facekit.py`）；沃土上的瓜藤两面都贴，
  但两张图正好重合、两面一样亮（`use_ao` 关着），看不出来。
- JE 按面变暗（朝上 1、南北 0.8、东西 0.6、朝下 0.5，元素写 `shade: false` 的不变）。网易方块模型开着 `use_ao` 时引擎也按面变暗（侧面都是 0.8），可是面照它朝着的那一格
  的光，没有厚度的面片、贴着别的方块的面会黑；关着就六面一样亮。关着、JE 又变暗的，把明暗乘进贴图：`<名>_shade.png` 是 2 × 2 拼的四份，模型的面取自己那一格。绳子和爬绳番茄藤
  中间那根是这样（`py -3 tools/gen_rope_shades.py` 写，`tests/test_rope_shades.py` 逐像素和 JE 比）。贴图名单写在 `blocks.json` 的 `model_textures` 里时，引擎会清掉模型的
  `textures_descriptions`、UV 一律按 16 × 16 算（Strata 引擎研究 NETEASE_BLOCK_MODEL_ENGINE §3.2），几个方块又共用同一个模型对象：番茄藤那张 32 × 32 的图在模型里按 16 × 16 写。
  安全网只有朝上一片，JE 朝上不变暗，一样；从下面看 JE 暗一半，这边一片两面一样亮，要分开就得叠两层，斜看有重影，没做。
- **会发光的方块开着 `use_ao` 也不变暗**：引擎走按面变暗那一支的条件里有一条"方块不发光"（Strata 引擎研究 NETEASE_BLOCK_MODEL_ENGINE §8.1，2026-12-19 第十九轮实机
  在末地乐事、下界乐事发光的盛宴上也是这样），`minecraft:block_light_emission` 大于 0 的一律六面一样亮；JE 给发光的方块只关柔和光照，按面变暗还在。
  本包用网易方块模型又发光的只有还剩几份的闪亮沙拉：`use_ao` 关着，明暗乘进贴图（`py -3 tools/gen_salad_shades.py` 写模型和 `*_shade.png`；`tests/test_lit_shades.py`
  把每个发光的网易方块模型逐面查一遍，新加的忘了做会红）。
- 方块物品在背包里画成什么：网易方块模型写了 `item_texture` 的画那张图，没写的画缩小的模型——十字形的植物漏写，就是一个小一半的立体十字（2026-12-20 在暇事的野生咖啡丛上看到的）；
  新格式的方块画方块，要画平图得写 `minecraft:item_visual`；`client_entity` 写了 `hand_model_use_client_entity` 的只能画 `block_icon` 一张图（砧板的那张是
  `tools/gen_board_icon.py` 从砧板贴图里裁出来的模型顶面那几块：JE 1.3.4 的贴图第 15 行是侧边的深色一条，整张拿来当图标最底下就多一条）。
  这种方块拿在手里、掉在地上画的是 `client_entity` 里叫 `default` 的几何，不跑渲染控制器、动画和脚本（Strata 引擎研究 BLOCK_ENTITY_MODEL_ENGINE §7），
  几何照方块的格子摆；砧板只有最底下 1 像素厚，第三人称吊在手下面、第一人称落到画面外，所以 `default` 是抬到方块正中的一份
  `cutting_board_hand.geo.json`，世界里的渲染控制器画 `board` 那份（`tests/test_cutting_board_model.py` 核对两份只差高度）。
  前置包的格子（背包、创造目录）也是把物品画成掉落物、画的也是这份 `default`，可它给砧板登的摆法（它的 `Vanilla/Client/ModBlockShapes.dropPoses`，
  `offset` 的 y 是 -0.25）是照贴底的旧几何量的，换了抬高的几何以后格子里的砧板偏到右下（右 3.5、下 5.5 像素）。所以主包在客户端联动的 `drops` 一步
  用前置包的 `registerDropPose` 重登一次：别的照它那一行，y 再往下挪抬高的那段（`offset` 的单位是模型棱长，7.5 / 16，-0.71875 在游戏里验过；
  `Compat/Diegesis/DropPoseClientLink.HAND_LIFT`，测试拿两份几何的高度差同时核几何和这个数）。前置包不用改：同一个名字后登的盖掉先登的，
  它那一行在它的客户端模块（`Vanilla/Client/VanillaClient`）导入时就登了——QuModLibs 在加载器系统头一次 `Update` 里导入各包登记的客户端模块，
  `LoadClientAddonScriptsAfter` 在那之后才来（两个包挂在这个事件上的监听都是导入时才挂的，游戏里都收得到）——主包这一步在这个事件里才跑，总在后面
  （这一处先后是从代码推的，没在游戏里单独量过）；格子里画掉落物是前置包 1.0.14 起才有的，更早的版本没有
  `BOARD_DROPS`，这一步跳过。哪天前置包照新几何改了它那一行，测试会提醒把这一步核一遍或拿掉。该是哪种照 JE 的物品模型：
  `item/generated` 的是图，方块模型的是立体的。`tests/test_picture_or_model.py` 列着进创造栏的每个方块，有 `.refs` 时从 JE 反推，漏写、多写、没登记都红；别的几个附属包各有一份一样的。
- 十字形植物的两片面照 JE 写长：JE 的 14.4 像素带 `rescale`，转 45° 后实际是 20.3647 像素（-2.1823 到 18.1823），原版的花也是这么宽；写成 16 像素就窄两成。长在耕地上的
  （`arris:web_preset` = JE 的 `template_crop_cross`，`arris:crop_with_rope` = `template_crop_with_rope`）从 -1 到 15，JE 用原版 `block/cross` 的（稻子、沃土上的火把花是
  `arris:cross`，沙生灌木、野生作物各有一个模型，两种蘑菇菌落是新格式的几何 `geometry.wild_crop`）从 0 到 16。洋葱和沃土上的小麦、胡萝卜、马铃薯、甜菜根是井字形
  （JE 的 `block/crop`，这边 `arris:crop`），四片 16 像素，别改长。`tests/test_cross_plants.py` 逐片和 JE 比四个角，再把资源包里转 45° 的薄片全扫一遍：新加的十字形要登记进去。
- 旧写法 `minecraft:block_light_emission` 是 0~1 的小数，引擎 ×15 取整：写 0.8 / 0.6 / 0.4 / 0.2 这种乘 15 正好落在整数上的值，别靠取整的方向碰运气。
- 方块的爆炸抗性在 JSON 里写 **JE 的数 × 5**：旧写法 `minecraft:explosion_resistance {"value": n}`、1.19.20 起的 `minecraft:destructible_by_explosion {"explosion_resistance": n}`
  都是这个刻度，引擎运行时存的是 n × 0.2（Strata 知识库的反编译读法）；硬度（`destroy_time` / `seconds_to_destroy`）照 JE 的数写，不乘（空手挖炉灶 10 秒，和 JE 一样）。
  实机（2026-12-07，3.10.0.467018）：方块放在黑曜石上，在它上方不同高度引爆不同威力的爆炸，看炸不炸得掉；拿 23 种原版方块（JE 的抗爆从玻璃 0.3 到末地石 9.0）做对照，
  炸得掉的门槛和 JE 的数同升同降，本包的方块全按写的数 × 0.2 落位（写 6.0 的炉灶、厨锅、煎锅和书架 1.5 同档；写 0.8 的榻榻米是新写法，一样比玻璃还脆）。
  官方文档 `destructible_by_explosion` 一节那句"实际爆炸抗性 = 5 × explosion_resistance"照字面读是反的，以实测为准。2026-12-07 之前全包写的是 JE 的数，抗爆只有 JE 的五分之一。
  `tests/test_block_strength.py` 守着：表里是 JE 的数，比的是 JSON = JE × 5，`bp/netease_blocks` 里每个方块都要在表里。
- 组件式物品（行为包 `items/`）和网易旧格式物品（`netease_items_beh/`，1.10）不一样的地方，2026-12-09 主会话实机（3.10.0.467018，探针包）：
  放进 `netease_items_beh/` 的 1.20.50 文件注册不上（没有报错）；旧格式 `netease:weapon` 的铁砧修复材料由 `level` 定（0 金锭、2 铁锭、3 钻石、4 下界合金锭），
  里面加 `minecraft:repairable` / `minecraft:digger` 不起作用。组件式的 `repairable` 管用（1.20.50、1.21.40 都试过）；`digger.destroy_speeds` 按方块名、按 netease_tags
  方块标签的 `q.any_tag(...)` 都生效，本包的方块也认，不在表里的方块按空手的速度（剑自带的加成没有了）。`GetItemBasicInfo`：`itemType` 空串、`itemTierLevel` −1、
  `weaponDamage` 0、`enchant_slot_type` 照槽位（sword 是 16）。`minecraft:damage` 写 N 实打 N + 1（和旧格式的 `attack_damage` 一样）；能带的魔咒和旧格式的剑一样
  （锋利、抢夺、耐久、背刺发得出来，效率、精准采集、时运发不出来）。被玩家拿着打一下扣 2 点，挖方块一点不扣（旧格式的剑：打一下 1 点、挖一块 2 点）。
  存档里背包中的旧格式物品，定义换成同名的组件式以后还在，耐久、魔咒原样。
  铁砧上同件合并（2026-12-17 第三轮实机，核对员量的）：组件式物品右边那件的剩余耐久按 1.7 倍算，和 `minecraft:repairable` 里写的表达式对不上；
  原版物品照 JE 的「左 + 右 + 0.12 × 上限」。用 `repairable` 指定的专属材料修照常。见「刀：组件式物品、挖掘、磨损」的修复一条。
  创造栏的分类进不了网易的自定义页签：`menu_category.category` 写自定义页名（`arris_farmers_delight`、`itemCategory.name.arris_farmers_delight`）、
  `description.category` 写它（带不带 `register_to_create_menu`、带不带 `menu_category`），物品都注册得上，`GetItemBasicInfo` 的 `itemCategory` 都读出 `items`
  （退回缺省页）；写 `equipment` 读出 `equipment`；旧格式物品写 `category: arris_farmers_delight` 读出 `custom`。Strata 对 `menu_category.category` 写自定义页名
  报整件物品解析失败，实机物品照样注册得上，以实机为准。
  名字：组件式物品缺省的名字键是 `item.<identifier>`（旧格式是 `item.<identifier>.name`），语言文件里没有这个键时 `GetItemBasicInfo` 的 `itemName` 两端读出来就是它，
  铁砧的名字栏、悬浮提示也显示它；`minecraft:display_name` 的 `value` 写语言键（`item.<identifier>.name`）就读出那句话，直接写字也行、但不跟着语言走。
- 按 `(方块名, aux)` 把方块放回去不可靠：树叶被邻格变动置了 `update_bit` 以后 `GetBlockNew` 读回 aux 1，照它 `SetBlockNew` 写回去成了深色橡木树叶
  （2026-12-17 核对员在农夫暇事的场景还原上实测）——aux 拼方块状态的规矩读、写两头对不上。自检摆场景记方块名 + 方块状态（`GetBlockStates`），
  放回时先放方块名（aux 0）、再 `SetBlockStates`，读回核对（`Server/Debug/SceneUndo`：游戏内自检摆场景都经它记、经它放回，原来照记的先后放的传 `inOrder=True`；跑 start / collect 的离线测试用 `tests/undokit.Watch` 把原样换成置了 update_bit 的树叶再核对，`tests/test_selftest_restore.py` 扫源码不许再按 (名字, aux) 或只按名字放回）。
  另外 `SetBlockNew` 往本来就是空气的格子写空气返回 False，不是没写上：要知道放没放回，读回来看。
  每个收场放回方块的自检，返回里都有 `not_restored`（读回来对不上的格子 `[坐标, 要的方块名, 读到的方块名]`，不影响 ok；start 没摆全、当场收回的那次也有；
  定时器里收场的先记在自己的 run 里、collect 再交）；`tests/test_selftest_restore.py` 也扫这一条：放回方块的调用不许单独成一句、把结果扔掉。
- 精准采集挖掉的方块掉它自己（带着 aux），不查战利品表：空表、按阶段掉别的东西的表都拦不住；`DestroyBlockEvent` 的 `dropEntityIds` 里还有邻格跟着
  碎掉的，也可能有玩家先前掉在那儿的一叠（脚本造的掉落物当场并进身边半格以内同样的那一叠、返回那一叠的 ID；引擎挖方块掉的当场不并），整单删会把它们一起删了。
  换掉落经 `Helpers/MinedDrops.ReplaceDrops`，空表加脚本掉的经 `Helpers/ScriptDrops`，照自己战利品表掉的由 `Server/MinedBlocks` 照生成的表换（见「战利品、刀与喂养」，2026-12-19 实机）。
- 随机刻：自定义方块（`netease:random_tick`）和原版方块一样，一格每刻轮到约 **2.35 / 4096** 次（规则值 `randomtickspeed` 1 时；JE 的缺省 3 是 3 / 4096）。
  实机（2026-12-07，3.10.0.467018）：256 株成熟洋葱数 `BlockRandomTickServerEvent`、64 株原版仙人掌读 age 数长了几次，两样一样多：白天 2.23、夜里 2.42、
  五层不同高度 2.19–2.37、规则值改成 3 时 7.47 ÷ 3 = 2.49；和高度无关，和规则值成正比。`GrowthRates.TICK_RATIO` = 3 / 2.35 照它换算（见「作物生长与耕地」）。
- 亮度带昼夜：随机刻事件的 `brightness` 和 `GetBlockLightLevel(pos, dim)` 读到的是同一个数，= max(方块光, 天空光 − 变暗量)；没有单独读天空光的接口。
  变暗量和 Java 的 `Level.updateSkyBrightness`（skyDarken）一样：0–12000 刻是 0，12500 / 13000 / 13500 是 3 / 6 / 9，14000–22000 是 11，22500 / 23000 / 23500 回到 9 / 6 / 3；
  正午下雨 3、打雷 5，夜里下雨还是 11；玻璃、树叶不挡天空光（玻璃顶、树叶顶下面和露天读数一样）。实机（2026-12-07，3.10.0.467018）：天上七块 8×8 的成熟洋葱
  （露天、露天插火把、石顶四面敞开、石盒、玻璃顶、树叶顶、石盒里插火把），十六个时刻 / 天气各记一段随机刻事件的亮度，整张表在 `tests/test_raw_light.py`。
  石顶四面敞开的白天 9–12（天空光从侧面进来）、夜里低到 0–1（这一块离插火把的那块只有 7–8 格，有几格是火把漏过来的方块光，夜里读到 2–7）；
  火把旁 12–13，夜里也是。`Shared/Rules/RawLight` 照它把 JE 的原始亮度估回来（见「作物生长与耕地」）。
- 原版耕地干透了照样退成泥土，上面是自定义作物（`custom_crop_block`）也一样（原版小麦上面的不退）。退的时候的先后（2026-12-07 实机，3.10.0.467018）：
  耕地先换成泥土 → 上面的作物收到 `BlockNeighborChangedServerEvent`（`fromBlockName` 是耕地、`toBlockName` 是泥土，邻居是脚下那一格）→ 同一趟里紧跟着
  `FarmBlockToDirtBlockServerEvent`（键 `dimension`、`setBlockType`、`x`、`y`、`z`；这时那一格已经是泥土、作物要是被拆了上面已经是空气）。
  `setBlockType` 是官方枚举 `SetBlockType`（`MAN_MADE` 0、`NATURE` 1、`API` 2）。2026-12-09 实机（3.10.0.467018，探针排在所有处理函数前面只记不改）：
  玩家自己摔在耕地上踩坏是 0（生存模式从 4 格高落下，三块地各一次）；**生物（猪）摔下来踩坏是 1**，和自然干掉同一个数（光秃的干耕地、湿耕地，
  36 格里踩坏 9 / 10 格，事件全是 1）；自然干掉是 1。2026-12-07 记的"生物踩坏是 0"是错的。官方文档说指令、接口改的不发这个事件。
  上面的作物收到的邻居事件里 `fromBlockAuxValue` 是耕地原来的湿度：湿耕地被踩时是 7 / 6，干耕地是 0，`toAuxValue` 都是 0；
  自然干掉的 200 个邻居事件全是 0。事件那一刻读耕地上面那一格里的实体（`GetEntitiesInSquareArea(None, (x, y, z), (x + 1, y + 3, z + 1), dim)`）：
  踩坏它的那只猪脚在 y + 0.938（耕地顶面）、`CreateActorMotion(...).GetMotion()` 的竖直分量正好是 0.0（玩家踩的时候是 `[0.0, 0.0, 0.0]`）；
  一直站在耕地上、没摔过的猪脚也在 0.938 / 0.94，竖直分量是 -0.078（每块地头 4 个事件的样本都是这个数；"站着的从来不是 0.0"
  由 `McdkFarmlandTest.mcdk_test_farmland_standing_*` 量）。在这个事件里 `SetBlockNew` 把耕地放回去管用（读回是耕地）。
  `Server/FarmlandKeep` 照这些保住干耕地上的作物（见「作物生长与耕地」）。
- 挡不挡光照 JE（`tests/test_block_light.py` 钉着表，并从 `.refs` 的 ModBlocks 反查）：整格不透明的方块（箱子、米袋、稻米捆、稻草捆、橱柜、炉灶、有机肥、沃土、榻榻米）
  挡住全部的光，写 15；别的写 0。旧写法是 `minecraft:block_light_absorption {"value": n}`（不写 = 不透光，所以每个方块都写），1.19.20 起的格式是 `minecraft:light_dampening n`。
  沃土耕地照原版耕地写 0：JE 的耕地只有整面的底面挡住往下的光，基岩版没有按面挡光。挡光的只能是整格、实心、不透明的立方体：引擎画整格方块的面取面外那一格的亮度，
  挡不挡光它自己看起来一样；网易模型、十字花草、薄片取自己那一格，挡光就画成黑的。2026-11-18 之前那些整格方块都写的 0，光直穿过去。
  实机（2026-11-18，四面和底都是石头、只从上面进光的竖井）：改前这些方块下面 15，改后 0，和原版橡木板一样；点着的炉灶下面 12（自己发的光照样往外传）；
  `GetBlockLightLevel` 读挡光方块自己那一格是 0（发光的也是）。28 种方块改前改后同机位截图逐像素比，没有差别；炉灶上的食物（掉落物）最低在顶面以上 0.019 格，熄着的炉灶上也照常亮。
- 它的读取走 Python 侧缓存，**只有赋值才会写进引擎、随存档落盘**，缓存在区块卸载时丢弃：
  改了取回来的字典 / 列表之后一定要整体赋值回去，否则区块卸载后恢复原值（煎锅曾因此刷熟食）。
  键必须是 `str`、列表元素类型要一致、值不能是 `unicode`，不满足时引擎只打日志不报错。
- `/setblock`、`/fill`、结构放出来的方块不走 `ServerPlaceBlockEntityEvent`，方块实体数据里没有初始化过的键，读取处要补默认值。
- `ServerBlockUseEvent` 的取消字段是 `cancel`；`ServerItemUseOnEvent` 的是 `ret`。
- `DestroyBlockEvent` / `BlockRemoveServerEvent` / `BlockRandomTickServerEvent` 的方块名字段是 `fullName`，其余事件是 `blockName`；
  `BlockRemoveServerEvent` 的维度字段是 `dimension`。
- 营火点燃 / 熄灭只改 `extinguished` 状态、名字不变：判断热源要读状态（`Helpers.Heat.IsHeatSource`）；熔岩炼药锅也是状态（`minecraft:cauldron` 的 `cauldron_liquid` = lava，没有 `lava_cauldron` 方块），
  方块状态只有服务端读得到。
- 原版的火焰 / 烟粒子（`minecraft:basic_flame_particle`、`basic_smoke_particle`、`campfire_smoke_particle`）都是 `emitter_rate_manual`：`Create` 返回非 0 的编号、却一颗粒子也不发，
  要再调 `EmitManually`，而且原版 JSON 的发射器寿命是 `expiration_expression: 0`（不会自己结束 [推断：没有在游戏里看过它被销毁]）；一次性的粒子在资源包里写自己的
  （`emitter_rate_instant` + `emitter_lifetime_once`，`rp/particles/arris_stove_flame.json`）。
- `netease:block_entity` 的 `client_tick` / `tick` 是方块实体的标志，存档里的方块实体会盖过方块 JSON（`ModBlockActor::load` 先照组件建、再拿存的 `_tick` / `_tickClient` 盖）：改了方块 JSON 里这两个开关，
  旧存档里已经放着的方块不受影响，要重新放（或换一次方块）。`netease:block_animate_random_tick` 是方块级的组件，旧存档里的方块也有。
- 客户端读方块实体数据拿到的是 NBT 形式，每个值包成 `{"__type__": …, "__value__": …}`（`Client.Engine.unwrap`）。
- 世界时间（`CreateTime().GetTime()`）会被 `/time set` 改、被 `doDaylightCycle false` 冻住，不能拿来做 tick 节拍：
  用 `Shared/Rules/Ticks.Pacer`（真实时间）。
- 客户端读方块实体数据时，服务端存的 None 读出来不是 None、也不是缺键：实机（3.10.0.467018）是 `{'__type__': 1, '__value__': 2}`，解包后是整数 2。
  所以物品先过 `BlockDisplay.isItem` 再用，开关只认 `in (0, 1)`（砧板的"插着"标记清掉以后曾被读成插着；取回过东西的空砧板，区块一重新加载客户端就报
  `'int' object has no attribute 'get'`——`Client/BlockItems._itemsFromExData`，`tests/test_block_items_exdata.py`）。
- 服务端 `SetBlockNew` 放的方块，客户端不发 `ModBlockEntityLoadedClientEvent`；这个事件也可能重复触发——客户端渲染要幂等，
  内容以服务端广播为准。
- 客户端掉落物（`AddDropItemToWorld`）：轴心在贴图底边中点，缩放 1 时贴图边长 **0.45 格 = 7.2 像素**（`ItemPose.ITEM_SPAN`；引擎是调用方缩放 0.3 x 物品变换 1.5，方块物品的小立方体 0.25 格）。2026-11-19 之前按半格 8 像素算，站点里和方块上摆着的东西都只有九成大、还朝贴图的底边偏 0.4 x 缩放 像素；实机重量过（蛋糕 7.1、虞美人 7.2），改完截图对过砧板上的蛋糕正好 10 像素见方。画成平面的方块物品（花、野生作物）另外被抬高 0.2 格、轴心在离底边 5/16 个边长处（`RAISED_PIVOT` = 2.25 像素）。经典摆法里 Java 的 `scale(s)`：立方体是掉落物缩放 `2 s`，贴图是 `16 / 7.2 x s`（`BlockDisplay.FD_SCALE / FD_SPRITE`）；`SetDropItemTransform` 的 `rot=(x,y,z)` 是
  R = Rz·Rx·Ry，"躺平后再绕竖轴转"要先拼矩阵再换算（`ItemPose.engineEuler`）。
- 新加的自定义魔咒（`netease_enchants/`）、方块、物品定义要**完整重启游戏**才登记，重进存档不够（配方 JSON 重进存档就生效）。
- 带方块态的自定义方块不写战利品表时，掉出来的物品带着方块的 aux（实机：配了对的榻榻米掉 `arris:tatami` aux 8，和普通的叠不到一起）：写战利品表 `set_data 0`。
  `netease:face_directional` 的 `direction`、`netease:block_chest`（注册时引擎自己加朝向：原版箱子的 `facing_direction`，2 北 3 南 4 西 5 东，
  2026-12-09 实机读的旧格式橡木橱柜；见「橱柜的开门 / 关门声」；新格式的橱柜还带自己的方块态，aux 是它们按位拼起来的）也一样（2026-12-07 实机：橱柜、篮子、短垫、长垫的脚、关着的绳栅栏门、
  砧板、点着的炉灶拆下来物品的 aux 就是朝向；捡起来能和 aux 0 的叠在一起，可脚本里按 (名字, 0) 查表的地方认不出）。战利品表里点名的物品不写 `set_data` 时
  aux 是 0（2026-12-07 实机：剪刀剪下的满龄菌落），本包照样写明；`tests/test_block_drops.py` 守着。`netease:block_chest` 写了战利品表以后，拆下来箱子里的东西
  照掉、方块自己只掉表里那一个（2026-12-09 实机：放了一个苹果的橡木橱柜掉橱柜 1 个 + 苹果 1 个）。
  1.19.10 起的格式 `minecraft:loot` 直接写路径字符串，网易 1.10 格式是 `{"table": 路径}`。
- 新格式（1.21.90）的 `netease:block_chest`（2026-12-10 实机，橱柜的探针）：`SetBlockStates` 改任何一个方块态，柜里的东西当场全掉成掉落物（开着界面时也一样，界面不关）——
  要改就同一次调用里先把格子读出来、清空、改、原样放回（`Server/CabinetStates.apply`）；引擎照样给原版箱子的 `facing_direction`，但不按它转新格式的模型、
  permutation 的条件里也读不到它（`query.block_state is making use of non-registered block state`）；放置特性 `minecraft:placement_direction` 对它不起作用
  （放下来都是缺省值）。旧格式（1.10）的 block_chest 加的自定义状态引擎不注册（只有 `facing_direction` 的 6 个排列，`SetBlockStates` 返回 True、什么都不变）。
  脚本 `SetBlockNew` 的 aux 只收 0～5，6 往上全摆不上，返回 False、那一格还是空气（2026-12-20 第二十一轮实机，三种橱柜 0～11 正反各量过；第二十轮记的 0～7 不对）：
  橱柜柜门朝北、南、西的（0～5）摆得上，朝东的（6、7）和玩家手放的（带着 `facing_direction`，16 往上）摆不上；要朝东就先摆 aux 0，再 `SetBlockStates` 转过去。
  摆上的引擎日志里每个有两行 `Invalid CardinalDirection 255`（第二十轮实机，橡木、棕榈木橱柜）。
  详见「篮子、绳子、安全网、炉灶」的橱柜两条。
- 方块被活塞推、被流水冲（官方文档 + 实机）：不写组件的自定义方块被活塞推着走、流水冲不掉也不进它的液体层（2026-12-07 实机）。`netease:redstone_property` 的 `value`
  只认 `break_on_push`（被推就碎、照战利品表掉东西，闪亮沙拉和短垫 2026-12-07 实机碎了并掉出自己）；`netease:water_destory`（官方的拼写）写 `true`："无法摆放在水源和流水方块中，
  会被流水摧毁，可以在方块的 loottable 中设置被水流摧毁后的掉落物"。2026-12-09 实机（`McdkBlockPropsTest`）：被推碎、被冲掉的都照方块的战利品表掉东西，
  带方块实体的方块（苹果派）被推碎不经脚本多掉；写了 `water_destory` 的 `MayPlace` 说放不进水源格（卷心菜 0 级、帆布地毯），空气格行。
  `SetBlockNew` 放的 aux 5 的原版活塞是横着的，臂伸向西边（-x）。
- `netease:aabb`（官方文档）：`clip` 是准星 / 射线，`collision` 是碰撞，单位是格；没有碰撞写全 0；有碰撞的 `clip` 不能比 `collision` 大（否则弹射物命中异常）；
  写成数组时每个盒子的 `enable` 只支持 `query.is_connect`，所以跟着方块实体变的形状写不出来。带 `netease:face_directional` 的方块，盒子跟着 `direction` 转：
  JSON 写的是 direction 0 的，aux 0 / 2 读回来原样、aux 1 / 3 转了 90°（2026-12-09 实机，绳栅栏门的一个盒子；量的盒子转半圈不变，往哪边转、数组里的盒子转不转没量）。
  `GetBlockClip` / `GetBlockCollision` 读回来的是世界坐标的盒子，和 JSON 一致；没有碰撞时读回来六个 0，或者一个贴在格子原点、大小 0 的盒子（沙生灌木；
  它的 `collision` 和野生作物一样写全 0，JSON 上能看到的区别是野生作物、读回来六个 0 的作物都有 `base_block: custom_crop_block`，灌木没有，是不是这个原因没查）。
  1.20.10 起的 `minecraft:selection_box` / `collision_box` 的 `origin` 以方块底面中心为原点（换成格：(origin + (8, 0, 8)) / 16，Strata 知识库 shape_components §1，核实过代码）。
- `netease:block_container` 的 `hopper` 字段（官方文档《自定义容器》、3.5 / 3.8 的更新说明；Strata 知识库反编译的 `NeteaseContainerBlockActor::canPushInItem` /
  `canPullOutItem` 和 `initializeFromNetwork`，3.9 的）：不写时全通（2026-12-07 实机）。`input` 为真时按 `input_slot` 收，写法 `[{"face": 面, "slot": [格…]}]`，
  引擎存成"面 → 格的集合"，按 (格, 面) 查：表里没有的面拒，某个面的 `slot` 是空表那个面全收；`output` 为真时按 `output_slot` 出，它是一张格号表
  （3.8 更新说明的写法 `[1, 10]`；《自定义容器》的示例把它写成和 `input_slot` 一样的 `{face, slot}`，反编译里拉出只按格号查、不看面，所以示例是错的）。
  面的编号照基岩的 `Facing`（0 下、1 上、2 北、3 南、4 西、5 东），给的是容器被漏斗碰到的那个面（反编译的原版熔炉：上面的漏斗进 0 号格是面 1，
  下面抽是面 0）。**这几条都是读代码得出的，没在游戏里量过**（`McdkPotHopperTest` 量）。格子、物品过了这一关才发 `ItemPushInCustomContainerServerEvent` /
  `ItemPullOutCustomContainerServerEvent`（载荷有格号 `collectionIndex`、物品、坐标，能 `cancel`，没有面）。
- `netease:tier`（官方文档）：`digger` 认 `shovel` / `pickaxe` / `hatchet`（斧）/ `hoe`，"用这个工具挖时有速度加成"；`destroy_special` 缺省假，为真时只有拿 `digger` 的工具挖才掉东西，
  `level` 只在它为真时管用。刀不在里面。2026-12-09 实机：加了以后 `GetDestroyTotalTime`（引擎按公式算的）拿对的工具变快，数和 JE 的算法一样（见「方块 JSON 照 JE 的方块属性」），
  真拿工具挖没量过；`destroy_special` 为真的点着的炉灶用 `SetBlockNew(…, 1, …)` 带掉落地拆照样掉东西，拿空手 / 镐真拆没量。
- 自定义方块态按名字**降序**从低位往高位排进 aux（名字大的占低位；arrisCreate 枚举反推，榻榻米实机再验过），往已有方块加状态时按这条挑名字，旧存档的 aux 才解得对。
- 走新管线的方块（`minecraft:geometry` + `minecraft:material_instances`）在 `blocks.json` 里写 `textures` 引擎不认还报错，只留 `sound`；
  `minecraft:geometry.full_block` 的底面贴图右 = 西、上 = 北，比 JE / 旧管线转了 180°，其余五面和 JE 一样。
- 服务端取消 `ServerItemUseOnEvent`（`ret`）拦不住客户端接着"使用物品"（吃）：原版南瓜派对着方块按住右键，放下一个之后还会吃掉一个。
  要在客户端 `ClientItemTryUseEvent` 里取消（`Client/Input.py`：准星对着方块时不吃，`CreateCamera.PickFacing()` 的 `type == "Block"`）。
- QuMod 的 RPC 端点按裸函数名注册：服务端端点一律 `@AllowCall` + `@InjectHttpPlayerId`，玩家身份只认注入的，坐标、维度、背包下标都要校验。
- 主人不是现存实体的组件（`CreateModAttr("随便一个名字")` 这种）存不住：引擎每 18000 帧（10 分钟）清一次，之后工厂给新的空组件（3.10 实机，内省 `EntityMgrServer.mCheckEntityFrame`）。
  别拿假 id 当全局存储；兼容入口的 `"arris"` 靠 `Server/LegacyApi` 每秒查、挂回去（见「联动契约与客户端的表」）。
- `OnScriptTickClient` 这类每帧事件引擎不带参数，处理函数写 `def f(args=None)`（Strata 沙箱 `script inspect` 抓到的）；`ItemPosType`：背包 0、副手 1、主手 2、盔甲 3。
- Netease 没有"按住使用"的服务端事件（据引擎反编译，武器类物品的 `use` 不会 `startUsingItem`，没实机核），要知道玩家有没有按住右键只能让客户端报告
  （`RightClickBeforeClientEvent` / `RightClickReleaseClientEvent` + 每帧事件里的心跳，服务端对超时的当松手）。
- 给玩家看的句子不用全角冒号"："：游戏的字体把全角标点画得窄、后面不留空，冒号后面的字会挤在一起。写英文冒号加一个空格（冒号后面空一格）；句末的冒号（后面是换行或字符串结束）只换成英文冒号，不加空格。
  语言文件、服务端提示（`Shared/Data/Tips`）、界面上的句子（`DishStation.statusText`）、物品悬停文字（物品 JSON 的 `netease:customtips`、`PotItem` 写进 `customTips` 的那两句）、成就文字、指南书（`Shared/Data/GuideBook`：分类名、标题、正文）都算；
  照 JE 翻译抄来的也一样换（JE 的 `zh_cn.json` 用全角冒号）。日志、`print`、接口的出错信息、注释、文档不算，不用改。
  `tests/test_player_text_colons.py` 守着两条：没有全角冒号（上面这些加物品 / 方块的 JSON 都查）；英文冒号后面是空格、换行或句末（语言文件、`Tips`、`PotItem`、`statusText`、成就文字、指南书查；
  物品 / 方块的 JSON 不查，悬停说明里有 `05:00` 这样的时间）。第二条先去掉 `§x` 颜色码，只放过三种写法里面的冒号：物品 / 方块 / 标签的 ID（`arris:x`，命名空间在测试里写死几个）、网址、时间；
  要加例外就往测试里的 `SHAPES` 加一种写法，不要整类放过。已经拆下来、带着旧写法悬停文字（`装有3份：`）的厨锅物品：悬停文字是拆锅时写在物品上的，没有代码按这段文字认东西（锅里的菜靠 `extraId` 认），旧物品保持旧写法，再放下、拆一次才换成新的。
- 引擎的 `ImportModule`（`serverApi` / `clientApi` 各一个，里面调 `importlib.import_module`）取一个模块有三种结果（3.10.0.467018 单机实机，2026-11-26，
  服务端、客户端线程各量一遍，结果一样；官方文档"不存在返回 `None`"只对第一种成立）。
  第一种，路径的第一段不是已加载的脚本根（那个模组没装、名字写错；连标准库的 `json.nothing` 也是）：返回 `None`，不抛。
  第二种，**脚本根在、下面没有这个模块或子包：抛 `ImportError`，不给 `None`**。文字是 `No module named <缺的那一截>`：缺最后一段就是那一段
  （取 `arrisJeiScripts.api.nothing` → `No module named nothing`），缺中间的包是从它起的整截（取 `arrisDiegesisScripts.NoSuchPkg.Thing` → `No module named NoSuchPkg.Thing`）。
  对方装着、但版本旧、没有这个模块，就是这一种。
  第三种，**模块在、它自己导入时出错：把那个异常原样抛给调用的人**，类型和文字都不变（量过四种：`from x import` 一个不存在的名字 → `ImportError: cannot import name …`、
  模块里 `import` 一个不存在的模块 → `ImportError: No module named …`、顶层 `raise ValueError`、语法错 → `SyntaxError: invalid syntax (包.模块, line 6)`，都是 `Exception` 的子类）。
  另一个会话先撞上的：森罗物语的一个接口模块导入时 `ImportError`，一路抛进了前置包内容包的服务端入口模块，那个入口没导入成、端点全没了。
  模块里 `import` 一个不存在的模块，文字和第二种是同一种，区别只在缺的那个名字是不是所取路径的结尾。
  同一个坏模块再取，它的模块体从头再跑一遍、再抛同样的异常（连取三次跑三遍）：失败的模块不留在 `sys.modules`，它出错之前导入成的别的模块留着、不重跑。
  不会给导了一半的模块：只在第一次导入时出错的模块，第二次取到的是完整的。联机、专用服务器、打包发布以后的加载器没量过。
  所以本包取别的模组的模块一律经 `Compat/OtherMods.find(引擎的 ImportModule, 路径)`，调用的地方都照它原来"没装"的那条路走：第一种原样给 `None`；
  第二种（`OtherMods.isMissing`：`ImportError`、只有一个参数、文字正好是 `No module named T`、所取路径以 `.T` 结尾）也安静地返回 `None`——不打日志、不记进 `failures()`，
  那是正常的配置，不是出错（比如新的农夫乐事配还没有 `Vanilla/` 的旧前置包：原版工作台的两个登记口取不到）；别的异常（第三种，包括文字是 `No module named X`、
  `X` 却不是所取路径结尾的）接住，打一行日志（哪个模块）连同调用栈，返回 `None`。
  同一个名字只打一次日志（JEI 每类配方各取一次、四个站点各取一次声明模块），之后照样再取（它可能只是那一次没导入成，不记成永远没装）。取门面时才导入自己模块的那种调用
  （机械动力的 `getExtensionApi` 到这时才 `from ._facade import`）经 `OtherMods.call`：没有所取的路径，抛什么都照第三种。用到的地方：前置包的接口（`Presence`）、声明模块（`Compat/Diegesis/SchemaKit`，
  四个站点的 `View.register`：拿不到就不登记、这一步 skipped）、原版工作台的两个登记口（`TableHooksLink` / `TableClientLink`）、机械动力的 RecipeApi（`CreateRecipes`）和门面
  （`PotatoCannonAmmo`，两端的入口导入时就取）、成就系统的接口（`AdvBoot`，导入时就可能晚接）、arrisJei（`Compat/Jei/Registry`）；游戏里看哪些出过错：`OtherMods.failures()`。
  `Server/`、`Client/` 不导入 `Compat`，那两层现在只有游戏内自检（`Debug/`）取别的模组的模块。测试 `tests/test_other_mods*.py`（五种回答：抛 `ImportError`、抛别的异常、`None`、
  对方装着却没有这个模块、正常的模块）。
  QuModLibs 的加载器（`QuModLibs/Systems/Loader/Server.py` / `Client.py` 的 `regSystemInit`，照代码读的）按 `modMain.py` 登记的顺序导入入口模块，每个单独 `try`：一个入口导入失败只记一条
  "系统文件错误"，不连累排在后面的入口；但它自己只做了一半——出错之前挂上的监听、登记的东西留着，之后的没做，这个入口也不会再导一次。
- 引擎的事件派发（3.10.0.467018 单机实机，2026-11-26，两端各量一遍：自定义事件 `BroadcastEvent`，引擎事件 `AddEntityServerEvent` / `AddEntityClientEvent`）：
  同一事件的监听按挂上的先后同步派发；一个监听抛异常，引擎在事件总线里逐个接住、往错误日志打一段调用栈，**后面的监听照常收到这一次事件**，
  广播的人（调 `BroadcastEvent` 的）收不到这个异常，抛过异常的监听也不会被摘掉（下一次事件照样调它）。所以一个监听出错不连累同一事件的别的监听，
  但它自己停在出错的那一行，后面的没做：在事件里取别的模组的模块（`CreateRecipes`、`Compat/Jei/Registry`）经 `OtherMods`，就是为了取不到时照"没装"那条路走完。
  本包 ready 广播（`Api/ExtensionApi/Ready.py`）外面那层 `try` 照这个量法接不到别的模组处理函数的异常，只是第二道。

## 新增内容的清单

新食物 / 方块 / 配方需要同时改：
1. `Shared/Data/` 对应的表（厨锅配方、砧板配方、可烹饪食物、作物阶段……）；
2. `bp/netease_items_beh/`、`bp/netease_blocks/`、`bp/recipes/`、`bp/loot_tables/` 的定义；新方块在 `tests/blockkit.py` 的 JE 对照里登记，
   被推就碎、被流水冲掉、形状、挖掘工具、带方块态的掉落照 JE 写（见「方块 JSON 照 JE 的方块属性」，`tests/test_block_*.py` 守着）；
3. `rp/` 的贴图、模型、`netease_items_res`、`blocks.json`。
   JE 的方块模型（盛宴一类）用 `tools/je_model_to_netease.py` 转，不手抄坐标（见"闪亮沙拉"一节）。

Python 只管运行时行为，物品 / 方块是否存在由 JSON 决定。新东西都放进前置的 `bp/`、`rp/`；本体的 `arrisFarmersDelightBp/`、`arrisFarmersDelightRp/` 是空包，
什么都不往里放（见「发版」）。

## 测试

```
py -3 tools/run_tests.py           跑全部（按每个文件第 2 行的 "# runner: py2|py3|both" 选解释器）
py -3 tools/run_tests.py cooking   只跑文件名含 cooking 的
FD_GAME_DIR=<不存在的目录>         照 CI 的样子跑：当本机没装游戏（tools/vanilla_pack.py），对原版资源包的核对跳过或只比本包的
```

`tests/` 只测不依赖引擎的部分（`Shared/`、`Api/`、`Server/EventRegistry.py`）和静态结构；
与引擎交互的部分用 Strata 的 `script_inspect` / `script_run`（沙箱加载、按剧本驱动事件）和游戏内实测。

- `fdtest.py`：农夫乐事包的导入与用例收集（`tipText`：服务端的一句提示在中文的游戏里显示成什么，假引擎的 `ShowTip` 记它）；`test_handson_*.py` 是 HoD 规则内核的测试。
- `engineitem.py`：引擎把物品读出来是什么样——没设置的也带着全套键（耐久 0、空的附魔列表、空串的 `customTips` / `extraId`、None 的 `userData`……，2026-12-20 实机）。各个假引擎存测试写的那几个键，
  读给玩法代码的经 `read` 补全、写进来的经 `written` 去掉没设置的（`test_engine_item.py`）；新写的假引擎也要这样，不然"有没有这个键"写错了离线看不出来。
- 按玩家的语言给的字：`test_tips.py`（服务端提示：语言文件、JE 的键、每一处调用、载荷、真的 `ShowTip` / `OnTip`）、`test_pot_screen_texts.py`（经典厨锅界面）、`test_jei_texts.py`（JEI 五类；砧板页的概率另在 `test_jei_cutting_chance.py`，分解页在 `test_jei_decomposition.py`），
  站点上的字在 `test_station_texts.py`（要前置包）。
- 食物 / 小刀对 JE 1.3.4 的核对：`jefood.py`（参照表，抄自 FoodValues.java / ModItems.java，不依赖 .refs）、`test_food_values.py`
  （营养、饱和度、容器、使用时长、效果、提示）、`test_knife_values.py`（耐久、附魔能力、防火）；`test_food_effects_rules.py` 测
  `Shared/Rules/FoodEffects.py`，`test_food_effects_server.py` 把假的 Engine 模块塞进 `sys.modules` 来驱动 `Server/FoodEffects.py` 的事件处理。
- JE 方块模型转网易模型：`test_je_model_convert.py`（转换工具对 JE 烘焙规则逐顶点逐 UV）；闪亮沙拉：`test_gleaming_salad.py`（方块 / 战利品 / 盛菜 / 模型 / 砧板摆盘，
  JE 资源在场时重转空盘的模型比对，`FD_JE_ASSETS` 指定位置）、`test_lit_shades.py`（四个发光的阶段按面变暗）、`test_gleaming_sparkle.py`（闪光的概率 / 位置 / 粒子文件 / 客户端处理，假的 `Listen` 与 `compFactory`）；
  六种盛宴的整份物品堆叠 1：`test_feast_stacks.py`（只有 stage0 进创造栏、做出来和拆下来的整份都是 stage0，`.refs` 在时从 ModBlocks / ModItems 重推）；
  派和盛宴的"可放置"提示：`test_placeable_tips.py`；五种盛宴的模型是 `gen_feast_models.py` 现在写的、牧羊人派的侧面取 1.3.4 的行：`test_feast_models.py`；
  砧板的几何逐面对 JE：`test_cutting_board_model.py`；和 JE 同名的贴图逐像素是 JE 的原图：`test_je_textures.py`（「贴图照 JE 1.3.4」）。
- 挖掉以后地上有什么：`test_mined_drops.py`（真的处理函数和注册表在 `fakeengine.py` 上走，`dropkit.py` 管掉落物当场合堆、挖一块的那一串事件）。
- 篮子 / 绳子 / 安全网 / 炉灶（对照 JE，期望值抄自 JE 代码）：`test_basket_rules.py`（收集区、塞的次序、冷却）、`test_basket_server.py`（接线：事件与轮询两条路、红石、
  满了、吸一半、叠放的两个篮子）、`test_rope_reel.py`、`test_safety_net.py`、`test_stove_burn.py`、`test_wooden_basket.py`（配方 / 砧板 / 模型 / 贴图 / 名字）、
  `test_block_strength.py`（硬度、爆炸抗性（JSON 写 JE × 5）、亮度；`bp/netease_blocks` 里每个方块都在它的表里）、`test_event_wiring.py`（每个 `registerHandler` 的事件在 ModServer 里有人监听，触发组件在方块 JSON 里）。
  `RopeAndNet` 导入了离线导入不了的 `QuModLibs.Server`，这几个测试先往 `sys.modules` 里塞一个只有两个装饰器的替身。
- 橱柜（见「篮子、绳子、安全网、炉灶」的橱柜两条）：`test_cabinet_look.py`（方块 JSON 的方块态和排列、属性和旧格式时一样、`tools/gen_cabinets.py` 的生成物是最新的、
  抄的 JE 数据、每个状态六个面逐像素对回 JE 模型、开门贴图是 JE 的原图）、`test_cabinet_states.py`（`CabinetLook` 的规则；`CabinetStates.apply` 取出—改—放回，
  假引擎 `cabinetkit.py` 照实机改方块态时把东西倒出来；放下时的朝向）、`test_cabinet_doors.py`（人头、声音和柜门那一面、开 / 关换样子、随机刻）、
  `test_cabinet_doors_client.py`（客户端报开 / 关）、`test_cabinet_selftest.py`（三个游戏内自检离线整条跑一遍）。
- 方块 JSON 照 JE 的属性（见「方块 JSON 照 JE 的方块属性」，JE 的表写在各自文件里，有 `.refs` 时从 JE 的源码 / 数据再推一遍）：`test_block_push.py`（被推就碎）、
  `test_block_water.py`（被流水冲掉）、`test_block_shapes.py`（选取框 / 碰撞箱）、`test_block_tools.py`（`netease:tier`）、`test_block_drops.py`（带方块态的方块由战利品表掉 aux 0 的物品）；
  JE 名到这边方块的对照、读方块 / 战利品表的小工具在 `blockkit.py`；`test_block_props_selftest.py` 把游戏内自检 `McdkBlockPropsTest` 离线整条跑一遍。
- 服务端入口的接线：`modserverkit.py`（把 `Server/ModServer.py` 原样执行一遍，相对导入全换成假的：`Listen` 记下挂了什么、`dispatch` 记下转了什么、别的模块给空壳，不碰 `sys.modules`）、
  `test_mod_server_events.py`（每个事件只挂一个监听、转出去的是同一个参数字典和原来的匹配键、监听函数不重名）。活塞：`test_piston_push.py`、`test_pistons_server.py`、
  `test_piston_selftest.py`（见「活塞推不动带方块实体的方块」）。
- dolorContainer：`test_dolor_vendor.py`（库文件与编译产物的哈希、界面文件登记、导入闭包；随库装入，不手改）、`test_rpc_caller_id.py`
  （客户端可调的服务端端点只用注入的玩家 ID；随库装入）、`test_cooking_pot_book.py` / `test_cooking_pot_menu.py`（厨锅经典界面的食谱规则与
  界面模型，用库的纯逻辑部分在内存里跑，py2 与 py3 都跑：食谱格按搜索过滤与选中的底格、写法按注入的钟轮换、添加食材挑写法的先后与三种拒绝、
  两种界面档的 Shift 点击与双击收集、两种界面档编译出的是同一个界面）。
- 沉浸式交互前置不在这个仓库里：它是单独的作品、单独的工程 arrisDiegesis（`ArrisTeam/netease-diegesis`，2026-11-25 从本目录搬出去，有自己的全套测试）。
  亲手做菜的站点要拿它的源码和测试小工具（它的 `tests/dg*.py`：`dgtest`、`dgstation`、`dgkit`……）一起测：在哪由 `tests/prereqdir.py` 找——环境变量 `FD_PREREQ_DIR`
  给了就只认它（指向不存在的目录 = 当作没有，在装着前置包的机器上照"只 clone 了本仓库"的样子跑），没给就找旁边的 `../arrisDiegesis`。
  用到它的用例先 `import prereq`（`tests/prereq.py`）：找到了把那边的 `tests/` 放进 `sys.path`，前置包里的路径用它的 `BP` / `RP` / `SCRIPTS` / `TESTS` / `DOCS`；
  找不到时以 77 退出，跑器记成跳过。"有它就多查一点"的用例（`test_flat_faces.py`、`test_pan_smoke_particle.py`）直接看 `prereqdir` 的路径，没有就只查本包的。
  只有本仓库时 `py -3 tools/run_tests.py` 的最后一行是「N 项，失败 0，跳过 M」；`test_architecture.py` 只守本包，
  「没装前置包时什么都不联动」由 `test_presence_*.py`、`test_handson_mode.py`、`test_handson_options_gate.py` 守着，它们不需要前置包。
- 合成：`test_recipe_rules.py`（配方 JSON 的静态检查、生成的 `CraftReturns` 表是否最新、原版物品写现在的名字）、`test_recipe_parity.py`（对照 JE 的做法 / 摆法 / 剩余物）、
  `test_crafting_rules.py`（`Shared/Rules/Crafting.py` 和 `Server/CraftReturns.py`，`fakeengine.py` 的假合成格驱动）；配方书的解锁条件：`test_recipe_unlock.py`
  （对照 JE 的配方进度，见「合成与合成剩余物」）、`test_recipe_unlock_selftest.py`（游戏内自检 `McdkRecipeUnlockTest` 离线跑一遍）；背刺：`test_backstabbing.py`。
- 下游追加的表同步到客户端：`tablekit.py`（把行为包脚本根换个顶层包名再导入一遍，得到"另一个进程"里各自的 `Shared/Data`；`downstream()` 照 Ends Delight 的写法经联动契约追加；
  `transport()` 先过前置包 `Shared/Wire.py` 的规矩、再 JSON 来回，py2 里字符串变 `unicode`、元组变列表，和网络上一样）；`test_table_wire.py`（编码）、`test_table_sync.py`（一份包当服务端、
  一份当客户端：内容一致、`tool` 引用、幂等、`AddCookingPotRecipe`、之后追加的只补变了的表、传不了的跳过、不是同一版不并、坏消息不理）、`test_table_sync_stations.py`（真的客户端类：
  砧板 / 煎锅 / 炉灶 / 厨锅 / 四本书对着下游追加的东西，并表前说不认、并表后认）、`test_table_sync_server.py`（进服发一次、定时补发只发变了的表）、`test_table_sync_selftest.py`（游戏内自检的两半）。
- 游戏内自检：`Server/Debug/McdkSelfTest.py`（`mcdk_test_run()` / 约 15 秒后 `mcdk_test_collect()`；collect 照原样放回摆过的格子（`SceneUndo`）、
  删掉那一片新出来的掉落物，run 之前就在的不动，`tests/test_selftest_collect.py`），含切菜板站点用例
  （直接驱动前置包的 Manager，与客户端点击走同一条校验路径；前置没装时跳过）。同目录还有 `McdkDishTest`（砧板摆盘、一桶水揉一叠面团）、
  `McdkBookTest`（食谱书放料）、`McdkPotTest` / `McdkPanTest` / `McdkGrillTest`（三个站点的烹饪；`McdkGrillTest` 还有炉灶四个朝向的自检：服务端读 direction 状态 / aux /
  站点朝向钩子，客户端 `Client/Debug/McdkGrillTest` 读同一格的 aux 和客户端的钩子，在游戏里对起来）、`McdkStoveFireTest`（点火 / 灭火换方块：记下引擎事件到的先后、核对东西带过去，`start` / `collect`）、`McdkPistonTest`（活塞推 / 拉带方块实体的方块：两排活塞，`start` / `collect`）、`McdkBlockPropsTest`（方块 JSON 的属性：活塞推就碎、流水冲掉、放不放得进水里、
  选取框 / 碰撞箱、挖掘时间、拆下来的 aux，`start` / `collect`）、`McdkCraftTest`（工作台合成：摆格子、
  点结果格、核对剩余物和拦截，要用 mc_input 点）、`McdkBackstabTest`（背刺）、`McdkSoundTest`（服务端发出去的放声调用：声音名、音量音调、位置；
  `start` / `trigger` / `collect`），调用方法写在各文件头。几个自检别同时跑（共用玩家脚边的位置）。
  `McdkTableSyncTest`（服务端 `Server/Debug/` 照下游的写法追加石剑当刀、黏土球的切菜配方、木棍 / 圆石煮钻石的厨锅配方、胡萝卜可煎烤，再补发；客户端 `Client/Debug/` 用
  `is_client` 为真的 `execute_code` 看本端的表和站点判断认不认得）。
- HoD 的配置（对照 `HandsOnConfig.java`，期望值抄自 JE 代码）：`optkit.py`（`with Config(skillet=False, ...)` 临时改配置表、出来放回原样）、`test_handson_options.py`（随包的表等于 JE 缺省、读法、
  派生规则、`scaled`）、`bootkit.py` + `test_handson_options_boot.py`（真的 `ServerBoot` / `ClientBoot`（经 `Presence` 和步骤表）和站点模块，引擎换成"什么名字都给无害替身"的模块，前置包服务端 Api 和客户端 Registry 是真的：
  每个开关只关自己的站点（它的步骤是 `skipped`）和连带的东西、32 种组合两端一致、前置包 API 低于 3 整个不联动、没装前置包是 `standalone`）、`test_handson_options_pot.py` / `_pan.py` / `_skillet.py` / `_stove.py`（三种倍率对着 JE 的 `sideTicks` / `timeFor`、FD 右键放的不乘、站点关了的交还）、
  `test_handson_options_book.py`（食谱书开关）；`test_pot_view.py` 里还有拿着容器点锅的哪些节点算盛。
- 联动（沉浸式交互前置）：这几个只用本仓库的东西（`linkkit.py` 是它们的小工具：`link()` / `Modes` 拨联动状态、`install()` 装两端入口的假环境），旁边没有前置包也能跑——
  `test_handson_mode.py`（模式状态机、`linked()`、`whenDecided`）、`test_presence.py`（判定的各种先后：导入时就在 / 事件时才在 / 一直没有 / 太旧，客户端事件之前什么也不碰，模式先于步骤拨到 `linked`）、
  `test_presence_steps.py`（步骤执行器：出错 / 跳过 / 条件；两张表每个目标都存在）、`test_presence_boots.py`（真的入口和步骤模块，站点的 `register` 换成记账的：一个站点一步、连带的东西、关了的站点两端一致）、
  `test_presence_standalone.py`（没装 / 太旧时 `sys.modules` 里没有站点模块、没有它们的监听和端点；装了才有）、`test_presence_notice.py`（前置包太旧的提醒：三次、隔 8 秒、`str`）、
  `test_handson_options_gate.py`（没联动时每个取值函数说 HoD 不在、厨锅 / 煎锅 / 炉灶走农夫乐事原样、不写"做过几份"）。要站点和 HoD 配置照常生效的假引擎小工具（`optkit`、`potfake`、`panclient`、`boardclient`）开头 `linkkit.link()`。
- 取别的模组的模块（`Compat/OtherMods`，见「引擎坑」）：`otherkit.py`（假的 `ImportModule`、五种回答、截住打印数日志和调用栈）；`test_other_mods.py`（`find` / `isMissing` / `call` 本身、`Presence`）、
  `test_other_mods_entries.py`（成就系统、土豆加农炮的两个入口重新导入，机械动力的配方和 JEI 的事件）、`test_other_mods_links.py`（原版工作台的两个登记口，用 `linkkit`）、
  `test_other_mods_views.py`（四个站点取前置包的声明模块，用 `bootkit`，要前置包）。
- 煎锅 / 炉灶上东西朝上那面的熟色：`test_frying_tint.py`（`FryingTint`：表里真的颜色、肉和鱼、没有颜色不染、叠层的 (q, a) 叠回 c）、
  `test_top_overlay.py`（`TopOverlay`：粒子的轴和掉落物的轴对上、平躺只转 y、斜着扣着不给、`Rz·Ry·Rx` 分解、抬高的上下界、余量不为 0（实机：0 会被顶面整块吃掉）、
  停稳两个游戏刻），这两个不要前置包；
  `test_fry_tints.py`（接在 `PanScene` / `StoveScene` 上的 `FryTints`，`panclient.py` 的假引擎记粒子的 `Create` / `SetPos` / `SetRot` / `SetVariable` / `Remove` 和
  `GetIconInfo`：躺稳才亮、和掉落物朝上那面严丝合缝、颠 / 翻时收着、熟了 / 拿走 / 场景没了就删、蛋 / 没颜色 / 方块物品不叠、图集和粒子系统没好时再试、
  老引擎不染、歇着不碰引擎；要前置包）。
- 发版的工具和工作流：`test_release_tools.py`（在临时副本上跑 version 的各个命令（含 `--new-uuid`：配置里每个 manifest 的 UUID 都换、依赖 rp 的跟着换、`3ca4eaf4-…` 不动；
  header / module 的 UUID 两两不同）、tag 的核对（临时 git 仓库里和上一个发版 tag 比 UUID：没有上一个 tag、换了、漏换 header / module、拿了别的 manifest 上一版的 UUID、
  上一版还没有的 manifest 算新的、两个仓库叠在一个目录里的老样子）、更新说明的截短和条数上限；真出一次两个 zip 查根目录、排除项、
  许可文件、注释；配置写错、空包里多了文件、占位文件按包的种类留，结构检查和导入检查各种写法的报错；工作流的触发、job、权限、钉住的 action、调到的参数和 Windows 上装的第三方库，没有 PyYAML 时只做文本断言）、
  `test_split_packs.py`（本体两个包在 git 里只有 manifest 和占位文件，四个 manifest 同一个版本号、八个 UUID 两两不同、名字和说明、谁写依赖，`release.json` 的两个作品正好分了这四个包文件夹）。
- 网易打包机审的代码检查：`test_review_lint.py`（跑法在 `tests/reviewlint.py`）。机审就是 Python 2 的 pylint 1.9.5（astroid 1.6.6），同一套版本在本机跑出来的错和机审报的一样（2026-11-22 两个包被打回的 43 处一处不差，arrisCreate 的 `tools/check_pack_audit.py` 也这么做）；查进 zip 的整个脚本根（自检目录不查），开全部 E 类，只去掉本机没有引擎的 `mod` 包才报的（E0401 / E0611 / E1101 / E1102 / E1103）和机审不查的（python3 检查器的 E16xx、E1111）。pylint 装在引擎同款的 Python 2.7 里：`python2 -m pip install --user -r tools/requirements-pylint-py2.txt`；没装时这一项跳过（环境变量 `FD_REVIEW_LINT=required` 时算失败）。常见的错和改法：模块级字典里初值写 None、之后对它取下标 / 写下标 / `in`（初值写空字典，读没读过另记）；对先是 None 的量取下标、迭代（`x or ()` / `x or {}`，或者分开几个变量记）；混入类里先读后赋、初值在别的类的 `__init__` 里的属性（混入类上写同样的类属性）；`lambda node=node:` 这种同名默认参数（pylint 1.9 的毛病：换个名字）。
- 直接用 `python` 跑单个测试文件会在包目录里留下 `.pyc`；用 `tools/run_tests.py`（它设了 `PYTHONDONTWRITEBYTECODE`）。

## 发版

```
release.json                    这一套的配置：版本号所在的 manifest（第一个是权威来源）、两个作品（packages：zip 的名字、包文件夹、是不是空包、不进包的路径、额外放进包里的文件）
py -3 tools/version.py show     第一行是版本号，下面逐处列出版本号和 UUID；另有 check [--tag vX.Y.Z]、notes（Release 的正文）
py -3 tools/version.py bump --new-uuid       发版的第一步：末位加一、header / module 的 UUID 都换新的（或 set X.Y.Z --new-uuid）
py -3 tools/release_zips.py --check [--version X.Y.Z]            出包前的检查，两个作品都查（工作流的 check job 跑它）
py -3 tools/release_zips.py --version X.Y.Z --out dist           本机出一次包看看：每个作品一个 zip（上传的只用工作流出的）
```

上架分两个作品（照创想附加）：前置「棱花Arris-农夫乐事 前置」是 `bp/`、`rp/`，全部内容；本体「棱花Arris-农夫乐事」是 `arrisFarmersDelightBp/`、`arrisFarmersDelightRp/`，
只有 manifest 和占位的 `entities/.gitkeep`、`textures/.gitkeep`（网易按这两个文件夹认子包；农夫乐事没有网易通用设置要替前置注册，所以本体是空包）。
四个 manifest 同一个版本号，header / module 的 UUID 两两不同；前置和本体之间不写 manifest 依赖，前置先上架，在开发者平台上设为本体的前置模组。
`release.json` 把本体标成空包（`"empty": true`）：仓库里那两个文件夹多一个文件 `--check` 就报错，新内容一律放进前置。

每次发版都要换 UUID、提升版本号（这个仓库一直的做法），工作流会核对。发一版：`py -3 tools/version.py bump --new-uuid`（或 `set X.Y.Z --new-uuid`；
四个 manifest 和 `Api/ExtensionApi/Version.py` 一起改，同一套包之间的依赖跟着换，bp 对别的作品的那条依赖 `3ca4eaf4-…` 永远不动）→ 提交改过的文件 → `git tag vX.Y.Z` → 推送分支和 tag。推上去的 tag 形如 `vX.Y.Z` 就触发
`.github/workflows/release.yml`：`check`（ubuntu-22.04 自带的 Python 3.10：tag 等于版本号、各处一致、UUID 两两不同；有上一个发版 tag 时取那一版的这几个 manifest，
每个 header / module 的 UUID 都不能是那一版用过的（上一版还没有的 manifest 算新的，不报错），有一个没换就报错、写明该敲的命令；`release_zips.py --check`）→
`test`（windows-2022：python.org 的 Python 2.7.18 安装包核对 SHA256 后静默装上，加 3.13 和钉了版本的 Pillow，再往 2.7 里装机审复现用的 pylint（装不上不挡发版，那一项测试跳过），以 `tools/run_tests.py` 的退出码和最后一行为准）→
`release`（更新说明、来源信息、出包、`gh release create`）；在 Actions 页面手动运行照样检查、测试、出包，只列出 zip 里有什么，不建 Release。
一次出两个 zip，每个 zip 的根目录只有它自己的包文件夹（网易的要求）：
`arrisFarmersDelightContent_v<版本>.zip`（前置）根目录是 `bp/`、`rp/`；源码原样（不去注释、不去 print）；不进包的是 `Server/Debug`、`Client/Debug`
（只给 MCDK 调试时手动调的游戏内自检：进包的模块一个也不导入它们，`--check` 守着）、`__pycache__` / `*.pyc`、点开头的文件、`.md` 开发文档；
`bp/` 下多一份 `LICENSE` 和 `THIRD_PARTY_NOTICES.md`。`arrisFarmersDelight_v<版本>.zip`（本体）根目录是 `arrisFarmersDelightBp/`、`arrisFarmersDelightRp/`，
一共四个文件。来源信息（仓库、commit、版本、这次运行的地址、作品名）在每个 zip 的注释里（7-Zip 或 `unzip -z`）。

Actions 用不了的时候，在本机照 `release` 那几步出包：

1. 照常 `bump --new-uuid`，跑全量（带 `FD_REVIEW_LINT=required`，机审那一项不许跳过），然后提交、`git tag vX.Y.Z`。
2. 跑 `py -3 tools/version.py check --tag vX.Y.Z` 和 `py -3 tools/release_zips.py --check --version X.Y.Z`。
3. **从 tag 的干净检出里出包，不要在平时干活的目录里出**：`git -c core.autocrlf=input worktree add --detach <目录> vX.Y.Z`。
   出包工具读的是磁盘上的文件。Windows 上平时干活的目录里，可能有文件在磁盘上是 CRLF、git 里是 LF（`git ls-files --eol` 里 `i/lf w/crlf` 的那些；
   2026-12-14 有 64 个），在那里出的 zip 会带上 CRLF。
4. 在那个目录里依次跑：
   - `py -3 tools/version.py notes --tag vX.Y.Z --out <输出目录>/changelog.txt`；
   - 写一份 `<输出目录>/build_info.json`：`repository`、`commit`（tag 指的提交）、`version`，再加一项 `build` 写明是本机手动打包，代替工作流运行的地址；
   - `py -3 tools/release_zips.py --version X.Y.Z --comment <输出目录>/build_info.json --out <输出目录>/dist`。
5. 推送分支和 tag，再建 Release：`gh release create vX.Y.Z <输出目录>/dist/*.zip --verify-tag --title vX.Y.Z --notes-file <输出目录>/changelog.txt --repo ArrisTeam/arrisFarmersDelight`。
   tag 推上去照样会触发工作流：它要是跑得起来，会自己建 Release。先用 `gh run list` 看它跑没跑，跑完了就不用自己建。

这样出的 zip 和工作流出的逐个文件一样，只有注释不同（v1.0.5 两边都出过，逐项比过）。
沉浸式交互前置（独立工程 arrisDiegesis）有它自己的一套：`tools/dg_version.py`、`tools/dg_release_zips.py`、`tools/dg_release.json`，当初照这里的两个工具写的、只差配置文件那一行；
搬成独立工程以后两边各管各的（它的 `docs/diegesis/DESIGN.md` §3）。
