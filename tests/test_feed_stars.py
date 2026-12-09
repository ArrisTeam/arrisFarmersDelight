# -*- coding: utf-8 -*-
# runner: both
"""喂狗粮 / 马饲料成功时冒的 5 颗星星（对照表 C-039 / C-257）：位置（Shared/Rules/UseBursts.starPositions）、服务端广播（Server/Livestock.py
→ Helpers/Fx.ToAllPlayerBurst，tests/test_livestock.py）、粒子 rp/particles/arris_star.json 和贴图。

JE：DogFoodItem / HorseFeedItem 喂成功时 5 次 addParticle(STAR, getRandomX(1.0), getRandomY() + 0.5, getRandomZ(1.0), 高斯 × 0.02 ×3)；
StarParticle.Factory 在 y + 0.3 建 StarParticle：速度乘 0.01 再往上加 0.1、quadSize × 1.5、活 16 刻、不碰撞，每刻先走再乘 0.86；
getQuadSize 在头半刻里从 0 长到满（age / lifetime × 32）；PARTICLE_SHEET_OPAQUE、白色、跟着所在格子的光照。
"""
from __future__ import print_function

import io
import json
import math
import os
import random

import fdtest
import molangkit
import pngkit

Bursts = fdtest.load("Shared.Rules.UseBursts")
RP = os.path.join(fdtest.ROOT, "rp")
JE_STAR = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "resources", "assets", "farmersdelight", "textures", "particle",
                       "star.png")
TICK = 0.05


def _effect():
    with io.open(os.path.join(RP, "particles", "arris_star.json"), encoding="utf-8-sig") as handle:
        return json.load(handle)["particle_effect"]


class _Fixed(object):
    def __init__(self, values):
        self.values = list(values)

    def random(self):
        return self.values.pop(0)


def testFiveStarsAroundTheAnimalLikeJavasGetRandomXYZ():
    # getRandomX(1.0) = x + 宽 × (2r − 1)（整个宽），getRandomY() = y + 高 × r；再 + 0.5（addParticle 的参数）+ 0.3（Factory）
    rolls = [0.0, 0.0, 0.0, 1.0, 1.0, 1.0] + [0.5] * 9
    stars = Bursts.starPositions((10.0, 64.0, -3.0), 0.6, 0.85, _Fixed(rolls))
    assert len(stars) == Bursts.STAR_COUNT == 5
    assert stars[0] == (10.0 - 0.6, 64.0 + 0.8, -3.0 - 0.6) and stars[1] == (10.0 + 0.6, 64.0 + 0.85 + 0.8, -3.0 + 0.6)
    assert all(star == (10.0, 64.0 + 0.425 + 0.8, -3.0) for star in stars[2:])


def testTheStarFliesUpLikeStarParticle():
    """往上 0.1 格每刻、每刻走完乘 0.86：第 n 刻末走了 0.1 × (1 − 0.86^n) / 0.14。基岩的阻力是连续的 v' = −k v，
    初速 v0、k 照 v0 / k = 0.1 / 0.14、e^(−k / 20) = 0.86 取，每一刻末的位置正好对上。"""
    parts = _effect()["components"]
    speed, drag = parts["minecraft:particle_initial_speed"], parts["minecraft:particle_motion_dynamic"]["linear_drag_coefficient"]
    assert parts["minecraft:emitter_shape_point"]["direction"] == [0, 1, 0] and "linear_acceleration" not in parts["minecraft:particle_motion_dynamic"]
    for n in range(1, 17):
        java = 0.1 * (1 - 0.86 ** n) / 0.14
        bedrock = speed / drag * (1 - math.exp(-drag * n * TICK))
        assert abs(java - bedrock) < 1e-4, (n, java, bedrock)
    assert abs(parts["minecraft:particle_lifetime_expression"]["max_lifetime"] - 17 * TICK) < 1e-9, "活 16 刻：第 17 刻那一下才删，看得见 17 刻"
    assert parts["minecraft:emitter_rate_instant"]["num_particles"] == 1, "一处一颗：位置由服务端算好"


def testTheStarIsOneAndAHalfTimesAnOrdinaryQuadAndGrowsInHalfATick():
    size = _effect()["components"]["minecraft:particle_appearance_billboard"]["size"]
    assert size[0] == size[1]
    low = molangkit.value(size[0], particle_random_1=0.0, particle_age=1.0)
    high = molangkit.value(size[0], particle_random_1=1.0, particle_age=1.0)
    assert abs(low - 0.15) < 1e-9 and abs(high - 0.3) < 1e-9, "quadSize 0.1 ~ 0.2 再 × 1.5"
    assert molangkit.value(size[0], particle_random_1=1.0, particle_age=0.0) == 0.0
    assert abs(molangkit.value(size[0], particle_random_1=1.0, particle_age=0.0125) - 0.15) < 1e-9, "头半刻（0.025 秒）里长到满"


def testTheStarLooksLikeFarmersDelights():
    effect = _effect()
    assert effect["description"]["identifier"] == Bursts.STAR
    render = effect["description"]["basic_render_parameters"]
    assert render == {"material": "particles_alpha", "texture": "textures/particle/arris_star"}, "PARTICLE_SHEET_OPAQUE：不透明、镂空"
    assert effect["components"]["minecraft:particle_appearance_lighting"] == {}, "TextureSheetParticle 跟着所在格子的光照"
    uv = effect["components"]["minecraft:particle_appearance_billboard"]["uv"]
    width, height, rows = pngkit.read(os.path.join(RP, "textures", "particle", "arris_star.png"))
    assert (width, height) == (uv["texture_width"], uv["texture_height"]) == (8, 8) and uv["uv"] == [0, 0] and uv["uv_size"] == [8, 8]
    if not os.path.isfile(JE_STAR):
        print("跳过逐像素：没有 JE 的资源")
        return
    assert pngkit.read(JE_STAR)[2] == rows, "取 JE 的 star.png，不重画"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
