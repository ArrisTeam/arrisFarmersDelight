# -*- coding: utf-8 -*-
# runner: both
"""JE 的音量、音调换成引擎的数（Shared/Rules/SoundMix.py），以及服务端放一声到客户端放出来的来回（Server/Helpers/Fx.ToAllPlayerPlaySound -> Client/Endpoints.OnPlaySound）。

引擎放一声：音量 = 声音定义里采样自带的 volume × 调用给的音量，音调同理（Strata 知识库 SOUND_ENGINE.md §0.2）。本包刀声的采样自带 1.5、下料声 2.0：
JE 的数要除掉那一份，听到的才是 JE 的数。JE 自己也一样乘采样自带的数（原版 1.20.1 AbstractSoundInstance.getVolume / getPitch），
原版事件在 JE 的 sounds.json 里自带数的（挂灯放置声音调 1.1、下界砖破坏声音量 0.8……）JE 听到的就带着它：照 JE 听到的放。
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
# JE 原版 1.20.1 assets/minecraft/sounds.json 里这几个事件每个采样自带的 (音量, 音调)，左边是这边放的基岩版声音名（照抄，核对 SoundMix.JAVA_SAMPLES）
JAVA_SAMPLED = {
    "block.lantern.place": (1.0, 1.1),                  # block.lantern.place：lantern/place1-6 各 "pitch": 1.1
    "dig.nether_brick": (0.8, 1.0),                     # block.nether_bricks.break：nether_bricks/break1-6 各 "volume": 0.8
    "break.bamboo_wood_hanging_sign": (0.8, 1.0),       # block.bamboo_wood_hanging_sign.break：break1-4 各 "volume": 0.8
    "step.bamboo_wood_hanging_sign": (0.7, 1.1),        # block.bamboo_wood_hanging_sign.hit：step1-4 各 "volume": 0.7、"pitch": 1.1
    "step.nether_wood_hanging_sign": (0.8, 1.0),        # block.nether_wood_hanging_sign.hit：step1-4 各 "volume": 0.8
    "use.wood": (0.9, 1.0),                             # item.axe.strip：八个采样都是 "volume": 0.9，其中四个另带 "pitch": 0.85（这边做不到）
    "game.player.attack.critical": (0.7, 1.0),          # entity.player.attack.crit：crit1-3 各 "volume": 0.7
}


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


def testTheVanillaEntriesCarryWhatTheVanillaDefinitionsCarry():
    """BUILT_IN 里原版的那几条（基岩版原版定义里采样自带的数）和 JAVA_SAMPLES 里的每一条声音名，都照本机最新的原版资源包核对：
    基岩版的采样自带什么，BUILT_IN 就写什么（不写是 1 / 1）。"""
    assert Mix.JAVA_SAMPLES == JAVA_SAMPLED, "JE 的采样数照抄（来源见 JAVA_SAMPLED 的注释）"
    if VANILLA is None:
        print("（本机没有原版资源包：原版定义自带的数没查）")
        return
    vanilla = _definitions(VANILLA)
    own = _definitions(os.path.join(fdtest.ROOT, "rp", "sounds", "sound_definitions.json"))
    for name in sorted(set(Mix.JAVA_SAMPLES) | set(name for name in Mix.BUILT_IN if name not in own)):
        values = set((float(sample.get("volume", 1.0)), float(sample.get("pitch", 1.0))) for sample in _samples(vanilla[name]))
        assert values == set([Mix.BUILT_IN.get(name, (1.0, 1.0))]), (name, values)


def testVanillaSoundsAreHeardAsJavaHearsThem():
    """JE 听到的 = 调用给的 × JE 的 sounds.json 里采样自带的；这边听到的 = 交给引擎的 × 基岩版定义里采样自带的。两边自带的一样（挂灯放置声都是音调 1.1）
    就原样给，不一样（下界砖破坏声 JE 0.8、基岩版 1.0）就补上差的那一份。原来 BUILT_IN 把挂灯放置声的 1.1 除掉了，听到的比 JE 低 1.1 倍。"""
    for name, (javaVolume, javaPitch) in sorted(JAVA_SAMPLED.items()):
        builtVolume, builtPitch = Mix.BUILT_IN.get(name, (1.0, 1.0))
        for volume, pitch in ((1.0, 0.8), (0.5, 1.0), (0.25, 1.3)):
            given = Mix.engineArgs(name, volume, pitch)
            want = min(1.0 * builtVolume, volume * javaVolume), min(2.0, max(0.5, pitch * javaPitch))
            assert abs(given[0] * builtVolume - want[0]) < 1.0e-9 and abs(given[1] * builtPitch - want[1]) < 1.0e-9, (name, volume, pitch, given)
    volume, pitch = Mix.engineArgs("block.lantern.place", 1.0, 0.8)
    assert volume == 1.0 and abs(pitch * 1.1 - 0.88) < 1.0e-12, "煎锅放下来：JE 的 LANTERN_PLACE 1.0 / 0.8，听到的音调 0.8 × 1.1"
    assert Mix.engineArgs("game.player.attack.critical", 1.0, 1.0) == (1.0, 1.0), "暴击声：JE 听到 0.7，基岩版采样只有 0.2，给满 1 也只有 0.2"


def testWhatTheEngineMultipliesBackIsWhatJavaSays():
    assert Mix.engineArgs("ambient.cutting_board.knife", 0.8, 1.0) == (0.8 / 1.5, 1.0)
    assert Mix.engineArgs("ambient.skillet.addfood", 0.8, 1.0) == (0.4, 1.0)
    volume, pitch = Mix.engineArgs("block.lantern.place", 0.5, 1.0)
    assert volume == 0.5 and abs(pitch - 1.0) < 1.0e-12, "两边的采样都自带 1.1：原样给"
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
    assert lantern["volume"] == 0.5 and abs(lantern["pitch"] - 1.0) < 1.0e-12, "只给了音量：音调按 1"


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
