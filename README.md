# arrisFarmersDelight <img src="img/farmers_delight.png" width="32px">

### 棱花 Arris · 网易版农夫乐事

把 Java 版模组 Farmer's Delight（农夫乐事）移植到网易版我的世界（基岩版）的 AddOn。

## 简介

- 移植的基准是 JE 的 Farmer's Delight 1.3.4（Minecraft 1.20.1，Forge）：玩法照 JE 的源码做，哪里有意不一样、哪里做不到，逐条记在
  [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)「和 JE 的出入」。
- 需要网易版我的世界 3.10 或更新的版本：工作台里按标签写的配方、和别的模组互认原料，靠的都是 3.10 的物品标签（`netease_tags`）。开发和实机核对都在 3.10 上。
- 一个行为包加一个资源包，脚本跑在网易的 Python 2.7 上（ModSDK + QuModLibs）。
- 代码开源（MIT），可以拿来学、拿来改。

## 安装

在网易我的世界的资源中心里，农夫乐事是两个作品，两个都要装：

| 作品 | 里面有什么 |
| --- | --- |
| 「棱花Arris-农夫乐事 前置」 | 全部内容：方块、物品、配方、脚本、界面…… |
| 「棱花Arris-农夫乐事」（本体） | 空包 |

拆成两个是照团队别的模组（创想附加、无中生有）的做法：内容放在前置里，别的模组把它设为自己的前置模组，用到的接口和物品都在里面；
本体只放网易的通用设置，农夫乐事没有自己的通用设置，所以本体是空包。

自己导入（MC Studio、MCDK）用 [GitHub Releases](https://github.com/ArrisTeam/arrisFarmersDelight/releases)，每一版有两个 zip：

- `arrisFarmersDelightContent_v<版本>.zip`：前置，`bp/`、`rp/` 两个包，单独装也能玩；
- `arrisFarmersDelight_v<版本>.zip`：本体，两个空包。

## 可选联动

下面这些一起装上会多出东西，没装照常玩。

| 一起装上 | 多出来的 |
| --- | --- |
| 沉浸式交互前置（单独的作品） | 厨锅、砧板、煎锅、炉灶右键进贴近的操作视角，亲手放料、搅拌、切菜、颠锅、翻面（移植自 JE 的 Hands-On Delight）；砧板站点开着时，砧板上摆的菜不从工作台出，要在砧板上一层层摆；前置包够新时，每个站点能在网易的通用设置里关掉。没装时四个方块照农夫乐事原样用 |
| JEI（arrisJei） | 农夫乐事的配方页：烹饪、砧板、煎锅、炉灶、分解五类，装了沉浸式交互前置、砧板站点开着时多一类砧板摆盘；每一类左边列着做它的工作站，在厨锅、砧板、煎锅、炉灶、有机堆肥上按 U 打开那一类的全部配方。arrisJei 够新时还有：面团、草秆、火腿、刀和七种野生作物的「信息」页，能放进堆肥桶的东西列在「堆肥」页里 |
| 机械动力（arrisCreate） | 石磨磨野生作物和稻穗（8 条），搅拌做卷心菜叶、派皮、番茄酱（3 条），灌注做巧克力派（1 条）；土豆加农炮能打卷心菜、番茄、洋葱、烂番茄、南瓜片、整个的派、派和蛋糕的切片 |
| 成就系统（arrisAdvancements） | JE 农夫乐事的 21 条进度 |

和森罗物语厨房不是代码联动：两边都登记了团队的烹饪原料标签，原料和刀互认，森罗的炉灶也能给农夫乐事的锅加热（[docs/TAGS.md](docs/TAGS.md)）。

## 内容一览

| 模块 | 功能 |
|---|---|
| **厨锅 `arris:cooking_pot`** | 6 格食材、容器格、成品格，放在热源上煮；28 道菜照 JE（蘑菇煲、兔肉煲、牛肉炖、蔬菜汤、番茄酱、饺子、几种意面……），配料照 JE 按标签认，别的模组登记进同名标签的番茄、米、生肉也能下锅；拆下来时锅里煮好的菜跟着厨锅物品走，放回去还在；能接漏斗；界面用 dolorContainer，食谱带搜索和"添加食材"，经典版、携带版两种界面都能用 |
| **煎锅 `arris:skillet`** | 潜行右键才放成方块，放下的那一把记着耐久和附魔，拆下来原样掉回；放在热源上一件一件煎（6 秒一件，火焰附加 I 4 秒、II 起 3 秒），含水的不能煎；也能拿在手里煎：一只手拿煎锅、另一只手拿原料（生肉放不进副手，通常是煎锅放副手），在热源旁边按住右键；照 JE 是铁档的武器（耐久 250，打人分轻、重两种声音） |
| **炉灶 `arris:stove`** | 6 个烤位各自计时（一件 30 秒）；能烤有营火配方的东西：原版的肉、农夫乐事的切片，别的模组写了营火配方的也能烤（煎锅一样）；熄着的用打火石、火焰弹点着，点着的用铲子、水桶熄灭；上面盖着东西（锅、砧板、地毯……）时放不上；站上去烫脚 |
| **砧板 `arris:cutting_board`** | 刀切肉、菜、派、蛋糕、花（花切成染料）；斧削原木（掉树皮）、拆木头做的东西；镐、锹、锄、剪刀拆另外一些（都照 JE 的砧板配方）；别的模组的刀登记进 `common:knife` 标签也能切；潜行拿着工具右键，把它插在板上摆着 |
| **作物和沃土** | 卷心菜、番茄、洋葱、稻米，棕色和红色的蘑菇菌落；骨粉催熟；番茄藤顺着绳子往上爬，拆掉绳上的藤，绳子留下；稻米种在水里，长成两格高；有机堆肥慢慢变成沃土，沃土和湿的沃土耕地像骨粉一样催熟上面的植物，原版作物、南瓜和西瓜的茎也能种在沃土耕地上；带时运的工具收作物多掉作物和种子 |
| **世界生成和交易** | 野生的卷心菜、番茄、洋葱、胡萝卜、土豆、甜菜根、稻米按群系长在世界里，蘑菇岛上有蘑菇菌落；原版的战利品箱里多了农夫乐事的种子、作物、刀、绳子、火腿这些；农民收洋葱、番茄、卷心菜、稻米，流浪商人卖卷心菜种子、番茄种子、稻米、洋葱 |
| **堆肥** | 卷心菜叶、稻米、番茄、洋葱这些能放进原版堆肥桶，带概率，照原版的规则收（空桶第一件必成，到 7 层不再收）；漏斗也能往里送（方块类的东西只能右键放） |
| **盛宴和派** | 烤鸡、填馅南瓜、蜜汁火腿、牧羊人派、寿司拼盘、闪亮沙拉（会发光、冒闪光）放成方块，一份一份盛出来；苹果派、巧克力派、甜浆果芝士派和原版的南瓜派能放成方块，一块一块吃，拿刀切成片；下面要有方块撑着 |
| **绳子和安全网** | 绳子能爬（爬着不受摔落伤害、不踩坏耕地），空手右键拉响绳子顶上的钟，潜行空手右键卷回最下面一节，拿着绳子点绳子接到最下面（潜行时往点的那一面接）；掉在安全网上不受摔落伤害、会弹起来（潜行时照常摔）；绳栅栏和绳栅栏门 |
| **篮子、橱柜和存储方块** | 竹篮、木篮吸进落在里面和上面一格的掉落物（旁边有红石信号时不吸）；11 种木头的橱柜，有人开着时是开门的样子；6 种箱装作物、袋装稻米、稻穗捆、草捆 |
| **榻榻米和粗布毯** | 榻榻米方块、长榻榻米垫（两格）、短榻榻米垫，粗布毯 |
| **合成** | 配方照 JE（奶桶和奶瓶、熟羊肉和熟羊排可以混着放）；原料用完剩下的容器照 JE 还：空了的那格放回空桶、玻璃瓶、碗，面团配方的水桶原样留下 |
| **刀和背刺** | 燧石、金、铁、钻石、下界合金五把刀（在原版的"装备"页）；背刺魔咒（最高 III 级）：从背后打中，伤害 ×1.4 / 1.6 / 1.8。JE 里是刀的魔咒，网易的自定义魔咒只能挂在剑这一类上，所以原版的剑也可能附上 |
| **食物和效果** | 滋养 `arris:nourishment`：带着它跑跳不掉饥饿值、也不掉饱和度，受伤时照常花饱和度回血，菜肴和蘑菇煲、甜菜汤、兔肉煲给它，时长照 JE 分 30 秒、1、3、5 分钟；舒适 `arris:comfort`：照 JE 1.3.4，没有生命恢复效果、饱和度用完时每 4 秒回 1 点血（JE 1.3.2 起没有食物给它，只能用指令拿到）；牛奶瓶随机清除一个效果，热可可随机清除一个有害效果，西瓜汁回 2 点生命，西瓜冰棒灭火，兔肉煲另给跳跃提升 II 10 秒 |
| **烂番茄** | `arris:rotten_tomato` 能扔，扔出去和砸中都有声音 |
| **动物和村民** | 马食 `arris:horse_feed`（速度、跳跃提升）、狗粮 `arris:dog_food`（速度、力量、抗性提升），拿着点一下驯服的马类、狼才喂；猫认鱼片，鸡、猪、兔子认农夫乐事的作物（拿着能引过来、能繁殖、能喂小崽），驯服的狼吃农夫乐事的肉，鹦鹉能用卷心菜种子、番茄种子、稻米驯服；村民捡农夫乐事的作物和种子，猪灵喜欢金刀，蜜蜂把野生作物当花 |
| **指南书** | 一根稻草合成，拿着用一下打开，分食物、工具、植物、杂物四章（JE 没有，这边加的） |

## 给模组作者

农夫乐事给别的模组留了接口：在 ready 事件里拿到 `ext`，登记配方、刀、热源、炉灶……；不写 Python 也行，在你的行为包里放配方 JSON、
往同名的标签里登记你的东西，农夫乐事就认。文档从 [docs/README.md](docs/README.md) 开始找：有哪几篇、一共有哪些接口、先读哪篇都在那里。

最小的配方 JSON：放在你的行为包根下的 `farmersdelight_recipes/mymod/cooking/tomato_stew.json`，配方 ID 按路径是 `mymod:cooking/tomato_stew`
（[docs/RECIPE-JSON.md](docs/RECIPE-JSON.md)）：

```json
{
  "type": "farmersdelight:cooking",
  "ingredients": [{"tag": "common:tomato"}, {"tag": "common:tomato"}, {"item": "mymod:tofu"}],
  "result": {"item": "mymod:tomato_stew"},
  "container": {"item": "minecraft:bowl"},
  "cookingtime": 200
}
```

同一条用 Python 登记：在你的服务端系统的 `__init__` 里监听农夫乐事的 ready 事件，在处理函数里登记（[docs/EXTENSION-API.md](docs/EXTENSION-API.md) §1）：

```python
import mod.server.extraServerApi as serverApi

ServerSystem = serverApi.GetServerSystemCls()


class MyServerSystem(ServerSystem):
    def __init__(self, namespace, systemName):
        ServerSystem.__init__(self, namespace, systemName)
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

农夫乐事没装时 ready 事件不来、配方文件没人读，你的模组照常加载，不用写 `try` 兜着。

## 开发

用 MC Studio 或 MCDK 导入 `bp/`、`rp/` 启动。在这个仓库里干活先读 [AGENTS.md](AGENTS.md)（分层、硬规矩、容易踩的坑），
每个模块管什么、站点怎么接、和 JE 的出入在 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

```
arrisFarmersDelight/
├── bp/                                   # 前置作品的行为包（全部内容）
│   ├── arrisFarmersDelightScripts/       # 脚本根（Python 2.7）
│   │   ├── modMain.py                    # 入口：登记两端的模块和各个联动入口
│   │   ├── Shared/                       # 两端共用、不碰引擎：Data/ 数据表、Rules/ 纯规则、Menus/ 厨锅界面的模型
│   │   ├── Server/  Client/              # 服务端、客户端（Server/Debug、Client/Debug 是游戏内自检，不进发布包）
│   │   ├── Api/                          # 对外接口：ExtensionApi/（新接口）、LegacyModAttr.py（旧接口）
│   │   ├── Compat/                       # 联动：Diegesis/、Jei/、Create/、Advancements/，对方没装时什么都不做
│   │   ├── dolorContainer/  dolorLayouts.py   # 容器界面库（拷进来的，只读）
│   │   └── QuModLibs/                    # 框架（拷进来的，只读）
│   ├── netease_blocks/  netease_items_beh/  items/   # 方块、物品（items/ 是组件式的五把刀）
│   ├── recipes/                          # 工作台、熔炉 / 营火、锻造台的配方
│   ├── netease_tags/                     # 标签，一个标签一个文件（tools/gen_tags.py 生成）
│   ├── netease_features/  netease_feature_rules/   # 世界生成
│   ├── loot_tables/  trading/  entities/  netease_effects/  netease_enchants/  netease_tab/  netease_group/
│   └── manifest.json
├── rp/                                   # 前置作品的资源包：模型、贴图、动画、粒子、声音、着色器、界面、语言文件
├── arrisFarmersDelightBp/  arrisFarmersDelightRp/   # 本体作品的两个空包（新内容一律放进 bp/、rp/）
├── docs/                                 # 文档，入口是 docs/README.md
├── linkage.md                            # 旧联动接口
├── layouts/  dolor.json  dolor.lock      # dolorContainer 的布局源文件、配置、拷入记录
├── tools/                                # 生成器、发版工具、跑测试的 run_tests.py
├── tests/                                # 离线测试
└── img/                                  # README 的配图
```

跑测试（离线，不开游戏）：

```
py -3 tools/run_tests.py            跑全部
py -3 tools/run_tests.py cooking    只跑文件名含 cooking 的
```

- 要装 Python 2.7（和引擎同版本）和 Python 3，每个测试文件第 2 行写着用哪个解释器跑。别直接运行测试文件，会在包里留下 `.pyc`。
- 亲手做菜站点的测试要沉浸式交互前置的源码：找旁边的 `../arrisDiegesis`，或者环境变量 `FD_PREREQ_DIR` 指的目录；找不到就跳过。
  核对原版资源的测试找本机的游戏目录（`FD_GAME_DIR`），找不到也跳过。
- 网易机审的代码检查（Python 2 的 pylint 1.9.5）也在全量里，依赖见 `tools/requirements-pylint-py2.txt`；没装时跳过，
  环境变量 `FD_REVIEW_LINT=required` 时算失败。
- 离线全绿不等于游戏里能用：动了和引擎打交道的代码，进游戏跑对应的自检（`Server/Debug/Mcdk*Test.py`、`Client/Debug/Mcdk*Test.py`，文件开头写着怎么调）。

改了数据表、配方、贴图，要重跑对应的生成器（测试核对生成的文件是不是最新的），哪样对哪个见 [AGENTS.md](AGENTS.md)「运行、测试、发版」那张表。
发版见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)「发版」：每次换 UUID、升版本号，打 tag 和推送由仓库所有者来做。

## 许可与致谢

- 本仓库的代码用 MIT 许可（[LICENSE](LICENSE)）。作者：棱花 Arris - lovely_小柒丫。
- 移植自 vectorwing 的 Java 版模组 Farmer's Delight（MIT）。
- 亲手做菜那部分的规则移植自 Hands-On Delight，厨锅汤面的着色器照 Diegesis 改写，还有几样声音、贴图、场景数据出自这两个项目（都是 Pocky 的，MIT）；
  厨锅汤的底噪是 Joseph Sardin 的录音（CC0，BigSoundBank）；几张贴图是 Java 版原版的素材（Mojang）。逐项的清单和许可原文在 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 拷进来的库：QuModLibs（框架，用的是机械动力 arrisCreate 那份精简过的）、dolorContainer（团队自己的容器界面库）。

## 效果图

![效果图](img/img111.png)
![效果图](img/img222.png)
![效果图](img/img333.png)
