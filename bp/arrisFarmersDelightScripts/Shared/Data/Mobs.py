# -*- coding: utf-8 -*-
"""Mobs - 狗粮 / 马饲料的喂食规则和并进 minecraft:interact 的那一条，给原版狼、马类追加的实体组件（JSON 串），原版动物认农夫乐事的食物（双端，纯数据）

喂食（真点一下驯服的生物）照 JE 的 DogFoodItem / HorseFeedItem；吸引（tempt / beg）照 JE 的 CommonEvents.onAnimalsJoinWorld：
马、驴、骡被马饲料吸引，狼向狗粮和农夫乐事的十种肉讨食（JE 的狼对所有 isMeat 的食物讨食）。
追加的 tempt / beg 会整个盖掉原版同名组件，所以这几个 JSON 都是原版（3.10）的同名组件加上本模组的物品，原版没动的字段原样抄来
（horse / wolf 两张是对外联动契约，下游可以往里加，所以照旧是写死的 JSON 串）。

猫、鸡、猪、兔子、鹦鹉、狼认农夫乐事的食物（吸引、繁殖、喂小崽、驯服、治疗），村民捡农夫乐事的作物和种子、猪灵喜欢金刀、蜜蜂把野生作物当花，
都在 ANIMAL_FOOD：不写死 JSON，服务端读生效的实体定义、在定义里的列表末尾追加这些条目，按实体现在的组件组下发
（Server/AnimalFood.py，规则 Shared/Rules/AnimalFood.py；{"like": 原版的一项, "item": 本包的} 是照原版那一项的写法换个名字、那一处没有它就不加）。

喂食要靠 FEED_INTERACTIONS 这一条交互：生物的 minecraft:interact 里有一条对上了、玩家真点了，引擎才发 PlayerDoInteractServerEvent
（Server/Livestock.py 在那里喂；2026-12-10 实机：对准不来，每点一下正好一次）。Server/AnimalFood.py 运行时把它并进生物现在的 interact
（规则 Shared/Rules/FeedInteract.py）。2026-12-10 以前用的是 bribeable 记号 + PlayerInteractServerEvent：那个事件准星一对上就来、不用点，
对准就喂掉了一份；记号留着的话点一下引擎自己还会多扣一个（同一天实机），所以不挂了、旧实体身上本包的那种也去掉（别的模组加的 bribeable 不动）。
"""
HORSE_FEED = "arris:horse_feed"
DOG_FOOD = "arris:dog_food"

# 喂食对哪些生物有效（JE 的 horse_feed_users / dog_food_users 实体标签），生物还得是驯服的
FEED_USERS = {
    HORSE_FEED: ("minecraft:horse", "minecraft:skeleton_horse", "minecraft:zombie_horse", "minecraft:donkey",
                 "minecraft:mule", "minecraft:llama"),
    DOG_FOOD: ("minecraft:wolf",),
}
# 喂食后的状态效果：(效果名, 秒, 等级 - 1)。JE 都是 6000 刻 = 300 秒
FEED_EFFECTS = {
    HORSE_FEED: (("speed", 300, 1), ("jump_boost", 300, 0)),
    DOG_FOOD: (("speed", 300, 0), ("strength", 300, 0), ("resistance", 300, 0)),
}
FEED_SOUNDS = {HORSE_FEED: "mob.horse.eat", DOG_FOOD: "random.eat"}
# 吃掉后还给玩家的容器（JE 的 craftRemainder），创造模式不给
FEED_RETURNS = {DOG_FOOD: "minecraft:bowl"}

_HORSE_TEMPT = '{"priority": 5, "speed_multiplier": 1.2, "items": ["arris:horse_feed", "golden_apple", "appleEnchanted", "golden_carrot"]}'


def _feedInteraction(itemName):
    """并进 minecraft:interact 的那一条：玩家手里是这种饲料就"能交互"（2026-12-10 主会话实机量过的写法）。use_item 为假：引擎自己不扣，
    扣不扣、还不还碗由 Server/Livestock 照 JE 做；按钮字是原版语言文件里的"喂养"。过滤器里不写驯服：没驯服的也要有这一条，
    不然点没驯服的狼玩家会开始吃狗粮（同一天实机），没驯服的由 Livestock 什么都不做。"""
    return {"on_interact": {"filters": {"all_of": [
        {"test": "is_family", "subject": "other", "value": "player"},
        {"test": "has_equipment", "domain": "hand", "subject": "other", "value": itemName}]}},
        "use_item": False, "interact_text": "action.interact.feed"}


# 实体 -> 并进它的 minecraft:interact 的那一条（JE 里吃这种饲料的生物都并，驯服不驯服都并）
FEED_INTERACTIONS = dict((entityType, _feedInteraction(itemName)) for itemName, entityTypes in FEED_USERS.items() for entityType in entityTypes)

# 下面几个"追加组件"表：键是组件名，值是组件的 JSON 串；horse / wolf 两张是对外联动契约的一部分（下游可以往里加）。
# 2026-12-10 起不再有 minecraft:bribeable 那一项（喂食记号换成了 FEED_INTERACTIONS，见文件头）
horseComponentsDict = {
    "minecraft:behavior.tempt": _HORSE_TEMPT,
}

wolfComponentsDict = {
    "minecraft:behavior.beg": '{"priority": 9, "look_distance": 8, "look_time": [2, 4], "items": ["arris:dog_food", "bone", "porkchop", "cooked_porkchop", "chicken", "cooked_chicken", "beef", "cooked_beef", "rotten_flesh", "muttonraw", "muttoncooked", "rabbit", "cooked_rabbit", "arris:minced_beef", "arris:beef_patty", "arris:chicken_cuts", "arris:cooked_chicken_cuts", "arris:bacon", "arris:cooked_bacon", "arris:mutton_chops", "arris:cooked_mutton_chops", "arris:ham", "arris:smoked_ham"]}',
}

donkeyComponentsDict = {"minecraft:behavior.tempt": _HORSE_TEMPT}
muleComponentsDict = {"minecraft:behavior.tempt": _HORSE_TEMPT}

# 实体 -> 要追加的组件表（服务端在实体出现时逐个 AddActorComponent）；骷髅马、僵尸马、羊驼不被马饲料吸引（JE 也是），没有要追加的
livestockComponents = {
    "minecraft:horse": horseComponentsDict,
    "minecraft:donkey": donkeyComponentsDict,
    "minecraft:mule": muleComponentsDict,
    "minecraft:wolf": wolfComponentsDict,
}

# ---- 原版动物认农夫乐事的食物（JE：CommonSetup 改 Chicken.FOOD_ITEMS、Pig.FOOD_ITEMS、Parrot.TAME_FOOD，Cat.TEMPT_INGREDIENT 加鱼片，
# RabbitsEatCabbageMixin 让卷心菜（标签 crops/cabbage：卷心菜、卷心菜叶）算兔子的食物，狼吃所有 isMeat 的食物）。
# JE 的 isFood 同时管吸引、繁殖、喂小崽：基岩的吸引是 behavior.tempt、繁殖在成年组的 breedable、喂小崽在幼年组的 ageable，都加。
CAT_SLICES = ("arris:cod_slice", "arris:salmon_slice")
CAT_SLICE_HEAL = 1                  # 猫吃一片鱼片回的血：JE 按食物的饱食度，两种鱼片都是 1（原版整条的鱼是 2）
CHICKEN_FOOD = ("arris:cabbage_seeds", "arris:tomato_seeds", "arris:rice")
PIG_FOOD = ("arris:cabbage", "arris:tomato")
RABBIT_FOOD = ("arris:cabbage", "arris:cabbage_leaf")
PARROT_FOOD = CHICKEN_FOOD
# 狼：JE FoodValues 里带 meat() 的 11 种去掉狗粮（狗粮对驯服的狼的右键由 Server/Livestock 接管，JE 的 DogFoodItem 也先于狼自己的喂食）。
# (物品, JE 的饱食度)；治疗量照基岩原版狼的写法 = 饱食度 × 2（原版生猪排饱食度 3、治疗 6，熟猪排 8、16）
WOLF_MEATS = (("arris:minced_beef", 2), ("arris:beef_patty", 4), ("arris:chicken_cuts", 1), ("arris:cooked_chicken_cuts", 3),
              ("arris:bacon", 2), ("arris:cooked_bacon", 4), ("arris:mutton_chops", 1), ("arris:cooked_mutton_chops", 3),
              ("arris:ham", 5), ("arris:smoked_ham", 10))
WOLF_FOOD = tuple(name for name, _food in WOLF_MEATS)


def _healing(pairs):
    return tuple({"item": name, "heal_amount": amount} for name, amount in pairs)


def _like(template, names):
    return tuple({"like": template, "item": name} for name in names)


# 村民（JE CommonSetup：Villager.WANTED_ITEMS 加卷心菜、番茄、洋葱、稻米、卷心菜种子、番茄种子、稻穗，FOOD_POINTS 加卷心菜、番茄、洋葱、稻米）：
# 基岩村民捡什么、分什么给别的村民是 minecraft:shareables（务农的 behavior_peasant、不务农的 behavior_non_peasant、农民上班的 work_schedule_farmer 三处），
# 吃的照胡萝卜那一项的写法（想要几个、多出几个分出去），种子、稻穗照小麦种子那一项（只捡不分；不务农的那一处没有种子，也就不加）。
# 繁殖要的食物、农民种哪些种子在引擎里（make_love / harvest_farm_block 没有物品字段），这里管不到
VILLAGER_FOOD = ("arris:cabbage", "arris:tomato", "arris:onion", "arris:rice")
VILLAGER_SEEDS = ("arris:cabbage_seeds", "arris:tomato_seeds", "arris:rice_panicle")
VILLAGER, SHAREABLES = "minecraft:villager_v2", "minecraft:shareables"
VILLAGER_FOOD_LIKE, VILLAGER_SEED_LIKE = "minecraft:carrot", "minecraft:wheat_seeds"     # 吃的照胡萝卜那一项写，种子照小麦种子那一项
# 下游模组的东西经新接口 ext.registerVillagerFood 也进村民的那一行（照胡萝卜写；Api/ExtensionApi/Registries.py 换掉下面 ANIMAL_FOOD[VILLAGER] 那一行，
# Server/AnimalFood 见行换了就重算补丁）
# 猪灵（JE 物品标签 minecraft:piglin_loved 加金刀）：照金剑那一项的写法（拿去欣赏、只捡一把、放进背包）
PIGLIN_LOVED = ("arris:golden_knife",)
# 蜜蜂（JE 方块 / 物品标签 minecraft:small_flowers 加六种野生作物、tall_flowers 加野生稻）：吸引、繁殖、喂小蜜蜂的物品，找花采蜜的方块，
# 都照虞美人那一项加（找蜂巢的 move_to_block 里没有虞美人，不加）
BEE_FLOWERS = ("arris:wild_cabbages", "arris:wild_onions", "arris:wild_tomatoes", "arris:wild_carrots", "arris:wild_potatoes",
               "arris:wild_beetroots", "arris:wild_rice")
BEE, BEE_FLOWER_LIKE = "minecraft:bee", "minecraft:poppy"
BEE_ITEM_ROWS = (("minecraft:behavior.tempt", "items"), ("minecraft:breedable", "breed_items"), ("minecraft:ageable", "feed_items"))
BEE_BLOCK_ROWS = (("minecraft:behavior.move_to_block", "target_blocks"),)
# 下游的花经新接口 ext.registerBeeFlower(方块名, 物品名) 也进蜜蜂那一行（物品进 BEE_ITEM_ROWS 三处、方块进 BEE_BLOCK_ROWS，都照虞美人写，物品名给 False 只进方块那一处；
# Api/ExtensionApi/Registries.py 换掉 ANIMAL_FOOD[BEE] 那一行，Server/AnimalFood 见行换了就重算补丁）


# 实体 -> ((组件, 列表字段, 追加的条目), ...)。组件在顶层还是哪个组件组里不写在这里：定义里凡是带这个组件的地方都追加
# （原版 3.10：猫的 tempt 在野生 / 驯服两组、tameable 在野生组、healable 在顶层；鸡、猪、兔子的 tempt 在顶层、ageable 在幼年组、
# breedable 在成年组；鹦鹉的 tameable 在野生组；狼的 breedable / ageable 在成年 / 幼年组、healable 在顶层）。
ANIMAL_FOOD = {
    "minecraft:cat": (
        ("minecraft:behavior.tempt", "items", CAT_SLICES),
        ("minecraft:tameable", "tame_items", CAT_SLICES),
        ("minecraft:breedable", "breed_items", CAT_SLICES),
        ("minecraft:ageable", "feed_items", CAT_SLICES),
        ("minecraft:healable", "items", _healing((name, CAT_SLICE_HEAL) for name in CAT_SLICES)),
    ),
    "minecraft:chicken": (
        ("minecraft:behavior.tempt", "items", CHICKEN_FOOD),
        ("minecraft:breedable", "breed_items", CHICKEN_FOOD),
        ("minecraft:ageable", "feed_items", CHICKEN_FOOD),
    ),
    "minecraft:pig": (
        ("minecraft:behavior.tempt", "items", PIG_FOOD),
        ("minecraft:breedable", "breed_items", PIG_FOOD),
        ("minecraft:ageable", "feed_items", PIG_FOOD),
    ),
    "minecraft:rabbit": (
        ("minecraft:behavior.tempt", "items", RABBIT_FOOD),
        ("minecraft:breedable", "breed_items", RABBIT_FOOD),
        ("minecraft:ageable", "feed_items", RABBIT_FOOD),
    ),
    "minecraft:parrot": (
        ("minecraft:tameable", "tame_items", PARROT_FOOD),
    ),
    "minecraft:wolf": (
        ("minecraft:breedable", "breed_items", WOLF_FOOD),
        ("minecraft:ageable", "feed_items", WOLF_FOOD),
        ("minecraft:healable", "items", _healing((name, food * 2) for name, food in WOLF_MEATS)),
    ),
    VILLAGER: (
        (SHAREABLES, "items", _like(VILLAGER_FOOD_LIKE, VILLAGER_FOOD) + _like(VILLAGER_SEED_LIKE, VILLAGER_SEEDS)),
    ),
    "minecraft:piglin": (
        ("minecraft:shareables", "items", _like("minecraft:golden_sword", PIGLIN_LOVED)),
    ),
    BEE: tuple((component, field, _like(BEE_FLOWER_LIKE, BEE_FLOWERS)) for component, field in BEE_ITEM_ROWS + BEE_BLOCK_ROWS),
}
