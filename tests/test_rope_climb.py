# -*- coding: utf-8 -*-
# runner: both
"""爬绳子（Shared/Rules/RopeClimb.py、Server/RopeAndNet.py 的 OnEntityInsideClimbable）对照 JE 的可攀爬方块（对照表 A-209）。

JE（原版 1.20.1 LivingEntity.handleOnClimbable / handleRelativeFrictionAndCalculateMovement，java:2251-2293）：移动之前水平速度夹在 ±0.15、
竖直不低于 -0.15，玩家潜行时往下的竖直速度改成 0；移动之后按着跳竖直速度设成 0.2，减重力 0.08、乘 0.98 以后下一刻往上走 0.1176 格。
基岩版脚本改的是玩家下一刻要走的那一步（SetPlayerMotion）。原来的写法：按着跳给 +0.15、不按给 -0.15（潜行照样往下滑），水平速度清零。
"""
from __future__ import print_function

import sys
import types

import fakeengine
import fdtest

world = fakeengine.install()
sys.modules[fakeengine.ENGINE_MODULE].IsLiving = lambda entityId: entityId in world.entities
quMod = types.ModuleType(fdtest.SCRIPTS + ".QuModLibs.Server")
quMod.AllowCall = lambda func: func
quMod.InjectHttpPlayerId = lambda func: func
sys.modules[quMod.__name__] = quMod

world.sneakState = {}        # 玩家 id -> isSneaking()
world.flying = set()         # 在飞的玩家
world.extra = {}             # (实体 id, 键) -> SetExtraData 写的值
world.velocity = {}          # 实体 id -> GetMotion() 给的速度
world.setMotions = []        # [(实体 id, SetPlayerMotion 给的速度)]
_basePlayer = world._Player


def _player(target):
    methods = _basePlayer(target)
    methods["isSneaking"] = lambda: world.sneakState.get(target, False)
    return methods


world._Player = _player
world._Fly = lambda target: {"IsPlayerFlying": lambda: target in world.flying}
world._ExtraData = lambda target: {"GetExtraData": lambda key: world.extra.get((target, key)),
                                   "SetExtraData": lambda key, value: world.extra.__setitem__((target, key), value) or True}
world._ActorMotion = lambda target: {"GetMotion": lambda: world.velocity.get(target),
                                     "SetPlayerMotion": lambda motion: world.setMotions.append((target, tuple(motion))) or True}

Registry = fdtest.load("Server.EventRegistry")
RopeAndNet = fdtest.load("Server.RopeAndNet")
RopeClimb = fdtest.load("Shared.Rules.RopeClimb")
Blocks = fdtest.load("Shared.Data.Blocks")

ROPE = "arris:rope"


def _near(a, b, eps=1e-9):
    assert len(a) == len(b) and all(abs(x - y) < eps for x, y in zip(a, b)), (a, b)


# ---- 规则 ----

def testJavasNumbers():
    assert RopeClimb.HORIZONTAL_LIMIT == 0.15 and RopeClimb.FALL_LIMIT == 0.15 and RopeClimb.CLIMB_SET == 0.2
    assert abs(RopeClimb.CLIMB_STEP - 0.1176) < 1e-9                         # (0.2 - 0.08) × 0.98
    assert abs(RopeClimb.expectedSpeed("jump") - 2.352) < 1e-9 and RopeClimb.expectedSpeed("fall") == -3.0
    assert RopeClimb.expectedSpeed("sneak") == 0.0


def testHoldingJumpClimbsOneStepWhateverTheSpeedWas():
    for vy in (-0.5, -0.15, 0.0, 0.3):
        _near(RopeClimb.climbMotion((0.0, vy, 0.0), True, False), (0.0, RopeClimb.CLIMB_STEP, 0.0))
    _near(RopeClimb.climbMotion((0.0, -0.4, 0.0), True, True), (0.0, RopeClimb.CLIMB_STEP, 0.0))      # 潜行也按着跳：照样往上


def testSlidingDownIsCappedAndSlowerSpeedsAreKept():
    _near(RopeClimb.climbMotion((0.0, -0.6, 0.0), False, False), (0.0, -0.15, 0.0))
    _near(RopeClimb.climbMotion((0.0, -0.0784, 0.0), False, False), (0.0, -0.0784, 0.0))
    _near(RopeClimb.climbMotion((0.0, 0.42, 0.0), False, False), (0.0, 0.42, 0.0))       # 往上的不管（跳起来的那一下）


def testSneakingStopsTheSlideButNotARise():
    _near(RopeClimb.climbMotion((0.0, -0.3, 0.0), False, True), (0.0, 0.0, 0.0))
    _near(RopeClimb.climbMotion((0.0, 0.2, 0.0), False, True), (0.0, 0.2, 0.0))


def testHorizontalSpeedIsKeptButClamped():
    _near(RopeClimb.climbMotion((0.3, -0.1, -0.2), False, False), (0.15, -0.1, -0.15))
    _near(RopeClimb.climbMotion((0.1, -0.1, -0.05), False, False), (0.1, -0.1, -0.05))


def testOnlyARealChangeIsSent():
    assert not RopeClimb.differs((0.0, -0.0784, 0.0), (0.0, -0.0784, 0.0))
    assert not RopeClimb.differs((0.0, 0.1, 0.0), (0.00005, 0.1, 0.0))
    assert RopeClimb.differs((0.0, -0.3, 0.0), (0.0, -0.15, 0.0))


# ---- 服务端 ----

def _setUp():
    Registry.clearAll()
    Registry.registerHandler("OnEntityInsideBlockServerEvent", match=Blocks.canClimbList)(RopeAndNet.OnEntityInsideClimbable)
    world.players.clear()
    world.entities.clear()
    for table in (world.sneakState, world.extra, world.velocity):
        table.clear()
    world.flying.clear()
    world.setMotions[:] = []
    world.addPlayer("p1")
    world.addEntity("cow", "minecraft:cow")


def _inside(entityId, blockName=ROPE):
    args = {"entityId": entityId, "blockX": 0, "blockY": 64, "blockZ": 0, "blockName": blockName, "cancel": False,
            "slowdownMultiX": 0.0, "slowdownMultiY": 0.0, "slowdownMultiZ": 0.0}
    Registry.dispatch("OnEntityInsideBlockServerEvent", args, blockName)
    return args


def testHoldingJumpInARopeClimbsAtJavasStep():
    _setUp()
    world.extra[("p1", "isJump")] = True
    world.velocity["p1"] = (0.05, -0.0784, 0.0)
    _inside("p1")
    assert len(world.setMotions) == 1
    _near(world.setMotions[0][1], (0.05, RopeClimb.CLIMB_STEP, 0.0))         # 水平速度留着


def testFallingThroughARopeIsSlowedAndSneakingHangs():
    _setUp()
    world.velocity["p1"] = (0.0, -0.5, 0.2)
    _inside("p1")
    _near(world.setMotions[-1][1], (0.0, -0.15, 0.15))
    world.sneakState["p1"] = True
    _inside("p1", "arris:tomatoes_vine_stage2")                              # 绳上的番茄藤也能爬（JE 的 #minecraft:climbable）
    _near(world.setMotions[-1][1], (0.0, 0.0, 0.15))


def testNothingIsSentWhenTheSpeedIsAlreadyRight():
    _setUp()
    world.velocity["p1"] = (0.0, -0.0784, 0.0)                               # 站在绳子底下的地上：重力一刻的量，不用改
    _inside("p1")
    assert world.setMotions == []


def testOnlyPlayersThatAreNotFlyingClimb():
    _setUp()
    world.velocity["cow"] = (0.0, -0.5, 0.0)
    _inside("cow")
    world.flying.add("p1")
    world.velocity["p1"] = (0.0, -0.5, 0.0)
    world.extra[("p1", "isJump")] = True
    _inside("p1")
    assert world.setMotions == []


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
