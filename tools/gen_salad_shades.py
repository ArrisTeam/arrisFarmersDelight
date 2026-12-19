# -*- coding: utf-8 -*-
"""gen_salad_shades - 会发光的闪亮沙拉照 JE 按面变暗：四个网易方块模型（从 JE 的模型转过来）和乘了明暗的贴图（开发工具，py -3 运行，要 Pillow 和 .refs 里的 JE 源码）

引擎给网易方块模型按面变暗（use_ao）的条件里有一条"方块不发光"（Strata 引擎研究 NETEASE_BLOCK_MODEL_ENGINE §8.1）：闪亮沙拉还剩几份都发光，use_ao 写着 true 也是
六面一样亮（2026-12-19 第十九轮实机，末地乐事、下界乐事发光的盛宴都是这样）。JE 给发光的方块只关柔和光照，按面变暗还在。所以 use_ao 关着，明暗乘进贴图：
- 每个面照 facekit.shade 指到 <贴图>_shade.png 的那一格（照 SHADES 乘暗的四份拼成 2 x 2）；朝上的、JE 写了 shade: false 的（发光浆果）用原图；
- 没有厚度的菜叶只留看得见的那一面（facekit.hidden）：alpha 层不剔背面，朝上、朝下的明暗不一样，两面都画会抢深度；
- 盛空了的盘子（leftover）不发光，引擎照常变暗，模型就是 tools/je_model_to_netease.py 转出来的那份，不归这里。
明暗图在 terrain_texture.json 里的短名手写（原图的短名加 _shade）。tests/test_lit_shades.py 逐面、逐像素和 JE 比。用法：py -3 tools/gen_salad_shades.py [--check]
"""
from __future__ import print_function

import io
import json
import os
import sys

from PIL import Image

import facekit
import je_model_to_netease as Converter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RP = os.path.join(ROOT, "rp")
JE = os.environ.get("FD_JE_ASSETS") or os.path.join(ROOT, ".refs", "FarmersDelight", "src", "main", "resources", "assets", "farmersdelight")
# JE 的贴图名 -> 本包 terrain_texture.json 的短名（tray_bottom 用本包已有的）
TEXTURES = {"bowl": "arris:gleaming_salad_bowl", "tray_bottom": "arris:tray_bottom", "salad": "arris:gleaming_salad",
            "details": "arris:gleaming_salad_details"}
ICON = "arris:gleaming_salad_block_icon"
STAGES = ("stage0", "stage1", "stage2", "stage3")
SHADED, SHADES = "_shade", (0.85, 0.7, 0.6, 0.5)           # 明暗图：短名、文件名的后缀；四格（左上、右上、左下、右下）各多亮（和末地、下界乐事的一样）


def elements(stage):
    """JE 这一阶段的模型（读成 dict）。"""
    with io.open(os.path.join(JE, "models", "block", "gleaming_salad_block_%s.json" % stage), encoding="utf-8") as handle:
        return json.load(handle)


def brightness(element, direction):
    """JE 里这个面多亮：元素写了 shade: false 的不变暗。"""
    return 1.0 if element.get("shade") is False else facekit.shade(direction, element.get("rotation"))


def model(stage):
    """这一阶段的网易方块模型：转过来，再把每个面指到自己多暗的那一格。"""
    java = elements(stage)
    made = Converter.convert(java, "arris:gleaming_salad_block_" + stage, ICON if stage == "stage0" else "", TEXTURES)
    description, cubes = made["netease:block_geometry"]["description"], made["netease:block_geometry"]["bones"][0]["cubes"]
    old, names = description["textures"], []
    for element, cube in zip(java["elements"], cubes):
        cube["uv"].pop(facekit.hidden(element["from"], element["to"], element.get("rotation"), element["faces"]), None)
        for direction in Converter.FACES:
            if direction in cube["uv"]:
                face, light = cube["uv"][direction], brightness(element, direction)
                face["texture"] = old[face["texture"]]
                if light < 1:
                    cell = SHADES.index(light)
                    face["texture"], face["uv"] = face["texture"] + SHADED, [face["uv"][0] + 16 * (cell % 2), face["uv"][1] + 16 * (cell // 2)]
                if face["texture"] not in names:
                    names.append(face["texture"])
    names.sort(key=lambda name: name.endswith(SHADED))      # 原图排在前面：打碎时的碎屑用头一张，是 JE 写的 particle（gleaming_salad）
    for cube in cubes:
        for face in cube["uv"].values():
            face["texture"] = names.index(face["texture"])
    description["textures"], description["use_ao"] = names, False
    description["textures_descriptions"] = [{"width": size, "length": size} for size in (32 if name.endswith(SHADED) else 16 for name in names)]
    return made


def sheet(picture):
    """一张贴图照 SHADES 乘暗的四份拼成 2 x 2，透明度不变。"""
    found = Image.new("RGBA", (32, 32))
    for index, light in enumerate(SHADES):
        cell = picture.point([int(value * light + 0.5) for value in range(256)] * 3 + list(range(256)))
        found.paste(cell, (16 * (index % 2), 16 * (index // 2)))
    return found


def _picture(path):
    return Image.open(path).convert("RGBA")


def main(argv):
    if not os.path.isdir(JE):
        print("没有 JE 的源码（.refs/FarmersDelight，或者 FD_JE_ASSETS）")
        return 1
    with io.open(os.path.join(RP, "textures", "terrain_texture.json"), encoding="utf-8") as handle:
        terrain = json.load(handle)["texture_data"]
    stale, used, check = [], set(), "--check" in argv
    for stage in STAGES:
        made = model(stage)
        used.update(name for name in made["netease:block_geometry"]["description"]["textures"] if name.endswith(SHADED))
        path = os.path.join(RP, "models", "netease_block", "gleaming_salad_block_%s.json" % stage)
        text = json.dumps(made, indent=4, ensure_ascii=False, sort_keys=True) + "\n"
        with io.open(path, encoding="utf-8") as handle:
            current = handle.read()
        if current != text:
            stale.append(os.path.basename(path))
            if not check:
                with io.open(path, "w", encoding="utf-8", newline="\n") as handle:
                    handle.write(text)
    for name in sorted(used):
        plain = os.path.join(RP, terrain[name[:-len(SHADED)]]["textures"])
        made = sheet(_picture(plain + ".png"))
        if not os.path.isfile(plain + SHADED + ".png") or _picture(plain + SHADED + ".png").tobytes() != made.tobytes():
            stale.append(os.path.basename(plain) + SHADED + ".png")
            if not check:
                made.save(plain + SHADED + ".png", optimize=True)
    for name in stale:
        print(("不是最新的 " if check else "写了 ") + name)
    return 1 if stale and check else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
