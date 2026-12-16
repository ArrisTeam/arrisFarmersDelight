# -*- coding: utf-8 -*-
# runner: both
"""厨锅的烹饪（Server/HandCooking.py + Helpers/PotContainer.py + Compat/Diegesis/PotLogic.py）：手放的料等勺子、搅出来的整批、
星星多送的份数、FD 原样一份一份煮、不煮时进度往回掉、成品放不下、余料交给厨师、经验、两项配置。引擎是 potfake.py 里的假的。"""
from __future__ import print_function

import random as realRandom

import prereq  # noqa: F401 - 前置包不在这个仓库里：旁边没有它就跳过（tests/prereq.py）
import dgtest
import fdtest
import potkit as K
from optkit import Config
from potkit import BOWL, POT, SAUCE, TOMATO, fake

HandCooking = K.HandCooking
PotCooking = HandCooking.PotCooking
COCOA = ("minecraft:milk_bucket", "minecraft:sugar", "minecraft:cocoa_beans")
SAUCE_ID = "farmersdelight:cooking/tomato_sauce"         # 煮出来的份数按用的那条配方的 id 记（Helpers/PotUsed，JE 的 usedRecipeTracker）


def _hand():
    return HandCooking.handOf(0, POT)


def _tomatoes(each):
    """漏斗放进来的番茄：0、1 号格各 each 个（番茄酱每份要两格各 1 个，所以是 each 份）。"""
    fake.setContainer(POT, 0, TOMATO, each)
    fake.setContainer(POT, 1, TOMATO, each)


def _cocoa(manager=None):
    """热可可的一整套料放进锅：牛奶桶、糖、两个可可豆（各占一格）；manager 有值时经站点放（算手放的），没有就直接写进容器。"""
    if manager is None:
        for index, name in enumerate(COCOA + (COCOA[2],)):
            fake.setContainer(POT, index, name, 1)
        return
    for index, name in enumerate(COCOA + (COCOA[2],)):
        K.feed(manager, name, 1, slotIndex=index)


def testFoodTheCookPutInWaitsForTheSpoonThenTheStirredBatchComesOutTogether():
    manager, data = K.setup()
    K.feed(manager, TOMATO, 16)
    K.run(manager, 20.0)
    hand = _hand()
    assert K.preview() == {} and hand.mode == PotCooking.WAITING and hand.clock.cookTime == 0.0, "没人搅：手放的料不煮"
    assert hand.batch == 8 and data["handsOnByHand"] is True, "整批 8 份在等；料是手放的随锅存档"
    K.effects()
    K.run(manager, 20.0, stir=True)
    assert K.preview()["count"] == 8, "搅着煮：整批 8 份同时出锅（一份 5 秒，批大了慢：5 / (1.5 / sqrt 8) 约 9.4 秒）"
    assert data["potUsedRecipes"] == {SAUCE_ID: 8} and data["potUsed"] is None, "煮了几份按用的那条配方记下来（给经验用）"
    assert K.effects() == [("served", {"grade": 1, "bonus": 0})], "只开着 1 颗星：评 1 星，不多送"
    assert K.shape(K.cells()) == [None] * 6 and hand.served == 1 and hand.mode == PotCooking.WAITING
    assert [m for m in fake.multi if m[1] == "OnPotLook"] == [], "世界外观广播默认关着：什么也不发"


def testThreeOpenStarsLetAGoodStirBringBonusServings():
    manager, data = K.setup()
    HandCooking.addMade("a", SAUCE, 40)
    K.feed(manager, TOMATO, 16)
    K.run(manager, 20.0, stir=True)
    assert K.preview()["count"] == 12, "8 份 + 3 星多送 4 份"
    assert K.effects() == [("served", {"grade": 3, "bonus": 4})]
    assert data["potUsedRecipes"] == {SAUCE_ID: 8}, "多送的份数不算煮出来的，不多给经验"


def testFoodThatCameInWithoutTheCookIsCookedTheOldWayOneServingEveryFiveSeconds():
    manager, data = K.setup()
    _tomatoes(8)                                 # 漏斗放进来的
    K.alone(21.0)
    hand = _hand()
    assert hand.mode == PotCooking.FD_WAY and hand.clock.byHand is False
    assert K.preview()["count"] == 4 and fake.container(POT, 0)["count"] == 8 - 4 and fake.container(POT, 1)["count"] == 8 - 4, \
        "不用搅：每 5 秒一份（番茄酱 2 个番茄出 1 份）"
    assert data["handsOnByHand"] is None, "不是手放的：不用记"


def testTheHandFedFoodCooksTheOldWayWhenTheCookHasBeenAwayForTwoSeconds():
    manager, data = K.setup()
    K.feed(manager, TOMATO, 4)
    manager.close("a")
    K.alone(1.0)
    assert _hand().mode == PotCooking.WAITING, "厨师刚走：2 秒内还等他"
    K.alone(9.0)
    assert K.preview()["count"] == 1 and _hand().mode == PotCooking.FD_WAY, "走开 2 秒后按 FD 原样自己煮：此后 5 秒出一份，共 10 秒内 1 份"


def testTheByHandMarkSurvivesAReload():
    manager, data = K.setup()
    K.feed(manager, TOMATO, 4)
    K.alone(0.5)
    assert data["handsOnByHand"] is True
    HandCooking._hands.clear()                   # 区块卸载再加载
    assert HandCooking.handOf(0, POT, data).clock.byHand is True
    HandCooking._hands.clear()
    data["handsOnByHand"] = None
    assert HandCooking.handOf(0, POT, data).clock.byHand is False


def testAPotThatDoesNotCookLosesItsProgressTwoSecondsPerSecondInsteadOfStartingOver():
    manager, data = K.setup()
    _tomatoes(1)
    K.alone(3.0)
    hand = _hand()
    assert 2.6 < hand.clock.cookTime <= 3.01, hand.clock.cookTime
    data["heatEnable"] = False                    # 熄了火
    before = hand.clock.cookTime
    K.alone(0.2)
    assert abs(hand.clock.cookTime - (before - 0.4)) < 1e-6, "一步 0.2 秒掉 0.4 秒（每刻 2 刻）"
    assert abs(data["timer"] - (hand.total - hand.clock.cookTime)) < 1e-6, "界面读的 timer 跟着掉"
    K.alone(2.0)
    assert hand.clock.cookTime == 0.0 and hand.batch == 0 and hand.mode == PotCooking.WAITING, "掉到 0 为止"
    data["heatEnable"] = True
    K.alone(2.0)
    assert 1.6 < hand.clock.cookTime <= 2.05, "再点火接着煮（不是退回一整份）"
    fake.setContainer(POT, 0, "minecraft:dirt", 3)  # 料变得凑不成菜：也往回掉
    before = hand.clock.cookTime
    K.alone(0.4)
    assert hand.clock.cookTime < before - 0.7 and hand.dish is None


def testTheMealStackCapStopsTheCookingAt64AndAnotherMealBlocksIt():
    manager, data = K.setup()
    _tomatoes(8)
    K.setMeal(SAUCE, 64, data)
    K.alone(8.0)
    assert K.preview()["count"] == 64 and _hand().batch == 0 and _hand().mode == PotCooking.WAITING, "成品放不下：不煮"
    assert fake.container(POT, 0)["count"] == 8
    K.setMeal(SAUCE, 63, data)
    K.alone(8.0)
    assert K.preview()["count"] == 64 and fake.container(POT, 0)["count"] == 7, "63 + 1 = 64：煮一份就停"
    K.setMeal("arris:cooked_rice", 3, data)
    K.alone(8.0)
    assert K.preview() == {"newItemName": "arris:cooked_rice", "newAuxValue": 0, "count": 3}, "等着盛的是别的菜：不煮"
    assert fake.container(POT, 0)["count"] == 7


def testTheEmptyContainerOfAnIngredientGoesToTheCookWhileTheyAreHere():
    manager, data = K.setup()
    _cocoa(manager)
    assert K.shape(K.cells())[:4] == [(COCOA[0], 1), (COCOA[1], 1), (COCOA[2], 1), (COCOA[2], 1)]
    K.run(manager, 15.0, stir=True)
    assert K.preview()["count"] == 1 and K.preview()["newItemName"] == "arris:hot_cocoa"
    assert fake.count("a", "minecraft:bucket") == 1, "牛奶桶剩下的空桶交给在工位的厨师"
    assert fake.spawned == [], "没掉在地上"


def testTheEmptyContainerFallsBesideThePotWhenNobodyIsHere():
    manager, data = K.setup()
    _cocoa()
    K.alone(12.0)
    assert K.preview()["count"] == 1
    assert [(item["newItemName"], where) for item, dim, where in fake.spawned] == [("minecraft:bucket", (10.75, 64.7, 10.5))], \
        fake.spawned
    assert list(fake.motions.values()) == [(0.08, 0.25, 0.0)], "JE 的 ejectIngredientRemainder：朝南放的锅从东边（FACING 逆时针）弹出去，带初速（B-074）"


def testTheExperienceOfABatchIsGivenOnceToWhoeverServesFirstAtTheirFeet():
    manager, data = K.setup()
    K.PotContainer.random = K.FixedRandom(0.0)
    try:
        K.feed(manager, TOMATO, 16)
        K.run(manager, 20.0, stir=True)
        assert K.orbs() == [], "煮好时不给，盛走时才给"
        fake.give("a", 0, BOWL, 8)
        assert K.do(manager, "a", K.custom("scoop", from_inventory=True))
        assert K.orbs() == [3], "8 份 x 0.35 = 2.8：整数部分 2，零头 0.8 掷到 0.0 进一"
        orb = list(fake.orbs.values())[0]
        assert orb["pos"] == (10.5, 64.0, 8.5) and orb["dim"] == 0, "经验球在盛菜的人脚下"
        assert data["potUsed"] is None and data["potUsedRecipes"] is None, "记着的份数清掉了"
        assert K.do(manager, "a", K.custom("scoop", from_inventory=True, all=True))
        assert K.orbs() == [3], "以后再盛不再给"
        K.PotContainer.random = K.FixedRandom(0.99)
        K.setMeal(SAUCE, 8, data)
        K.PotContainer.addUsed(data, SAUCE, 8)
        fake.give("a", 1, BOWL, 1)
        assert K.do(manager, "a", K.custom("scoop", from_inventory=True))
        assert sorted(K.orbs()) == [2, 3], "零头 0.8 没掷中（0.99）就不进一"
    finally:
        K.PotContainer.random = realRandom


def testTheClassicPathKeepsTheExperienceUntilSomeoneTakesTheMealFromTheResultSlot():
    # JE（对照表 B-076）：moveMealToOutput / useStoredContainersOnMeal 只挪东西；经验等玩家从成品格取走（CookingPotResultSlot.onTake ->
    # awardUsedRecipes，给在玩家身上）或拆锅（onRemove，锅心）。原来菜一转进产出格就在锅上方弹经验球，漏斗自动化时球堆在锅上
    manager, data = K.setup()
    K.PotContainer.random = K.FixedRandom(0.0)
    try:
        fake.setContainer(POT, 6, BOWL, 5)
        _tomatoes(2)
        K.alone(11.0)                                      # 2 份（FD 原样：每份 5 秒），装进碗里转到产出格
        assert fake.container(POT, 7)["count"] == 2 and fake.container(POT, 6)["count"] == 3
        assert K.orbs() == [], "转进产出格不给经验"
        assert data["potUsedRecipes"] == {SAUCE_ID: 2}, "记着，等人取走或拆锅"
        fake.containers[(0, POT)][7] = None                # 漏斗把产出格抽空：也不给
        K.alone(1.0)
        assert K.orbs() == [] and data["potUsedRecipes"] == {SAUCE_ID: 2}
        K.PotServe.takenFromMenu("a", 0, POT, {"newItemName": SAUCE, "newAuxValue": 0, "count": 1})
        assert K.orbs() == [1], "从经典界面的成品格取走：记着的 2 份 x 0.35 = 0.7，零头掷 0.0 进一"
        assert [orb["pos"] for orb in fake.orbs.values()] == [(10.5, 64.0, 8.5)] and data["potUsedRecipes"] is None, "在取的人脚下，给完清零"
    finally:
        K.PotContainer.random = realRandom


def testTheCookingTimeConfigScalesEveryWayOfCooking():
    manager, data = K.setup()
    with Config(cooking_pot_time=2.0):
        _tomatoes(8)
        K.alone(21.0)
        assert K.preview()["count"] == 2 and _hand().total == 10.0, "倍率 2：一份 10 秒"
        assert abs(PotCooking.bookSeconds(5.0) - 10.0 / PotCooking.batchSpeed(1)) < 1e-9
    with Config(cooking_pot_time=100.0):
        assert PotCooking.timeFor(5.0) == 50.0, "夹进 0.1..10"
    with Config(cooking_pot_time=0.0):
        assert abs(PotCooking.timeFor(5.0) - 0.5) < 1e-9


def testStirringCanBeSwitchedOffAndTheFoodTheCookPutInCooksByItself():
    manager, data = K.setup()
    with Config(stirring_required=False):
        K.feed(manager, TOMATO, 8)
        K.run(manager, 11.0)
        assert K.preview()["count"] == 2 and _hand().mode == PotCooking.FD_WAY, "不用搅也煮（FD 原样每 5 秒一份）"
        assert data["handsOnByHand"] is True, "料还是记着是手放的（搅起来照样按批量、评星）"
    manager, data = K.setup()
    K.feed(manager, TOMATO, 8)
    K.run(manager, 11.0)
    assert K.preview() == {} and _hand().mode == PotCooking.WAITING, "缺省：等勺子"


def testStirringStillBringsTheWholeBatchAndTheStarsWhenItIsNotRequired():
    # HoD 配置的说明文字：关了不搅也煮，"stirring still cooks the whole pot at once and earns stars"
    with Config(stirring_required=False):
        manager, data = K.setup()
        HandCooking.addMade("a", SAUCE, 40)
        K.feed(manager, TOMATO, 16)
        K.run(manager, 20.0, stir=True)
        assert K.preview()["count"] == 12, "整批 8 份一起出锅，3 星多送 4 份"
        assert K.effects() == [("served", {"grade": 3, "bonus": 4})]


def testWithoutThePotStationThereIsNoSpoonSoNothingWaitsForIt():
    # HandsOnConfig.stirringRequired() 是 stirringRequired && cookingPot：站点关了不等勺子（站点是 K.setup 在配置还缺省时登记的，
    # 之后才把配置改成关：模拟重启之前手放的料，锅这一步按关了的配置煮）
    manager, data = K.setup()
    with Config(cooking_pot=False):
        K.feed(manager, TOMATO, 8)
        K.run(manager, 11.0)
        assert K.preview()["count"] == 2 and _hand().mode == PotCooking.FD_WAY


def testADownstreamRecipeForTheSameDishGivesItsOwnExperience():
    """同一个成品两条配方（玉米乐事的玉米面包填馅南瓜 0.5、主包原配方 2.0 那种）：锅按煮的时候用的那条配方记份数（JE 的 usedRecipeTracker），
    给经验按那一条的。这里下游登记一条两根胡萝卜做的番茄酱、经验 1.0；以前按同成品的第一条活配方（主包的 0.35）给。"""
    recipes = fdtest.load("Api.ExtensionApi.Facade").getExtensionApi("server").recipes
    saved = [(row, dict(row)) for row in K.Recipes.CookingPotRecipeList]
    try:
        answer = recipes.registerFromJson({"type": "farmersdelight:cooking", "ingredients": [{"item": "minecraft:carrot"}, {"item": "minecraft:carrot"}],
                                           "result": {"item": SAUCE}, "container": {"item": BOWL}, "experience": 1.0, "cookingtime": 100},
                                          "mymod:cooking/carrot_sauce")
        assert answer["ok"], answer
        manager, data = K.setup()
        fake.setContainer(POT, 0, "minecraft:carrot", 1)
        fake.setContainer(POT, 1, "minecraft:carrot", 1)
        K.alone(6.0)
        assert K.preview()["count"] == 1 and data["potUsedRecipes"] == {"mymod:cooking/carrot_sauce": 1}, data["potUsedRecipes"]
        assert abs(K.PotContainer.pendingExperience(data) - 1.0) < 1e-9, "按下游那一条的 1.0，不是主包番茄酱的 0.35"
    finally:
        K.Recipes.CookingPotRecipeList[:] = [row for row, _ in saved]
        for row, fields in saved:
            row.clear()
            row.update(fields)
        fdtest.load("Shared.Rules.CookingPot").rebuildIndex()


def testNamesThatGoIntoTheBlockEntityDataOrTheExtraDataAreAlwaysPlainStrings():
    manager, data = K.setup()
    unicodeName = u"arris:tomato_sauce"                 # py2：引擎读回来的字符串可能是 unicode，写回去引擎只打日志、不存
    K.PotContainer.addUsed(data, unicodeName, 2)
    data["potUsed"] = dict([(unicodeName, 2)])
    K.PotContainer.addUsed(data, SAUCE, 1)
    assert data["potUsed"] == {SAUCE: 3} and [type(name) for name in data["potUsed"]] == [str]
    HandCooking.addMade("a", unicodeName, 3)
    saved = fake.extra[("a", HandCooking.MADE_KEY)]
    assert saved == {SAUCE: 3} and [type(name) for name in saved] == [str]
    fake.extra[("b", HandCooking.MADE_KEY)] = {unicodeName: 5}       # 存档里读回来的
    assert HandCooking.madeOf("b", SAUCE) == 5
    HandCooking.addMade("b", SAUCE, 1)
    assert fake.extra[("b", HandCooking.MADE_KEY)] == {SAUCE: 6}
    assert [type(name) for name in fake.extra[("b", HandCooking.MADE_KEY)]] == [str], "读回来的 unicode 键写回去前也转成 str"
    assert type(K.PotContainer.plain(unicodeName)) is str and K.PotContainer.plain(SAUCE) == SAUCE


if __name__ == "__main__":
    raise SystemExit(dgtest.run(globals()))
