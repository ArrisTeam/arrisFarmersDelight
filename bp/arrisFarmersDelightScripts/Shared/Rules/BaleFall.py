# -*- coding: utf-8 -*-
"""BaleFall - 摔在稻草捆、稻米捆上只受两成伤害（双端，纯规则）

JE：HayBlock.fallOn（稻草捆继承它）和 RiceBaleBlock.fallOn 都是 entity.causeFallDamage(fallDistance, 0.2F, 摔落)；
LivingEntity.calculateFallDamage = Mth.ceil((fallDistance - 3.0F - 跳跃提升) * 0.2F)，跳跃提升 = 效果的 amplifier + 1（没有是 0），都用 float 算。
网易：方块 JSON 开 netease:on_before_fall_on 才有 OnBeforeFallOnBlockServerEvent，事件里能改 fallDistance（官方文档：回传浮点）。
引擎拿这个距离算 ceil(距离 − 3 − 跳跃提升)（Strata 知识库 ENGINE_SOUNDS §4.1b 读的 Player::causeFallDamageToActor：自定义方块走基类的 onFallOn，倍率 1.0），
所以把距离换成"引擎照它算出来正好是 JE 的伤害"的那个数：3 + 跳跃提升 + (JE 的伤害 − 0.5)。不用"距离 × 0.2"：原版干草块就是这么做的，
算出来是 ceil(0.2 × 距离 − 3)，和 JE 差得多（摔 10 格 JE 掉 2 点，这样 0 点）。
引擎的式子里还乘着一个没认出来的数（知识库记作 #111），这里当它是 1；游戏内自检 McdkKnifeTest.mcdk_test_bale_fall_* 拿石头作对照量。
"""
import math
import struct

BALES = ("arris:straw_bale", "arris:rice_bale")
MULTIPLIER = 0.2            # HayBlock / RiceBaleBlock 的 0.2F
SAFE_FALL = 3.0             # calculateFallDamage 的 3.0F
JUMP_BOOST = "jump_boost"   # 跳跃提升的效果名（GetAllEffects 的 effectName）


def _f32(value):
    """Java float 的舍入。"""
    return struct.unpack("f", struct.pack("f", value))[0]


def jumpBoostOf(effects):
    """GetAllEffects 给的效果表里的跳跃提升：amplifier + 1，没有是 0（JE 的 getEffect(MobEffects.JUMP)）。"""
    for effect in effects or ():
        if effect.get("effectName") == JUMP_BOOST:
            return int(effect.get("amplifier") or 0) + 1
    return 0


def javaDamage(fallDistance, jumpBoost=0):
    """摔 fallDistance 格到捆上，JE 掉几点血：ceil((fallDistance - 3 - 跳跃提升) * 0.2)，float 运算。"""
    over = _f32(_f32(fallDistance) - _f32(SAFE_FALL) - _f32(float(jumpBoost)))
    return int(math.ceil(_f32(over * _f32(MULTIPLIER))))


def cushioned(fallDistance, jumpBoost=0):
    """交还引擎的摔落距离：摔得不够伤人的原样给（引擎、JE 都不掉血），伤人的换成引擎算出 JE 那个伤害的距离。"""
    damage = javaDamage(fallDistance, jumpBoost)
    if damage <= 0:
        return float(fallDistance)
    return SAFE_FALL + jumpBoost + damage - 0.5
