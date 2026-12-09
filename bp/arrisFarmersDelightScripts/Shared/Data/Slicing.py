# -*- coding: utf-8 -*-
"""Slicing - 刀切派、蛋糕、南瓜的数据（双端，纯数据）

照 JE：PieBlock（4 口）、CakeBlock（7 口）、战利品修饰器 slicing_*.json 与 scavenging_pumpkin.json。
"""
PIE_BITES = 4       # 一个派 4 块（JE PieBlock.getMaxBites）
CAKE_BITES = 7      # 一整块蛋糕 7 片（JE MAX_CAKE_BITES）；基岩版蛋糕的 bite_counter 取 0 到 6

# 派方块 -> 切下来的一片
pieSliceItems = {
    "arris:apple_pie": "arris:apple_pie_slice",
    "arris:chocolate_pie": "arris:chocolate_pie_slice",
    "arris:sweet_berry_cheesecake": "arris:sweet_berry_cheesecake_slice",
    "arris:pumpkin_pie": "arris:pumpkin_pie_slice",
}

CAKE = "minecraft:cake"
CAKE_SLICE = "arris:cake_slice"
# 插了蜡烛的蛋糕：无色加 16 种颜色（JE 的 drops_cake_slice 标签）
CANDLE_CAKES = tuple(
    "minecraft:%scandle_cake" % color
    for color in ("", "white_", "orange_", "magenta_", "light_blue_", "yellow_", "lime_", "pink_", "gray_",
                  "light_gray_", "cyan_", "purple_", "blue_", "brown_", "green_", "red_", "black_"))

PUMPKIN = "minecraft:pumpkin"
PUMPKIN_SLICE = "arris:pumpkin_slice"
PUMPKIN_SLICES = 4

# 刀切下的那一片从哪、带着什么初速出来（初速的单位同 JE 的 setDeltaMovement：每刻几格；位置是离方块角的距离，占方块边长的比例）：
# 蛋糕（KnifeItem.onCakeInteraction java:107-120 / 93-105）：(已吃口数 × 0.1, 0.2, 0.5)，初速 (-0.05, 0, 0)——往西飞，JE 的蛋糕从西边吃起；
# 插蜡烛的蛋糕写的是 pos.getX()，即已吃口数当 0
CAKE_SLICE_STEP = 0.1
CAKE_SLICE_HEIGHT = 0.2
CAKE_SLICE_MOTION = (-0.05, 0.0, 0.0)
# 派（PieBlock.cutSlice java:167-169）：方块中心 (0.5, 0.3, 0.5)，初速朝玩家那边（玩家面朝方向的反方向）0.15、向上 0.05
PIE_SLICE_AT = (0.5, 0.3, 0.5)
PIE_SLICE_SPEED, PIE_SLICE_UP = 0.15, 0.05

# 刀切下一片派 / 蛋糕的声音 (声音名, 音量, 音调)：FD 的 block.food.slice 就是原版羊毛的破坏声（sounds.json；采样 dig/cloth1-4，基岩版 dig.cloth 同），
# 0.8 / 0.8（PieBlock.cutSlice java:170、KnifeItem.onCakeInteraction java:100 / 117），在方块中心放。原来放的是砧板的刀声（定义自带 1.5 倍）
SLICE_SOUND = ("dig.cloth", 0.8, 0.8)
