# -*- coding: utf-8 -*-
# runner: py3
"""方块碎屑的颜色表（tools/gen_crumb_colors.py 按 JE 的贴图生成的 Shared/Data/CrumbColors.py）和 JE 的贴图一致。"""
from __future__ import print_function

import os
import subprocess
import sys

import fdtest

TOOL = os.path.join(fdtest.ROOT, "tools", "gen_crumb_colors.py")
JE_TEXTURES = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "resources", "assets", "farmersdelight", "textures", "block")


def testTheTableMatchesJavasTextures():
    """本机没有 .refs（别人的机器、CI）跳过。"""
    if not os.path.isdir(JE_TEXTURES):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    code = subprocess.call([sys.executable, "-B", TOOL, "--check"])
    assert code == 0, "表和贴图对不上：py -3 tools/gen_crumb_colors.py 重新生成 Shared/Data/CrumbColors.py"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
