# -*- coding: utf-8 -*-
# runner: both
"""联动文档的入口页 docs/README.md 和代码、别的文档对得上。

- 页里的相对链接指向的文件都在（网址、只有锚点的不查）；docs/ 下的每一篇和 linkage.md 都在页里链到了；
- 页里写的 ext.xxx（含 ext.recipes.xxx、ext.tags.xxx、ext.devices.xxx、ext.crops.xxx）在 Api/ExtensionApi/ 里真有这个名字：
  读源码（ast）找类里定义的方法、属性，不导入；ext.tags 的大写名字是词表 Shared/Data/Tags.py 里的常量；
- 带"端"和"能力名"两列的表：能力名一列里加了反引号的都是 Events 登记了的能力名，写的端和它登记在哪一端一样；
  两端的能力名每个都在这几张表里出现过（加了能力名，这一页也补一行）。
能力名一列里只给能力名加反引号；别的措辞随便改，这里不管。
"""
from __future__ import print_function

import ast
import io
import os
import re

import fdtest

Events = fdtest.load("Api.ExtensionApi.Events")
DOCS = os.path.join(fdtest.ROOT, "docs")
INDEX = os.path.join(DOCS, "README.md")
SCRIPTS = os.path.join(fdtest.BP, fdtest.SCRIPTS)
API = os.path.join(SCRIPTS, "Api", "ExtensionApi")
# ext 的哪一层 -> (Api/ExtensionApi 下的文件, 类名)；"" 是 ext 自己（门面）
LAYERS = {"": ("Facade.py", "ExtensionApiFacade"), "recipes": ("Recipes.py", "Recipes"), "tags": ("Registries.py", "TagView"),
          "devices": ("Devices.py", "Devices"), "crops": ("Crops.py", "Crops")}
SIDES = ((u"服务端", "server"), (u"客户端", "client"))


def _text(path):
    with io.open(path, encoding="utf-8") as handle:
        return handle.read()


def _tree(path):
    """源码的语法树；读字节交给 ast（py2 的 ast.parse 不收带编码声明的 unicode）。"""
    with io.open(path, "rb") as handle:
        return ast.parse(handle.read())


def _members(fileName, className):
    """这个类里 def 的名字（方法和 property）。"""
    for node in _tree(os.path.join(API, fileName)).body:
        if isinstance(node, ast.ClassDef) and node.name == className:
            return set(item.name for item in node.body if isinstance(item, ast.FunctionDef))
    raise AssertionError("%s 里没有 class %s" % (fileName, className))


def _isString(node):
    if hasattr(ast, "Constant") and isinstance(node, ast.Constant):      # py3：字面量都是 Constant
        return isinstance(node.value, str)
    return node.__class__.__name__ == "Str"                               # py2


def _constants():
    """词表 Shared/Data/Tags.py 顶层赋了字符串的大写名字（ext.tags 照它们挂名字常量）。"""
    found = set()
    for node in _tree(os.path.join(SCRIPTS, "Shared", "Data", "Tags.py")).body:
        if isinstance(node, ast.Assign) and _isString(node.value):
            found.update(target.id for target in node.targets if isinstance(target, ast.Name) and target.id.isupper())
    return found


def _extNames(page):
    """页里代码片段中写的 ext.xxx -> {(层, 名字)}：ext.recipes.findRecipe 是 ("recipes", "findRecipe")，ext.side 是 ("", "side")。"""
    found = set()
    for span in re.findall(u"`[^`]+`", page):
        for dotted in re.findall(u"\\bext((?:\\.[A-Za-z_][A-Za-z0-9_]*)+)", span):
            parts = dotted[1:].split(".")
            found.add((parts[0], parts[1]) if len(parts) > 1 and parts[0] in LAYERS else ("", parts[0]))
    return found


def _capabilityRows(page):
    """带"端"和"能力名"两列的表的每一行 -> (端那一格, 能力名那一格)。"""
    rows, header = [], None
    for line in page.splitlines():
        line = line.strip()
        if not line.startswith(u"|"):
            header = None
            continue
        cells = [cell.strip() for cell in line.strip(u"|").split(u"|")]
        if header is None:
            header = cells
        elif not all(re.match(u"^:?-+:?$", cell) for cell in cells) and u"端" in header and u"能力名" in header:
            rows.append((cells[header.index(u"端")], cells[header.index(u"能力名")]))
    return rows


def _sides(cell):
    if u"两端" in cell:
        return set(["server", "client"])
    return set(side for word, side in SIDES if word in cell)


def testLinkedFilesExist():
    page = _text(INDEX)
    links = [link.split(u"#")[0] for link in re.findall(u"\\]\\(([^)\\s]+)\\)", page)
             if not re.match(u"^[a-z]+:", link) and not link.startswith(u"#")]
    assert links, "页里没有链接"
    missing = [link for link in links if not os.path.isfile(os.path.normpath(os.path.join(DOCS, link)))]
    assert not missing, "链到的文件不在：%r" % missing
    linked = set(os.path.normpath(os.path.join(DOCS, link)) for link in links)
    wanted = [os.path.join(DOCS, name) for name in sorted(os.listdir(DOCS)) if name.endswith(".md") and name != "README.md"]
    wanted.append(os.path.join(fdtest.ROOT, "linkage.md"))
    absent = [os.path.basename(path) for path in wanted if os.path.normpath(path) not in linked]
    assert not absent, "文档表里没有：%r" % absent


def testEveryExtNameIsInTheApi():
    members = dict((layer, _members(*where)) for layer, where in LAYERS.items())
    constants = _constants()
    names = _extNames(_text(INDEX))
    assert ("recipes", "createBuilder") in names and ("", "hasCapability") in names, sorted(names)
    unknown = []
    for layer, name in sorted(names):
        if layer and layer not in members[""]:
            unknown.append("ext." + layer)
        elif layer == "tags" and name.isupper():
            if name not in constants:
                unknown.append("ext.tags." + name)
        elif name not in members[layer]:
            unknown.append(".".join(part for part in ("ext", layer, name) if part))
    assert not unknown, "Api/ExtensionApi 里没有：%r" % unknown


def testCapabilitiesAreRegisteredOnTheSidesWritten():
    rows = _capabilityRows(_text(INDEX))
    assert rows, "没找到带端和能力名两列的表"
    seen, wrong = set(), []
    for sideCell, capabilityCell in rows:
        written = _sides(sideCell)
        for name in re.findall(u"`([^`]+)`", capabilityCell):
            registered = set(side for side, names in (("server", Events.SERVER_CAPABILITIES), ("client", Events.CLIENT_CAPABILITIES))
                             if name in names)
            if registered != written:
                wrong.append((name, sorted(written), sorted(registered)))
            seen.add(name)
    assert not wrong, "能力名、写的端、Events 里登记的端：%r" % wrong
    missing = sorted((Events.SERVER_CAPABILITIES | Events.CLIENT_CAPABILITIES) - seen)
    assert not missing, "总览里没写到的能力名：%r" % missing


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
