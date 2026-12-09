# -*- coding: utf-8 -*-
# runner: both
"""野生作物 / 菌落在哪些群系生成（bp/netease_feature_rules 的 minecraft:biome_filter，对照表 W-001–W-010）。

JE（FD 1.3.4）的写法是"群系标签 + 基础温度区间"（forge/biome_modifier/*.json，AddFeaturesByFilterBiomeModifier：在允许的群系里、
不在拒绝的群系里、温度在区间内才加，放置时还要 minecraft:is_overworld）；基岩只能按群系标签筛，所以 9 条规则用标签把 JE 那一组群系拼出来。
这里从 JE 的条件 + JE 1.20.1 的群系数据推出"每个 JE 群系该长哪几种"，换到对应的基岩群系上，再拿基岩群系的标签去算本包的规则，两边要一样。

- JE 的群系数据（温度、展开后的群系标签）照原版 1.20.1 的 data/minecraft/worldgen/biome、tags/worldgen/biome 和 Forge 47 的
  data/forge/tags/worldgen/biome 抄成下面的表；FD 的条件抄成 JE_MODIFIERS，.refs 在场时对着 FD 的 biome_modifier 文件核。
- 地下群系（forge:is_underground：deep_dark、dripstone_caves、lush_caves）一株也长不出来：JE 的落点先取地表高度
  （HeightmapPlacement 的 MOTION_BLOCKING）再查落点的群系，地表不会是洞穴群系；基岩也是按落点所在的群系放（区块里有几种群系时
  只放在本群系里，Strata 知识库 FEATURE_ENGINE.md §3）。所以推出来的表里去掉它们（JE 的胡萝卜、洋葱名义上允许前两个）。
- 基岩群系的标签照本机 3.10 原版行为包抄成 BE_BIOMES，找得到本机原版行为包时逐个核。
- 海洋群系：JE 温度 0.5 的海洋都在胡萝卜 / 洋葱的区间里（frozen_ocean 是 0.0，不在），暖水海洋还在 forge:is_hot/overworld 里，
  所以海里露出水面的小岛、沙洲上会长；地物本身的地面条件不变，水下长不出来。
- 移植基线是 JE 1.20.1：基岩独有、1.20.1 没有的苍白之园（pale_garden）不长（JE 1.21.4 里它温度 0.7，按 FD 的条件会长胡萝卜和洋葱）。
"""
from __future__ import print_function

import io
import json
import os
import re

import fdtest

RULES = os.path.join(fdtest.BP, "netease_feature_rules")
MODIFIERS = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "generated", "resources", "data", "farmersdelight",
                         "forge", "biome_modifier")

# JE 1.20.1 主世界（minecraft:is_overworld）53 个群系的基础温度
JE_TEMPERATURE = {
    "badlands": 2.0, "bamboo_jungle": 0.95, "beach": 0.8, "birch_forest": 0.6, "cherry_grove": 0.5, "cold_ocean": 0.5,
    "dark_forest": 0.7, "deep_cold_ocean": 0.5, "deep_dark": 0.8, "deep_frozen_ocean": 0.5, "deep_lukewarm_ocean": 0.5,
    "deep_ocean": 0.5, "desert": 2.0, "dripstone_caves": 0.8, "eroded_badlands": 2.0, "flower_forest": 0.7, "forest": 0.7,
    "frozen_ocean": 0.0, "frozen_peaks": -0.7, "frozen_river": 0.0, "grove": -0.2, "ice_spikes": 0.0, "jagged_peaks": -0.7,
    "jungle": 0.95, "lukewarm_ocean": 0.5, "lush_caves": 0.5, "mangrove_swamp": 0.8, "meadow": 0.5, "mushroom_fields": 0.9,
    "ocean": 0.5, "old_growth_birch_forest": 0.6, "old_growth_pine_taiga": 0.3, "old_growth_spruce_taiga": 0.25, "plains": 0.8,
    "river": 0.5, "savanna": 2.0, "savanna_plateau": 2.0, "snowy_beach": 0.05, "snowy_plains": 0.0, "snowy_slopes": -0.3,
    "snowy_taiga": -0.5, "sparse_jungle": 0.95, "stony_peaks": 1.0, "stony_shore": 0.2, "sunflower_plains": 0.8, "swamp": 0.8,
    "taiga": 0.25, "warm_ocean": 0.5, "windswept_forest": 0.2, "windswept_gravelly_hills": 0.2, "windswept_hills": 0.2,
    "windswept_savanna": 2.0, "wooded_badlands": 2.0,
}

# FD 的条件用到的群系标签，展开到群系（原版 1.20.1 + Forge 47）
JE_TAGS = {
    "minecraft:is_overworld": frozenset(JE_TEMPERATURE),
    "minecraft:is_beach": frozenset(["beach", "snowy_beach"]),
    "forge:is_mushroom": frozenset(["mushroom_fields"]),
    "forge:is_underground": frozenset(["deep_dark", "dripstone_caves", "lush_caves"]),
    "forge:is_wet/overworld": frozenset(["bamboo_jungle", "beach", "jungle", "lush_caves", "mangrove_swamp", "sparse_jungle", "swamp"]),
    "forge:is_wet": frozenset(["bamboo_jungle", "beach", "jungle", "lush_caves", "mangrove_swamp", "sparse_jungle", "swamp"]),
    "forge:is_hot/overworld": frozenset(["bamboo_jungle", "desert", "eroded_badlands", "jungle", "mangrove_swamp", "savanna",
                                         "savanna_plateau", "sparse_jungle", "stony_peaks", "warm_ocean", "windswept_savanna"]),
}

# FD 1.3.4 的 forge/biome_modifier/<作物>.json：(allowed_biomes, denied_biomes, min_temperature, max_temperature)
JE_MODIFIERS = {
    "wild_cabbages": ("#minecraft:is_beach", None, None, None),
    "wild_beetroots": ("#minecraft:is_beach", None, None, None),
    "wild_carrots": ("#minecraft:is_overworld", ["minecraft:lush_caves", "minecraft:mushroom_fields"], 0.4, 0.9),
    "wild_onions": ("#minecraft:is_overworld", ["minecraft:lush_caves", "minecraft:mushroom_fields"], 0.4, 0.9),
    "wild_potatoes": ("#minecraft:is_overworld", "#forge:is_underground", 0.1, 0.3),
    "wild_tomatoes": ("#forge:is_hot/overworld", "#forge:is_wet", None, None),
    "wild_rice": ("#forge:is_wet/overworld", "#forge:is_underground", None, None),
    "brown_mushroom_colony": ("#forge:is_mushroom", None, None, None),
    "red_mushroom_colony": ("#forge:is_mushroom", None, None, None),
}

# JE 1.20.1 的群系 -> 1.18 以后世界里实际生成的那个基岩群系、它在本机 3.10 原版行为包里的标签
BE_BIOMES = {
    "badlands": ("mesa", "animal mesa monster overworld spawns_mesa_mobs spawns_warm_variant_farm_animals"),
    "bamboo_jungle": ("bamboo_jungle", "animal bamboo jungle monster overworld spawns_jungle_mobs spawns_warm_variant_farm_animals"),
    "beach": ("beach", "beach monster overworld warm"),
    "birch_forest": ("birch_forest", "animal bee_habitat birch forest monster overworld"),
    "cherry_grove": ("cherry_grove", "bee_habitat cherry_grove monster mountains overworld"),
    "cold_ocean": ("cold_ocean", "cold monster ocean overworld spawns_cold_variant_farm_animals"),
    "dark_forest": ("roofed_forest", "animal forest monster no_legacy_worldgen overworld roofed"),
    "deep_cold_ocean": ("deep_cold_ocean", "cold deep monster ocean overworld spawns_cold_variant_farm_animals"),
    "deep_dark": ("deep_dark", "caves deep_dark overworld spawns_cold_variant_farm_animals spawns_cold_variant_frogs"),
    "deep_frozen_ocean": ("deep_frozen_ocean", "deep frozen monster ocean overworld spawns_cold_variant_farm_animals "
                                               "spawns_cold_variant_frogs spawns_polar_bears_on_alternate_blocks"),
    "deep_lukewarm_ocean": ("deep_lukewarm_ocean", "deep lukewarm monster ocean overworld spawns_warm_variant_farm_animals"),
    "deep_ocean": ("deep_ocean", "deep monster ocean overworld spawns_warm_variant_farm_animals"),
    "desert": ("desert", "desert monster overworld spawns_gold_rabbits spawns_warm_variant_farm_animals spawns_warm_variant_frogs"),
    "dripstone_caves": ("dripstone_caves", "caves dripstone_caves monster overworld"),
    "eroded_badlands": ("mesa_bryce", "animal mesa monster mutated overworld spawns_mesa_mobs spawns_warm_variant_farm_animals"),
    "flower_forest": ("flower_forest", "animal bee_habitat flower_forest monster mutated overworld"),
    "forest": ("forest", "animal bee_habitat forest monster overworld"),
    "frozen_ocean": ("frozen_ocean", "frozen monster ocean overworld spawns_cold_variant_farm_animals spawns_cold_variant_frogs "
                                     "spawns_polar_bears_on_alternate_blocks spawns_snow_foxes spawns_white_rabbits"),
    "frozen_peaks": ("frozen_peaks", "frozen frozen_peaks monster mountains overworld spawns_cold_variant_farm_animals "
                                     "spawns_cold_variant_frogs spawns_snow_foxes spawns_white_rabbits"),
    "frozen_river": ("frozen_river", "frozen overworld river spawns_cold_variant_farm_animals spawns_cold_variant_frogs "
                                     "spawns_river_mobs spawns_snow_foxes spawns_white_rabbits"),
    "grove": ("grove", "cold grove monster mountains overworld spawns_cold_variant_farm_animals spawns_cold_variant_frogs "
                       "spawns_snow_foxes spawns_white_rabbits"),
    "ice_spikes": ("ice_plains_spikes", "frozen ice_plains monster mutated overworld spawns_cold_variant_farm_animals "
                                        "spawns_cold_variant_frogs spawns_white_rabbits"),
    "jagged_peaks": ("jagged_peaks", "frozen jagged_peaks monster mountains overworld spawns_cold_variant_farm_animals "
                                     "spawns_cold_variant_frogs spawns_snow_foxes spawns_white_rabbits"),
    "jungle": ("jungle", "animal has_structure_trail_ruins jungle monster overworld rare spawns_jungle_mobs "
                         "spawns_warm_variant_farm_animals"),
    "lukewarm_ocean": ("lukewarm_ocean", "lukewarm monster ocean overworld spawns_warm_variant_farm_animals"),
    "lush_caves": ("lush_caves", "caves lush_caves monster overworld spawns_tropical_fish_at_any_height"),
    "mangrove_swamp": ("mangrove_swamp", "mangrove_swamp monster overworld spawns_slimes_on_surface spawns_warm_variant_farm_animals "
                                         "spawns_warm_variant_frogs"),
    "meadow": ("meadow", "bee_habitat meadow monster mountains overworld"),
    "mushroom_fields": ("mushroom_island", "mooshroom_island overworld spawns_without_patrols"),
    "ocean": ("ocean", "monster ocean overworld"),
    "old_growth_birch_forest": ("birch_forest_mutated", "animal bee_habitat birch forest has_structure_trail_ruins monster mutated "
                                                        "overworld_generation"),
    "old_growth_pine_taiga": ("mega_taiga", "animal forest has_structure_trail_ruins mega monster overworld rare "
                                            "spawns_cold_variant_farm_animals taiga"),
    "old_growth_spruce_taiga": ("redwood_taiga_mutated", "animal forest has_structure_trail_ruins mega monster mutated overworld "
                                                         "spawns_cold_variant_farm_animals taiga"),
    "plains": ("plains", "animal bee_habitat monster overworld plains"),
    "river": ("river", "overworld river spawns_more_frequent_drowned spawns_reduced_water_ambient_mobs spawns_river_mobs"),
    "savanna": ("savanna", "animal monster overworld savanna spawns_savanna_mobs spawns_warm_variant_farm_animals"),
    "savanna_plateau": ("savanna_plateau", "animal monster overworld plateau savanna spawns_savanna_mobs spawns_warm_variant_farm_animals"),
    "snowy_beach": ("cold_beach", "beach cold monster overworld spawns_cold_variant_farm_animals spawns_cold_variant_frogs "
                                  "spawns_snow_foxes spawns_white_rabbits"),
    "snowy_plains": ("ice_plains", "frozen ice ice_plains overworld spawns_cold_variant_farm_animals spawns_cold_variant_frogs "
                                   "spawns_snow_foxes spawns_white_rabbits"),
    "snowy_slopes": ("snowy_slopes", "frozen monster mountains overworld snowy_slopes spawns_cold_variant_farm_animals "
                                     "spawns_cold_variant_frogs spawns_snow_foxes spawns_white_rabbits"),
    "snowy_taiga": ("cold_taiga", "animal cold forest has_structure_trail_ruins monster overworld spawns_cold_variant_farm_animals taiga"),
    "sparse_jungle": ("jungle_edge", "animal edge jungle monster overworld spawns_jungle_mobs spawns_warm_variant_farm_animals"),
    "stony_peaks": ("stony_peaks", "monster mountains overworld spawns_cold_variant_farm_animals"),
    "stony_shore": ("stone_beach", "beach monster overworld stone"),
    "sunflower_plains": ("sunflower_plains", "animal bee_habitat monster mutated overworld plains"),
    "swamp": ("swampland", "animal monster overworld spawns_slimes_on_surface swamp"),
    "taiga": ("taiga", "animal forest has_structure_trail_ruins monster overworld spawns_cold_variant_farm_animals taiga"),
    "warm_ocean": ("warm_ocean", "monster ocean overworld spawns_warm_variant_farm_animals spawns_warm_variant_frogs warm"),
    "windswept_forest": ("extreme_hills_plus_trees", "animal extreme_hills forest monster mountain overworld "
                                                     "spawns_cold_variant_farm_animals"),
    "windswept_gravelly_hills": ("extreme_hills_mutated", "animal extreme_hills monster mutated overworld spawns_cold_variant_farm_animals"),
    "windswept_hills": ("extreme_hills", "animal extreme_hills monster overworld spawns_cold_variant_farm_animals"),
    "windswept_savanna": ("savanna_mutated", "animal monster mutated overworld savanna spawns_savanna_mobs spawns_warm_variant_farm_animals"),
    "wooded_badlands": ("mesa_plateau_stone", "animal mesa monster overworld plateau rare spawns_mesa_mobs spawns_warm_variant_farm_animals stone"),
}
# 基岩独有、JE 1.20.1 没有的群系里会生成的（苍白之园；旧版的 *_hills / *_mutated 新世界不生成，不核）
BE_ONLY = {"pale_garden": "monster overworld pale_garden"}


def _loose(path):
    """基岩的 JSON 允许注释：去掉 // 和 /* */ 再解析。"""
    with io.open(path, encoding="utf-8-sig") as handle:
        text = handle.read()
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"(?m)^\s*//.*$", "", text)
    return json.loads(text)


def _rules():
    """{作物: biome_filter}：规则文件名 <标签>_after_surface_<作物>_feature_rules.json。"""
    found = {}
    for name in sorted(os.listdir(RULES)):
        body = _loose(os.path.join(RULES, name))["minecraft:feature_rules"]
        crop = [one for one in JE_MODIFIERS if name.endswith("_%s_feature_rules.json" % one)]
        assert len(crop) == 1, name
        found[crop[0]] = body["conditions"]["minecraft:biome_filter"]
    assert sorted(found) == sorted(JE_MODIFIERS), sorted(found)
    return found


def _passes(node, tags):
    """基岩过滤器的求值：列表 = 全部满足，any_of / all_of / none_of，has_biome_tag 的 operator 缺省是 ==。"""
    if isinstance(node, list):
        return all(_passes(one, tags) for one in node)
    if "any_of" in node:
        return any(_passes(one, tags) for one in node["any_of"])
    if "all_of" in node:
        return all(_passes(one, tags) for one in node["all_of"])
    if "none_of" in node:
        return not any(_passes(one, tags) for one in node["none_of"])
    assert node["test"] == "has_biome_tag", node
    operator = node.get("operator", "==")
    assert operator in ("==", "not", "!="), node
    return (node["value"] in tags) == (operator == "==")


def _holders(spec):
    if spec is None:
        return frozenset()
    if isinstance(spec, list):
        return frozenset(one.split(":")[1] for one in spec)
    assert spec.startswith("#"), spec
    return JE_TAGS[spec[1:]]


def _jeGrows(crop, biome):
    allowed, denied, low, high = JE_MODIFIERS[crop]
    temperature = JE_TEMPERATURE[biome]
    return (biome in _holders(allowed) and biome not in _holders(denied) and biome in JE_TAGS["minecraft:is_overworld"]
            and (low is None or temperature >= low) and (high is None or temperature <= high))


def _expected(crop, biome):
    """推出来的"这个群系该长这种吗"：JE 的条件，去掉落不到地表的地下群系（文件头）。"""
    return _jeGrows(crop, biome) and biome not in JE_TAGS["forge:is_underground"]


def testTheJeConditionsAreFarmersDelightsBiomeModifiers():
    if not os.path.isdir(MODIFIERS):
        print("跳过：没有 JE 的数据（.refs/FarmersDelight）")
        return
    for crop, (allowed, denied, low, high) in sorted(JE_MODIFIERS.items()):
        with io.open(os.path.join(MODIFIERS, crop + ".json"), encoding="utf-8") as handle:
            data = json.load(handle)
        assert (data["allowed_biomes"], data.get("denied_biomes"), data.get("min_temperature"), data.get("max_temperature")) \
            == (allowed, denied, low, high), (crop, data)
        assert data["step"] == "vegetal_decoration", data


def testTheBedrockBiomeTagsAreTheLocalVanillaPacks():
    rp = fdtest.vanilla()
    if rp is None:
        print("跳过：找不到本机原版行为包")
        return
    folder = os.path.join(os.path.dirname(rp), "..", "behavior_packs", "vanilla", "biomes")
    local = {}
    for name in os.listdir(folder):
        body = _loose(os.path.join(folder, name))["minecraft:biome"]
        components = body["components"]
        tags = set(components.get("minecraft:tags", {}).get("tags", []))
        tags.update(key for key in components if not key.startswith("minecraft:"))       # 旧写法：不带前缀的空组件就是标签
        local[body["description"]["identifier"].split(":")[-1]] = tags
    for jeName, (beName, tags) in sorted(list(BE_BIOMES.items()) + [(name, (name, tags)) for name, tags in BE_ONLY.items()]):
        assert local[beName] == set(tags.split()), (jeName, beName, sorted(local[beName]))


def testEachBedrockBiomeGrowsWhatItsJeBiomeGrows():
    rules = _rules()
    wrong = []
    for jeName in sorted(JE_TEMPERATURE):
        beName, tags = BE_BIOMES[jeName]
        for crop in sorted(JE_MODIFIERS):
            want, got = _expected(crop, jeName), _passes(rules[crop], set(tags.split()))
            if want != got:
                wrong.append((jeName, beName, crop, "JE 长" if want else "JE 不长"))
    assert not wrong, wrong


def testTheOceansGrowCarrotsAndOnionsAndTheWarmOneTomatoes():
    # W-003 / W-004 / W-006 那几格：海洋群系（frozen_ocean 太冷）长胡萝卜、洋葱，暖水海洋另长番茄灌木
    rules = _rules()
    for jeName in ("ocean", "deep_ocean", "cold_ocean", "deep_cold_ocean", "lukewarm_ocean", "deep_lukewarm_ocean",
                   "warm_ocean", "deep_frozen_ocean"):
        tags = set(BE_BIOMES[jeName][1].split())
        assert _passes(rules["wild_carrots"], tags) and _passes(rules["wild_onions"], tags), jeName
        assert _passes(rules["wild_tomatoes"], tags) == (jeName == "warm_ocean"), jeName
    frozen = set(BE_BIOMES["frozen_ocean"][1].split())
    assert not _passes(rules["wild_carrots"], frozen) and not _passes(rules["wild_onions"], frozen)


def testUndergroundBiomesAreOnlyNominalInJe():
    # JE 的胡萝卜 / 洋葱条件名义上含 deep_dark、dripstone_caves，落点在地表、长不出来；规则里也不写
    assert _jeGrows("wild_carrots", "deep_dark") and _jeGrows("wild_onions", "dripstone_caves")
    rules = _rules()
    for jeName in ("deep_dark", "dripstone_caves", "lush_caves"):
        tags = set(BE_BIOMES[jeName][1].split())
        assert not any(_passes(rules[crop], tags) for crop in JE_MODIFIERS), jeName


def testBedrockOnlyBiomesGrowNothing():
    rules = _rules()
    for name, tags in sorted(BE_ONLY.items()):
        assert not any(_passes(rules[crop], set(tags.split())) for crop in JE_MODIFIERS), name


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
