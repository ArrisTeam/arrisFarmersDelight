# -*- coding: utf-8 -*-
"""Fx - 声音、粒子、方块实体 molang 的广播（服务端 → 全体客户端）

都是单次 Call("*") 广播，由客户端按维度过滤（见 Client/Endpoints.py）：
比在服务端给每个玩家建一次维度组件查询要便宜。只给一个人听的声音走 ToPlayerPlaySound（JE 的 playLocalSound 不一定是这种：
手持煎锅的嗞嗞在别人的客户端里也放，见 Server/SkilletHand._sizzle）。
发给客户端的 OnPlaySound 只经这里（tests/test_sound_call_sites.py 守着）：本包自带音量的声音不给 JE 的数就按定义的原值放。
"""
from .Engine import Call
from ...Shared.Rules import SoundMix


def _payload(dimensionId, pos, soundName, volume, pitch):
    payload = {"soundName": soundName, "pos": pos, "dimensionId": dimensionId}
    if volume is not None or pitch is not None:
        payload["volume"], payload["pitch"] = SoundMix.engineArgs(soundName, 1.0 if volume is None else volume, 1.0 if pitch is None else pitch)
    return payload


def ToAllPlayerPlaySound(dimensionId, pos, soundName, volume=None, pitch=None):
    """在 pos 放一声。不给 volume / pitch 就按声音定义原样；给了的是 JE 里这一声的数，定义里自带音量 / 音调的声音（Shared/Rules/SoundMix）
    在这里除掉那一份，各客户端听到的就是 JE 的数。"""
    Call("*", "OnPlaySound", _payload(dimensionId, pos, soundName, volume, pitch))


def ToPlayerPlaySound(playerId, dimensionId, pos, soundName, volume=None, pitch=None):
    """只有 playerId 一个人听得到的一声，音量音调和 ToAllPlayerPlaySound 一样经 SoundMix。"""
    Call(playerId, "OnPlaySound", _payload(dimensionId, pos, soundName, volume, pitch))


def ToAllPlayerCrumbs(dimensionId, blockPos, itemName):
    """砧板切了一件 itemName：方块中心上方飞出几颗它颜色的碎屑（FD 的 spawnCuttingParticles，放什么样在 Client/Endpoints.py）。"""
    Call("*", "PlayCrumbs", {"dimensionId": dimensionId, "blockPos": blockPos, "itemName": itemName})


def ToAllPlayerBurst(dimensionId, particle, positions):
    """一小撮粒子：particle 在 positions 的每一处各放一颗（喂狗粮 / 马饲料的星星、堆肥桶的堆肥粒子；位置在 Shared/Rules/UseBursts，放什么样在 Client/UseBursts.py）。"""
    Call("*", "PlayUseBurst", {"dimensionId": dimensionId, "particle": particle, "positions": [[float(value) for value in pos] for pos in positions]})


def ToAllPlayerBlockCrumbs(dimensionId, burst):
    """JE 的 sendParticles(BLOCK, …)：盛菜、吃 / 切派、收菌落时飞的方块碎屑。burst 是 Shared/Rules/BlockCrumbs.burst 给的（None 不发），
    放什么样在 Client/Endpoints.PlayBlockCrumbs。"""
    if burst is None:
        return
    payload = dict(burst)
    payload["dimensionId"] = dimensionId
    Call("*", "PlayBlockCrumbs", payload)


def ToAllPlayerGrowthParticle(pos):
    """骨粉 / 作物生长的绿色粒子。"""
    Call("*", "PlayParticle", pos)


def ToAllPlayerBlockMolang(blockPos, name, value):
    """设置所有客户端上该方块实体的 molang 变量（name 形如 "variable.mod_heat"）。"""
    Call("*", "SetEntityBlockMolang", {"molang": value, "blockPos": blockPos, "name": name})
