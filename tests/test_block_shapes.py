# -*- coding: utf-8 -*-
# runner: both
"""方块的形状（准星选取框 = netease:aabb 的 clip / minecraft:selection_box，碰撞箱 = collision / minecraft:collision_box）对照 JE。

JE 的 getShape 是准星的选取框；有碰撞的方块碰撞箱缺省就是它（BlockBehaviour.getCollisionShape），noCollission 的作物、野生作物、菌落
只有选取框。下面的表是 FD 1.3.4 各方块类里写的形状（像素，(x0, y0, z0, x1, y1, z1)，行号在注释里），沃土耕地上的原版作物、耕地、
单个蘑菇照原版 1.20.1 的类；旁边有 JE 的源码（.refs/FarmersDelight）时把 FD 的那部分从源码再推一遍对账。
这边一个方块只写一个盒子（或者固定的几个）时的取法，在测试里写明：
- 几个 JE 年龄合成一级的（洋葱、番茄苗的第 2 级、沃土上的胡萝卜 / 土豆，Shared/Rules/CropGrowth 的 starts）：取这几个年龄的外接盒（最高的那个）；
- 盛宴：JE 是托盘加菜几个盒子拼的、跟着朝向转（RotatedFeastBlock / ShapeUtils.buildPlatedFoodShapes），这边取托盘和菜的外接盒：
  托盘 1..15 见方、菜都在它里面，所以哪个朝向外接盒都一样（testThePlatedFeastsOuterBoxDoesNotTurn），南瓜盅、闪亮沙拉 JE 本来就不随朝向；
  闪亮沙拉的两个盒子照写两个；
- 饭卷拼盘 JE 按朝向是 14 × 12 或 12 × 14（空盘也一样）：网易的 netease:aabb 跟着 direction 转（2026-12-09 实机：绳栅栏门 JSON 写的盒子
  aux 0 / 2 读回来原样、aux 1 / 3 转了 90°），JSON 写 direction 0 的那个、引擎去转（MEDLEY_OF_DIRECTION）；
- 派：JE 吃一块少四分之一（PieBlock.SHAPES，跟着朝向转），这边吃了几口记在方块实体里，不是方块态，盒子只能写一个：取没吃过的整个派
  （netease:aabb 的 enable 官方文档只支持 query.is_connect，读不到方块实体），见 docs/ARCHITECTURE.md「和 JE 的出入」；
- 厨锅：JE 托盘状态的碰撞箱另多一块伸到方块下面的板（SHAPE_WITH_TRAY），这边的托盘不是方块态，碰撞照没有托盘的写；
- 菌落 growth 0–1（这边多出来的"单个蘑菇"那一档，JE 没有）：照原版蘑菇 MushroomBlock.SHAPE。
官方文档：有碰撞箱的方块，clip 要小于等于 collision，否则弹射物命中时会异常（这里的都相等）。
"""
from __future__ import print_function

import os
import re

import blockkit
import fdtest

CropGrowth = fdtest.load("Shared.Rules.CropGrowth")
ColonyRules = fdtest.load("Shared.Rules.ColonyRules")
Placement = fdtest.load("Shared.Rules.Placement")


def _rows(*heights):
    return [(0.0, 0.0, 0.0, 16.0, float(height), 16.0) for height in heights]


def _box(*values):
    return tuple(float(value) for value in values)


CROSS = _box(2, 0, 2, 14, 13, 14)
RICE = [_box(3, 0, 3, 13, 8, 13), _box(3, 0, 3, 13, 10, 13), _box(2, 0, 2, 14, 12, 14), _box(1, 0, 1, 15, 16, 15)]
COLONY = [_box(4, 0, 4, 12, 8, 12), _box(3, 0, 3, 13, 10, 13), _box(2, 0, 2, 14, 12, 14), _box(1, 0, 1, 15, 14, 15)]
# JE 注册名 -> 每个年龄的形状（getShape；年龄超出列表的用最后一个）
JE_AGE_SHAPES = dict([
    ("cabbages", _rows(2, 3, 5, 7, 8, 9, 9, 10)),          # CabbageBlock.java:16-25
    ("onions", _rows(2, 3, 4, 5, 6, 7, 8, 9)),             # OnionBlock.java:16-25
    ("budding_tomatoes", _rows(2, 6, 10, 14, 14)),         # BuddingBushBlock.java:33-38（第 5 个是旧存档的年龄 4）
    ("tomatoes", [_box(2, 0, 2, 14, 16, 14)]),             # TomatoBlock.java:40，不分年龄
    ("tomatoes_on_rope", [_box(2, 0, 2, 14, 16, 14)]),     # HangingTomatoBlock 继承 TomatoBlock
    ("rice", RICE),                                        # RiceBlock.java:40-44（SUPPORTING 只换模型）
    ("rice_panicles", RICE),                               # RicePaniclesBlock.java:22-27
    ("brown_mushroom_colony", COLONY), ("red_mushroom_colony", COLONY),     # MushroomColonyBlock.java:44-49
    ("sandy_shrub", [CROSS])]                              # SandyShrubBlock.java:21
    + [(name, [CROSS]) for name in blockkit.WILD_CROPS])   # WildCropBlock.java:23（不随方块的随机偏移挪）
# 原版 1.20.1 的类（反编译源码）
VANILLA_AGE_SHAPES = {
    "WHEAT": _rows(2, 4, 6, 8, 10, 12, 14, 16),            # CropBlock.java:27
    "CARROTS": _rows(2, 3, 4, 5, 6, 7, 8, 9),              # CarrotBlock.java:13
    "POTATOES": _rows(2, 3, 4, 5, 6, 7, 8, 9),             # PotatoBlock.java:13
    "BEETROOTS": _rows(2, 4, 6, 8),                        # BeetrootBlock.java:21
    "TORCHFLOWER_CROP": [_box(5, 0, 5, 11, 6, 11), _box(5, 0, 5, 11, 10, 11)],   # TorchflowerCropBlock.java:22
    "TORCHFLOWER": [_box(5, 0, 5, 11, 10, 11)],            # FlowerBlock.java:14（JE 另有随机 XZ 偏移，这边没有）
    "BROWN_MUSHROOM": [_box(5, 0, 5, 11, 6, 11)],          # MushroomBlock.java:22
    "PUMPKIN_STEM": [_box(7, 0, 7, 9, 2 * age + 2, 9) for age in range(8)],   # StemBlock.java:26 SHAPE_BY_AGE
    "MELON_STEM": [_box(7, 0, 7, 9, 2 * age + 2, 9) for age in range(8)],
}
# 结了瓜的茎：AttachedStemBlock.java:29 AABBS（按朝向，瓜在哪边就伸到哪边）；这边一个朝向一个方块
ATTACHED_STEM = {"south": _box(6, 0, 6, 10, 10, 16), "west": _box(0, 0, 6, 10, 10, 10), "north": _box(6, 0, 0, 10, 10, 10),
                 "east": _box(6, 0, 6, 16, 10, 10)}
FARMLAND = _box(0, 0, 0, 16, 15, 16)                       # FarmBlock.java:32（getShape 也是碰撞）
# 有碰撞的几个：JE 的形状（碰撞箱同它）
JE_SOLID_SHAPES = {"safety_net": _box(0, 7, 0, 16, 9, 16),     # SafetyNetBlock.java:30
                   "cooking_pot": _box(2, 0, 2, 14, 10, 14),   # CookingPotBlock.java:60
                   "pie": _box(2, 0, 2, 14, 4, 14)}            # PieBlock.java:51（没吃过的整个派，SHAPES[0]）
TRAY = _box(1, 0, 1, 15, 2, 15)                                # BlockShapes.TRAY_OUTER_SHAPE（TRAY_SHAPE 挖掉的中间一层在它里面）
# 盛宴：从 1 份到满份的菜（朝北的写法），BlockShapes.java:17-36；南瓜盅是 FeastBlock.SHAPES 的 1~4 份（:47-53，不转、没有托盘）
JE_DISHES = {"roast_chicken_block": [_box(4, 1, 10, 12, 8, 12), _box(4, 1, 8, 12, 8, 12), _box(4, 1, 6, 12, 8, 12), _box(4, 1, 4, 12, 8, 12)],
             "honey_glazed_ham_block": [_box(4, 1, 3, 12, 3, 11), _box(4, 1, 6, 12, 9, 10), _box(4, 2, 4, 12, 10, 10),
                                        _box(4, 2, 2, 12, 10, 10)],
             "shepherds_pie_block": [_box(2, 1, 8, 8, 8, 14), _box(2, 1, 8, 14, 8, 14), _box(2, 1, 2, 14, 8, 14), _box(2, 1, 2, 14, 8, 14)],
             "stuffed_pumpkin_block": [_box(2, 0, 2, 14, 2, 14), _box(2, 0, 2, 14, 4, 14), _box(2, 0, 2, 14, 6, 14),
                                       _box(2, 0, 2, 14, 8, 14)]}
GLEAMING_SALAD = [_box(3, 0, 3, 13, 2, 13), _box(2, 2, 2, 14, 6, 14)]   # GleamingSaladBlock.java:19-22（不随份数、朝向）
# 饭卷拼盘：朝东西时 SHAPE_NORTH_SOUTH、朝南北时 SHAPE_EAST_WEST（RiceRollMedleyBlock.java:24-31、67-71；getShape 不看份数，空盘一样），各取外接盒
MEDLEY = [_box(2, 0, 1, 14, 3, 15), _box(1, 0, 2, 15, 3, 14)]


def _medleyOfDirection(direction):
    """这边的 direction 状态 -> JE 那个朝向的饭卷拼盘外接盒。direction 是方块正面朝哪（Placement.FACING_VECTORS：0 南 1 西 2 北 3 东，
    放置的玩家面朝的反方向，Placement.directionOfFacing），JE 的 FACING 也是玩家面朝的反方向（FeastBlock.getStateForPlacement），
    同一个方向；JE 沿 X 轴的用 SHAPE_NORTH_SOUTH，沿 Z 轴的用 SHAPE_EAST_WEST。"""
    return MEDLEY[0] if Placement.FACING_VECTORS[direction][0] else MEDLEY[1]


MEDLEY_OF_DIRECTION = dict((direction, _medleyOfDirection(direction)) for direction in range(4))


def _outer(boxes):
    return (min(box[0] for box in boxes), min(box[1] for box in boxes), min(box[2] for box in boxes),
            max(box[3] for box in boxes), max(box[4] for box in boxes), max(box[5] for box in boxes))


def _turns(box):
    """一个朝北写的盒子绕方块中心转 0 / 90 / 180 / 270 度（ShapeUtils.rotateY）。"""
    x0, y0, z0, x1, y1, z1 = box
    return [box, (16 - z1, y0, x0, 16 - z0, y1, x1), (16 - x1, y0, 16 - z1, 16 - x0, y1, 16 - z0), (z0, y0, 16 - x1, z1, y1, 16 - x0)]


def _ageShape(javaName, age):
    shapes = VANILLA_AGE_SHAPES.get(javaName) or JE_AGE_SHAPES[javaName]
    return shapes[min(age, len(shapes) - 1)]


def _cropShape(prefix, stage):
    """这一级方块覆盖的 JE 年龄（CropGrowth.ageRange）的形状的外接盒。番茄苗那一族的年龄轴是 苗 0~3 接 地上的番茄藤 0~3。"""
    javaName = {"arris:cabbages_stage": "cabbages", "arris:onions_stage": "onions", "arris:tomatoes_vine_stage": "tomatoes_on_rope",
                "arris:rice_stage": "rice", "arris:rice_upper_crop_stage": "rice_panicles", "arris:rich_soil_wheat": "WHEAT",
                "arris:rich_soil_carrots": "CARROTS", "arris:rich_soil_potatoes": "POTATOES", "arris:rich_soil_beetroot": "BEETROOTS",
                "arris:rich_soil_torchflower": "TORCHFLOWER_CROP", "arris:rich_soil_pumpkin_stem": "PUMPKIN_STEM",
                "arris:rich_soil_melon_stem": "MELON_STEM"}.get(prefix)
    low, high = CropGrowth.ageRange(prefix, stage)
    boxes = []
    for age in range(low, high + 1):
        if prefix == "arris:budding_tomatoes_stage":
            boxes.append(_ageShape("budding_tomatoes", age) if age < 4 else _ageShape("tomatoes", age - 4))
        elif prefix == "arris:rich_soil_torchflower" and age >= 2:
            boxes.append(_ageShape("TORCHFLOWER", 0))                  # 2 龄就是开花的火把花
        else:
            boxes.append(_ageShape(javaName, age))
    return _outer(boxes)


def _feasts():
    """{方块: 形状}：每级盛宴（stage0 = 满份，往后少一份，leftover = 空盘）。"""
    found = {}
    for feast in blockkit.FEASTS:
        for identifier in blockkit.oursOf(feast):
            if feast == "gleaming_salad_block":
                found[identifier] = GLEAMING_SALAD
            elif feast == "rice_roll_medley_block":
                found[identifier] = MEDLEY_OF_DIRECTION[0]                  # 引擎按 direction 转（见文件头）
            elif identifier.endswith("_leftover"):
                found[identifier] = TRAY
            else:
                dishes = JE_DISHES[feast]
                dish = dishes[len(dishes) - 1 - int(identifier[-1])]
                found[identifier] = dish if feast == "stuffed_pumpkin_block" else _outer([TRAY] + _turns(dish))
    return found


def expected():
    """{方块: (选取框, 碰撞箱)}，碰撞箱 None = 没有；菌落是 {growth: 选取框}（没有碰撞）。"""
    found = {}
    for prefix in CropGrowth.FAMILIES:
        for stage in range(CropGrowth.lastStage(prefix) + 1):
            found[CropGrowth.stageName(prefix, stage)] = (_cropShape(prefix, stage), None)
    found["arris:rice_supporting"] = (_ageShape("rice", 3), None)
    for fruit in ("pumpkin", "melon"):
        for facing, box in ATTACHED_STEM.items():
            found["arris:rich_soil_attached_%s_stem_%s" % (fruit, facing)] = (box, None)
    for name in ("sandy_shrub",) + blockkit.WILD_CROPS:
        found["arris:" + name] = (CROSS, None)
    for colony in ("brown_mushroom_colony", "red_mushroom_colony"):
        found["arris:" + colony] = dict((growth, VANILLA_AGE_SHAPES["BROWN_MUSHROOM"][0] if growth in ColonyRules.SPROUT_GROWTH
                                         else COLONY[ColonyRules.ageOfGrowth(growth)]) for growth in range(8))
    for identifier in blockkit.oursOf("rich_soil_farmland"):
        found[identifier] = (FARMLAND, FARMLAND)
    found["arris:safety_net"] = (JE_SOLID_SHAPES["safety_net"],) * 2
    found["arris:cooking_pot"] = (JE_SOLID_SHAPES["cooking_pot"],) * 2
    for pie in blockkit.PIES:
        found["arris:" + pie] = (JE_SOLID_SHAPES["pie"],) * 2
    for identifier, shape in _feasts().items():
        found[identifier] = (shape, shape)
    return found


def _pixels(box):
    return tuple(round(value * 16, 4) for value in box["min"] + box["max"])


def _aabb(value):
    if isinstance(value, list):
        assert all("enable" not in box for box in value)
        return [_pixels(box) for box in value]
    found = _pixels(value)
    return None if found == (0.0,) * 6 else found


def ours(identifier):
    """这边写的：(选取框, 碰撞箱)，菌落是 {growth: 选取框}。"""
    block = blockkit.blocks()[identifier]
    components = block["components"]
    if "netease:aabb" in components:
        aabb = components["netease:aabb"]
        return _aabb(aabb["clip"]), _aabb(aabb["collision"])
    assert components["minecraft:collision_box"] is False, identifier
    found = {}
    for permutation in block["permutations"]:
        growth = int(permutation["condition"].rsplit("==", 1)[1])
        box = permutation["components"]["minecraft:selection_box"]
        low = [box["origin"][0] + 8, box["origin"][1], box["origin"][2] + 8]
        found[growth] = tuple(float(value) for value in low + [low[axis] + box["size"][axis] for axis in range(3)])
    return found


def testShapesFollowJava():
    wrong = []
    for identifier, shape in sorted(expected().items()):
        found = ours(identifier)
        if found != shape:
            wrong.append("%s：写的 %r\n    JE 的 %r" % (str(identifier), found, shape))
    assert not wrong, "形状和 JE 对不上：\n" + "\n".join(wrong)


def testTheClipNeverReachesOutsideTheCollision():
    # 官方文档：有碰撞箱的方块，clip 的范围要小于等于 collision，否则弹射物命中时会异常
    for identifier, shape in sorted(expected().items()):
        if isinstance(shape, tuple) and shape[1] is not None:
            clip = _outer(shape[0]) if isinstance(shape[0], list) else shape[0]
            collision = _outer(shape[1]) if isinstance(shape[1], list) else shape[1]
            assert all(clip[axis] >= collision[axis] and clip[axis + 3] <= collision[axis + 3] for axis in range(3)), identifier


def testThePlatedFeastsOuterBoxDoesNotTurn():
    # 烤鸡、火腿、牧羊人派 JE 的菜跟着朝向转，但托盘 1..15 见方、菜都在托盘的 X / Z 范围里：每个朝向的外接盒一样，写一个不用转
    for feast in ("roast_chicken_block", "honey_glazed_ham_block", "shepherds_pie_block"):
        for dish in JE_DISHES[feast]:
            outers = set(_outer([TRAY, turned]) for turned in _turns(dish))
            assert len(outers) == 1, (feast, dish, outers)


def testTheMedleyTurnsWithItsDirection():
    # direction 0 / 2 正面朝南 / 北（JE FACING 沿 Z 轴，SHAPE_EAST_WEST），1 / 3 朝西 / 东（沿 X 轴，SHAPE_NORTH_SOUTH）
    assert MEDLEY_OF_DIRECTION == {0: MEDLEY[1], 1: MEDLEY[0], 2: MEDLEY[1], 3: MEDLEY[0]}
    assert [Placement.directionOfFacing(facing) for facing in range(4)] == [2, 3, 0, 1], "玩家面朝北（2）放下的方块正面朝南（0）"
    # 两个外接盒绕中心转半圈都不变：引擎的 aux 2 是原样还是转半圈、aux 1 是转 90° 还是 270°（实机量的门也是这种盒子，分不出来）都一样
    assert all(_turns(box)[2] == box for box in MEDLEY) and _turns(MEDLEY[1])[1] == _turns(MEDLEY[1])[3] == MEDLEY[0]


# ---- 从 JE 的源码再推一遍 ----

_BOX = re.compile(r"box\(\s*" + r"\s*,\s*".join([r"(-?[\d.]+)D?"] * 6) + r"\s*\)")


def _boxes(text):
    return [tuple(float(value) for value in match.groups()) for match in _BOX.finditer(text)]


def _constant(className, name):
    text = blockkit.readJava(*(["block", className + ".java"] if className != "BlockShapes" else ["BlockShapes.java"]))
    return re.search(r"\b%s\s*=\s*(.*?);" % name, text, re.S).group(1)


def _elements(className, name):
    """`name = new VoxelShape[]{ … }` 的每个元素的外接盒（元素可以是 Shapes.join / or 拼起来的几个盒子）。"""
    text = _constant(className, name)
    body, parts, depth, current = text[text.index("{") + 1:text.rindex("}")], [], 0, ""
    for char in body:
        depth += {"(": 1, ")": -1}.get(char, 0)
        if char == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += char
    return [_outer(_boxes(part)) for part in parts + [current] if _boxes(part)]


def testTheTableIsJavasOwn():
    if not os.path.isdir(blockkit.JE_SOURCE):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    derived = dict([("cabbages", _elements("CabbageBlock", "SHAPE_BY_AGE")), ("onions", _elements("OnionBlock", "SHAPE_BY_AGE")),
                    ("budding_tomatoes", _elements("BuddingBushBlock", "SHAPE_BY_AGE")),
                    ("tomatoes", _boxes(_constant("TomatoBlock", "SHAPE"))), ("tomatoes_on_rope", _boxes(_constant("TomatoBlock", "SHAPE"))),
                    ("rice", _elements("RiceBlock", "SHAPE_BY_AGE")), ("rice_panicles", _elements("RicePaniclesBlock", "SHAPE_BY_AGE")),
                    ("brown_mushroom_colony", _elements("MushroomColonyBlock", "SHAPE_BY_AGE")),
                    ("red_mushroom_colony", _elements("MushroomColonyBlock", "SHAPE_BY_AGE")),
                    ("sandy_shrub", _boxes(_constant("SandyShrubBlock", "SHAPE")))]
                   + [(name, _boxes(_constant("WildCropBlock", "SHAPE"))) for name in blockkit.WILD_CROPS])
    assert derived == JE_AGE_SHAPES, sorted(name for name in derived if derived[name] != JE_AGE_SHAPES.get(name))
    assert "getShape" not in blockkit.readJava("block", "HangingTomatoBlock.java"), "挂绳番茄自己没改形状，用 TomatoBlock 的"
    assert _boxes(_constant("SafetyNetBlock", "SHAPE")) == [JE_SOLID_SHAPES["safety_net"]]
    assert _boxes(_constant("CookingPotBlock", "SHAPE")) == [JE_SOLID_SHAPES["cooking_pot"]]
    assert _elements("PieBlock", "SHAPES")[0] == JE_SOLID_SHAPES["pie"]
    assert _boxes(_constant("BlockShapes", "TRAY_OUTER_SHAPE")) == [TRAY]
    for feast, name in (("roast_chicken_block", "ROAST_CHICKEN_SHAPES"), ("honey_glazed_ham_block", "HONEY_GLAZED_HAM_SHAPES"),
                        ("shepherds_pie_block", "SHEPHERDS_PIE_SHAPES")):
        assert _elements("BlockShapes", name) == JE_DISHES[feast], feast
    assert _elements("FeastBlock", "SHAPES")[1:] == JE_DISHES["stuffed_pumpkin_block"]
    assert _boxes(_constant("GleamingSaladBlock", "SHAPE")) == GLEAMING_SALAD
    assert [_outer(_boxes(_constant("RiceRollMedleyBlock", name))) for name in ("SHAPE_NORTH_SOUTH", "SHAPE_EAST_WEST")] == MEDLEY
    medley = blockkit.readJava("block", "RiceRollMedleyBlock.java")
    getShape = medley[medley.index("VoxelShape getShape("):]
    getShape = getShape[:getShape.index("@Override")]
    assert "Direction.Axis.X" in getShape and "return SHAPE_NORTH_SOUTH" in getShape and "Servings" not in getShape, "沿 X 轴是 SHAPE_NORTH_SOUTH、不看份数"
    assert "getStateForPlacement" not in medley, "饭卷拼盘用 FeastBlock 的放置朝向"
    assert "setValue(FACING, context.getHorizontalDirection().getOpposite())" in blockkit.readJava("block", "FeastBlock.java")


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
