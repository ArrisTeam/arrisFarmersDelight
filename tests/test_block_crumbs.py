# -*- coding: utf-8 -*-
# runner: both
"""盛菜、吃 / 切派、收菌落时飞的方块碎屑（Shared/Rules/BlockCrumbs.py、Shared/Data/CrumbColors.py、rp/particles/arris_block_crumbs.json、
Client/Endpoints.PlayBlockCrumbs）。对照表 B-209、B-235、B-238、A-114。

JE 的事实（出处见 BlockCrumbs 的说明）：sendParticles(BLOCK(state), x, y, z, count, d, d, d, speed) 在客户端每颗放在中心 + 各轴高斯 σ = d；
TerrainParticle：速度 = 立方体随机方向归一到 (r1 + r2 + 1) × 0.06 格/刻、y 再加 0.1 格/刻，重力 0.04 格/刻²，每刻 × 0.98，
寿命 4 / (r × 0.9 + 0.1) 刻，半边长 0.05 ~ 0.1 格，颜色 = 方块粒子贴图 × 0.6。
"""
from __future__ import print_function

import ast
import io
import json
import math
import os
import sys
import types

import fdtest

Crumbs = fdtest.load("Shared.Rules.BlockCrumbs")
Colors = fdtest.load("Shared.Data.CrumbColors").CrumbColors
Food = fdtest.load("Shared.Data.Food")
RP = os.path.join(fdtest.ROOT, "rp")
JE_MODELS = [os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", part, "resources", "assets", "farmersdelight", "models", "block")
             for part in ("main", "generated")]


# ---- 规则 ----

def testTheFourBurstsAreJavasNumbers():
    assert Crumbs.SERVE == ((0.5, 0.5, 0.5), 3, 0.1), "FeastBlock.takeServing:129-131"
    assert Crumbs.PIE == ((0.5, 0.3, 0.5), 3, 0.1), "PieBlock.consumeBite:149-151 / cutSlice:171-173"
    assert Crumbs.COLONY_SHEARS == ((0.5, 0.5, 0.5), 3, 0.1), "MushroomColonyBlock.use:69"
    assert Crumbs.COLONY_KNIFE == ((0.5, 0.5, 0.5), 10, 0.2), "MushroomColonyBlock.use:82"
    assert Crumbs.SHADE == 0.6, "TerrainParticle：rCol = gCol = bCol = 0.6"


def testABurstStartsInTheBlockAndCarriesTheColourOfTheTexture():
    assert Crumbs.burst(Crumbs.PIE, (3, 64, -2), "apple_pie_top", Colors) == \
        {"at": (3.5, 64.3, -1.5), "count": 3, "spread": 0.1, "color": Colors["apple_pie_top"]}
    assert Crumbs.burst(Crumbs.COLONY_KNIFE, (0, 70, 0), "red_mushroom_colony_stage3", Colors)["count"] == 10
    assert Crumbs.burst(Crumbs.SERVE, (0, 0, 0), None, Colors) is None, "没有贴图记录的（下游追加的盛宴、派）不飞"
    assert Crumbs.burst(Crumbs.SERVE, (0, 0, 0), "no_such_texture", Colors) is None


def testEveryServingFeastStageAndEveryPieHasATexture():
    for blockName, entry in sorted(Food.platePackagedFoodDict.items()):
        texture = Crumbs.textureOf(blockName)
        if blockName.startswith("arris:rice_roll_medley_block") or entry.get("item") is None:
            assert texture is None, blockName                  # 饭卷拼盘（hasServingParticles 假）、空盘（JE 不放）
        else:
            assert texture in Colors, blockName
    for pie in Food.pieList:
        assert Crumbs.textureOf(pie) in Colors, pie


def testAColonyUsesTheTextureOfItsAgeBeforeTheHarvest():
    # arris:growth 4-5 = JE 年龄 1、6 = 2、7 = 3（ColonyRules）
    assert Crumbs.textureOf("arris:brown_mushroom_colony", 7) == "brown_mushroom_colony_stage3"
    assert Crumbs.textureOf("arris:red_mushroom_colony", 5) == "red_mushroom_colony_stage1"
    assert Crumbs.textureOf("arris:red_mushroom_colony", 6) == "red_mushroom_colony_stage2"
    assert Crumbs.textureOf("arris:red_mushroom_colony") is None


def testTheColourTableHoldsExactlyTheTexturesInUse():
    used = set(Crumbs.PARTICLE_TEXTURES.values())
    for pattern in Crumbs.COLONIES.values():
        used.update(pattern % age for age in range(4))
    assert set(Colors) == used == set(fdtest.load("Shared.Data.CrumbTextures").allTextures())
    assert all(isinstance(value, int) and 0 <= value <= 0xFFFFFF for value in Colors.values())


def testOnlyPlayersWithinThirtyTwoBlocksOfTheBurstSeeIt():
    """JE ServerLevel.sendParticles（1108-1119）：player.blockPosition().closerToCenterThan(起点, 32)——所在那一格的中心，严格小于 32。"""
    assert Crumbs.inReach((0.9, 64.2, 0.1), (32.4, 64.5, 0.5))           # 格中心 (0.5, 64.5, 0.5) 到它 31.9
    assert not Crumbs.inReach((0.9, 64.2, 0.1), (32.5, 64.5, 0.5)), "正好 32 不算"
    assert not Crumbs.inReach((-0.1, 64.0, 0.0), (31.6, 64.5, 0.5)), "格中心是 -0.5：到它 32.1"


def testTheEmitterVariablesAreTheShadedColourCountAndSpread():
    variables = dict(Crumbs.emitterVariables(0xFF8000, 3, 0.1))
    assert abs(variables["variable.tint_r"] - 0.6) < 1e-9 and abs(variables["variable.tint_g"] - 0.6 * 128 / 255.0) < 1e-9
    assert variables["variable.tint_b"] == 0.0 and variables["variable.count"] == 3.0 and variables["variable.spread"] == 0.1


def _javaTextures(model):
    """JE 方块模型连同 parent 链合起来的 textures（子模型的盖过父模型的）；minecraft:block/cross 不在 FD 的源码里，它的 particle 是 #cross。"""
    if model == "cross":
        return {"particle": "#cross"}
    for folder in JE_MODELS:
        path = os.path.join(folder, model + ".json")
        if os.path.exists(path):
            with io.open(path, encoding="utf-8") as handle:
                data = json.load(handle)
            merged = _javaTextures(data["parent"].split("/")[-1]) if "parent" in data else {}
            merged.update(data.get("textures", {}))
            return merged
    return {}


def _javaParticleTexture(model):
    """JE 方块模型的 "particle" 贴图（#名字 按合起来的 textures 解开）。"""
    textures = _javaTextures(model)
    found = textures.get("particle")
    while found is not None and found.startswith("#"):
        found = textures.get(found[1:])
    return found


def testTheTexturesAreTheParticleTexturesOfJavasBlockModels():
    if not os.path.isdir(JE_MODELS[0]):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    for blockName, texture in sorted(Crumbs.PARTICLE_TEXTURES.items()):
        model = blockName.split(":")[1]                         # 盛宴各级和 JE 的 *_stageN 模型同名（各级的粒子贴图一样）；派是整个派那张模型
        assert _javaParticleTexture(model) == "farmersdelight:block/" + texture, blockName
    for colony, pattern in sorted(Crumbs.COLONIES.items()):
        for age in range(4):
            model = "%s_stage%d" % (colony.split(":")[1], age)
            assert _javaParticleTexture(model) == "farmersdelight:block/" + pattern % age, model


# ---- 粒子文件 ----

def _particle():
    with io.open(os.path.join(RP, "particles", "arris_block_crumbs.json"), encoding="utf-8") as handle:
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
    assert effect["description"]["identifier"] == Crumbs.PARTICLE
    render = effect["description"]["basic_render_parameters"]
    assert render == {"material": "particles_alpha", "texture": "textures/particle/pixel"}, "原版资源包的 1×1 白像素"
    vanilla = fdtest.vanilla("textures", "particle", "pixel.png")
    if vanilla is not None:
        assert os.path.exists(vanilla), vanilla
    components = effect["components"]
    assert components["minecraft:particle_appearance_tinting"]["color"] == ["variable.tint_r", "variable.tint_g", "variable.tint_b", 1]
    assert "minecraft:particle_appearance_lighting" in components, "JE 的碎屑跟着所在那一格的光"
    names = set(name for name, _value in Crumbs.emitterVariables(0, 1, 0.1))
    created = components["minecraft:emitter_initialization"]["creation_expression"]
    assert all(name + " =" in created for name in names), "规则里设的变量粒子文件都给了缺省值"
    assert components["minecraft:emitter_rate_instant"]["num_particles"] == "variable.count"


def testTheStartIsSpreadLikeJavasGaussian():
    # 均匀分布的标准差 = 半宽 / √3：半宽写成 √3 σ，和 JE 的高斯同一个标准差（工程 CLAUDE.md 的换算）
    box = _particle()["components"]["minecraft:emitter_shape_box"]
    for half in box["half_dimensions"]:
        assert abs(_molang(half, variable_spread=0.2) / math.sqrt(3) - 0.2) < 1e-6


def testSizeLifetimeGravityAndDragFollowTerrainParticle():
    components = _particle()["components"]
    size = components["minecraft:particle_appearance_billboard"]["size"]
    assert size[0] == size[1]
    assert abs(_molang(size[0], variable_particle_random_4=0.0) - 0.05) < 1e-9 and abs(_molang(size[0], variable_particle_random_4=1.0) - 0.1) < 1e-9
    life = components["minecraft:particle_lifetime_expression"]["max_lifetime"]
    assert abs(_molang(life, random=lambda a, b: 1.0) - 0.2) < 1e-9 and abs(_molang(life, random=lambda a, b: 0.0) - 2.0) < 1e-9, "4 ~ 40 刻"
    motion = components["minecraft:particle_motion_dynamic"]
    assert motion["linear_acceleration"] == [0, -16, 0], "0.04 格/刻² = 16 格/秒²"
    assert abs(math.exp(-motion["linear_drag_coefficient"] / 20.0) - 0.98) < 0.001, "每刻 × 0.98"


def testTheStartSpeedIsJavasSpeedInBlocksPerSecond():
    speed = _particle()["components"]["minecraft:particle_initial_speed"]
    for r1, r2, r3 in ((0.0, 0.5, 0.5), (0.9, 0.1, 0.3), (0.5, 1.0, 0.5), (0.2, 0.7, 0.95)):
        values = dict(variable_particle_random_1=r1, variable_particle_random_2=r2, variable_particle_random_3=r3)
        vx, vy, vz = [_molang(axis, **values) for axis in speed]
        flat = math.sqrt(vx * vx + (vy - 2.0) ** 2 + vz * vz)
        assert 1.2 - 1e-9 <= flat <= 3.6 + 1e-9, "(r1 + r2 + 1) × 0.06 格/刻 = 1.2 ~ 3.6 格/秒"
        direction = (2 * r1 - 1, 2 * r2 - 1, 2 * r3 - 1)
        length = math.sqrt(sum(value * value for value in direction))
        assert abs(vx / flat - direction[0] / length) < 1e-6 and abs(vz / flat - direction[2] / length) < 1e-6, "立方体里的随机方向"
        assert abs((vy - 2.0) / flat - direction[1] / length) < 1e-6, "再加 0.1 格/刻 = 2 格/秒向上"


# ---- 客户端端点 ----

class _Engine(object):
    def __init__(self):
        self.particles = []
        self.ready = True
        self.dimension = 0
        self.foot = (1.5, 64.0, 1.5)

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
        if not self.ready:
            return 0
        self.particles.append({"name": name, "at": offset, "vars": {}})
        return len(self.particles)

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


def _play(dimension=0, ready=True, foot=(1.5, 64.0, 1.5)):
    ENGINE.particles[:] = []
    ENGINE.ready = ready
    ENGINE.foot = foot
    Endpoints.PlayBlockCrumbs({"dimensionId": dimension, "at": (1.5, 64.3, 1.5), "count": 3, "spread": 0.1, "color": 0xD18D53})
    return ENGINE.particles


def testTheEndpointMakesOneEmitterWithTheVariables():
    particle, = _play()
    assert particle["name"] == "arris:block_crumbs" and particle["at"] == (1.5, 64.3, 1.5)
    assert particle["vars"] == dict(Crumbs.emitterVariables(0xD18D53, 3, 0.1))


def testAnotherDimensionOrAParticleSystemThatIsNotReadyDrawsNothing():
    assert _play(dimension=1) == []
    assert _play(ready=False) == [], "进世界头几秒粒子系统还没好：Create 回 0，不能拿 0 去设变量"


def testAPlayerThirtyTwoBlocksAwayGetsNoCrumbs():
    assert len(_play(foot=(32.9, 64.0, 1.5))) == 1, "格中心 (32.5, 64.5, 1.5) 到起点 (1.5, 64.3, 1.5) 31.0"
    assert _play(foot=(33.2, 64.0, 1.5)) == [], "格中心 (33.5, 64.5, 1.5)：32.0，不算"
    assert _play(foot=None) == [], "读不到自己在哪（还没进世界）不放"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
