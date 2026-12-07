# -*- coding: utf-8 -*-
"""SoundMix - JE 的音量、音调换成交给引擎放声音的数（双端，纯规则）

引擎放一声：音量 = 声音定义里那个采样自带的 volume × 调用给的音量，音调 = 采样自带的 pitch × 调用给的音调（调用给的音量先钳在 0..1，
Strata 知识库 SOUND_ENGINE.md §0.2）。JE 的声音事件不带这些数，所以定义里自带了数的声音，调用要把那一份除掉，听到的才是 JE 的音量 / 音调：
    ambient.cutting_board.knife   本包的刀声，两个采样都是 volume 1.5（rp/sounds/sound_definitions.json）：FD 的 0.8 要给 0.8 / 1.5
    ambient.skillet.addfood       本包的下料声，两个采样都是 volume 2.0：FD 的 0.8 要给 0.4
    ambient.skillet.sizzle、ambient.cooking_pot.boil_soup   本包的嗞嗞声、汤沸声，采样都是 volume 20
    ambient.skillet.attack_*      本包的煎锅打人声（2.0；弱的 1.6、音调 0.9）
    block.lantern.place           原版的挂灯放置声，每个采样 pitch 1.1（原版 sound_definitions.json）：JE 的 LANTERN_PLACE 音调 1.0 要给 1 / 1.1
服务端放的（Server/Helpers/Fx，给了音量或音调才除）、站点里砧板 / 煎锅 / 炉灶放的（Compat/Diegesis 的 BoardFx / PanFx / GrillFx）都经 engineArgs；
厨锅站点（Compat/Diegesis/PotSceneFx）不经这里，它的声音表里写死了除回去的倍数（沸腾、嗞嗞 0.05 = 1 / 20，下料 0.5 = 1 / 2）：
这几条定义的音量改了，站点听到的就变了。全包放声音的地方由 tests/test_sound_call_sites.py 一处一处扫（不给 JE 的数就放自带音量的定义、
绕过 Fx 发 OnPlaySound、客户端放声不经这里又没写理由、站点的倍数表和 BUILT_IN 对不上，都会报）。
JE 的客户端放声音时把音调钳在 0.5 ~ 2（原版 1.20.1 SoundEngine.calculatePitch，java:554-556）：这里先照钳，再除定义自带的那一份
（炉灶拿铲子灭火的那一声 JE 写的是 2.6 ± 0.8，听到的几乎都是 2；烂番茄扔出去的 0.33 ~ 0.5 听到的都是 0.5）。
MODEL_ONLY 是只由方块实体模型的动画放的定义（rp/entity/cooking_pot.json 的 sound_effects）：动画传不了音量音调（Strata 知识库
ANIMATION_EFFECTS.md §5.1：音量音调全看定义），JE 的数直接写进定义——音量写死，JE 每声随机的音调拆成几档等概率的变体。脚本不放它们。
改了声音定义里的 volume / pitch 要同步改这里（tests/test_sound_mix.py 对着 rp 里本包的每一条核对）。
"""
BUILT_IN = {                                  # 声音名 -> (每个采样自带的音量, 每个采样自带的音调)
    "ambient.cutting_board.knife": (1.5, 1.0),
    "ambient.skillet.addfood": (2.0, 1.0),
    "ambient.skillet.sizzle": (20.0, 1.0),
    "ambient.skillet.attack_strong": (2.0, 1.0),
    "ambient.skillet.attack_weak": (1.6, 0.9),
    "ambient.cooking_pot.boil_soup": (20.0, 1.0),
    "block.lantern.place": (1.0, 1.1),
}
# 只给模型动画放的定义 -> (每个采样的音量, 各档音调)。厨锅烧着时的水沸声：JE CookingPotBlock.animateTick（java:183-196）的
# block.cooking_pot.boil（FD sounds.json：boil_water1-2），音量 0.5、音调 nextFloat() * 0.2 + 0.9——[0.9, 1.1) 切五段等概率，每段取平均
MODEL_ONLY = {
    "ambient.cooking_pot.boil": (0.5, (0.92, 0.96, 1.0, 1.04, 1.08)),
}


PITCH_RANGE = (0.5, 2.0)                      # JE 听到的音调夹在这里面（SoundEngine.calculatePitch）


def engineArgs(name, volume, pitch):
    """JE 里这一声的 (音量, 音调) -> 交给 PlayCustomMusic 的 (音量, 音调)。引擎把调用的音量钳在 0..1，这里先钳好（JE 里大于 1 的音量也只是更远听得到）；
    音调先照 JE 的客户端钳在 0.5 ~ 2。"""
    builtVolume, builtPitch = BUILT_IN.get(name, (1.0, 1.0))
    heardPitch = min(PITCH_RANGE[1], max(PITCH_RANGE[0], float(pitch)))
    return min(1.0, float(volume) / builtVolume), heardPitch / builtPitch
