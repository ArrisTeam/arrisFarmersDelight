# -*- coding: utf-8 -*-
"""BlockPropsCases - Server/Debug/McdkBlockPropsTest 摆的方块和各自的预期（服务端自检用，纯数据；不进发布包）

预期都是照 JE 推的：被推就碎看 tests/test_block_push，被流水冲掉看 test_block_water，形状看 test_block_shapes，挖掘工具看 test_block_tools，
拆下来的 aux 看 test_block_drops。方块名、地面名都是引擎里的 identifier。
"""
STONE, FARMLAND, DIRT, SAND, GRASS = "minecraft:stone", "minecraft:farmland", "minecraft:dirt", "minecraft:sand", "minecraft:grass_block"
RICH = "arris:rich_soil_farmland"
BREAKS, MOVES, WASHED, STAYS = "breaks", "moves", "washed", "stays"
# 活塞那一排：(标签, 方块, aux, 预期, 脚下的地)。地上的番茄藤 JE 是 NORMAL（被推着走）、石头是对照
PUSH = (("cabbages_mid", "arris:cabbages_stage3", 0, BREAKS, FARMLAND), ("cabbages_ripe", "arris:cabbages_stage7", 0, BREAKS, FARMLAND),
        ("onions_ripe", "arris:onions_stage3", 0, BREAKS, FARMLAND), ("budding_tomato", "arris:budding_tomatoes_stage1", 0, BREAKS, FARMLAND),
        ("tomato_vine", "arris:budding_tomatoes_stage4", 0, MOVES, FARMLAND), ("panicle_ripe", "arris:rice_upper_crop_stage3", 0, BREAKS, STONE),
        ("rich_soil_wheat", "arris:rich_soil_wheat7", 0, BREAKS, RICH), ("wild_carrots", "arris:wild_carrots", 0, BREAKS, GRASS),
        ("sandy_shrub", "arris:sandy_shrub", 0, BREAKS, SAND), ("colony_full", "arris:brown_mushroom_colony", 7, BREAKS, STONE),
        ("apple_pie", "arris:apple_pie", 0, BREAKS, STONE), ("roast_chicken", "arris:roast_chicken_block_stage0", 0, BREAKS, STONE),
        ("ham_half", "arris:honey_glazed_ham_block_stage2", 0, BREAKS, STONE), ("half_mat", "arris:tatami_half_mat", 0, BREAKS, STONE),
        ("stone", STONE, 0, MOVES, STONE))
# 流水那一排：(标签, 方块, aux, 预期, 脚下的地)。稻苗、野生稻长在水里（先放水再放它），原版小麦、蛋糕是对照
WATER_RIGS = (("cabbages_mid", "arris:cabbages_stage3", 0, WASHED, FARMLAND), ("tomato_vine", "arris:budding_tomatoes_stage5", 0, WASHED, FARMLAND),
              ("wild_carrots", "arris:wild_carrots", 0, WASHED, GRASS), ("sandy_shrub", "arris:sandy_shrub", 0, WASHED, SAND),
              ("colony_full", "arris:brown_mushroom_colony", 7, WASHED, STONE), ("canvas_rug", "arris:canvas_rug", 0, WASHED, STONE),
              ("half_mat", "arris:tatami_half_mat", 0, WASHED, STONE), ("rich_soil_wheat", "arris:rich_soil_wheat3", 0, WASHED, RICH),
              ("vanilla_wheat", "minecraft:wheat", 7, WASHED, FARMLAND), ("cake", "minecraft:cake", 0, STAYS, STONE),
              ("apple_pie", "arris:apple_pie", 0, STAYS, STONE), ("rice", "arris:rice_stage1", 0, STAYS, DIRT), ("wild_rice", "arris:wild_rice", 0, STAYS, DIRT))
IN_WATER = ("arris:rice_stage1", "arris:wild_rice")
# MayPlace 问一问：(方块, 脚下的地)，各放进一格水源、一格空气
PROBES = (("arris:cabbages_stage0", FARMLAND), ("arris:canvas_rug", STONE), ("arris:rice_stage0", DIRT), ("minecraft:wheat", FARMLAND))
PLATE, FOOD, CROSS = (1, 0, 1, 15, 2, 15), (1, 0, 1, 15, 8, 15), (2, 0, 2, 14, 13, 14)
MEDLEY_Z, MEDLEY_X = (1, 0, 2, 15, 3, 14), (2, 0, 1, 14, 3, 15)        # 饭卷拼盘正面朝南北 / 东西（JE SHAPE_EAST_WEST / SHAPE_NORTH_SOUTH 的外接盒）
# 形状那一排：(标签, 方块, aux, 选取框, 碰撞箱)，这一格里的像素 (x0, y0, z0, x1, y1, z1)，没有碰撞写 None；选取框写 None 的只记下来
SHAPES = (("cabbages_2", "arris:cabbages_stage2", 0, (0, 0, 0, 16, 5, 16), None), ("onions_3", "arris:onions_stage3", 0, (0, 0, 0, 16, 9, 16), None),
          ("budding_2", "arris:budding_tomatoes_stage2", 0, (0, 0, 0, 16, 10, 16), None), ("wheat_0", "arris:rich_soil_wheat0", 0, (0, 0, 0, 16, 2, 16), None),
          ("panicle_0", "arris:rice_upper_crop_stage0", 0, (3, 0, 3, 13, 8, 13), None), ("carrots_2", "arris:rich_soil_carrots2", 0, (0, 0, 0, 16, 8, 16), None),
          ("torchflower_0", "arris:rich_soil_torchflower0", 0, (5, 0, 5, 11, 6, 11), None), ("wild", "arris:wild_cabbages", 0, CROSS, None),
          ("shrub", "arris:sandy_shrub", 0, CROSS, None), ("colony_sprout", "arris:brown_mushroom_colony", 0, (5, 0, 5, 11, 6, 11), None),
          ("colony_age0", "arris:brown_mushroom_colony", 2, (4, 0, 4, 12, 8, 12), None),
          ("colony_age3", "arris:brown_mushroom_colony", 7, (1, 0, 1, 15, 14, 15), None),
          ("farmland", RICH, 0, (0, 0, 0, 16, 15, 16), (0, 0, 0, 16, 15, 16)), ("safety_net", "arris:safety_net", 0, (0, 7, 0, 16, 9, 16), (0, 7, 0, 16, 9, 16)),
          ("cooking_pot", "arris:cooking_pot", 0, (2, 0, 2, 14, 10, 14), (2, 0, 2, 14, 10, 14)),
          ("chicken_full", "arris:roast_chicken_block_stage0", 0, FOOD, FOOD), ("chicken_plate", "arris:roast_chicken_block_leftover", 0, PLATE, PLATE),
          ("ham_one", "arris:honey_glazed_ham_block_stage3", 0, (1, 0, 1, 15, 3, 15), (1, 0, 1, 15, 3, 15)),
          ("pumpkin_three", "arris:stuffed_pumpkin_block_stage1", 0, (2, 0, 2, 14, 6, 14), (2, 0, 2, 14, 6, 14)),
          ("medley_0", "arris:rice_roll_medley_block_stage0", 0, MEDLEY_Z, MEDLEY_Z), ("medley_1", "arris:rice_roll_medley_block_stage0", 1, MEDLEY_X, MEDLEY_X),
          ("salad", "arris:gleaming_salad_block_stage0", 0, (2, 0, 2, 14, 6, 14), (2, 0, 2, 14, 6, 14)))
SHAPES += tuple(("gate_%d" % aux, "arris:rope_fence_gate", aux, None, None) for aux in range(4))
# 拆下来看 aux 的那一排：(标签, 方块, 放成的 aux)；熄着的炉灶掉的是点着的炉灶，原版箱子是对照。两种橱柜 2026-12-10 起是新格式：aux 不再是
# facing_direction，是 arris:open、arris:facing 按位拼起来的（2026-12-10 主会话实机，GetBlockStatesFromAuxValue：2 是关着、柜门朝南，3 是开着、朝南，
# facing_direction 0），也都不是缺省的方块态；判法照旧：掉的是 aux 0 的自己（掉落表 set_data 0）、柜里的苹果照掉（2026-12-10 主会话实机：两行都过）
AUX = (("oak_cabinet", "arris:oak_cabinet", 3), ("mangrove_cabinet", "arris:mangrove_cabinet", 2), ("basket", "arris:basket", 2),
       ("wooden_basket", "arris:wooden_basket", 3), ("half_mat", "arris:tatami_half_mat", 3), ("full_mat_foot", "arris:tatami_full_mat", 2),
       ("gate", "arris:rope_fence_gate", 1), ("cutting_board", "arris:cutting_board", 3), ("stove", "arris:stove", 2),
       ("stove_unlit", "arris:stove_extinguish", 2), ("chest", "minecraft:chest", 3))
DROPS_AS = {"arris:stove_extinguish": "arris:stove"}
AUX_RECORDED = ("minecraft:chest",)     # 对照，只记下来、不算进 ok（2026-12-09 实机：放成 aux 3 的原版箱子掉 minecraft:chest/2）
# GetDestroyTotalTime 空手 / 拿这个工具：(方块, 工具)
DIG = (("arris:cutting_board", "minecraft:iron_axe"), ("arris:roast_chicken_block_stage0", "minecraft:iron_axe"), ("arris:straw_bale", "minecraft:iron_hoe"),
       ("arris:rice_bale", "minecraft:iron_hoe"), ("arris:oak_cabinet", "minecraft:iron_axe"), ("minecraft:hay_block", "minecraft:iron_hoe"),
       ("arris:rice_bag", "minecraft:iron_axe"))
