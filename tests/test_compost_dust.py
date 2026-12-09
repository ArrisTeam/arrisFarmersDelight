# -*- coding: utf-8 -*-
# runner: both
"""有机肥顶上冒菌丝（JE 的 OrganicCompostBlock.animateTick，对照表 A-155）：概率、位置、方块 JSON、粒子文件、客户端处理。

JE 的事实（OrganicCompostBlock.java:86-92，抄在下面，离线可跑）：客户端的动画刻轮到这一格时 random.nextInt(10) == 0 才放一颗 ParticleTypes.MYCELIUM，
位置 (x + nextFloat, y + 1.1, z + nextFloat)，速度 0。基岩版：四个有机肥方块的 JSON 写 netease:block_animate_random_tick（trigger_rate 0.1），
引擎按概率发客户端事件 BlockAnimateRandomTickEvent，Client/CompostDust.py 收到就在 Shared/Rules/CompostDust.py 算的位置放 rp/particles/arris_mycelium.json 的粒子
（原版 minecraft:mycelium_dust_particle 的样子，改成放一次出一颗）。
"""
from __future__ import print_function

import io
import json
import os
import sys
import types

import fdtest

Dust = fdtest.load("Shared.Rules.CompostDust")
Compost = fdtest.load("Shared.Rules.CompostRules")
BLOCKS_DIR = os.path.join(fdtest.BP, "netease_blocks")
RP = os.path.join(fdtest.ROOT, "rp")
handlers = {}
created = []


def _read(path):
    with io.open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _install():
    """客户端模块只通过 QuModLibs.Client 的 Listen 和 Client/Engine 的 compFactory 碰引擎：先换成假的再导入它。"""
    class _Particles(object):
        def Create(self, name, offset=(0, 0, 0), rotation=(0, 0, 0)):
            created.append((name, offset))
            return 1

    class _Factory(object):
        def CreateParticleSystem(self, target):
            assert target is None, "世界里的粒子不绑实体"
            return _Particles()

    def listen(eventName):
        def register(func):
            handlers[eventName] = func
            return func
        return register

    quMod = types.ModuleType(fdtest.SCRIPTS + ".QuModLibs.Client")
    quMod.Listen = listen
    engine = types.ModuleType(fdtest.SCRIPTS + ".Client.Engine")
    engine.compFactory = _Factory()
    sys.modules[quMod.__name__] = quMod
    sys.modules[engine.__name__] = engine
    return fdtest.load("Client.CompostDust")


CompostDust = _install()


class _Dice(object):
    def __init__(self, *values):
        self.values = list(values)

    def random(self):
        return self.values.pop(0)


def _fire(blockName, blockPos=(3, 64, -2), dice=(0.5, 0.5)):
    del created[:]
    CompostDust.random = _Dice(*dice)
    handlers["BlockAnimateRandomTickEvent"]({"blockPos": blockPos, "blockName": blockName, "auxData": 0})
    return list(created)


def testTheChanceIsOneInTenAndTheSpotIsTheTopFace():
    assert Dust.TRIGGER_RATE == 0.1, "JE：random.nextInt(10) == 0"
    assert Dust.dustSpot((3, 64, -2), 0.0, 0.999) == (3.0, 65.1, -1.001)
    assert Dust.dustSpot((3, 64, -2), 0.5, 0.25) == (3.5, 65.1, -1.75)


def testEveryCompostStageAsksTheEngineForTheEventAtTheJavaChance():
    for name in Compost.COMPOST_STAGES:
        components = _read(os.path.join(BLOCKS_DIR, name.replace("arris:", "arris_") + ".json"))["minecraft:block"]["components"]
        tick = components["netease:block_animate_random_tick"]
        assert tick == {"send_event": True, "trigger_rate": Dust.TRIGGER_RATE}, name
        assert components["netease:random_tick"]["tick_to_script"] is True, "堆沤的随机刻照旧"


def _particle():
    return _read(os.path.join(RP, "particles", "arris_mycelium.json"))["particle_effect"]


def testTheParticleIsTheVanillaMyceliumDustFiredOnce():
    effect = _particle()
    assert effect["description"]["identifier"] == Dust.DUST
    components = effect["components"]
    assert components["minecraft:emitter_rate_instant"]["num_particles"] == 1, "放一次出一颗（原版的是手动发射，Create 出来一颗也不发）"
    assert "minecraft:emitter_lifetime_once" in components
    vanillaPath = fdtest.vanilla("particles", "mycelium_dust.json")
    if vanillaPath is None:
        print("跳过对照原版：本机没有原版资源包")
        return
    vanilla = _read(vanillaPath)["particle_effect"]
    assert vanilla["description"]["identifier"] == "minecraft:mycelium_dust_particle"
    assert effect["description"]["basic_render_parameters"] == vanilla["description"]["basic_render_parameters"]
    same = ("minecraft:particle_lifetime_expression", "minecraft:particle_initial_speed", "minecraft:particle_motion_dynamic",
            "minecraft:particle_appearance_billboard", "minecraft:particle_appearance_lighting")
    for key in same:
        assert components[key] == vanilla["components"][key], key
    ours, theirs = components["minecraft:particle_appearance_tinting"]["color"], vanilla["components"]["minecraft:particle_appearance_tinting"]["color"]
    assert ours[:3] == theirs[:3] and ours[3] == 1, "颜色照原版；alpha 写 1（particles_alpha 下 tinting 的 alpha 看不出来，原版写的 0）"


def testTheEventMakesOneDustAtTheJavaSpotOnlyForCompost():
    assert "BlockAnimateRandomTickEvent" in handlers
    for name in Compost.COMPOST_STAGES:
        assert _fire(name, (3, 64, -2), dice=(0.0, 0.5)) == [(Dust.DUST, (3.0, 65.1, -1.5))], name
    for name in ("arris:gleaming_salad_block_stage0", "arris:stove", "arris:rich_soil", "othermod:leaves"):
        assert _fire(name) == [], name


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
