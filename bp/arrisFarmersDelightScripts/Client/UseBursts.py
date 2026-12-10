# -*- coding: utf-8 -*-
"""UseBursts - 物品用出去时冒的一小撮粒子：喂狗粮 / 马饲料的星星、堆肥桶收东西的绿点（客户端）

服务端（Server/Helpers/Fx.ToAllPlayerBurst）算好每一颗的位置广播给全部客户端，这里按维度过滤、每颗建一个只放一颗的粒子；
位置怎么算在 Shared/Rules/UseBursts.py，粒子的样子在 rp/particles（arris:star、arris:composter_fill）。
进世界头几秒粒子系统还没好时引擎回 0：这一撮就不放了（只是看的）。端点名就是函数名，服务端按名字调用，改名要两边一起改。
"""
from ..QuModLibs.Client import AllowCall
from .Engine import compFactory, levelId
from ..Shared.Rules import UseBursts


@AllowCall
def PlayUseBurst(args):
    if args.get("dimensionId") != compFactory.CreateGame(levelId).GetCurrentDimension():
        return
    particle = args.get("particle")
    if particle not in UseBursts.PARTICLES:
        return
    system = compFactory.CreateParticleSystem(None)
    for pos in args.get("positions") or ():
        system.Create(particle, tuple(float(value) for value in pos))
