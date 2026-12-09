# -*- coding: utf-8 -*-
# runner: both
"""同一下右键里方块使用认领了没有（Shared/Rules/UseClaims.py）：引擎先发方块使用、再发物品使用，方块使用认领了（JE 的 use 返回 SUCCESS），
物品使用才置 ret 不让手里的东西再用出去；没认领（PASS）就照常用出去。按玩家记、认位置、过期作废、问一次就清掉。"""
from __future__ import print_function

import fdtest

Claims = fdtest.load("Shared.Rules.UseClaims")

HERE = (0, (7, 64, 7))


def testAClaimIsAnsweredOnceForTheSamePlayerAndPlaceWithinTheWindow():
    claims = Claims.UseClaims()
    claims.claim("p1", HERE, 10.0)
    assert claims.take("p1", HERE, 10.05) is True and claims.take("p1", HERE, 10.06) is False, "问一次就清掉"


def testAnotherPlaceAnotherPlayerOrALateQuestionIsNotTheSameClick():
    claims = Claims.UseClaims()
    claims.claim("p1", HERE, 10.0)
    assert claims.take("p2", HERE, 10.0) is False and claims.take("p1", (0, (8, 64, 7)), 10.0) is False
    claims.claim("p1", HERE, 10.0)
    assert claims.take("p1", (1, (7, 64, 7)), 10.0) is False, "别的维度"
    claims.claim("p1", HERE, 10.0)
    assert claims.take("p1", HERE, 10.0 + Claims.WINDOW + 0.01) is False and len(claims) == 0, "过期作废"


def testClearForgetsEverything():
    claims = Claims.UseClaims()
    claims.claim("p1", HERE, 1.0)
    claims.claim("p2", HERE, 1.0)
    claims.clear()
    assert len(claims) == 0 and claims.take("p1", HERE, 1.0) is False


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
