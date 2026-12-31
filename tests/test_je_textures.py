# -*- coding: utf-8 -*-
# runner: both
"""资源包里和 JE（.refs 里的 Farmer's Delight 1.3.4）同名的贴图就是 JE 的原图，逐像素比

rp/textures/blocks、items、entity 下的图对 JE 的 textures/block、item、entity 里同名的那张；整份盛宴、榻榻米垫的物品图 JE 放在 item/ 下，
这边放在 blocks/ 下（terrain_texture.json 的 *_icon 这些），也比（ITEM_PICTURES）。2026-12-31 之前有 31 张同名的还是 JE 旧版的图（稻子四个阶段和下半截、
砧板、安全网、托盘底、寿司拼盘、牧羊人派、酿南瓜、三张整份盛宴的图、十二件物品），换成了 1.3.4 的；这里守着别再混进旧图。
名字和 JE 不一样、内容是 JE 原图的写在 RENAMED 里（稻穗、野生稻的物品图），逐像素比 JE 的那张。
同名却不是同一张的写在 DIFFERENT 里：
- budding_tomatoes_stage3：这边是地上那株番茄藤 0 龄（JE 的 tomatoes_stage0，tests/test_tomato_textures.py 守着），JE 同名的那张是番茄苗 3 龄，
  这边叫 budding_tomatoes_age3；
- canvas_rug、rich_soil_farmland、rich_soil_farmland_moist：网易方块模型一个模型只用一张图，这三张是 32 × 32 的拼图，模型的 UV 照拼图写；
  拼图里每一块都是 JE 的原图（ATLASES 写着哪张放在哪），别处透明。野生稻 wild_rice（JE 是上下两格、两张图，这边一个两格高的模型）也是这样的拼图。
不再有模型用的旧图（蜜汁火腿、烤鸡、牧羊人派原来的托盘和菜，名字和 JE 都不一样）留在包里，不比。没有 .refs（别人的机器、CI）跳过。
"""
from __future__ import print_function

import os

import fdtest
import pngkit

RP = os.path.join(fdtest.ROOT, "rp", "textures")
JE = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "resources", "assets", "farmersdelight", "textures")
FOLDERS = (("blocks", "block"), ("items", "item"), ("entity", "entity"))
ITEM_PICTURES = ["gleaming_salad_block", "honey_glazed_ham_block", "rice_roll_medley_block", "roast_chicken_block", "shepherds_pie_block",
                 "stuffed_pumpkin_block", "full_tatami_mat", "half_tatami_mat"]
ATLASES = {"canvas_rug": [("canvas_rug", 8, 0), ("canvas_rug_fraying", 8, 16)],
           "rich_soil_farmland": [("rich_soil_farmland", 0, 0), ("rich_soil", 0, 16)],
           "rich_soil_farmland_moist": [("rich_soil_farmland_moist", 0, 0), ("rich_soil_farmland_moist_side", 0, 16), ("rich_soil", 16, 16)],
           "wild_rice": [("wild_rice_top", 8, 0), ("wild_rice_bottom", 8, 16)]}
DIFFERENT = ["blocks/budding_tomatoes_stage3", "blocks/canvas_rug", "blocks/rich_soil_farmland", "blocks/rich_soil_farmland_moist"]
# 这边的图（相对 rp/textures，不带扩展名）-> JE 的哪一张（相对 JE 的 textures）
RENAMED = dict([("blocks/rice_upper_crop_stage%d" % stage, "block/rice_panicles_stage%d" % stage) for stage in range(4)]
               + [("items/wild_rice_icon", "block/wild_rice_top")])
SKIP = "跳过：没有 JE 的源码（.refs/FarmersDelight）"


def _pixels(path):
    width, height, rows = pngkit.read(path)
    return width, height, [[pixel if pixel[3] else (0, 0, 0, 0) for pixel in row] for row in rows]     # 全透明的像素颜色不算


def _pairs():
    """[(这边的相对名, 这边的文件, JE 的文件)]：三个文件夹里同名的。"""
    found = []
    for ours, theirs in FOLDERS:
        for folder, _folders, names in os.walk(os.path.join(RP, ours)):
            for name in sorted(names):
                if not name.endswith(".png"):
                    continue
                relative = os.path.relpath(os.path.join(folder, name), os.path.join(RP, ours))
                java = os.path.join(JE, theirs, relative)
                if os.path.isfile(java):
                    found.append((ours + "/" + relative[:-4].replace(os.sep, "/"), os.path.join(folder, name), java))
    return found


def testSameNamedPicturesAreJavas():
    if not os.path.isdir(JE):
        print(SKIP)
        return
    pairs, wrong = _pairs(), []
    assert len(pairs) > 200, len(pairs)
    assert set(DIFFERENT) <= set(name for name, _ours, _java in pairs), "DIFFERENT 里的名字 JE 都有同名的"
    for name, ours, java in pairs:
        if name not in DIFFERENT and _pixels(ours) != _pixels(java):
            wrong.append(name)
    assert not wrong, ("和 JE 的同名贴图不一样（JE 换过图就照新的拷，有意不一样的写进 DIFFERENT 并写明原因）", wrong)


def testTheItemPicturesInBlocksAreJavas():
    if not os.path.isdir(JE):
        print(SKIP)
        return
    for name in ITEM_PICTURES:
        assert not os.path.isfile(os.path.join(JE, "block", name + ".png")), name
        assert _pixels(os.path.join(RP, "blocks", name + ".png")) == _pixels(os.path.join(JE, "item", name + ".png")), name


def testTheRenamedPicturesAreJavas():
    if not os.path.isdir(JE):
        print(SKIP)
        return
    for ours, java in sorted(RENAMED.items()):
        assert not os.path.isfile(os.path.join(JE, ours.replace("blocks/", "block/").replace("items/", "item/") + ".png")), ours
        assert _pixels(os.path.join(RP, ours + ".png")) == _pixels(os.path.join(JE, java + ".png")), (ours, java)


def testTheAtlasesAreJavaPicturesSideBySide():
    if not os.path.isdir(JE):
        print(SKIP)
        return
    for name, parts in sorted(ATLASES.items()):
        width, height, rows = _pixels(os.path.join(RP, "blocks", name + ".png"))
        assert (width, height) == (32, 32), name
        expected = [[(0, 0, 0, 0)] * width for _row in range(height)]
        for part, left, top in parts:
            _w, _h, piece = _pixels(os.path.join(JE, "block", part + ".png"))
            for y, row in enumerate(piece):
                for x, pixel in enumerate(row):
                    if pixel[3]:
                        expected[top + y][left + x] = pixel
        assert rows == expected, (name, "拼图里的每一块要是 JE 的原图，别处透明")


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
