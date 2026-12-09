# -*- coding: utf-8 -*-
# runner: both
"""经典玩法的厨锅烧着时的沸腾声（rp/entity/cooking_pot.json 的动画放，定义 rp/sounds/sound_definitions.json 的 ambient.cooking_pot.boil）对照 JE。

JE CookingPotBlock.animateTick（java:183-196）：受热时每次 1/10 放一声，锅里有煮好的菜放 block.cooking_pot.boil_soup，没有放 block.cooking_pot.boil
（FD sounds.json：boil 只有 boil_water1-2 两段水沸声，boil_soup 是 boil_soup1-3 三段），音量 0.5、音调 nextFloat() * 0.2 + 0.9，位置 (x + 0.5, y, z + 0.5)。
方块实体模型的动画放声音传不了音量音调（Strata 知识库 ANIMATION_EFFECTS.md §5.1：音量音调全看定义），JE 的数写进定义（SoundMix.MODEL_ONLY）：
音量 0.5；音调在 JE 里是 [0.9, 1.1) 里均匀随机，定义拆成五档等概率的变体，每档取那一段的中点 0.92 / 0.96 / 1.00 / 1.04 / 1.08。
节拍：动画是固定周期。JE 的 animateTick 每刻在玩家身边抽 667 × 2 次格子（ClientLevel.animateTick：半径 16、32 各一次，每轴 nextInt(r) - nextInt(r)），
离玩家 1 ~ 3 格的锅平均 2.9 ~ 3.5 秒响一声；取 3 秒一声（原来 8 秒一声，采样本身 4.6 ~ 5.1 秒长，JE 里一段没完下一段就来了）。
锅里有没有煮好的菜由服务端推给模型（variable.mod_meal，Server/CookingPot.syncMealFlag；方块实体加载时 Client/BlockEntityRestore 照存着的补），
有菜放汤沸声 ambient.cooking_pot.boil_soup_classic（JE 的 boil_soup，数一样；对照表 C-234），没有放水沸声；装了前置包、站点画着锅里有东西时
模型两条都不响，由站点放汤沸声（tests/test_pot_boil_sound.py）。
"""
from __future__ import print_function

import io
import json
import os

import fdtest

RP = os.path.join(fdtest.ROOT, "rp")
Mix = fdtest.load("Shared.Rules.SoundMix")
WATER = ["sounds/cooking_pot/boil_water1", "sounds/cooking_pot/boil_water2"]
SOUP = ["sounds/cooking_pot/boil_soup1", "sounds/cooking_pot/boil_soup2", "sounds/cooking_pot/boil_soup3"]
PITCHES = (0.92, 0.96, 1.0, 1.04, 1.08)


def _json(*path):
    with io.open(os.path.join(RP, *path), encoding="utf-8-sig") as handle:
        return json.load(handle)


DEFINITIONS = _json("sounds", "sound_definitions.json")["sound_definitions"]
ENTITY = _json("entity", "cooking_pot.json")["minecraft:client_entity"]["description"]
ANIMATIONS = _json("animations", "cooking_pot.animation.json")["animations"]


def testTheModelsBoilIsJavasWaterBoilAtHalfVolumeWithFivePitches():
    samples = DEFINITIONS["ambient.cooking_pot.boil"]["sounds"]
    assert sorted(set(sample["name"] for sample in samples)) == WATER, "JE 的 block.cooking_pot.boil 只有两段水沸声（原来汤声水声五段混着）"
    assert set(sample["volume"] for sample in samples) == set([0.5]), "JE 的 0.5（原来 20）"
    for name in WATER:
        assert sorted(sample["pitch"] for sample in samples if sample["name"] == name) == list(PITCHES), name
    assert len(set(sample["weight"] for sample in samples)) == 1, "等概率"
    assert Mix.MODEL_ONLY["ambient.cooking_pot.boil"] == (0.5, PITCHES)
    assert "ambient.cooking_pot.boil" not in Mix.BUILT_IN and "ambient.cooking_pot.boil_water" not in DEFINITIONS


def testTheFivePitchesAreTheMeansOfFiveEqualSlicesOfJavasRange():
    """JE：0.9 + 0.2 × u，u 在 [0, 1) 里均匀。切成五段等概率，每段取平均：0.92、0.96、1.00、1.04、1.08（总平均 1.0、范围 0.9 ~ 1.1 不变）。"""
    slices = [0.9 + 0.2 * (index + 0.5) / 5 for index in range(5)]
    assert all(abs(got - want) < 1e-9 for got, want in zip(PITCHES, slices))


def _jeMeanInterval(dx, dy, dz):
    """JE 离玩家 (dx, dy, dz) 格的锅平均几秒响一声：每刻被 animateTick 抽中的概率 × 1/10。"""
    def axis(r, d):
        return (r - abs(d)) / float(r * r) if abs(d) < r else 0.0
    chosen = sum(667 * axis(r, dx) * axis(r, dy) * axis(r, dz) for r in (16, 32))
    return 1.0 / (chosen / 10.0 * 20)


def testTheModelBoilsEveryThreeSecondsLikeJavaNextToThePot():
    animation = ANIMATIONS["animation.cooking_pot.boil"]
    assert animation["loop"] is True and animation["animation_length"] == 3
    assert list(animation["sound_effects"].items()) == [("2.9", {"effect": "boil"})]
    near = [_jeMeanInterval(*offset) for offset in ((1, 0, 0), (1, 0, 1), (2, 0, 0), (2, 1, 1), (3, 0, 0))]
    assert 2.8 < min(near) and max(near) < 3.6, near
    assert min(near) <= animation["animation_length"] <= max(near)


def testTheModelBoilsWhenHeatedUnlessTheSceneShowsFoodInThePot():
    gates = [entry for entry in ENTITY["scripts"]["animate"] if isinstance(entry, dict) and set(entry) & set(["boil", "boil_soup"])]
    scene = "(variable.mod_open < 0.5 || variable.mod_food < 0.5)"
    assert gates == [{"boil": "variable.mod_heat == 1.0 && variable.mod_meal < 0.5 && " + scene},
                     {"boil_soup": "variable.mod_heat == 1.0 && variable.mod_meal >= 0.5 && " + scene}], gates
    assert ENTITY["sound_effects"] == {"boil": "ambient.cooking_pot.boil", "boil_soup": "ambient.cooking_pot.boil_soup_classic"}
    assert ENTITY["animations"]["boil"] == "animation.cooking_pot.boil" and ENTITY["animations"]["boil_soup"] == "animation.cooking_pot.boil_soup"
    assert "boil_water" not in ENTITY["animations"] and "animation.cooking_pot.boil_water" not in ANIMATIONS
    assert "variable.mod_food = 0.0;" in ENTITY["scripts"]["initialize"] and "variable.mod_open = 0.0;" in ENTITY["scripts"]["initialize"]
    assert "variable.mod_meal = 0.0;" in ENTITY["scripts"]["initialize"]


def testWithAMealInThePotTheModelBoilsJavasSoupSamplesTheSameWay():
    """JE：锅里有菜时 animateTick 放 block.cooking_pot.boil_soup（boil_soup1-3），音量音调和水沸声一样（对照表 C-234）。
    站点的 ambient.cooking_pot.boil_soup（采样自带 20，站点除回去）不动，模型用另一条定义。"""
    samples = DEFINITIONS["ambient.cooking_pot.boil_soup_classic"]["sounds"]
    assert sorted(set(sample["name"] for sample in samples)) == SOUP
    assert set(sample["volume"] for sample in samples) == set([0.5]) and len(set(sample["weight"] for sample in samples)) == 1
    for name in SOUP:
        assert sorted(sample["pitch"] for sample in samples if sample["name"] == name) == list(PITCHES), name
    assert Mix.MODEL_ONLY["ambient.cooking_pot.boil_soup_classic"] == (0.5, PITCHES)
    assert Mix.BUILT_IN["ambient.cooking_pot.boil_soup"] == (20.0, 1.0), "站点的那条照旧"
    soup, water = ANIMATIONS["animation.cooking_pot.boil_soup"], ANIMATIONS["animation.cooking_pot.boil"]
    assert soup["loop"] is True and soup["animation_length"] == water["animation_length"]
    assert list(soup["sound_effects"].items()) == [("2.9", {"effect": "boil_soup"})]


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
