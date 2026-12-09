# -*- coding: utf-8 -*-
# runner: both
"""刀切蛋糕 / 派的游戏内自检（Server/Debug/McdkSliceTest）的期望和判据：不是测切片本身（那在 test_knife_slicing.py、test_slicing_rules.py），
是保证自检拿 GetPos 读到的数和期望比得上。GetPos 读的是掉落物实体的中心，比生成给的位置（脚下）高 0.125（掉落物高 0.25）；
2026-12-09 主会话实机 cut 一步读到的四片（位置、初速）原样写在这里：x、z、初速和 JE 的一样，y 比生成点高 0.125，老的期望没加这一截，四格都判不过。
"""
from __future__ import print_function

import fakeengine
import fdtest
import skilletkit

world = fakeengine.install()
skilletkit.extend(world)
T = fdtest.load("Server.Debug.McdkSliceTest")

# 2026-12-09 实机：start 摆的格子、cut 读到的那一片 [位置, 初速]
MEASURED = {
    "cake0": ((-80, 71, -16), [-80.0, 71.32499694824219, -15.5], [-0.05000000074505806, 0.0, 0.0]),
    "cake3": ((-77, 71, -16), [-76.69999694824219, 71.32499694824219, -15.5], [-0.05000000074505806, 0.0, 0.0]),
    "candle": ((-74, 71, -16), [-74.0, 71.32499694824219, -15.5], [-0.05000000074505806, 0.0, 0.0]),
    "pie": ((-71, 71, -16), [-70.5, 71.42500305175781, -15.5], [0.0, 0.05000000074505806, -0.15000000596046448]),
}


def testWhatTheGameReadBackMatchesTheExpectation():
    cases = dict((case[0], case) for case in T.CASES)
    assert sorted(cases) == sorted(MEASURED)
    for label, (cell, pos, motion) in sorted(MEASURED.items()):
        wantPos, wantMotion = T._expect(cases[label], cell)
        assert T._close(pos, wantPos) and T._close(motion, wantMotion), (label, wantPos, wantMotion)


def testTheExpectationIsTheSpawnPointPlusHalfAnItem():
    cake0 = [case for case in T.CASES if case[0] == "cake0"][0]
    wantPos, _motion = T._expect(cake0, (0, 64, 0))
    assert T._close(wantPos, [0.0, 64.2 + 0.125, 0.5]), wantPos
    assert not T._close([0.0, 64.2, 0.5], wantPos), "生成点（脚下）本身不算对上"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
