# -*- coding: utf-8 -*-
# runner: both
"""野生作物、菌落的地物规则在哪个阶段放（对照表 W-024）：排在原版全部植被之后。

JE 的 biome modifier 把 FD 的地物加在 vegetal_decoration 的最后，排在原版的树、草、花之后。基岩的小地物按 11 个写死顺序的阶段一个接一个跑，
同一阶段里的先后是引擎哈希表的遍历顺序（Strata 知识库 FEATURE_ENGINE.md §2.1、LOADING.md §3.5）；原来写的 after_surface_pass 里有原版的樱花树、
高草、花……一百条上下，照 Strata 的模拟野生胡萝卜、马铃薯、棕色菌落排在不少原版植被前面。改成原版一条规则都没用的 before_sky_pass。
"""
from __future__ import print_function

import io
import os
import re

import fdtest

RULES = os.path.join(fdtest.BP, "netease_feature_rules")
# 小地物阶段的先后（引擎 FeatureRegistry 写死的表，pregeneration_pass 是大地物）
PASSES = ("first_pass", "before_underground_pass", "underground_pass", "after_underground_pass", "before_surface_pass",
          "surface_pass", "after_surface_pass", "before_sky_pass", "sky_pass", "after_sky_pass", "final_pass")
OURS = "before_sky_pass"
PASS_KEY = re.compile(r'"placement_pass"\s*:\s*"(\w+)"')


def _pass(path):
    """规则文件写的 placement_pass（原版的文件带注释、末尾逗号，不按 JSON 解析，只找这一个键）。"""
    with io.open(path, encoding="utf-8-sig") as handle:
        found = PASS_KEY.findall(handle.read())
    assert len(found) == 1, (path, found)
    return found[0]


def testEveryRuleRunsInBeforeSkyPass():
    passes = dict((name, _pass(os.path.join(RULES, name))) for name in os.listdir(RULES))
    assert len(passes) == 9 and set(passes.values()) == {OURS}, passes


def testNoVanillaRuleRunsThatLate():
    rp = fdtest.vanilla()
    if rp is None:
        print("跳过：找不到本机原版行为包")
        return
    folder = os.path.join(os.path.dirname(rp), "..", "behavior_packs", "vanilla", "feature_rules")
    late = []
    for name in os.listdir(folder):
        found = _pass(os.path.join(folder, name))
        if found in PASSES and PASSES.index(found) >= PASSES.index(OURS):
            late.append((name, found))
    assert not late, late


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
