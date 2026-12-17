# 配方 JSON（行为包里的 farmersdelight_recipes/）

不写 Python 也能给农夫乐事加配方：在你自己的行为包根下建 `farmersdelight_recipes/` 目录，放配方 JSON。
写法就是 JE 农夫乐事的配方 JSON，物品名换成网易版的、标签写农夫乐事词表里的 `common:` 名（JE 的标签名也认，见 §3）：
把 JE 的配方文件改改物品名就能用。代码里登记用的是同一种写法（`ext.recipes.registerFromJson`、Builder 的 `toJson()`，见 [EXTENSION-API.md](EXTENSION-API.md) §5 和本文 §7）。

> 能力名 `recipe_json_files`（服务端）。跨行为包读文件用的是引擎内部的 `server_resource`（和机械动力的 `create_recipes/` 同一条路），
> 2026-11-26 在游戏里核过：另一个行为包里不写 `id`、带注释的配方 JSON 开服时读到了，按路径派生了 ID，登记上了。

---

## JSON 还是 Python

两条路登记的是同一种配方：文件读出来交给 `ext.recipes.registerFromJson`，Builder 写出来的也是这样一份 JSON（§7）。
格式检查、ID 的规矩、同 ID 覆盖走的是同一段代码。

| 要做的 | 配方 JSON | Python（`ext.recipes`） |
| --- | --- | --- |
| 写几条固定的配方，或者从 JE 搬配方 | 用它 | 也行 |
| 你的包没有脚本，或者不想写联动代码 | 用它 | — |
| 装了别的某个模组才加，按条件加 | — | 用它 |
| 批量生成（几十种木头各一条） | — | 用它 |
| 删掉一条配方，包括农夫乐事自带的 | 做不到 | `removeRecipe`（§8） |
| 登记完马上在 ready 的处理函数里查它、抄进自己的机器 | 做不到：文件在 ready 之后才读 | 用它 |
| 进服以后再加、再改 | 做不到：文件只在开服时读 | 用它，改完调 `syncToClients` |

农夫乐事没装时，`farmersdelight_recipes/` 放着没人读，也不报错。

---

## 工作原理

1. 开服时（服务端的 `LoadServerAddonScriptsAfter`）农夫乐事先广播 ready，各模组在处理函数里用代码登记（EXTENSION-API.md §1.3 的 T2、T3）。
2. 然后读全部行为包里的 `farmersdelight_recipes/`（T4）：经 `server_resource` 跨行为包列目录、读文件，子目录农夫乐事自己一层一层往下列，只要 `.json`。
   所有包的路径合在一起去重、按路径排好序，一个一个读：按 UTF-8 解码（开头带 BOM 也行），去掉 `//` 和 `/* */` 注释，读成字典。
3. 每个文件定一个配方 ID（§1），交给 `ext.recipes.registerFromJson(字典, ID)`，和代码登记是同一段代码。
   没登记上的文件在日志里写一行（§9.1），不耽误别的文件。
4. 全读完以后调一次 `ext.recipes.onRecipesChanged` 的处理函数（`types`、`recipeIds` 都是 `None`，T5）。
5. 玩家进服时，表同步把这些配方发给他的客户端（T6）。客户端的 `ext.recipes` 查的是同步过来的那一份；
   营火配方在客户端查到的是派生的 `legacy:` ID（EXTENSION-API.md §5.5）。

- 只在开服时读这一次：改了文件要重进世界。
- 配方存在农夫乐事原来那几张表里（厨锅 `CookingPotRecipeList`、砧板 `CuttingBoardDict` / `CuttingTagDict`、营火 `CanCookedFoodDict`），
  旧接口、表同步、站点、JEI 读的都是它们，所以文件里的配方哪里都认。
- 跨行为包读文件靠的是引擎内部的模块，不是公开的接口。哪天引擎不给了，日志里会有一行"读不了行为包里的 farmersdelight_recipes/"（§9.1），
  文件一个也不读；在意这一点的，用 Python 登记。

---

## 1. 放在哪、配方 ID 怎么定

```text
mymod_bp/
└── farmersdelight_recipes/
    └── mymod/                      ← 第一层目录 = 配方 ID 的命名空间
        ├── cooking/
        │   └── tomato_stew.json    → mymod:cooking/tomato_stew
        └── cutting/
            └── tofu.json           → mymod:cutting/tofu
```

- 一个 `.json` 文件一条配方，`farmersdelight_recipes/` 下面的目录怎么分随你。
- 配方 ID：文件里写了 `"id"` 就用它；没写按路径，`farmersdelight_recipes/<命名空间>/<其余>.json` → `<命名空间>:<其余>`。
  直接放在 `farmersdelight_recipes/` 下、又没写 `"id"` 的文件不收（不知道算谁的）。ID 的规矩和代码登记一样（EXTENSION-API.md §5.2）：
  用你自己的命名空间；`farmersdelight:` 只能覆盖农夫乐事已有的配方；`legacy:` 不能用。
- 可以写 `//` 和 `/* */` 注释，文件用 UTF-8（开头带 BOM 也行）。
- 读的时机：ready 广播之后（EXTENSION-API.md §1.3 的 T4），所以别的模组在 ready 里用代码登记的同 ID 配方会被文件覆盖（这个先后 2026-11-26 在游戏里核过）。
  全部行为包的文件按路径排好序一个一个读；同一个 ID 写了两份时后读的覆盖先读的，两个包里有同一个路径的文件时只读到一份（别这么写，§9.5）。
- 读不进来的文件，每个在日志里写一行，不耽误别的文件：

  ```text
  [arrisFarmersDelight] 行为包里的配方 farmersdelight_recipes/mymod/cooking/bad.json 没有登记：invalid_recipe message=result 要写成 {"item": 物品名}，给的是 None
  ```

  原因是错误码加说明：`invalid_json`（不是 JSON）、`no_id`（没 ID）、或者代码登记时的错误码（EXTENSION-API.md §4）。

---

## 2. 厨锅 `farmersdelight:cooking`

```json
{
  "type": "farmersdelight:cooking",
  "ingredients": [
    {"tag": "common:tomato"},
    {"tag": "common:tomato"},
    [{"item": "mymod:tofu"}, {"tag": "common:raw_beef"}]
  ],
  "result": {"item": "mymod:tomato_stew"},
  "container": {"item": "minecraft:bowl"},
  "cookingtime": 200,
  "experience": 1.0
}
```

| 键 | 必填 | 说明 |
| --- | --- | --- |
| `type` | 是 | `"farmersdelight:cooking"`（`"cooking"` 也认） |
| `ingredients` | 是 | 1 到 6 个配料，一个是一格（写法见 §3）；锅里每件东西要分给一个收它的格，格子正好用完才配得上 |
| `result` | 是 | `{"item": 物品名, "count": 一份出几个, "data": aux}`，`count`、`data` 可不写（1、0），`item` 也可以写成 `id`（JE 1.20.5 起的写法）；也可以直接写物品名字符串（§3） |
| `container` | 否 | 盛这道菜要的容器 `{"item": 物品名}`。不写时照 JE 推：成品有合成剩余物（农夫乐事的剩余物表 `Shared/Data/Remainders.py`：碗装的菜剩碗、饮料剩玻璃瓶、奶桶剩桶……）就要它，没有就不要容器；别的模组的成品不在那张表里，要容器就写明 |
| `cookingtime` | 否 | 一份煮多少刻（20 刻一秒，整数），不写是 200。`cookingTime`、`cooking_time` 也认（照机械动力：驼峰、蛇形都行；几种都写了时 `cookingtime` 优先） |
| `experience` | 否 | 一份给多少经验，不写是 0（JE 的缺省） |
| `text` | 否 | 农夫乐事加的：经典厨锅界面详情的标题，搜索框也拿它比。不写时标题显示成品物品的显示名（界面所在那一端的语言；要不到时显示物品 ID）。搜索框照 JEI 按成品和食材的显示名、物品 ID 搜（看界面的那一端自己的语言），写不写 `text` 都搜得到。覆盖已有配方时不写：成品没变才沿用原来的名字，换了成品就当没写。`getRecipeById` 给的样子里只有写了的 `text` |
| `id` | 否 | 配方 ID（§1） |

同一个成品只有一套容器、时间：锅里存的是成品，盛的时候按表里这个成品的第一条配方算（推出来的容器也一样）。经验按煮的时候用的那条配方的
`experience` 给（2026-12-16 起，同 JE）。
所以给农夫乐事已有的菜再写一条"换个碗"的配方是做不到的；要换就用那道菜的 ID 覆盖它。JE 的 `recipe_book_tab` 这类键不管。几条配方都配得上同一锅东西时，表里靠前的赢（农夫乐事自己的在最前）。

---

## 3. 配料的写法

| 写法 | 意思 |
| --- | --- |
| `{"item": "mymod:tofu"}` | 这样物品（aux 0） |
| `{"item": "minecraft:potion", "data": 4}` | 这样物品、这个 aux |
| `{"tag": "common:tomato"}` | 现在带这个标签的任何物品（标签格不看 aux：带标签的物品哪个 aux 都收） |
| `[配料, 配料, ...]` | 这一格的几个选项，任一个都行 |
| `"mymod:tofu"`、`"#common:tomato"` | 字符串的简写，同上面两种 |
| `"minecraft:potion:4"` | 带 aux 的简写（机械动力的写法），同 `{"item": "minecraft:potion", "data": 4}` |
| `{"id": "mymod:tofu"}` | 同 `{"item": ...}`（JE 1.20.5 起的写法；成品、容器、砧板的产物里也认） |

- 物品名只能有一个冒号（`命名空间:名字`）。别的多冒号写法（`{"item": "minecraft:potion:4"}`、`"a:b:c"`）报 `invalid_recipe`，
  不会被当成一个永远配不上的物品名收下；带 aux 写 `"data"`，或者用上面的字符串简写。
- 物品名末尾的空格原样收、不去掉：有的 ID 引擎里注册的就是末尾带空格的（农夫暇事的茶籽 `"arris:tea_seeds "`、绿茶饼干 `"arris:green_tea_cookie "`，
  老存档里也是它们），去掉了对不上。开头、中间有空格的报 `invalid_recipe`。
- 配料里写的 `count` 不算数：一格就是一件，要两件就写两格。

- 标签写农夫乐事词表里的 `common:` 名（[TAGS.md](TAGS.md)）。JE 的标签名（1.20.1 的 `forge:raw_beef`、`forge:vegetables/tomato`，
  1.21 的 `c:foods/raw_beef`、`c:crops/tomato`……）按 TAGS.md 的对照表自动换成 `common:` 名，认不出的标签名原样用（可能是别的模组登记的标签）。
- 一个标签此刻一个成员都没有时，那一格什么都不收，这条配方配不上；不报错。
- 原版的蛋写 `{"tag": "minecraft:egg"}`（普通、蓝色、棕色三种都收）；JE 的 `forge:eggs`、`c:eggs` 也换成它。

---

## 4. 砧板 `farmersdelight:cutting`

```json
{
  "type": "farmersdelight:cutting",
  "ingredients": [{"item": "mymod:tofu_block"}],
  "tool": {"type": "farmersdelight:tool_action", "action": "knife_dig"},
  "result": [
    {"item": "mymod:tofu", "count": 4},
    {"item": "mymod:okara", "chance": 0.5}
  ]
}
```

| 键 | 必填 | 说明 |
| --- | --- | --- |
| `type` | 是 | `"farmersdelight:cutting"`（`"cutting"` 也认） |
| `ingredients` | 是 | 正好一个配料，一样物品或一个标签（不能是几个选项）。一样原料可以有几条砧板配方，工具不能重（EXTENSION-API.md §5.2） |
| `tool` | 是 | 用什么工具切，见下表；可以是几个的列表，认第一个认得出的动作或标签，都没有就是列出的物品 |
| `result` | 是 | 1 到 4 个产物 `{"item", "count", "data", "chance"}`；`chance` 是 0 到 1 的概率，不写是必出 |

| `tool` 的写法 | 意思 |
| --- | --- |
| `{"type": "farmersdelight:tool_action", "action": "knife_dig"}`、`{"tag": "forge:tools/knives"}`、`{"tag": "farmersdelight:tools/knives"}`、`{"tag": "c:tools/knife"}`、`{"tag": "common:knife"}`、`{"tag": "arris:knife"}` | 刀：农夫乐事认作刀的东西都行（`knifeList`、带 `common:knife` 或 `arris:knife` 标签的） |
| `"action": "axe_dig"` / `"axe_strip"`、`{"tag": "minecraft:axes"}` | 斧：原版的斧、物品类型是斧的 |
| `"action": "pickaxe_dig"`、`{"tag": "minecraft:pickaxes"}` | 镐 |
| `"action": "shovel_dig"`、`{"tag": "minecraft:shovels"}` | 锹 |
| `"action": "hoe_dig"`、`{"tag": "minecraft:hoes"}` | 锄 |
| `"action": "shears_dig"`、`{"tag": "forge:shears"}` | 剪刀：原版剪刀、物品类型是剪刀的 |
| `{"item": "mymod:saw"}`（或几个） | 只认列出的这几样 |

---

## 5. 营火烹饪 `minecraft:campfire_cooking`

```json
{
  "type": "minecraft:campfire_cooking",
  "ingredient": {"item": "mymod:tofu"},
  "result": "mymod:grilled_tofu"
}
```

煎锅、炉灶、手持煎锅读的"能煎烤什么"：一样物品煎成一样物品。`ingredient` 只能是物品（不收标签），`result` 写物品名或 `{"item": 物品名}`；
原料、成品都只看物品名，写了 `data`、`count` 也不管（原料哪个 aux 都收，煎好一次出一个）。
JE 的 `experience`、`cookingtime` 不管（煎锅、炉灶的时间是它们自己的）。一样原料只有一条。

这里登记的和原版的营火配方是两回事：煎锅、炉灶先查这里，查不到再问引擎的营火配方（配方 JSON 的 `tags` 带 `campfire` 的），所以给自己的生肉写一份原版的
营火配方也能煎。登记在这里的好处是食谱书、JEI 的煎锅 / 炉灶页会列出它。

---

## 6. 从 JE 搬一份

JE 农夫乐事（1.20.1）的 `data/farmersdelight/recipes/cooking/beef_stew.json`：

```json
{
  "type": "farmersdelight:cooking",
  "cookingtime": 200,
  "experience": 1.0,
  "ingredients": [{"tag": "forge:raw_beef"}, {"tag": "forge:crops/carrot"}, {"tag": "forge:crops/potato"}],
  "recipe_book_tab": "meals",
  "result": {"item": "farmersdelight:beef_stew"}
}
```

照它给你自己的一道菜写一份：标签名不用改（会自动换成 `common:raw_beef`、`common:carrot`、`common:potato`），配料、成品换成你的，给它一个你的 ID。
JE 的文件常常不写 `container`（JE 用成品物品的合成剩余物：碗装的菜就要碗），这边同样推，但只认得农夫乐事那张剩余物表（§2）：
你自己的成品不在表里，要容器就写明。

```json
{
  "id": "mymod:cooking/venison_stew",
  "type": "farmersdelight:cooking",
  "container": {"item": "minecraft:bowl"},
  "cookingtime": 200,
  "experience": 1.0,
  "ingredients": [{"item": "mymod:venison"}, {"tag": "forge:crops/carrot"}, {"tag": "forge:crops/potato"}],
  "result": {"item": "mymod:venison_stew"}
}
```

要改农夫乐事自带的那一道，用它的 ID（`farmersdelight:cooking/beef_stew`）覆盖：照搬上面 JE 那份、成品写 `arris:cookbeef_stew`，
不写 `container` 也会推出碗（牛肉炖在剩余物表里）。

---

## 7. Python 的等价写法

§2、§4、§5 的例子用代码登记的写法。在服务端 ready 的处理函数里写（怎么拿到 `ext` 见 [EXTENSION-API.md](EXTENSION-API.md) §1）；
客户端调登记的方法一律答 `server_only`。每条都有两种写法：Builder 一句一句写，或者把同一份 JSON 交给 `registerFromJson`。
两种写法登记出来的一样，`getRecipeById` 查出来也一样。

### 7.1 厨锅（§2）

```python
recipes = ext.recipes
recipes.createBuilder("mymod:cooking/tomato_stew", "cooking") \
    .ingredientTag("common:tomato", count=2) \
    .ingredient("mymod:tofu", "#common:raw_beef") \
    .output("mymod:tomato_stew") \
    .container("minecraft:bowl") \
    .cookingTime(200).experience(1.0) \
    .register()
```

`ingredientTag("common:tomato", count=2)` 是两格番茄；`ingredient` 给几个就是这一格的几个选项。

```python
TOMATO_STEW = {
    "type": "farmersdelight:cooking",
    "ingredients": [{"tag": "common:tomato"}, {"tag": "common:tomato"}, [{"item": "mymod:tofu"}, {"tag": "common:raw_beef"}]],
    "result": {"item": "mymod:tomato_stew"},
    "container": {"item": "minecraft:bowl"},
    "cookingtime": 200,
    "experience": 1.0,
}
recipes.registerFromJson(TOMATO_STEW, "mymod:cooking/tomato_stew")
```

### 7.2 砧板（§4）

```python
recipes.createBuilder("mymod:cutting/tofu", "cutting") \
    .ingredient("mymod:tofu_block") \
    .tool("knife") \
    .output("mymod:tofu", count=4) \
    .output("mymod:okara", chance=0.5) \
    .register()
```

`tool` 收 `"knife"`、`"axe"`、`"pickaxe"`、`"shovel"`、`"hoe"`、`"shears"`，或者 `"#标签"`、`"物品名"`、它们的列表（EXTENSION-API.md §5.3）。

```python
TOFU_CUTTING = {
    "type": "farmersdelight:cutting",
    "ingredients": [{"item": "mymod:tofu_block"}],
    "tool": {"type": "farmersdelight:tool_action", "action": "knife_dig"},
    "result": [{"item": "mymod:tofu", "count": 4}, {"item": "mymod:okara", "chance": 0.5}],
}
recipes.registerFromJson(TOFU_CUTTING, "mymod:cutting/tofu")
```

### 7.3 营火烹饪（§5）

```python
recipes.createBuilder("mymod:campfire_cooking/tofu", "campfire_cooking") \
    .ingredient("mymod:tofu") \
    .output("mymod:grilled_tofu") \
    .register()

recipes.registerFromJson({"type": "minecraft:campfire_cooking", "ingredient": {"item": "mymod:tofu"}, "result": "mymod:grilled_tofu"},
                         "mymod:campfire_cooking/tofu")
```

### 7.4 两种写法共同的

- `register()`、`registerFromJson` 都返回 `{"ok": ..., "error": ..., "id": ...}`，看 `ok`；没登记上时 `error` 是错误码（EXTENSION-API.md §4），
  格式不对另带 `message` 说哪里不对。都不抛异常。
- 配方 ID：Builder 是 `createBuilder` 的第一个参数；`registerFromJson` 是第二个参数，不给就用 JSON 里的 `"id"`。
- `registerFromJson` 收字典，也收 JSON 文本。文本里不能写注释（注释只在 `farmersdelight_recipes/` 的文件里会去掉），写了是 `invalid_json`。
- Builder 的 `toJson()` 给的是一份带 `"id"` 的 JSON：存成 `farmersdelight_recipes/` 下的文件，和代码登记的一样。
- 一次登记很多条没有批量的口：一条一条交，记下没登记上的（EXTENSION-API.md §5.4 有例子）。

---

## 8. 覆盖和删除农夫乐事自带的配方

**覆盖**：用同一个 ID 再登记一次就是覆盖，JSON 和代码都行。农夫乐事自带的配方 ID（规矩见 EXTENSION-API.md §5.2）：

| 类型 | ID |
| --- | --- |
| 厨锅 | `farmersdelight:cooking/<JE 的配方文件名>`，如 `farmersdelight:cooking/beef_stew` |
| 砧板 | `farmersdelight:cutting/<物品的命名空间>/<物品名>`（aux 不是 0 时加 `_<aux>`），如 `farmersdelight:cutting/arris/cabbage`；切面团的那条是 `farmersdelight:cutting/tag_dough` |
| 营火 | `farmersdelight:campfire_cooking/<物品的命名空间>/<物品名>` |

不确定就在服务端 `ext.recipes.getRecipesOfType("cooking")` 列出来看。`getRecipeById` 给的就是能交回去的 JSON：改几个字段，
交给 `registerFromJson`，或者存成文件（留着 `"id"`）。

- 文件里写 `"id": "farmersdelight:cooking/beef_stew"`，或者放在 `farmersdelight_recipes/farmersdelight/cooking/beef_stew.json`（按路径派生出同一个 ID）。例子见 §6 末尾。
- `farmersdelight:` 只能用来覆盖已有的配方；拿它写一条新配方是 `reserved_namespace`。
- 厨锅配方覆盖以后还在表里原来的位置。成品没变时，没写 `text` 就沿用原来的名字，别的模组经旧接口给这道菜加的写法也留着（EXTENSION-API.md §9）。
- 自带的砧板、营火配方 ID 是从原料派生的：换原料是 `input_mismatch`，拿它登记别的类型是 `type_mismatch`。
  想把"切卷心菜"换成"切海带"：删掉自带的那条，再用你自己的 ID 登记海带。

**删除**：只能用代码，`ext.recipes.removeRecipe(配方 ID)`（服务端）。文件做不到。

```python
answer = ext.recipes.removeRecipe("farmersdelight:cooking/beef_stew")   # {"ok": True, "error": None, "id": ...}；没有这个 ID 是 not_found
```

- 厨锅配方删了留墓碑：表里那一行带 `"Disabled": True`，锅、书、界面、JEI 都不认它；同一个 ID 再登记就回来，还在原来的位置（EXTENSION-API.md §5.6）。
- 砧板、营火配方是真删，删除也会同步给客户端。
- 文件在 ready 之后才读：你在 ready 里删了一条，之后哪个包的文件用同一个 ID 登记，它又回来了。
  要删的配方可能来自别人的文件时，在 `onRecipesChanged` 的处理函数里删（文件读完以后调一次，EXTENSION-API.md §5.8）。
- 进服以后删的，调 `ext.recipes.syncToClients()` 马上发给在线的玩家，不调也会在 5 秒内补发。

---

## 9. 调试与常见坑

### 9.1 日志

登记上的文件不打日志。没登记上的每个文件一行，"路径 + 原因"：

```text
[arrisFarmersDelight] 行为包里的配方 farmersdelight_recipes/mymod/cooking/bad.json 没有登记：invalid_recipe message=result 要写成 {"item": 物品名}，给的是 None
[arrisFarmersDelight] 行为包里的配方 farmersdelight_recipes/mymod/cutting/tofu2.json 没有登记：input_taken by=mymod:cutting/tofu
[arrisFarmersDelight] 行为包里的配方 farmersdelight_recipes/stew.json 没有登记：no_id：没写 "id"，也不在 farmersdelight_recipes/<命名空间>/ 下面
```

原因的开头是错误码，后面是登记时回答里别的键（`message`、`by`、`current`）。`invalid_json`（文件不是 JSON）和 `no_id`（定不出 ID）只在读文件时有，
别的错误码和代码登记时一样，含义见 EXTENSION-API.md §4。整个目录读不了时只有这一行：

```text
[arrisFarmersDelight] 新联动接口：读不了行为包里的 farmersdelight_recipes/（引擎没有 server_resource 这条路），不读
```

### 9.2 登记上了，锅里却配不上

- 标签名写错了，或者这个标签此刻一个成员都没有：那一格什么都不收，不报错。在服务端问 `ext.tags.itemsOf("common:xxx")` 看有没有成员。
- `{"item": ...}` 不写 `data` 是 aux 0，只收 aux 0 的那一样；标签格不看 aux。
- 配料里的 `count` 不算数：一格一件，要两件就写两格（写了 `count` 照样登记上，不报错）。
- 几条配方都配得上同一锅东西时，表里靠前的赢，农夫乐事自己的在最前：和自带的菜用一模一样的料，你的那条做不出来。
- 同一个成品只有一套容器、时间（§2）：锅按这个成品在表里的第一条配方要容器、算时间。

### 9.3 容器

不写 `container` 时，只从农夫乐事的剩余物表推（碗装的菜要碗、饮料要玻璃瓶……）。你自己的成品不在表里，不写就是不要容器。
要容器就写明；或者在 ready 里先 `ext.registerRemainder(成品, 容器)`（EXTENSION-API.md §6.4），文件在 ready 之后读，推得出来。

### 9.4 写法

- 物品名只能有一个冒号。带 aux 写 `"data"`，或者用字符串简写 `"minecraft:potion:4"`（只有写成字符串、第三段是数字时才算 aux）；
  `{"item": "minecraft:potion:4"}` 是 `invalid_recipe`。
- 物品名末尾的空格原样留着（§3）；开头、中间有空格是 `invalid_recipe`。
- 文件名里有空格，按路径派生的 ID 也有空格，是 `invalid_id`：写 `"id"`，或者改文件名。
- `type` 没写或者写错是 `invalid_recipe`（`message=type None 不认识……`）。
- 砧板的 `tool` 写标签时只认 §4 表里那几个；别的标签（比如你自己的 `mymod:saws`）当认不出，是 `invalid_recipe`。要别的工具就列物品 `{"item": ...}`。
- 营火的 `ingredient` 写标签是 `invalid_recipe`：只认物品。
- 注释只能写在文件里；交给 `registerFromJson` 的文本里写了注释是 `invalid_json`。

### 9.5 同一个 ID 写了两份

- 两个文件路径不同、ID 一样（写了同样的 `"id"`，或者一个写的 `"id"` 正好是另一个按路径派生的）：两个都读，按路径的先后，后读的覆盖先读的；
  类型不一样时后读的那个是 `type_mismatch`。
- 两个包里有同一个路径的文件：列目录时合成一条，只读到其中一份。读到的是哪一份由引擎定，没有核实过。
- 避开的办法：第一层目录用你自己的命名空间（`farmersdelight_recipes/<你的命名空间>/...`），ID 也就落在你的命名空间里。

### 9.6 和代码登记的先后

- 文件在 ready 之后读：别的模组在 ready 里用代码登记的同一个 ID 会被文件覆盖（2026-11-26 在游戏里核过）。
- 反过来，ready 的处理函数里查不到文件里的配方（还没读）。要等文件读完再做的事，放进 `onRecipesChanged` 的处理函数（EXTENSION-API.md §5.8）。
- 文件里的配方要靠剩余物推容器的，在 ready 里登记剩余物就赶得上（§9.3）。

### 9.7 改了没生效

- 文件只在开服时读一次：改了要重进世界。
- `farmersdelight_recipes/` 要在行为包的根下，和 `entities/`、`netease_tags/` 同一层；放在别的目录下读不到。

---

## 10. 完整流程

1. 在你的行为包根下建 `farmersdelight_recipes/<你的命名空间>/`，按类型分子目录（`cooking/`、`cutting/`、`campfire_cooking/`），一个文件一条配方。
2. 照 §2–§5 写；从 JE 搬的照 §6 改物品名、给 ID。
3. 进游戏（改了文件要重进世界）。
4. 看日志：你的文件没出现在"没有登记"的那几行里，就是登记上了；出现了照原因改（§9）。
5. 核对：在服务端调 `ext.recipes.getRecipeById("mymod:cooking/tomato_stew")`，给的就是你写的配方，`None` 是没登记上；
   装了 JEI 的在 JEI 里查成品（厨锅、砧板、煎锅、炉灶各有一类）。
6. 真做一次：厨锅里放料煮、砧板上拿对的工具切、煎锅或炉灶上煎。
