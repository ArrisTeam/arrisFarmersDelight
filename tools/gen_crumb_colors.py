# -*- coding: utf-8 -*-
"""gen_crumb_colors - 盛菜、吃派、切派、收菌落时飞的方块碎屑是什么颜色，生成 Shared/Data/CrumbColors.py（开发工具，py -3 运行，要 Pillow）

JE 的方块碎屑（TerrainParticle）是这块方块模型"粒子贴图"的一小块。哪张贴图照 Shared/Data/CrumbTextures.py（allTextures：方块表里的、菌落四个年龄），
读 JE 的原图（.refs/FarmersDelight 的 assets/farmersdelight/textures/block/），颜色和 gen_food_colors 同一个算法（HoD 的 FoodColors.sample：
不透明像素按鲜艳度加权平均）。本机没有 .refs 就不生成。
用法：py -3 tools/gen_crumb_colors.py [--check]
"""
import importlib.util
import io
import os
import sys

sys.dont_write_bytecode = True      # 别在 tools/、包里留 .pyc

import gen_food_colors

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "bp", "arrisFarmersDelightScripts", "Shared", "Data")
OUT = os.path.join(DATA, "CrumbColors.py")
JE_TEXTURES = os.path.join(ROOT, ".refs", "FarmersDelight", "src", "main", "resources", "assets", "farmersdelight", "textures", "block")


def textures():
    """要算颜色的 JE 贴图名（Shared/Data/CrumbTextures.allTextures；那个文件不导入别的，按文件读）。"""
    spec = importlib.util.spec_from_file_location("CrumbTextures", os.path.join(DATA, "CrumbTextures.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.allTextures()


def colors():
    table = {}
    for name in textures():
        color = gen_food_colors.sample(os.path.join(JE_TEXTURES, name))
        if color is None:
            raise SystemExit("JE 没有这张贴图：%s" % name)
        table[name] = color
    return table


def render(table):
    lines = [
        "# -*- coding: utf-8 -*-",
        '"""CrumbColors - 方块碎屑是什么颜色：JE 方块模型的粒子贴图 -> 0xRRGGBB（双端，纯数据，由 tools/gen_crumb_colors.py 按 JE 的贴图生成，别手改）',
        "",
        "算法和 FoodColors 一样（HoD 的 FoodColors.sample）；哪块方块用哪张贴图在 Shared/Data/CrumbTextures.py，怎么用在 Shared/Rules/BlockCrumbs.py。",
        '"""',
        "CrumbColors = {",
    ]
    for name in sorted(table):
        lines.append("    %r: 0x%06X," % (str(name), table[name]))
    lines.append("}")
    return "\n".join(lines) + "\n"


def main(argv):
    if not os.path.isdir(JE_TEXTURES):
        print("没有 JE 的贴图（.refs/FarmersDelight）：不生成")
        return 1
    text = render(colors())
    current = io.open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
    if "--check" in argv:
        return 0 if current == text else 1
    if current != text:
        io.open(OUT, "w", encoding="utf-8", newline="\n").write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
