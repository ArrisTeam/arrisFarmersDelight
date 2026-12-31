# -*- coding: utf-8 -*-
"""DropPoseClientLink - 联动步骤 drops（客户端）：前置包格子里的砧板照抬高过的手持几何重登一次摆法

前置包的格子（背包、创造目录……）把物品画成掉落物，偏心的模组方块各登一份摆法（它的 Shared/DropPose.register），
砧板那一行在它的 Vanilla/Client/ModBlockShapes.dropPoses 里，是照贴底的旧几何量的（offset 的 y 是 -0.25）。
掉落物画的是 client_entity 里叫 default 的几何，现在那是抬高 HAND_LIFT 像素的一份（rp/models/entity/cutting_board_hand.geo.json：
手里、地上才不吊在下面），照旧的摆法格子里的砧板偏到右下（测的人量过：右 3.5、下 5.5 像素）。offset 的单位是缩放后的模型棱长
（一格 16 像素），y 再往下挪 HAND_LIFT / 16 就回到格心（测的人在游戏里验过 -0.71875）。
同一个名字后登的盖掉先登的；前置包那一行在它的客户端模块（Vanilla/Client/VanillaClient）导入时登，这一步在 LoadClientAddonScriptsAfter 才跑，
总在它后面，所以前置包不用改。（QuModLibs 在加载器系统头一次 Update 里导入各包登记的客户端模块，两个包挂在这个事件上的监听都是那时才挂上的、
游戏里都收得到，所以事件来的时候前置包那一行已经登过了；这一处先后没在游戏里单独量过。）
条件是接口的 BOARD_DROPS（它和 registerDropPose 从前置包 1.0.14 起一起有，格子里画掉落物也是那时才有；老的没有，这一步 skipped、什么都不登）。
两份几何的高度差、HAND_LIFT 和登的 offset 由 tests/test_cutting_board_model.py 绑在一起；前置包那一行还是不是 FLUSH / SCALE 也在那里核（找得到前置包工程时）。
"""
NAME = "arris:cutting_board"
HAND_LIFT = 7.5                    # 手里那份几何比世界里的砧板高几像素（两份几何每一块 origin 的 y 之差）
SCALE = 1.13                       # 这个和 FLUSH 照前置包那一行（贴底的旧几何量的）
FLUSH = (0.5, -0.25, -0.5)


def pose():
    """登给前置包的摆法（registerDropPose 的关键字参数）：前置包那一行，y 再往下挪抬高的那一段。"""
    x, y, z = FLUSH
    return {"lying": True, "scale": SCALE, "offset": (x, y - HAND_LIFT / 16.0, z)}


def link(ctx):
    ctx.api.registerDropPose(NAME, **pose())
