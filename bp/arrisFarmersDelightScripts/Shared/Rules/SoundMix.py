# -*- coding: utf-8 -*-
"""SoundMix - JE 的音量、音调换成交给引擎放声音的数（双端，纯规则）

引擎放一声：音量 = 声音定义里那个采样自带的 volume × 调用给的音量，音调 = 采样自带的 pitch × 调用给的音调（调用给的音量先钳在 0..1，
Strata 知识库 SOUND_ENGINE.md §0.2）。JE 也一样：听到的 = 调用给的 × JE 的 sounds.json 里采样自带的（原版 1.20.1 AbstractSoundInstance.getVolume /
getPitch，java:77-83）。所以要照 JE 听到的放：调用给的 × JE 采样自带的（JAVA_SAMPLES）÷ 基岩版定义里采样自带的（BUILT_IN）。
BUILT_IN 是这边定义里采样自带的数：
    ambient.cutting_board.knife   本包的刀声，两个采样都是 volume 1.5（rp/sounds/sound_definitions.json）：FD 的 0.8 要给 0.8 / 1.5
    ambient.skillet.addfood       本包的下料声，两个采样都是 volume 2.0：FD 的 0.8 要给 0.4
    ambient.skillet.sizzle、ambient.cooking_pot.boil_soup   本包的嗞嗞声、汤沸声，采样都是 volume 20
    ambient.skillet.attack_*      本包的煎锅打人声（2.0；弱的 1.6、音调 0.9）
    block.lantern.place           原版的挂灯放置声，每个采样 pitch 1.1（原版 sound_definitions.json）；JE 的 block.lantern.place 也是 1.1（JAVA_SAMPLES），
                                  两边抵掉，JE 的数原样给（原来只除基岩版这一份，听到的比 JE 低 1.1 倍）
    game.player.attack.critical   原版的暴击声，每个采样 volume 0.2；JE 的 0.7：给满 1 也只有 0.2，补不回来
JAVA_SAMPLES 是 JE 的 sounds.json 里自带数的原版事件（本包 FD 自己的事件都不带数）：只列这边放到的、和基岩版定义不一样或要抵掉的那几条；
同一个事件里一部分采样另带音调的（axe.strip 一半是 0.85、bucket.empty 一个是 0.9）这边做不到，只照音量。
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
    "game.player.attack.critical": (0.2, 1.0),
}
# JE 原版 1.20.1 assets/minecraft/sounds.json：基岩版声音名 -> 对应的 JE 事件每个采样自带的 (音量, 音调)
JAVA_SAMPLES = {
    "block.lantern.place": (1.0, 1.1),                  # block.lantern.place：lantern/place1-6 各 pitch 1.1
    "dig.nether_brick": (0.8, 1.0),                     # block.nether_bricks.break：nether_bricks/break1-6 各 volume 0.8
    "break.bamboo_wood_hanging_sign": (0.8, 1.0),       # block.bamboo_wood_hanging_sign.break：break1-4 各 volume 0.8
    "step.bamboo_wood_hanging_sign": (0.7, 1.1),        # block.bamboo_wood_hanging_sign.hit：step1-4 各 volume 0.7、pitch 1.1
    "step.nether_wood_hanging_sign": (0.8, 1.0),        # block.nether_wood_hanging_sign.hit：step1-4 各 volume 0.8
    "use.wood": (0.9, 1.0),                             # item.axe.strip：八个采样都是 volume 0.9（其中四个另带 pitch 0.85，做不到）
    "game.player.attack.critical": (0.7, 1.0),          # entity.player.attack.crit：crit1-3 各 volume 0.7
}
# 只给模型动画放的定义 -> (每个采样的音量, 各档音调)。厨锅烧着时的水沸声：JE CookingPotBlock.animateTick（java:183-196）的
# block.cooking_pot.boil（FD sounds.json：boil_water1-2），音量 0.5、音调 nextFloat() * 0.2 + 0.9——[0.9, 1.1) 切五段等概率，每段取平均；
# 锅里有煮好的菜时同一处换成 block.cooking_pot.boil_soup（boil_soup1-3），数一样（对照表 C-234）。站点自己放的汤沸声是另一条定义
# ambient.cooking_pot.boil_soup（采样自带 20，见 BUILT_IN），不动它
MODEL_ONLY = {
    "ambient.cooking_pot.boil": (0.5, (0.92, 0.96, 1.0, 1.04, 1.08)),
    "ambient.cooking_pot.boil_soup_classic": (0.5, (0.92, 0.96, 1.0, 1.04, 1.08)),
}


PITCH_RANGE = (0.5, 2.0)                      # JE 听到的音调夹在这里面（SoundEngine.calculatePitch）


def engineArgs(name, volume, pitch):
    """JE 里调用这一声给的 (音量, 音调) -> 交给 PlayCustomMusic 的 (音量, 音调)：先乘 JE 采样自带的（JE 听到的），音调照 JE 的客户端钳在 0.5 ~ 2，
    再除基岩版定义里采样自带的。引擎把调用的音量钳在 0..1，这里先钳好（JE 里大于 1 的音量也只是更远听得到）。"""
    javaVolume, javaPitch = JAVA_SAMPLES.get(name, (1.0, 1.0))
    builtVolume, builtPitch = BUILT_IN.get(name, (1.0, 1.0))
    heardPitch = min(PITCH_RANGE[1], max(PITCH_RANGE[0], float(pitch) * javaPitch))
    return min(1.0, float(volume) * javaVolume / builtVolume), heardPitch / builtPitch
