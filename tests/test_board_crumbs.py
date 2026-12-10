# -*- coding: utf-8 -*-
# runner: both
"""经典砧板每切一件飞的 5 颗物品碎片（Shared/Rules/ItemCrumbs.py、rp/particles/arris_item_crumbs.json、客户端 Client/Endpoints.PlayCrumbs；
对照表 B-171：贴图做不到，大小和运动照 JE）。

JE 的事实（出处见 ItemCrumbs 的说明）：sendParticles(ITEM, x + 0.5, y + 0.2, z + 0.5, 5, 0.1, 0.1, 0.1, 0.05)——每颗起点加各轴高斯 σ 0.1，
给的速度各轴高斯 σ 0.05 格/刻；BreakingItemParticle 的速度 = Particle 自带的那一份（立方体里的随机方向归一到 (r1 + r2 + 1) × 0.06 格/刻、y 加 0.1 格/刻）× 0.1
+ 给的速度，重力 0.04 格/刻²、每刻 × 0.98、寿命 4 / (r × 0.9 + 0.1) 刻、半边长 0.05 ~ 0.1 格（和方块碎屑同一个 Particle），颜色不压暗。
基岩版用白像素按这件东西的颜色（FoodColors）染。2026-12-10 之前借的是站点的 arris:board_dust（半边长 0.0047 ~ 0.0094 格，JE 的十分之一；初速写死向上 1.2 格/秒）。
"""
from __future__ import print_function

import ast
import io
import json
import math
import os
import re
import sys
import types

import fdtest

ItemCrumbs = fdtest.load("Shared.Rules.ItemCrumbs")
Colors = fdtest.load("Shared.Data.FoodColors").FoodColors
PARTICLES = os.path.join(fdtest.ROOT, "rp", "particles")
JE_BOARD = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "java", "vectorwing", "farmersdelight", "common", "block", "entity",
                        "CuttingBoardBlockEntity.java")


# ---- 规则 ----

def testTheBoardBurstIsJavasNumbers():
    assert ItemCrumbs.BOARD == ((0.5, 0.2, 0.5), 5, 0.1, 0.05), "CuttingBoardBlockEntity.spawnCuttingParticles:148-150"
    if not os.path.exists(JE_BOARD):
        print("跳过对源码：没有 JE 的源码（.refs/FarmersDelight）")
        return
    with io.open(JE_BOARD, encoding="utf-8") as handle:
        source = handle.read()
    found = re.search(r"sendParticles\(new ItemParticleOption\(ParticleTypes\.ITEM, stack\), pos\.getX\(\) \+ ([\d.]+), pos\.getY\(\) \+ ([\d.]+), "
                      r"pos\.getZ\(\) \+ ([\d.]+), (\d+), ([\d.]+), ([\d.]+), ([\d.]+), ([\d.]+)D\)", source)
    assert found, "JE 的 spawnCuttingParticles 那一行变了"
    numbers = [float(value) for value in found.groups()]
    assert ItemCrumbs.BOARD == (tuple(numbers[0:3]), int(numbers[3]), numbers[4], numbers[7]) and numbers[4] == numbers[5] == numbers[6]


def testTheBurstStartsAboveTheMiddleOfTheBoard():
    assert ItemCrumbs.startOf(ItemCrumbs.BOARD, (3, 64, -2)) == (3.5, 64.2, -1.5)


def testTheEmitterVariablesAreTheUnshadedColourTheCountTheSpreadAndTheSpeedPerSecond():
    variables = dict(ItemCrumbs.emitterVariables(ItemCrumbs.BOARD, 0xFF8000))
    assert variables["variable.tint_r"] == 1.0 and abs(variables["variable.tint_g"] - 128 / 255.0) < 1e-9 and variables["variable.tint_b"] == 0.0, \
        "BreakingItemParticle 不压暗（TerrainParticle 才 × 0.6）"
    assert variables["variable.count"] == 5.0 and variables["variable.spread"] == 0.1
    assert abs(variables["variable.speed"] - 1.0) < 1e-9, "0.05 格/刻 = 1 格/秒"


# ---- 粒子文件 ----

def _particle(name="arris_item_crumbs.json"):
    with io.open(os.path.join(PARTICLES, name), encoding="utf-8") as handle:
        return json.load(handle)["particle_effect"]


def _molang(text, **variables):
    """粒子文件里的表达式算一遍：数字、变量（variable.x -> 关键字 variable_x）、加减乘除、负号、括号和 math 的 max / sqrt / pow / mod / random。"""
    operators = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b}
    functions = {"max": max, "sqrt": math.sqrt, "pow": math.pow, "mod": math.fmod, "random": variables.get("random")}

    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.BinOp):
            return operators[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp):
            return -walk(node.operand)
        if isinstance(node, ast.Call):
            return functions[node.func.id](*[walk(arg) for arg in node.args])
        if isinstance(node, ast.Name):
            return variables[node.id]
        return node.value if hasattr(ast, "Constant") and isinstance(node, ast.Constant) else node.n
    text = str(text).replace("math.", "").replace("variable.", "variable_")
    return walk(ast.parse(text, mode="eval"))


def testTheParticleIsATintedWhitePixelLitByTheWorld():
    effect = _particle()
    assert effect["description"]["identifier"] == ItemCrumbs.PARTICLE
    assert effect["description"]["basic_render_parameters"] == {"material": "particles_alpha", "texture": "textures/particle/pixel"}
    components = effect["components"]
    assert components["minecraft:particle_appearance_tinting"]["color"] == ["variable.tint_r", "variable.tint_g", "variable.tint_b", 1]
    assert "minecraft:particle_appearance_lighting" in components, "JE 的碎片跟着所在那一格的光（Particle.getLightColor）"
    created = components["minecraft:emitter_initialization"]["creation_expression"]
    assert all(name + " =" in created for name, _value in ItemCrumbs.emitterVariables(ItemCrumbs.BOARD, 0)), "规则里设的变量粒子文件都给了缺省值"
    assert components["minecraft:emitter_rate_instant"]["num_particles"] == "variable.count"


def testTheStartAndTheGivenSpeedAreSpreadLikeJavasGaussians():
    # 均匀分布的标准差 = 半宽 / √3：半宽写成 √3 σ，和 JE 的高斯同一个标准差（工程 CLAUDE.md 的换算）
    components = _particle()["components"]
    for half in components["minecraft:emitter_shape_box"]["half_dimensions"]:
        assert abs(_molang(half, variable_spread=0.1) / math.sqrt(3) - 0.1) < 1e-6
    randoms = dict(variable_particle_random_1=0.3, variable_particle_random_2=0.8, variable_particle_random_3=0.6, variable_speed=1.0)
    for axis in components["minecraft:particle_initial_speed"]:
        middle = _molang(axis, random=lambda low, high: (low + high) / 2.0, **randoms)
        top = _molang(axis, random=lambda low, high: high, **randoms)
        bottom = _molang(axis, random=lambda low, high: low, **randoms)
        assert abs((top - middle) / math.sqrt(3) - 1.0) < 1e-6 and abs((middle - bottom) / math.sqrt(3) - 1.0) < 1e-6, \
            "给的速度：各轴 ±√3 σ 的均匀分布，σ = variable.speed（格/秒）"


def testTheOwnSpeedIsATenthOfTheSpeedEveryParticleIsBornWith():
    speed = _particle()["components"]["minecraft:particle_initial_speed"]
    for r1, r2, r3 in ((0.0, 0.5, 0.5), (0.9, 0.1, 0.3), (0.5, 1.0, 0.5), (0.2, 0.7, 0.95)):
        values = dict(variable_particle_random_1=r1, variable_particle_random_2=r2, variable_particle_random_3=r3, variable_speed=1.0)
        vx, vy, vz = [_molang(axis, random=lambda low, high: (low + high) / 2.0, **values) for axis in speed]
        flat = math.sqrt(vx * vx + (vy - 0.2) ** 2 + vz * vz)
        assert 0.12 - 1e-9 <= flat <= 0.36 + 1e-9, "(r1 + r2 + 1) × 0.06 格/刻 × 0.1 = 0.12 ~ 0.36 格/秒"
        direction = (2 * r1 - 1, 2 * r2 - 1, 2 * r3 - 1)
        length = math.sqrt(sum(value * value for value in direction))
        assert abs(vx / flat - direction[0] / length) < 1e-6 and abs(vz / flat - direction[2] / length) < 1e-6, "立方体里的随机方向"
        assert abs((vy - 0.2) / flat - direction[1] / length) < 1e-6, "向上的 0.1 格/刻也乘了 0.1：0.2 格/秒"


def testSizeLifetimeGravityAndDragAreJavasAndTheSameAsTheBlockCrumbs():
    components = _particle()["components"]
    size = components["minecraft:particle_appearance_billboard"]["size"]
    assert size[0] == size[1]
    assert abs(_molang(size[0], variable_particle_random_4=0.0) - 0.05) < 1e-9 and abs(_molang(size[0], variable_particle_random_4=1.0) - 0.1) < 1e-9, \
        "半边长 0.05 ~ 0.1 格（billboard 的 size 是半宽、半高）"
    life = components["minecraft:particle_lifetime_expression"]["max_lifetime"]
    assert abs(_molang(life, random=lambda a, b: 1.0) - 0.2) < 1e-9 and abs(_molang(life, random=lambda a, b: 0.0) - 2.0) < 1e-9, "4 ~ 40 刻"
    motion = components["minecraft:particle_motion_dynamic"]
    assert motion["linear_acceleration"] == [0, -16, 0], "0.04 格/刻² = 16 格/秒²"
    assert abs(math.exp(-motion["linear_drag_coefficient"] / 20.0) - 0.98) < 0.001, "每刻 × 0.98"
    block = _particle("arris_block_crumbs.json")["components"]
    own = ("minecraft:emitter_initialization", "minecraft:particle_initial_speed")
    assert sorted(components) == sorted(block)
    for name in components:
        if name not in own:
            assert components[name] == block[name], "BreakingItemParticle 和 TerrainParticle 是同一个 Particle：%s 该一样" % name


# ---- 客户端端点 ----

class _Engine(object):
    def __init__(self):
        self.particles = []
        self.ready = True
        self.dimension = 0
        self.foot = (7.5, 64.0, 7.5)

    def CreateParticleSystem(self, target):
        assert target is None
        return self

    def CreateGame(self, target):
        return self

    def CreatePos(self, target):
        assert target == "player", "本地玩家"
        return self

    def GetFootPos(self):
        return self.foot

    def GetCurrentDimension(self):
        return self.dimension

    def Create(self, name, offset=(0, 0, 0), rotation=(0, 0, 0)):
        self.particles.append({"name": name, "at": offset, "vars": {}})
        return len(self.particles) if self.ready else 0

    def SetVariable(self, particleId, name, value):
        self.particles[particleId - 1]["vars"][name] = value
        return True


ENGINE = _Engine()


def _install():
    quMod = types.ModuleType(fdtest.SCRIPTS + ".QuModLibs.Client")
    quMod.AllowCall = lambda func: func
    engine = types.ModuleType(fdtest.SCRIPTS + ".Client.Engine")
    engine.compFactory, engine.levelId, engine.playerId = ENGINE, "level", "player"
    sys.modules[quMod.__name__] = quMod
    sys.modules[engine.__name__] = engine
    return fdtest.load("Client.Endpoints")


Endpoints = _install()


def _crumbs(item="arris:cabbage", pos=(7, 64, 7), dimension=0, ready=True, foot=(7.5, 64.0, 7.5)):
    ENGINE.particles[:] = []
    ENGINE.ready, ENGINE.foot = ready, foot
    Endpoints.PlayCrumbs({"dimensionId": dimension, "blockPos": pos, "itemName": item})
    return ENGINE.particles


def testFiveCrumbsOfTheThingsColourRiseFromAboveTheBoardCentre():
    particle, = _crumbs()
    assert particle["name"] == "arris:item_crumbs" and particle["at"] == (7.5, 64.2, 7.5), "方块中心、高 0.2（FD 的 spawnCuttingParticles）"
    assert particle["vars"] == dict(ItemCrumbs.emitterVariables(ItemCrumbs.BOARD, Colors["arris:cabbage"]))


def testAThingWithoutAColourRecordGetsTheDefaultOne():
    assert "minecraft:oak_log" not in Colors
    particle, = _crumbs("minecraft:oak_log")
    assert particle["vars"] == dict(ItemCrumbs.emitterVariables(ItemCrumbs.BOARD, ItemCrumbs.DEFAULT_COLOR))


def testAnotherDimensionsCrumbsAreDropped():
    assert _crumbs(dimension=1) == []


def testNothingIsSetWhenTheParticleSystemIsNotReadyYet():
    """进世界头几秒粒子系统还没好：引擎回 0（不是 None），不能当编号去设变量。"""
    particle, = _crumbs(ready=False)
    assert particle["vars"] == {}


def testAPlayerThirtyTwoBlocksAwayGetsNoCrumbs():
    """JE 的 sendParticles 只发给所在那一格的中心离起点不到 32 格的玩家（BlockCrumbs.inReach）。"""
    assert len(_crumbs(foot=(38.9, 64.0, 7.5))) == 1, "格中心 (38.5, 64.5, 7.5) 到起点 (7.5, 64.2, 7.5) 31.0"
    assert _crumbs(foot=(39.6, 64.0, 7.5)) == [], "格中心 (39.5, 64.5, 7.5)：32.0，不算"
    assert _crumbs(foot=None) == [], "读不到自己在哪（还没进世界）不放"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
