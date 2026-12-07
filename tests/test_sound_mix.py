# -*- coding: utf-8 -*-
# runner: both
"""JE 的音量、音调换成引擎的数（Shared/Rules/SoundMix.py），以及服务端放一声到客户端放出来的来回（Server/Helpers/Fx.ToAllPlayerPlaySound -> Client/Endpoints.OnPlaySound）。

引擎放一声：音量 = 声音定义里采样自带的 volume × 调用给的音量，音调同理（Strata 知识库 SOUND_ENGINE.md §0.2）。本包刀声的采样自带 1.5、下料声 2.0，
原版挂灯放置声每个采样自带音调 1.1：JE 的数要除掉那一份，听到的才是 JE 的数。
"""
from __future__ import print_function

import io
import json
import os

import boardclient
import fakeengine
import fdtest

world = fakeengine.install()
Mix = fdtest.load("Shared.Rules.SoundMix")
Fx = fdtest.load("Server.Helpers.Fx")
Endpoints = fdtest.load("Client.Endpoints")
engine = boardclient.engine

VANILLA = fdtest.vanilla("sounds", "sound_definitions.json")      # 本机最新的原版资源包里的（tools/vanilla_pack.py）；没有游戏目录是 None


def _definitions(path):
    data = json.load(io.open(path, encoding="utf-8"))
    return data.get("sound_definitions", data)


def _samples(definition):
    return [sample if isinstance(sample, dict) else {"name": sample} for sample in definition["sounds"]]


def _heard(volume, pitch, name):
    """JE 的 (volume, pitch) 经 SoundMix 交给引擎，引擎再乘上每个采样自带的数：听到的。"""
    given = Mix.engineArgs(name, volume, pitch)
    return [(given[0] * sample.get("volume", 1.0), given[1] * sample.get("pitch", 1.0))
            for sample in _samples(_definitions(os.path.join(fdtest.ROOT, "rp", "sounds", "sound_definitions.json"))[name])]


def testTheKnifeAndTheAddFoodSoundsCarryTheVolumeTheTableSays():
    own = _definitions(os.path.join(fdtest.ROOT, "rp", "sounds", "sound_definitions.json"))
    for name in ("ambient.cutting_board.knife", "ambient.skillet.addfood"):
        volume, pitch = Mix.BUILT_IN[name]
        samples = _samples(own[name])
        assert samples and all(sample.get("volume", 1.0) == volume and sample.get("pitch", 1.0) == pitch for sample in samples), name


def testEveryOwnDefinitionThatCarriesItsOwnVolumeOrPitchIsInTheOneTable():
    """本包的声音定义里，采样自带音量 / 音调（不是 1）的每一条都在 BUILT_IN 里、数一样：全包放声音只经这一张表除回去，
    原来砧板、煎锅、炉灶、厨锅各抄一份，煎锅那份漏了挂灯放置声的音调。"""
    own = _definitions(os.path.join(fdtest.ROOT, "rp", "sounds", "sound_definitions.json"))
    for name, definition in sorted(own.items()):
        values = set((sample.get("volume", 1.0), sample.get("pitch", 1.0)) for sample in _samples(definition)) if definition.get("sounds") else set()
        if name in Mix.MODEL_ONLY:                 # 只给模型动画放：JE 的音量写死、音调拆成几档变体，这里核对的是 MODEL_ONLY 那一行
            volume, pitches = Mix.MODEL_ONLY[name]
            assert values == set((volume, pitch) for pitch in pitches) and name not in Mix.BUILT_IN, name
            continue
        if values and values != set([(1.0, 1.0)]):
            assert len(values) == 1, "一条定义里的采样不一样，除不回去：" + name
            assert Mix.BUILT_IN.get(name) == values.pop(), name


def testTheLanternPlaceSoundCarriesTheVanillaPitch():
    if VANILLA is None:
        print("（本机没有原版资源包：挂灯放置声的音调没查）")
        return
    samples = _samples(_definitions(VANILLA)["block.lantern.place"])
    assert samples and all(sample.get("pitch", 1.0) == Mix.BUILT_IN["block.lantern.place"][1] for sample in samples)


def testWhatTheEngineMultipliesBackIsWhatJavaSays():
    assert Mix.engineArgs("ambient.cutting_board.knife", 0.8, 1.0) == (0.8 / 1.5, 1.0)
    assert Mix.engineArgs("ambient.skillet.addfood", 0.8, 1.0) == (0.4, 1.0)
    volume, pitch = Mix.engineArgs("block.lantern.place", 0.5, 1.0)
    assert volume == 0.5 and abs(pitch - 1.0 / 1.1) < 1.0e-12
    assert Mix.engineArgs("dig.wood", 1.0, 0.8) == (1.0, 0.8), "定义里什么都不自带的声音原样给"
    for volume, pitch in ((0.8, 1.0), (0.4, 0.75)):
        heard = _heard(volume, pitch, "ambient.cutting_board.knife")
        assert all(abs(got[0] - volume) < 1.0e-12 and abs(got[1] - pitch) < 1.0e-12 for got in heard), heard


def testThePitchIsClampedLikeJavasClientDoes():
    """JE 的客户端放声音时把音调钳在 0.5 ~ 2（原版 1.20.1 SoundEngine.calculatePitch，java:554-556）：炉灶拿铲子灭火的 2.6 ± 0.8 听到的几乎都是 2，
    烂番茄扔出去的 0.4 / (r × 0.4 + 0.8) 听到的都是 0.5。先钳再除定义自带的。"""
    assert Mix.engineArgs("random.fizz", 0.5, 3.4) == (0.5, 2.0) and Mix.engineArgs("random.fizz", 0.5, 1.8) == (0.5, 1.8)
    assert Mix.engineArgs("random.bow", 0.5, 1.0 / 3) == (0.5, 0.5)
    volume, pitch = Mix.engineArgs("ambient.skillet.attack_weak", 0.8, 0.3)
    assert abs(volume - 0.5) < 1e-12 and abs(pitch - 0.5 / 0.9) < 1e-12, "先钳成 0.5，再除定义自带的 0.9"


def testTheServerSendsOnlyWhatWasAskedFor():
    world.soundArgs[:] = []
    Fx.ToAllPlayerPlaySound(0, (1.5, 2.5, 3.5), "random.pop")
    Fx.ToAllPlayerPlaySound(0, (1.5, 2.5, 3.5), "dig.wood", 1.0, 0.8)
    Fx.ToAllPlayerPlaySound(1, (1.5, 2.5, 3.5), "ambient.cutting_board.knife", 0.8, 1.0)
    Fx.ToAllPlayerPlaySound(0, (1.5, 2.5, 3.5), "block.lantern.place", volume=0.5)
    plain, wood, knife, lantern = world.soundArgs
    assert plain == {"soundName": "random.pop", "pos": (1.5, 2.5, 3.5), "dimensionId": 0}, "不给音量 / 音调：载荷和原来一样"
    assert (wood["volume"], wood["pitch"]) == (1.0, 0.8)
    assert knife["dimensionId"] == 1 and knife["volume"] == 0.8 / 1.5 and knife["pitch"] == 1.0
    assert lantern["volume"] == 0.5 and lantern["pitch"] == 1.0 / 1.1, "只给了音量：音调按 1"


def testASoundForOnePlayerGoesOnlyToThatPlayerWithTheSameMixing():
    """JE 的 playLocalSound（手持煎锅的嗞嗞）只有本人听得到：ToPlayerPlaySound 只发给他，音量音调和广播的一样经 SoundMix。"""
    heard = []
    original = Fx.Call
    Fx.Call = lambda target, endpoint, data=None: heard.append((target, endpoint, data))
    try:
        Fx.ToPlayerPlaySound("p7", 0, (1.5, 64.0, 2.5), "ambient.skillet.sizzle", 0.4, 0.95)
        Fx.ToPlayerPlaySound("p7", 0, (1.5, 64.0, 2.5), "random.pop")
    finally:
        Fx.Call = original
    (target, endpoint, mixed), (_t, _e, plain) = heard
    assert (target, endpoint) == ("p7", "OnPlaySound") and _t == "p7"
    assert mixed["soundName"] == "ambient.skillet.sizzle" and mixed["pos"] == (1.5, 64.0, 2.5) and mixed["dimensionId"] == 0
    assert abs(mixed["volume"] - 0.4 / 20.0) < 1e-12 and abs(mixed["pitch"] - 0.95) < 1e-12, "定义自带 20 倍：交给引擎 0.4 / 20"
    assert plain == {"soundName": "random.pop", "pos": (1.5, 64.0, 2.5), "dimensionId": 0}


def testTheClientPlaysItAtTheVolumeAndPitchItIsGiven():
    engine.reset()
    Endpoints.OnPlaySound({"soundName": "dig.wood", "pos": (1.5, 2.5, 3.5), "dimensionId": 0, "volume": 0.4, "pitch": 0.8})
    Endpoints.OnPlaySound({"soundName": "random.pop", "pos": (4.5, 5.5, 6.5), "dimensionId": 0})
    assert engine.played == [("dig.wood", 0.4, 0.8), ("random.pop", 1, 1)] and engine.playedAt == [(1.5, 2.5, 3.5), (4.5, 5.5, 6.5)]
    Endpoints.OnPlaySound({"soundName": "dig.wood", "pos": (1.5, 2.5, 3.5), "dimensionId": 1, "volume": 0.4, "pitch": 0.8})
    assert len(engine.played) == 2, "别的维度的声音丢掉"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
