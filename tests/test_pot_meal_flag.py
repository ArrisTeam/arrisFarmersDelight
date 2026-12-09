# -*- coding: utf-8 -*-
# runner: both
"""经典玩法的厨锅告诉方块实体模型"锅里有没有煮好的菜"（Server/CookingPot.syncMealFlag，对照表 C-234）：烧着时有菜放汤沸声、没有放水沸声
（JE CookingPotBlock.animateTick：getMeal() 不空换 boil_soup）。旗存在方块实体数据 mealEnable 里（1.0 / 0.0），变了才广播
variable.mod_meal（Call("*", "SetEntityBlockMolang", ...)）；锅每一步（OnCookingPotTick）看一眼预览槽，谁改的都跟得上。引擎是 potfake.py 里的假的。
"""
from __future__ import print_function

import potkit as K
from potkit import BOWL, POT, SAUCE, fake

CookingPot = K.CookingPot


def _pushes():
    """发给客户端的 mod_meal：[(坐标, 值)]。"""
    return [(tuple(args[0]["blockPos"]), args[0]["molang"]) for target, name, args in fake.calls
            if name == "SetEntityBlockMolang" and args[0]["name"] == "variable.mod_meal"]


def _tick():
    """锅的一步：真的 OnCookingPotTick（节拍器按真实时间放行，这里把这口锅的下一拍拨到过去，每次都放行）。"""
    fake.world.time += 0.2
    CookingPot._pacer._next[(0, POT)] = 0.0
    CookingPot.OnCookingPotTick({"dimension": 0, "posX": POT[0], "posY": POT[1], "posZ": POT[2]})


def testTheFlagFollowsThePreviewSlotAndIsSentOnlyWhenItChanges():
    manager, data = K.setup()
    del fake.calls[:]
    _tick()
    assert data["mealEnable"] == 0.0 and _pushes() == [(POT, 0.0)], "锅里没菜：记 0（以前没有这个键，第一步补上并发一次）"
    _tick()
    assert _pushes() == [(POT, 0.0)], "没变不再发"
    K.setMeal(SAUCE, 3, data)
    _tick()
    assert data["mealEnable"] == 1.0 and _pushes() == [(POT, 0.0), (POT, 1.0)], "煮好了：换汤沸声"
    fake.setContainer(POT, 6, BOWL, 3)              # 碗来了，三份都装碗转进产出格：锅里没菜了
    _tick()
    assert K.preview() == {} and data["mealEnable"] == 0.0 and _pushes()[-1] == (POT, 0.0)


def testAPotPlacedWithAMealSaysSoAtItsFirstStep():
    manager, data = K.setup()
    K.setMeal(SAUCE, 2, data)                      # 带着菜的锅放下（CookingPotItem.attachPending 写进预览槽）
    del fake.calls[:]
    _tick()
    assert _pushes() == [(POT, 1.0)] and data["mealEnable"] == 1.0


if __name__ == "__main__":
    raise SystemExit(K.dgtest.run(globals()))
