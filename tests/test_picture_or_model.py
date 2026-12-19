# -*- coding: utf-8 -*-
# runner: py3
"""进创造栏的方块物品，背包里画一张平图还是画立体的方块，照 JE 的物品模型。

JE：物品模型往上找到 item/generated 的是一张图（PICTURES），找到方块模型的是立体的（MODELS）。这边引擎怎么画（_drawn；Strata 引擎研究
NETEASE_BLOCK_MODEL_ENGINE §12、BLOCK_LEGACY_ENGINE §7、ITEM_RENDER_ENGINE §1.6）：
- 网易方块模型写了 item_texture 的画那张图，没写的画缩小的模型。十字形的植物漏写，背包里就是小一半的立体十字（2026-12-20 实机：暇事的野生咖啡丛）；
- 新格式的方块画方块；写了 minecraft:item_visual 的画它指的几何，gui 不转的是平图（tests/test_flat_items.py），转了的是立体的；
- 方块实体画的方块（client_entity 写了 hand_model_use_client_entity）只能画 block_icon 那一张图；别的旧格式方块画整格的方块。
新方块没登记、平图的漏写了 item_texture、立体的写了 item_texture，都是红的；和 JE 不一样又改不了的写在 DIFFERENT 里。有 JE 的源码时两张表从它的物品模型反推一遍，
平图还得是 JE 的那一张。六个包各有一份这个文件，「这个包」那一段是各包自己的，别的一样。
"""
from __future__ import print_function

import io
import json
import os

import fdtest as kit

# ---- 这个包 ----
RP = os.path.join(kit.ROOT, "rp")
JAVA = "farmersdelight"
# 和 JE 的物品不同名的：这边的方块 -> JE 的物品
NAMES = {"arris:basket": "bamboo_basket", "arris:organic_compost_stage0": "organic_compost", "arris:tatami_full_mat": "full_tatami_mat", "arris:tatami_half_mat": "half_tatami_mat"}
NAMES.update(("arris:%s_block_stage0" % feast, feast + "_block") for feast in
             ("gleaming_salad", "honey_glazed_ham", "rice_roll_medley", "roast_chicken", "shepherds_pie", "stuffed_pumpkin"))
PICTURES = ["arris:rope", "arris:safety_net", "arris:sandy_shrub", "arris:tatami_full_mat", "arris:tatami_half_mat",
            "arris:brown_mushroom_colony", "arris:red_mushroom_colony"]
PICTURES += ["arris:wild_" + crop for crop in ("beetroots", "cabbages", "carrots", "onions", "potatoes", "rice", "tomatoes")]
PICTURES += [name for name in NAMES if name.endswith("_block_stage0")]
MODELS = ["arris:basket", "arris:canvas_rug", "arris:cooking_pot", "arris:cutting_board", "arris:organic_compost_stage0", "arris:rice_bag", "arris:rice_bale",
          "arris:rich_soil", "arris:rich_soil_farmland", "arris:rope_fence", "arris:rope_fence_gate", "arris:stove", "arris:straw_bale", "arris:tatami", "arris:wooden_basket"]
MODELS += ["arris:%s_crate" % crop for crop in ("beetroot", "cabbage", "carrot", "onion", "potato", "tomato")]
MODELS += ["arris:%s_cabinet" % wood for wood in ("acacia", "bamboo", "birch", "cherry", "crimson", "dark_oak", "jungle", "mangrove", "oak", "spruce", "warped")]
DIFFERENT = {
    "arris:cooking_pot": ("icon", "方块实体画的，背包里只能是一张图：用的是照 JE 的样子渲好的立体图"),
    "arris:cutting_board": ("icon", "方块实体画的，背包里只能是一张图：用的是砧板的贴图"),
    "arris:rope_fence": ("picture", "JE 画两根柱子加绳子；网易方块模型当物品画时四面都算没连上，只剩一根细柱子，所以照 JE 那个模型的正面拼了一张图"),
}
# 图和 JE 1.3.4 的不一样（形状差不多，颜色、细节不同）：JE 后来重画过，这边还是原来的
REDRAWN = ["arris:rope", "arris:safety_net", "arris:wild_rice", "arris:honey_glazed_ham_block_stage0", "arris:rice_roll_medley_block_stage0", "arris:stuffed_pumpkin_block_stage0"]


def _assets(space):
    """JE 的 assets/<space>/ 在哪（数据生成的一份、手写的一份）；没有源码时是空的。"""
    roots = [os.path.join(kit.ROOT, ".refs", "FarmersDelight", "src", part, "resources", "assets", space) for part in ("generated", "main")]
    return [root for root in roots if os.path.isdir(root)]


# ---- 六个包一样的 ----
def _read(path):
    with io.open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def _files(*parts):
    for folder, _folders, names in os.walk(os.path.join(*parts)):
        for name in sorted(names):
            if name.endswith(".json"):
                yield _read(os.path.join(folder, name))


def _blocks():
    """{方块: 组件}：进创造栏的（写了分类、没写不登记）。"""
    found = {}
    for document in _files(kit.BP, "netease_blocks"):
        block = document["minecraft:block"]
        about = block["description"]
        category = about.get("category") or (about.get("menu_category") or {}).get("category")
        if category and category != "none" and about.get("register_to_creative_menu", about.get("register_to_create_menu")) is not False:
            found[about["identifier"]] = block["components"]
    return found


BLOCKS, LOOKS = _blocks(), _read(os.path.join(RP, "blocks.json"))
NETEASE = dict((document["netease:block_geometry"]["description"]["identifier"], document["netease:block_geometry"]["description"]) for document in _files(RP, "models", "netease_block"))
SHAPES = dict((body["description"]["identifier"], body) for document in _files(RP, "models", "blocks") for body in document["minecraft:geometry"])


def _drawn(name):
    """引擎把这件方块物品画成什么：("picture", 贴图短名) 一张图；("model", None) 立体的；("icon", 短名) 方块实体画的方块，只有一张图。"""
    visual, look = BLOCKS[name].get("minecraft:item_visual"), LOOKS.get(name, {})
    if visual:
        shape = visual["geometry"]
        turned = SHAPES[shape["identifier"] if isinstance(shape, dict) else shape]["item_display_transforms"]["gui"]["rotation"]
        return ("model", None) if any(turned) else ("picture", visual["material_instances"]["*"]["texture"])
    client = look.get("client_entity", {})
    if client.get("hand_model_use_client_entity"):
        return "icon", client.get("block_icon")
    picture = look.get("model_item_texture") or NETEASE.get(look.get("netease_model"), {}).get("item_texture")
    return ("picture", picture) if picture else ("model", None)


def _java(name):
    """(JE 的物品模型是不是一张图, 那张图)：照 parent 往上找，走到原版的就看是 item/ 还是 block/。"""
    owner, short = name.split(":")
    model, picture = "%s:item/%s" % (owner if owner != "arris" else JAVA, NAMES.get(name, short)), None
    while True:
        space, path = model.split(":") if ":" in model else ("minecraft", model)
        if space == "minecraft":
            return path.startswith("item/"), picture
        (body,) = [_read(os.path.join(root, "models", path + ".json")) for root in _assets(space) if os.path.isfile(os.path.join(root, "models", path + ".json"))]
        picture = picture or body.get("textures", {}).get("layer0")
        if "elements" in body:
            return False, None
        model = body["parent"]


def _picture(short):
    """贴图短名指的那张 PNG。"""
    return os.path.join(RP, *(_read(os.path.join(RP, "textures", "terrain_texture.json"))["texture_data"][short]["textures"] + ".png").split("/"))


def _samePicture(ours, java):
    """同一张图：字节一样，或者像素一样（重新存过的）。没有 Pillow 时字节不同的说不准，不算错。"""
    with io.open(ours, "rb") as one, io.open(java, "rb") as two:
        if one.read() == two.read():
            return True
    try:
        from PIL import Image
    except ImportError:
        return None
    with Image.open(ours) as one, Image.open(java) as two:
        return one.size == two.size and one.convert("RGBa").tobytes() == two.convert("RGBa").tobytes()


def testEveryBlockInTheCreativeTabIsListed():
    listed = PICTURES + MODELS
    assert len(listed) == len(set(listed)) and set(DIFFERENT) <= set(listed) and set(REDRAWN) <= set(PICTURES)
    assert sorted(listed) == sorted(BLOCKS), ("进创造栏的方块都要登记 JE 画的是图还是立体的", sorted(set(listed) ^ set(BLOCKS)))


def testTheInventoryDrawsWhatJavaDraws():
    wrong = []
    for name in sorted(BLOCKS):
        kind, short = _drawn(name)
        wanted = DIFFERENT[name][0] if name in DIFFERENT else "picture" if name in PICTURES else "model"
        if kind != wanted:
            wrong.append("%s 画的是 %s，该是 %s" % (name, kind, wanted))
        elif short and short is not True and not os.path.isfile(_picture(short)):
            wrong.append("%s 的图 %s 没有" % (name, short))
    assert not wrong, "\n".join(wrong)


def testTheListsAndThePicturesAreJavas():
    if not all(_assets(JAVA if name.startswith("arris:") else name.split(":")[0]) for name in BLOCKS):
        print("跳过：没有 JE 的源码")
        return
    assert sorted(PICTURES) == sorted(name for name in BLOCKS if _java(name)[0]), "PICTURES 就是 JE 的物品模型是一张图的那些"
    for name in PICTURES:
        kind, short = _drawn(name)
        if kind != "picture":
            continue                    # 上面那一条已经报了
        space, path = _java(name)[1].split(":")
        (java,) = [found for found in [os.path.join(root, "textures", path + ".png") for root in _assets(space)] if os.path.isfile(found)]
        same = _samePicture(_picture(short), java)
        assert same is None or same == (name not in REDRAWN), (name, "和 JE 的图不一样" if name not in REDRAWN else "已经是 JE 的图了，从 REDRAWN 里去掉")


if __name__ == "__main__":
    raise SystemExit(kit.run(globals()))
