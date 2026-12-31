# -*- coding: utf-8 -*-
# runner: both
"""砧板方块实体的几何（rp/models/entity/cutting_board.geo.json 的 bone）贴图照 JE 1.3.4 的 models/block/cutting_board.json

JE 1.3.4 的 cutting_board.png 比旧图多了第 15 行：板子四周的侧边各面都取这一行（旧图没有这一行，侧面取的是板面边上那几行）。
这里逐块对 JE 的四个元素（板、把手、把手两边的两小块）：位置一样（文件里 x 取反），JE 写了的面这边也写、没写的这边也不写，
每个面取贴图上的同一块（只比那一块的范围，不比朝向）。没有 .refs 时只查侧面都取第 15 行。
描边（board_glow）用的是另一张图，不在这里。
背包图标（blocks.json 的 block_icon，方块实体画的方块背包里只画这一张）是 tools/gen_board_icon.py 从砧板贴图里裁出来的：
几何里朝上那几面取的那几块原样留着，别处（第 15 行的侧边那一条）透明。
拿在手里（还有掉在地上、别的生物拿着）引擎只画 client_entity 里叫 default 的几何，不跑渲染控制器、动画和脚本（Strata 引擎研究
BLOCK_ENTITY_MODEL_ENGINE §7），几何照方块的格子摆：砧板只有最底下 1 像素厚，原来第三人称吊在手下面、第一人称落到画面外。
所以 default 是抬到方块正中（y 7.5..8.5）的一份 cutting_board_hand.geo.json，和世界里那份只差高度；世界里的两个渲染控制器画 board 那份。
前置包格子里的砧板也是画这份 default 的掉落物：它自己那一行摆法是照贴底的旧几何量的，主包联动时照抬高的像素数重登一次
（Compat/Diegesis/DropPoseClientLink）。抬高几像素只写在那个模块里（HAND_LIFT），这里拿两份几何量出来的高度差同时核几何和登的 offset：
改了一边没改另一边都会红。
"""
from __future__ import print_function

import ast
import io
import json
import os

import fdtest
import pngkit
import prereqdir

GEOMETRY = os.path.join(fdtest.ROOT, "rp", "models", "entity", "cutting_board.geo.json")
HAND = os.path.join(fdtest.ROOT, "rp", "models", "entity", "cutting_board_hand.geo.json")
Drops = fdtest.load("Compat.Diegesis.DropPoseClientLink")
LIFT = Drops.HAND_LIFT      # 手里那份抬多高（像素）：1 像素厚的板放到方块正中；前置包格子里的摆法跟着它
JE = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "resources", "assets", "farmersdelight", "models", "block", "cutting_board.json")
SIDES = ("north", "south", "east", "west")


def _read(path):
    with io.open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def _board():
    (geometry,) = _read(GEOMETRY)["minecraft:geometry"]
    (bone,) = [bone for bone in geometry["bones"] if bone["name"] == "bone"]
    return bone["cubes"]


def _area(face):
    """这一面取贴图上的哪一块：(u 小, v 小, u 大, v 大)。"""
    (u, v), (w, h) = face["uv"], face["uv_size"]
    return (min(u, u + w), min(v, v + h), max(u, u + w), max(v, v + h))


def testEverySideTakesTheEdgeRow():
    sides = [face for cube in _board() for name, face in cube["uv"].items() if name in SIDES]
    assert len(sides) == 12, len(sides)
    for face in sides:
        assert _area(face)[1::2] == (15, 16), face


def testEveryFaceTakesWhatJavaTakes():
    if not os.path.isfile(JE):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    elements = _read(JE)["elements"]
    cubes = _board()
    assert len(cubes) == len(elements) == 4
    for element in elements:
        start = element["from"]
        (cube,) = [cube for cube in cubes if [-cube["origin"][0] - cube["size"][0]] + cube["origin"][1:] == start
                   and cube["size"] == [end - low for end, low in zip(element["to"], start)]]
        assert sorted(cube["uv"]) == sorted(element["faces"]), element["name"]
        for name, face in element["faces"].items():
            u0, v0, u1, v1 = face["uv"]
            assert _area(cube["uv"][name]) == (min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)), (element["name"], name)


def _json(*parts):
    return _read(os.path.join(fdtest.ROOT, "rp", *parts))


def testTheIconIsTheTopOfTheBoardPicture():
    look = _json("blocks.json")["arris:cutting_board"]["client_entity"]
    assert look["hand_model_use_client_entity"] is True and look["block_icon"] == "arris:cutting_board_icon", look
    assert _json("textures", "terrain_texture.json")["texture_data"]["arris:cutting_board_icon"] == {"textures": "textures/blocks/cutting_board_icon"}
    _w, _h, source = pngkit.read(os.path.join(fdtest.ROOT, "rp", "textures", "blocks", "cutting_board.png"))
    _w, _h, icon = pngkit.read(os.path.join(fdtest.ROOT, "rp", "textures", "blocks", "cutting_board_icon.png"))
    top = [_area(cube["uv"]["up"]) for cube in _board()]
    for y, row in enumerate(icon):
        for x, pixel in enumerate(row):
            inside = any(u0 <= x < u1 and v0 <= y < v1 for u0, v0, u1, v1 in top)
            wanted = source[y][x] if inside else None
            assert (pixel == wanted) if inside else pixel[3] == 0, (x, y, pixel, wanted, "先跑 py -3 tools/gen_board_icon.py")
    assert all(pixel[3] == 0 for pixel in icon[15]), "第 15 行是侧边那一条，不进图标"


def testTheHandDrawsARaisedCopyAndTheWorldDrawsTheBoard():
    entity = _json("entity", "cutting_board.json")["minecraft:client_entity"]["description"]
    assert entity["geometry"] == {"default": "geometry.cutting_board_hand", "board": "geometry.cutting_board"}, entity["geometry"]
    controllers = _json("render_controllers", "cutting_board.render_controllers.json")["render_controllers"]
    assert sorted(controllers) == ["controller.render.arris_cutting_board", "controller.render.arris_cutting_board_glow"]
    assert all(controller["geometry"] == "Geometry.board" for controller in controllers.values()), "世界里画 board 那份，default 只给手里用"
    (hand,) = _read(HAND)["minecraft:geometry"]
    assert hand["description"]["identifier"] == "geometry.cutting_board_hand" and [bone["name"] for bone in hand["bones"]] == ["bone"]
    world = _board()
    assert len(hand["bones"][0]["cubes"]) == len(world)
    for mine, theirs in zip(hand["bones"][0]["cubes"], world):
        assert mine["size"] == theirs["size"] and mine["uv"] == theirs["uv"], (mine, theirs)
        assert mine["origin"] == [theirs["origin"][0], theirs["origin"][1] + LIFT, theirs["origin"][2]], (mine["origin"], theirs["origin"])


def _measuredLift():
    """两份几何量出来的高度差（像素）：每一块都一样才算数。"""
    (hand,) = _read(HAND)["minecraft:geometry"]
    lifts = set(mine["origin"][1] - theirs["origin"][1] for mine, theirs in zip(hand["bones"][0]["cubes"], _board()))
    assert len(lifts) == 1, ("手里那份每一块抬得一样高", lifts)
    return lifts.pop()


class _Api(object):
    """前置包客户端接口的替身：只记 registerDropPose 登了什么。"""

    def __init__(self):
        self.poses = []

    def registerDropPose(self, names, **pose):
        self.poses.append((names, pose))


def testTheGridPoseGoesDownByTheLiftOfTheHandGeometry():
    lift = _measuredLift()
    api = _Api()
    Drops.link(type("Ctx", (object,), {"api": api})())
    x, y, z = Drops.FLUSH
    assert api.poses == [("arris:cutting_board", {"lying": True, "scale": Drops.SCALE, "offset": (x, y - lift / 16.0, z)})], \
        (api.poses, lift, "几何抬了多少，格子里就往下挪多少（offset 的单位是模型棱长，一格 16 像素）")
    if lift == 7.5:
        assert api.poses[0][1]["offset"] == (0.5, -0.71875, -0.5), "抬 7.5 像素时测的人在游戏里验过的那个数"


def testThePrerequisitesOwnLineIsStillTheOneForTheFlushGeometry():
    """前置包那一行（Vanilla/Client/ModBlockShapes.dropPoses）要还是照贴底的旧几何量的：主包是在它上面减掉抬高的那段。
    它改了（比如照抬高的几何重量过），FLUSH / SCALE 跟着核一遍，或者拿掉主包这一步。只读源码，不导入前置包。"""
    path = os.path.join(prereqdir.SCRIPTS, "Vanilla", "Client", "ModBlockShapes.py") if prereqdir.SCRIPTS else None
    if path is None or not os.path.isfile(path):
        print("跳过：找不到前置包工程（或它的 Vanilla/Client/ModBlockShapes.py）")
        return
    with io.open(path, "rb") as handle:
        tree = ast.parse(handle.read())     # 字节：py2 的 ast.parse 不收带编码声明的 unicode
    lines = [dict((word.arg, ast.literal_eval(word.value)) for word in node.keywords) for node in ast.walk(tree)
             if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "register" and node.args
             and _literal(node.args[0]) == Drops.NAME]
    assert lines == [{"lying": True, "scale": Drops.SCALE, "offset": Drops.FLUSH}], lines


def _literal(node):
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError):     # 不是字面量（名字、拼起来的串、列表推导）
        return None


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
