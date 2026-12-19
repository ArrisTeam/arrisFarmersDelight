# -*- coding: utf-8 -*-
"""FlatBlockItems - 基岩版说是方块、掉落物却画成一张平面贴图的物品（双端，纯数据）

四个站点（砧板、厨锅、煎锅、炉灶）把板上、手上的东西画成立着的方块还是一张平着的图标，JE 看的是物品模型立不立体：HoD 的 ItemVoxels.icon 在 model.isGui3d()
为真时是"方块"（BoardBehavior.drawItem / chopped 的 block）、FD 的 CuttingBoardRenderer.render 的 isBlockItem 也是 model.isGui3d()。花、野生作物、蘑菇的物品模型是
item/generated（一张贴图），JE 把它们像别的食物一样平着画，切的时候刀口按图标的轮廓走；原木、石头、栅栏、活板门、按钮、压力板、橱柜的模型是方块（父模型是 block/…），立着。
基岩版的 GetItemBasicInfo 对这两样都说 block，引擎画花、野生作物、蘑菇的掉落物却也是一张平面的图（3.10 实机看过），所以按名字把它们列在这里。

怎么得到这张表：四个站点的配方用到的、做出来的每一件（砧板 Cutting、厨锅 CookingPotRecipes、煎锅和炉灶 Cooking.CanCookedFoodDict、砧板摆盘 Dishes，标签展开成词表里的
成员），查 JE 1.20.1 的物品模型（原版 assets/minecraft/models/item/<名>.json、农夫乐事 data 生成的 assets/farmersdelight/models/item/<名>.json）：父模型一路找上去是
item/generated、基岩版的 itemType 又是 block 的。2026-12-19 以前只从砧板配方推，厨锅和摆盘用的漏了（第二十轮实机：蘑菇、菌拿在手上直直立着，比别的矮一截、影子离得远）。
tests/test_board_flat_blocks.py 照同样的办法反推，多了、漏了都会红。推出来而不在表里的：
- 两种蘑菇丛（ShownAs）：引擎把它们画成一张立着的薄片（2026-12-19 以前是缩小的立体小蘑菇），轴心、大小和表里的不一样。另做了两件只用来显示的平面物品，图标就是 JE 物品模型
  用的那张 block/<名>_stage3（bp/netease_items_beh/arris_*_mushroom_colony_look.json，创造栏里没有）：板上、世界里的展示、手上画的都是那一件，照普通贴图物品平躺；
- 漏斗（拆漏斗矿车切出来的）：JE 里也是一张图，引擎把它画成什么没看过，不收，照旧；
- 门、告示牌、蛋糕、海带这些基岩版本来就不说是 block，用不着列。
表里另有 5 种只有附属包的厨锅配方用到的原版东西（下界乐事、蟹农乐事），和厨锅那几种一起实机看过。
六种整盘的大菜是我们自己的方块：网易方块模型写了 item_texture，引擎就画成那一张图（第二十轮实机看过附属包同样写法的面包、蛋糕、派、头颅挂饰）。它们是盘装的，
物品类型我们两端都按食物算（服务端的 GetItemType、客户端的 BoardInv.typeOf），引擎那儿照样是方块物品，抬高照样要扣（BoardStation.Env.isRaised）。
引擎画表里这些和画贴图物品还有一处不同：照方块物品的规矩整体抬高 0.2 格、轴心在离贴图底边 5/16 处，摆的时候要扣掉（Shared/Rules/ItemPose.raisedShift，
BoardStation.Env.isRaised 说是不是这一类）——不扣的话平躺在板上会浮起 0.2 格。
砧板能切的 21 件有图标掩码（刀口怎么穿过它：Shared/Data/ItemMasks，tools/gen_item_masks.py 生成）；别的不切，没有。
下游往配方里追加的方块物品不在这张表里、也不登记，就照旧画成立着的方块；JE 里是一张平面图的经 ext.registerFlatDisplay（能力 flat_displays）写进 ShownAs，
随表同步到客户端（Shared/Rules/SyncTables）。表里已经有的再登一遍也没关系。下游的没有图标掩码，刀口线按整格算。
"""
# JE 里是一张平面图的方块物品画成哪一件：真物品名 -> 显示用的物品名。换成另一件的（只用来显示、不进创造栏），画出来就是一件普通的贴图物品（不是 block、不用扣抬高）；
# 写它自己的是引擎已经把它画成一张平面图（网易方块模型写了 item_texture），和下面那张表一样要扣抬高。读它的是 Shared/Rules/BoardStation 的 shownItem / drawnFlat
ShownAs = {
    "arris:brown_mushroom_colony": "arris:brown_mushroom_colony_look",
    "arris:red_mushroom_colony": "arris:red_mushroom_colony_look",
}

FlatBlockItems = frozenset((
    # 砧板切的：花（minecraft:item/generated，贴图 block/<名>）
    "minecraft:allium",
    "minecraft:azure_bluet",
    "minecraft:blue_orchid",
    "minecraft:cornflower",
    "minecraft:dandelion",
    "minecraft:lily_of_the_valley",
    "minecraft:orange_tulip",
    "minecraft:oxeye_daisy",
    "minecraft:pink_tulip",
    "minecraft:poppy",
    "minecraft:red_tulip",
    "minecraft:torchflower",
    "minecraft:white_tulip",
    "minecraft:wither_rose",
    # 砧板切的：农夫乐事的野生作物（minecraft:item/generated，贴图 farmersdelight:block/wild_<作物>；野生稻是 block/wild_rice_top）
    "arris:wild_beetroots",
    "arris:wild_cabbages",
    "arris:wild_carrots",
    "arris:wild_onions",
    "arris:wild_potatoes",
    "arris:wild_rice",
    "arris:wild_tomatoes",
    # 斧子切竹篮切出来的
    "minecraft:bamboo",
    # 厨锅的料：两种蘑菇（好几道菜），骨头汤里的发光地衣、垂根
    "minecraft:brown_mushroom",
    "minecraft:glow_lichen",
    "minecraft:hanging_roots",
    "minecraft:red_mushroom",
    # 砧板摆盘的料：下界沙拉的两种菌
    "minecraft:crimson_fungus",
    "minecraft:warped_fungus",
    # 整盘的大菜（farmersdelight:item/<菜>_block）：五种砧板上摆出来的、厨锅的填馅南瓜
    "arris:gleaming_salad_block_stage0",
    "arris:honey_glazed_ham_block_stage0",
    "arris:rice_roll_medley_block_stage0",
    "arris:roast_chicken_block_stage0",
    "arris:shepherds_pie_block_stage0",
    "arris:stuffed_pumpkin_block_stage0",
    # 只有附属包的厨锅配方用到的原版东西：两种菌索、缠怨藤（下界乐事），海泡菜、海草（蟹农乐事）
    "minecraft:crimson_roots",
    "minecraft:sea_pickle",
    "minecraft:seagrass",
    "minecraft:twisting_vines",
    "minecraft:warped_roots",
))
