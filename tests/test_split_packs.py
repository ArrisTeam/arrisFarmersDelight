# -*- coding: utf-8 -*-
# runner: both
"""本体与前置两个作品的拆分边界（照创想附加的 tests/test_split_packs.py）：

- 本体作品「棱花Arris-农夫乐事」（arrisFarmersDelightBp / arrisFarmersDelightRp）是空包：git 里只有两个 manifest、行为包的
  entities/.gitkeep 与资源包的 textures/.gitkeep（网易按这两个文件夹认子包）。农夫乐事没有网易通用设置要替前置注册，本体没有脚本；
  新内容一律放进前置（bp/、rp/）。出包工具（tools/release_zips.py 的空包检查）看的是本机的文件夹，这里守的是入了库的那份；
- 前置作品「棱花Arris-农夫乐事 前置」（bp / rp）是全部内容：脚本根 arrisFarmersDelightScripts 在前置行为包里；
- 四个 manifest 同一个版本号、八个 UUID 两两不同、模块类型对得上，名字和说明是定下的那几句；本体不写 dependencies，
  前置资源包也不写，前置行为包只有对外部作品的那一条 3ca4eaf4-…（原样留着）：前置和本体之间的关系在开发者平台上设，不写进 manifest；
- release.json 列着这四个 manifest（前置行为包的在第一个：版本号的权威来源），两个作品的包文件夹正好是这四个、不重不漏，
  仓库根下一层入了库的包文件夹也正好是这四个。
- 包里的路径不带网易认包用的词：机审按路径里的子串认包（错误码 38；团队的旅行背包在 btn_alch_entities.png 上被驳过），路径里一出现
  entities 就把它前面那段当成另一个行为包的根，资源包按 textures、shader 认；这几个词只能是自己那种包顶层的那个文件夹。
"""
from __future__ import print_function

import io
import json
import os
import subprocess

import fdtest

ROOT = fdtest.ROOT
MAIN_BP, MAIN_RP = "arrisFarmersDelightBp", "arrisFarmersDelightRp"
CONTENT_BP, CONTENT_RP = "bp", "rp"
MAIN_FILES = {
    MAIN_BP: ["entities/.gitkeep", "manifest.json"],
    MAIN_RP: ["manifest.json", "textures/.gitkeep"],
}
MODULE_TYPES = {MAIN_BP: "data", MAIN_RP: "resources", CONTENT_BP: "data", CONTENT_RP: "resources"}
NAMES = {   # 包文件夹 -> (header.name, header 和 module 的 description)
    MAIN_BP: (u"棱花Arris-农夫乐事", u"棱花Arris-农夫乐事 本体行为包（空包，内容在前置包）"),
    MAIN_RP: (u"棱花Arris-农夫乐事 资源", u"棱花Arris-农夫乐事 本体资源包（空包，内容在前置包）"),
    CONTENT_BP: (u"棱花Arris-农夫乐事 前置", u"棱花Arris-农夫乐事 前置行为包（全部内容；单独装也能玩，装有沉浸式交互前置时启用联动）"),
    CONTENT_RP: (u"棱花Arris-农夫乐事 前置资源", u"棱花Arris-农夫乐事 前置资源包（全部内容）"),
}
WORKS = [("arrisFarmersDelight", [MAIN_BP, MAIN_RP], True), ("arrisFarmersDelightContent", [CONTENT_BP, CONTENT_RP], False)]
OUTSIDE_DEPENDENCY = "3ca4eaf4-0177-4d9b-ab1f-bf863a9976fa"     # 前置行为包对外部作品的固定依赖（arrisJei 的 bp 里也有同一条）：版本号工具不动它
SCRIPT_ROOT = "bp/arrisFarmersDelightScripts"


def _json(rel):
    with io.open(os.path.join(ROOT, *rel.split("/")), encoding="utf-8-sig") as handle:
        return json.load(handle)


def _gitFiles():
    """入了库的文件（相对仓库根，/ 分隔，工作区里还在的）；没有 git（只拷了一份源码）时是 None。"""
    try:
        out = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    except (OSError, subprocess.CalledProcessError):
        return None
    return [name for name in out.decode("utf-8").split("\0") if name and os.path.isfile(os.path.join(ROOT, *name.split("/")))]


def _filesIn(folder):
    """这个文件夹里入了库的文件（相对它，/ 分隔，排好序）；没有 git 时看文件夹本身，不算 Python 缓存。"""
    tracked = _gitFiles()
    if tracked is not None:
        return sorted(name[len(folder) + 1:] for name in tracked if name.startswith(folder + "/"))
    found = []
    base = os.path.join(ROOT, folder)
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [name for name in dirnames if name != "__pycache__"]
        found += [os.path.relpath(os.path.join(dirpath, name), base).replace(os.sep, "/")
                  for name in filenames if not name.endswith((".pyc", ".pyo"))]
    return sorted(found)


def _packFolders():
    """仓库根下一层带 manifest.json 的文件夹（入了库的；没有 git 时看本机的，点开头的不算）。"""
    tracked = _gitFiles()
    if tracked is not None:
        return sorted(name.split("/")[0] for name in tracked if name.count("/") == 1 and name.endswith("/manifest.json"))
    return sorted(name for name in os.listdir(ROOT)
                  if not name.startswith(".") and os.path.isfile(os.path.join(ROOT, name, "manifest.json")))


def testTheMainWorkIsTwoEmptyPacks():
    for folder, expected in sorted(MAIN_FILES.items()):
        found = _filesIn(folder)
        assert found == expected, "%s 只能有 manifest.json 和占位的 .gitkeep（新内容放进 bp/、rp/）：%r" % (folder, found)
        placeholder = [name for name in expected if name.endswith(".gitkeep")][0]
        assert os.path.getsize(os.path.join(ROOT, folder, *placeholder.split("/"))) == 0, "%s/%s 是空的占位文件" % (folder, placeholder)


def testTheScriptRootIsInTheContentWork():
    assert os.path.isfile(os.path.join(ROOT, *(SCRIPT_ROOT + "/modMain.py").split("/"))), "脚本根在前置行为包里"
    for folder in (MAIN_BP, MAIN_RP):
        assert not [name for name in _filesIn(folder) if name.endswith(".py")], "本体没有脚本：%s" % folder


def testFourManifestsOneVersionEightDistinctUuids():
    uuids, versions = [], set()
    for folder, moduleType in sorted(MODULE_TYPES.items()):
        manifest = _json(folder + "/manifest.json")
        header = manifest["header"]
        uuids.append(header["uuid"])
        uuids.extend(module["uuid"] for module in manifest["modules"])
        versions.add(tuple(header["version"]))
        versions.update(tuple(module["version"]) for module in manifest["modules"])
        types = [module["type"] for module in manifest["modules"]]
        assert types == [moduleType], (folder, types)
        assert manifest["format_version"] == 2, folder
    assert len(uuids) == 8 and len(set(uuids)) == 8, "四个 manifest 的 header、module 一共八个 UUID，两两不同：%r" % uuids
    assert len(versions) == 1, "四个 manifest 同一个版本号：%r" % sorted(versions)


def testNamesAndDescriptions():
    for folder, (name, description) in sorted(NAMES.items()):
        manifest = _json(folder + "/manifest.json")
        assert manifest["header"]["name"] == name, folder
        assert manifest["header"]["description"] == description, folder
        assert [module.get("description") for module in manifest["modules"]] == [description], "module 的说明跟 header 的一样：%s" % folder


def testNoDependencyBetweenTheTwoWorks():
    for folder in (MAIN_BP, MAIN_RP, CONTENT_RP):
        assert "dependencies" not in _json(folder + "/manifest.json"), folder
    assert _json(CONTENT_BP + "/manifest.json")["dependencies"] == [{"uuid": OUTSIDE_DEPENDENCY, "version": [1, 0, 0]}], \
        "前置行为包只有对外部作品的那一条依赖，原样留着"


def testReleaseJsonShipsTheseFourPacksAsTwoWorks():
    cfg = _json("release.json")
    manifests = [folder + "/manifest.json" for folder in sorted(MODULE_TYPES)]
    assert cfg["manifests"][0] == CONTENT_BP + "/manifest.json", "版本号的权威来源是前置行为包的 manifest"
    assert sorted(cfg["manifests"]) == manifests, cfg["manifests"]
    works = [(work["name"], list(work["packs"]), bool(work.get("empty"))) for work in cfg["packages"]]
    assert works == WORKS, works
    packs = [pack for work in cfg["packages"] for pack in work["packs"]]
    assert sorted(packs) == sorted(MODULE_TYPES) and len(packs) == len(set(packs)), "两个作品的包文件夹正好是这四个、不重不漏：%r" % packs
    assert _packFolders() == sorted(MODULE_TYPES), "仓库根下一层的包文件夹正好是这四个：%r" % _packFolders()


PACK_WORDS = (("entities", "data", "entities"), ("textures", "resources", "textures"), ("shader", "resources", "shaders"))    # (词, 哪种包, 顶层的文件夹)


def testNoPathInsideAPackCarriesAWordNeteaseRecognisesPacksBy():
    for pack, kind in sorted(MODULE_TYPES.items()):
        paths = _filesIn(pack)
        assert paths, pack
        for word, owner, folder in PACK_WORDS:
            bad = [path for path in paths if word in path.lower() and not (kind == owner and path.lower().startswith(folder + "/"))]
            assert not bad, "%s 里的路径带着 %r（机审会把前面那段当成另一个包的根，整包驳回），改个名字: %r" % (pack, word, bad[:5])


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
