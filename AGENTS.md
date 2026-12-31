# AGENTS.md：棱花 Arris · 网易版农夫乐事（arrisFarmersDelight）

给在这个仓库里干活的编码代理和贡献者看的。细节在 `docs/`，这里只写开工前必须知道的事。

## 1. 这是什么

- 把 Java 版模组 **Farmer's Delight**（1.3.4 / MC 1.20.1）移植到**网易版我的世界基岩版**的 AddOn：行为包 `bp/` + 资源包 `rp/`，用 MC Studio 或 MCDK 导入、启动。
- 上架分成两个作品（照创想附加）：前置「棱花Arris-农夫乐事 前置」是全部内容（`bp/`、`rp/`），本体「棱花Arris-农夫乐事」是两个空包（见第 3 节的表）。
- 脚本跑在网易引擎内嵌的 **Python 2.7** 上（不是基岩版的 Script API）。服务端和客户端是两套系统，经 QuModLibs 的 RPC（`@AllowCall` / `Call`）通信。
- 内容命名空间是 `arris:`。移植的基准是 JE 的行为：改玩法前先对 JE 源码，哪里有意不一样、哪里做不到，逐条记在 `docs/ARCHITECTURE.md`「和 JE 的出入」。JE 没有的内容不往里加。
- 可选的联动（都是没装就不生效、不报错）：沉浸式交互前置（arrisDiegesis，亲手做菜的站点，对应 JE 的 Hands-On Delight）、arrisJei、机械动力（arrisCreate）、成就系统（arrisAdvancements）。**没装沉浸式交互前置时这就是原样的农夫乐事**，站点的代码一行都不跑。

## 2. 运行、测试、发版

- 进游戏：MC Studio / MCDK 打包 `bp/` + `rp/` 启动。新的方块、物品、附魔、标签文件、着色器 / 材质 / 模型 / 贴图 / 粒子 / 界面 JSON 要完整重启；配方 JSON 重进世界；只改 Python 可以重载脚本。
- 离线测试：`py -3 tools/run_tests.py`（可以带**一个**文件名过滤词，如 `py -3 tools/run_tests.py item_tags`）。每个 `tests/test_*.py` 第 2 行写 `# runner: py2|py3|both`，py2 是和引擎同版本的 Python 2.7，纯规则的测试写 `both`。不要直接运行测试文件（会在包里留下 `.pyc`）。
  - 需要沉浸式交互前置源码的测试找旁边的 `../arrisDiegesis`（或环境变量 `FD_PREREQ_DIR`），找不到就跳过；对原版资源的检查找本机的游戏目录（`FD_GAME_DIR`），找不到也跳过。
  - 网易机审的代码检查是 Python 2 的 pylint 1.9.5，已经在全量里（`tests/test_review_lint.py`，依赖见 `tools/requirements-pylint-py2.txt`）。
- 离线测试全绿不等于能用：引擎的标准库是删减过的、很多接口只在自己那一端的线程里答得出。动了和引擎打交道的代码，要进游戏跑对应的自检（`Server/Debug/Mcdk*Test.py`、`Client/Debug/Mcdk*Test.py`，每个文件开头写着怎么调），并看错误日志。
- 生成的文件别手改，改源头再跑生成器（测试会核对是不是最新的）：

  | 改了什么 | 跑什么 |
  | --- | --- |
  | `bp/recipes/**` | `py -3 tools/gen_crafts.py`、`py -3 tools/gen_dishes.py` |
  | 方块的 `minecraft:loot`、`bp/loot_tables/**` | `py -3 tools/gen_mined_drops.py`（精准采集挖掉也照战利品表掉的方块） |
  | `Shared/Data/Tags.py`、厨锅配方的 `Slots`、`CuttingTagDict` | `py -3 tools/gen_tags.py`（写 `bp/netease_tags/` 和 `docs/TAGS.md`） |
  | 榻榻米贴图 | `py -3 tools/gen_tatami.py` |
  | 稻草捆、稻米捆的贴图 | `py -3 tools/gen_bales.py` |
  | 橱柜的方块 JSON、贴图（11 种，整份由工具写） | `py -3 tools/gen_cabinets.py` |
  | 蘑菇菌落的图标贴图（stage3），别的要画成平图的新格式方块（`minecraft:item_visual`） | `py -3 tools/gen_flat_items.py`（把图挤成 1 像素厚的几何） |
  | JE 的炉灶顶面贴图换了（包里的是转了半圈的） | `py -3 tools/gen_stove_tops.py` |
  | JE 的绳子、爬绳番茄藤贴图换了（绳子按面乘了明暗） | `py -3 tools/gen_rope_shades.py` |
  | 闪亮沙拉的贴图（发光的方块引擎不按面变暗，明暗乘在贴图里；四个阶段的模型也由它写） | `py -3 tools/gen_salad_shades.py` |
  | 五种盛宴（酿南瓜、寿司拼盘、蜜汁火腿、烤鸡、牧羊人派）各阶段的模型（照 JE 1.3.4 的方块模型转） | `py -3 tools/gen_feast_models.py` |
  | 砧板的贴图、砧板方块实体几何的顶面（背包图标是裁出来的顶面那几块） | `py -3 tools/gen_board_icon.py` |
  | 游戏更新后原版交易表变了 | `py -3 tools/gen_vanilla_overrides.py` |
- 发版：改版本号用 `py -3 tools/version.py bump --new-uuid`（每次发版都换 UUID、升版本号；四个 manifest 一起改），提交后打 `vX.Y.Z` 的 tag，`.github/workflows/release.yml` 核对、跑测试、出包。打 tag 和推送由仓库所有者来做。
  - 一次出两个 zip（`release.json` 的 `packages`）：`arrisFarmersDelight_v<版本>.zip` 是本体，`arrisFarmersDelightContent_v<版本>.zip` 是前置。
  - 前置先上架，再在开发者平台上把它设为本体的前置模组。

## 3. 目录

仓库根下一层有四个包文件夹，分属两个作品：

| 目录 | 是什么 |
| --- | --- |
| `bp/` | 前置作品「棱花Arris-农夫乐事 前置」的行为包：全部内容，脚本根 `arrisFarmersDelightScripts/`、方块、物品、配方、标签…… |
| `rp/` | 前置作品的资源包：全部内容，模型、贴图、音效、界面、语言文件…… |
| `arrisFarmersDelightBp/` | 本体作品「棱花Arris-农夫乐事」的行为包：只有 manifest 和 `entities/.gitkeep`（空包） |
| `arrisFarmersDelightRp/` | 本体作品的资源包：只有 manifest 和 `textures/.gitkeep`（空包；网易按 `entities/`、`textures/` 这两个文件夹认子包） |

- **新内容一律放进前置（`bp/`、`rp/`），本体两个包保持空包。** 农夫乐事没有网易通用设置要替前置注册，所以本体没有脚本。
  `release.json` 把本体标成空包：`tools/release_zips.py --check` 在这两个文件夹里多看到一个文件就报错，`tests/test_split_packs.py` 守着入了库的那份。
- 四个 manifest 同一个版本号，由 `tools/version.py` 一起改。前置和本体之间不写 manifest 依赖，前置关系在开发者平台上设。

脚本根是 `bp/arrisFarmersDelightScripts/`（下面写作 `S/`）：

| 路径 | 是什么 |
| --- | --- |
| `S/modMain.py` | 入口：登记两端的模块 |
| `S/Shared/Data/` | 玩法数据表（配方、可煎烤的东西、热源、作物、标签词表……） |
| `S/Shared/Rules/` | 纯规则，不碰引擎，离线可测 |
| `S/Server/` | 服务端。`ModServer.py` 是唯一挂引擎事件监听的地方，分发到 `EventRegistry`；功能模块用 `@registerHandler(事件, match=…, priority=…)` |
| `S/Client/` | 客户端：服务端调的端点、方块实体的显示、输入、界面 |
| `S/Api/` | 对外接口：`LegacyModAttr.py`（旧联动契约）、`ExtensionApi/`（新联动接口） |
| `S/Compat/` | 联动：`Diegesis/`（沉浸式交互前置的站点）、`Jei/`、`Create/`、`Advancements/` |
| `S/QuModLibs/`、`S/dolorContainer/`、`S/dolorLayouts.py` | 拷进来的第三方库，**只读**；要更新就整份重新拷 |
| `bp/recipes/`、`bp/netease_tags/`、`bp/netease_blocks/`、`bp/netease_items_beh/`、`bp/loot_tables/`、`bp/trading/` | 数据驱动的内容 |
| `S/Server/Debug/`、`S/Client/Debug/` | 游戏内自检（`Mcdk*Test.py`），不进发布包，正式模块不许导入它们 |
| `tests/`、`tools/`、`docs/` | 测试、生成器和发版工具、文档 |

文档：`docs/README.md`（联动文档的入口：文档表、接口总览、建议阅读顺序）、`docs/ARCHITECTURE.md`（每个模块管什么、事件处理的先后、站点怎么接、和 JE 的出入、踩过的引擎坑；很长，按标题找）、`docs/EXTENSION-API.md` / `RECIPE-JSON.md` / `COMPATIBILITY.md` / `API-CHANGELOG.md`（新联动接口）、`docs/TAGS.md`（标签词表和 JE 的对照）、`linkage.md`（旧联动契约）、`README.md`（给玩家和下游开发者的介绍）。

## 4. 分层和硬规矩（`tests/test_architecture.py` 守着）

- `Shared` 不导入引擎、框架和两端；`Server` 和 `Client` 互不导入，也不导入 `Compat`；入口模块和联动的步骤表不在顶层导入站点模块。
- 不许 `import sys`、`__import__`、`namedtuple`、`eval` / `exec`、`pickle.loads`、星号导入；相对导入必须解析得到。
- 引擎的 Python 标准库是删减过的（没有 `numbers`、`fractions`、`decimal`、`unicodedata`……），能用的白名单在 `tests/test_architecture.py`；白名单外的模块先在游戏里 import 试过再用。
- 服务端的 `@AllowCall` 端点必须同时 `@InjectHttpPlayerId`；客户端传来的玩家 ID、坐标、维度、格号一律不信。
- 文件不超过 250 行（数据表除外），函数不超过 120 行。
- Python 2.7 语法且能被 Python 3 解析：不用 f-string 和类型注解，`print("…")` 只给一个参数，文件头 `# -*- coding: utf-8 -*-`。新模块用 PascalCase 文件名，docstring 第一行写 `模块名 - 说明（端）`。

## 5. 对外的东西（改之前想清楚谁在用）

- **旧联动契约** `S/Api/LegacyModAttr.py`：三个函数 + 白名单里的 25 张表，下游的乐事附属包拿的是表的活引用。只加不改，`tests/test_legacy_modattr_contract.py` 必须是绿的，新东西不往这里加。
- **新联动接口** `S/Api/ExtensionApi/`：农夫乐事加载完广播 ready 事件，交出 `ext`（配方的登记 / 查询 / 覆盖 / 删除、刀 / 热源 / 炉灶 / 堆肥的登记口、标签查询）；别的行为包还可以放 `farmersdelight_recipes/**.json`（JE 农夫乐事写法的配方）。文档 `docs/EXTENSION-API.md`、`RECIPE-JSON.md`、`COMPATIBILITY.md`、`API-CHANGELOG.md`；能力名只在实现、测试、文档都齐了才加（`tests/test_extension_docs.py` 核对文档和代码），加了也在 `docs/README.md` 的接口总览里补一行（`tests/test_docs_index.py` 核对名字、端和链接）。
- **标签**（`bp/netease_tags/`，词表 `S/Shared/Data/Tags.py`，说明 `docs/TAGS.md`）：团队的烹饪原料标签以森罗物语厨房定的 18 个平铺、单数的 `common:` 标签为准（`Tags.COOKING_STANDARD`），农夫乐事的东西登记进去、自己的配方不读它们；农夫乐事按 JE 配方要的细标签，名字照 JE 1.21 的 `c:` 约定取最后一段，嵌套照 JE 用 `#` 引用；`common:` 物品标签一律单数（团队 2026-11-26 定：模组的 `common:` 物品标签都用单数，JE 写复数的也写单数：`common:seed`、`common:crop`），例外只有农夫乐事自己的、照 JE 原名的 `farmersdelight:` 标签。凡是"按标签认"的判断都走 `S/Shared/Rules/ItemTags.py`。
- **配方存在契约表里**：厨锅的一行可以带 `Id`、`Slots`、`Disabled`（墓碑）；行只打墓碑、不删除，行号就是身份。表由 `Server/TableSync.py` 同步给客户端。
- 存档里的东西（方块实体数据的键、方块状态名、物品名）改名等于丢档，别改。

## 6. 容易踩的坑

- **方块实体数据不是字典**：不能 `.get()`，缺的键读出 `None`；读到的是缓存，**只有赋值才落盘**，改了嵌套的字典 / 列表要整个赋回去；键必须是 `str`。`/setblock`、结构放出来的方块不走放置事件，读的地方要给缺省值。
- 事件取消的字段不一样：`ServerBlockUseEvent` 用 `cancel`，`ServerItemUseOnEvent` 用 `ret`。点一下会同时来 ItemUseOn 和 BlockUse，按住右键每刻都来：交互的处理函数都过 `Helpers.Player.SetPlayerUsedCD`（0.2 秒），先处理的占住。
- 物品在数据表里是 `(物品名, aux)`，运行时的物品字典用 `newItemName` / `newAuxValue` / `count`。创造模式别自己扣数量，用 `SetNotCreateItem`；给物品用 `GiveOrDropItem`（背包满了不丢东西）。
- **单机时两端共用一份 `Shared` 模块**，而有些引擎接口跨线程调会静默返回 `None`：装在 `Shared` 里的引擎"口"要按端各存一个、挨个问、第一个不是 `None` 的算数，缓存只记真问到的答案。实机核对时先在客户端线程问、再在服务端线程问。
- **取别的模组的模块一律经 `Compat/OtherMods.find`**（取门面时才导入它自己模块的那种调用经 `OtherMods.call`）：对方的模块在、它自己导入时出错，引擎的 `ImportModule` 不给 `None`，而是把异常原样抛给调用的人，不接住就带倒农夫乐事的入口模块；对方装着但没有这个模块也是抛异常（`ImportError: No module named …`），`find` 安静地当没装（详见 `docs/ARCHITECTURE.md`「引擎坑」）。
- 显示名在登记的时候问不到（自定义物品那时还只有语言键），显示的时候再问。联机时两端问到的名字可能不一样：凡是"客户端选了哪一个"都按身份（行号、ID）传，不按过滤后的序号。
- **不整文件覆盖原版实体**：给原版动物加喂食 / 驯服物品走 `Server/AnimalFood.py`（读生效的实体定义，`AddActorComponent` 动态加组件，和别的模组的改动合并）。
- **精准采集不查战利品表**，引擎照样掉方块自己一个：东西由脚本掉、战利品表写空的方块要经 `Helpers/ScriptDrops` 拿走那一份，不然一个挖出两个。`DestroyBlockEvent` 的 `dropEntityIds` 里
  还有邻格跟着碎掉的，也可能有地上原有的一叠（脚本造的掉落物当场并进旁边同样的一叠；引擎挖方块掉的当场不并），换掉落经 `Helpers/MinedDrops.ReplaceDrops`，别自己整单删。战利品表不是掉自己的方块由 `Server/MinedBlocks` 照生成的表换，不用另写。
- 有序合成配方的容器写在 `result` 数组里；无序配方的由 `Server/CraftReturns.py` 补还，一次合成最多还一次、认不出配方就不还——动这条线先想清楚会不会刷物品。
- 完整不透明的方块才写吸光 15，其余写 0（网易缺省是不透明）；`tests/test_block_light.py` 里有表。
- 给玩家看的字放 `rp/texts/*.lang`，有官方中文翻译的照 JE 的翻译；标签写 `%` 要写成 `%%`；给玩家看的句子不用全角冒号，写英文冒号加一个空格（句末和换行前的只换成英文冒号；照 JE 翻译抄的也一样换；提示、成就文字、物品悬停文字、指南书都算；ID、网址、时间里的冒号不用管；游戏字体把全角标点画得窄、后面不留空；`tests/test_player_text_colons.py` 守着）。
- `arris:item_display` / `arris:corpse_display` 这两个展示实体由 `Server/DisplayGuard.py` 护着，别拆。

## 7. 提交

- 提交信息 `type: 中文说明`（feat / fix / refactor / perf / test / docs / chore），一个提交一件事，写清改了什么、为什么。
- 提交前全量测试要绿；暂存按文件名来，不要 `git add -A`（工作区里有本机的配置文件）。
- 仓库里不放交接记录、过程文档：长期有效的事实写进 `docs/ARCHITECTURE.md` 或本文件。
- `studio.json`、`work.mcscfg`、`world_*` 和所有点开头的目录是本机文件，不入库。
