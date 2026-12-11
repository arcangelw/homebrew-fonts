import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import urllib.parse
import urllib.request
import zipfile


ROOT = Path(__file__).resolve().parent.parent
STYLES = {"Regular": 400, "Bold": 700, "Italic": 400, "BoldItalic": 700}


class FontError(ValueError):
    pass


def catalog(name):
    return json.loads((ROOT / "catalog" / f"{name}.json").read_text(encoding="utf-8"))


def outside_repository(path):
    resolved = Path(path).expanduser().resolve()
    if resolved == ROOT or ROOT in resolved.parents:
        raise FontError("字体缓存和输出必须位于仓库外")
    return resolved


def safe_relative(name):
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts or "\\" in name or not relative.parts:
        raise FontError(f"不安全的相对文件名：{name}")
    return relative


def digest_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fetch(artifact, destination, online):
    destination = outside_repository(destination)
    if destination.is_file() and digest_file(destination) == artifact["sha256"]:
        return
    if not online:
        raise FontError("缓存缺失或摘要不符，请先运行对应来源的 download 命令")
    if urllib.parse.urlparse(artifact["url"]).scheme != "https":
        raise FontError("来源必须使用 HTTPS")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        request = urllib.request.Request(artifact["url"], headers={"User-Agent": "Font-Workbench"})
        with urllib.request.urlopen(request, timeout=60) as response:
            with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as stream:
                temporary = Path(stream.name)
                shutil.copyfileobj(response, stream)
        if digest_file(temporary) != artifact["sha256"]:
            raise FontError(f"下载摘要不符：{destination.name}")
        os.replace(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def prepare_source(source_id, sources, cache, online):
    if source_id not in sources:
        raise FontError(f"未知来源：{source_id}")
    source = sources[source_id]
    directory = outside_repository(outside_repository(cache) / safe_relative(source_id))
    directory.mkdir(parents=True, exist_ok=True)
    for artifact in source["artifacts"]:
        destination = directory / safe_relative(artifact["file"])
        fetch(artifact, destination, online)
        if artifact.get("extract"):
            with zipfile.ZipFile(destination) as archive:
                for member in artifact["extract"]:
                    target = directory / safe_relative(member)
                    if target.is_symlink() or directory not in target.resolve().parents:
                        raise FontError("解包路径越过来源缓存目录")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(member) as source_stream, target.open("wb") as target_stream:
                        shutil.copyfileobj(source_stream, target_stream)
    return directory


def subset_font(font, codepoints):
    from fontTools import subset

    options = subset.Options()
    options.layout_features = ["*"]
    options.name_IDs = ["*"]
    options.name_legacy = True
    options.name_languages = ["*"]
    worker = subset.Subsetter(options=options)
    worker.populate(unicodes=codepoints)
    worker.subset(font)


def center_cjk(font, cell_width):
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    widths = {}
    assignments = {}
    glyph_order = list(font.getGlyphOrder())
    for codepoint, glyph in list(font.getBestCmap().items()):
        halfwidth = 0xFF61 <= codepoint <= 0xFFDC or 0xFFE8 <= codepoint <= 0xFFEE
        target = cell_width if halfwidth else cell_width * 2
        key = (glyph, target)
        if key not in assignments:
            variant = glyph
            if glyph in widths:
                variant = f"{glyph}.cell{target}"
                while variant in glyph_order:
                    variant += "_"
                font["glyf"][variant] = copy.deepcopy(font["glyf"][glyph])
                font["hmtx"][variant] = font["hmtx"][glyph]
                if "vmtx" in font:
                    font["vmtx"][variant] = font["vmtx"][glyph]
                glyph_order.append(variant)
            assignments[key] = variant
            widths[variant] = target
        variant = assignments[key]
        for subtable in font["cmap"].tables:
            if subtable.isUnicode() and subtable.cmap.get(codepoint) == glyph:
                subtable.cmap[codepoint] = variant
    font.setGlyphOrder(glyph_order)
    glyphset = font.getGlyphSet()
    flattened = {}
    for glyph in widths:
        if font["glyf"][glyph].isComposite():
            recording = DecomposingRecordingPen(glyphset)
            glyphset[glyph].draw(recording)
            pen = TTGlyphPen(None)
            recording.replay(pen)
            flattened[glyph] = pen.glyph()
    for glyph, outline in flattened.items():
        font["glyf"][glyph] = outline
    for glyph, target in widths.items():
        advance, bearing = font["hmtx"][glyph]
        outline = font["glyf"][glyph]
        if target == cell_width and advance > target and outline.numberOfContours > 0:
            scale = target / advance
            for index, (horizontal, vertical) in enumerate(outline.coordinates):
                outline.coordinates[index] = (round(horizontal * scale), vertical)
            bearing = round(bearing * scale)
            advance = target
        shift = round((target - advance) / 2)
        if outline.numberOfContours > 0:
            outline.coordinates.translate((shift, 0))
        outline.recalcBounds(font["glyf"])
        font["hmtx"][glyph] = (target, bearing + shift)


def rename_font(font, recipe, style, copyrights):
    family = recipe["family"]
    subfamily = "Bold Italic" if style == "BoldItalic" else style
    names = font["name"]
    for name_id in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 16, 17, 18, 21, 22, 25):
        names.removeNames(nameID=name_id)
    values = {
        0: "\n".join(sorted(copyrights)),
        1: family,
        2: subfamily,
        3: f"{family};1.000;{style}",
        4: f"{family} {subfamily}",
        5: "Version 1.000",
        6: f"{recipe['postscript_prefix']}-{style}",
        8: "Font Workbench",
        10: "Local composite; see accompanying source licenses and build.json.",
        13: "Licensed under the SIL Open Font License, Version 1.1. See accompanying licenses.",
        14: "https://openfontlicense.org",
        16: family,
        17: subfamily,
    }
    for name_id, value in values.items():
        names.setName(value, name_id, 3, 1, 0x409)
    font["OS/2"].usWeightClass = STYLES[style]
    font["OS/2"].fsSelection &= ~((1 << 0) | (1 << 5) | (1 << 6))
    font["OS/2"].fsSelection |= (1 if "Italic" in style else 0) | (32 if "Bold" in style else 0)
    if style == "Regular":
        font["OS/2"].fsSelection |= 64
    font["head"].macStyle = (1 if "Bold" in style else 0) | (2 if "Italic" in style else 0)
    font["head"].fontRevision = 1.0
    font["post"].isFixedPitch = 1


def validate_output(path, family, cell_width, cjk_codes):
    from fontTools.ttLib import TTFont

    with TTFont(path) as font:
        cmap = font.getBestCmap()
        if font["name"].getDebugName(16) != family:
            raise FontError("输出字体族名称不符")
        for codepoint in range(32, 127):
            if codepoint not in cmap or font["hmtx"][cmap[codepoint]][0] != cell_width:
                raise FontError("输出 ASCII 等宽检查失败")
        if not cjk_codes.issubset(cmap):
            raise FontError("输出缺少选定的 CJK 字符")
        for codepoint in cjk_codes:
            halfwidth = 0xFF61 <= codepoint <= 0xFFDC or 0xFFE8 <= codepoint <= 0xFFEE
            expected = cell_width if halfwidth else cell_width * 2
            if font["hmtx"][cmap[codepoint]][0] != expected:
                raise FontError(f"输出 CJK 字宽检查失败：U+{codepoint:04X}")
        return len(cmap)


def build(recipe_id, recipes, sources, cache, output):
    from fontTools import version as fonttools_version
    from fontTools.merge import Merger
    from fontTools.ttLib import TTFont
    from fontTools.ttLib.scaleUpem import scale_upem
    from fontTools.varLib.instancer import instantiateVariableFont

    if recipe_id not in recipes:
        raise FontError("未知配方，请运行 list 查看可用配方")
    recipe = recipes[recipe_id]
    source_ids = [recipe["latin"], recipe["cjk"]]
    if any(sources[source_id]["license"] != "OFL-1.1" for source_id in source_ids):
        raise FontError("当前合成器只支持已核查为 OFL-1.1 的来源")
    output = outside_repository(output)
    if output.exists():
        raise FontError("输出目录已存在，请选择新的目录")
    directories = {
        source_id: prepare_source(source_id, sources, cache, online=False)
        for source_id in source_ids
    }
    latin_source = sources[recipe["latin"]]
    latin_directory = directories[recipe["latin"]]
    cjk_directory = directories[recipe["cjk"]]
    with TTFont(latin_directory / safe_relative(latin_source["fonts"]["Regular"])) as reference:
        upem = reference["head"].unitsPerEm
        cell_width = reference["hmtx"][reference.getBestCmap()[ord("A")]][0]
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".font-build-", dir=output.parent) as temporary:
        workspace = Path(temporary)
        result = workspace / "result"
        result.mkdir()
        copyrights = set()
        cjk_codes = None
        for weight in (400, 700):
            print(f"正在准备中文：{weight}", flush=True)
            with TTFont(cjk_directory / safe_relative(recipe["cjk_font"])) as original:
                for record in original["name"].names:
                    if record.nameID == 0:
                        copyrights.add(record.toUnicode())
                axes = {axis.axisTag: axis.defaultValue for axis in original["fvar"].axes}
                axes["wght"] = weight
                chinese = instantiateVariableFont(original, axes, inplace=False)
            try:
                if "glyf" not in chinese:
                    raise FontError("当前合成器只支持 TrueType 轮廓")
                if chinese["head"].unitsPerEm != upem:
                    scale_upem(chinese, upem)
                codes = {
                    codepoint for codepoint in chinese.getBestCmap()
                    if any(start <= codepoint <= end for start, end in recipe["cjk_ranges"])
                }
                if not codes:
                    raise FontError("中文来源不包含所选 CJK 范围")
                cjk_codes = codes
                subset_font(chinese, codes)
                center_cjk(chinese, cell_width)
                for tag in ("vhea", "vmtx", "VORG", "STAT", "DSIG"):
                    if tag in chinese:
                        del chinese[tag]
                chinese.save(workspace / f"cjk-{weight}.ttf")
            finally:
                chinese.close()
        generated = []
        for style, weight in STYLES.items():
            print(f"正在合成：{style}", flush=True)
            with TTFont(latin_directory / safe_relative(latin_source["fonts"][style])) as latin:
                for record in latin["name"].names:
                    if record.nameID == 0:
                        copyrights.add(record.toUnicode())
                subset_font(latin, set(latin.getBestCmap()) - cjk_codes)
                latin.save(workspace / "latin.ttf")
            merged = Merger().merge([str(workspace / "latin.ttf"), str(workspace / f"cjk-{weight}.ttf")])
            try:
                rename_font(merged, recipe, style, copyrights)
                merged["OS/2"].xAvgCharWidth = cell_width
                path = result / f"{recipe['postscript_prefix']}-{style}.ttf"
                merged.save(path)
                with TTFont(path) as checked:
                    checked["OS/2"].usWinAscent = max(checked["OS/2"].usWinAscent, checked["head"].yMax)
                    checked["OS/2"].usWinDescent = max(checked["OS/2"].usWinDescent, -checked["head"].yMin)
                    checked.save(path)
                coverage = validate_output(path, recipe["family"], cell_width, cjk_codes)
                generated.append({"file": path.name, "sha256": digest_file(path), "characters": coverage})
            finally:
                merged.close()
        notices = result / "licenses"
        notices.mkdir()
        for source_id in source_ids:
            for name in sources[source_id]["license_files"]:
                shutil.copyfile(
                    directories[source_id] / safe_relative(name),
                    notices / f"{source_id}-{Path(name).name}",
                )
        report = {
            "recipe": recipe_id,
            "family": recipe["family"],
            "fonttools": fonttools_version,
            "license": "OFL-1.1",
            "recipe_parameters": recipe,
            "sources": {source_id: sources[source_id] for source_id in source_ids},
            "outputs": generated,
        }
        (result / "build.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        result.rename(output)
    print(f"已生成 {len(generated)} 种样式：{output}")


def main():
    parser = argparse.ArgumentParser(description="从固定官方来源下载字体并在仓库外本地合成")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="列出来源和配方")
    download = commands.add_parser("download", help="下载并校验固定上游字体")
    download.add_argument("source")
    build_command = commands.add_parser("build", help="使用已下载缓存离线合成")
    build_command.add_argument("recipe")
    build_command.add_argument("--output", type=Path)
    for command in (download, build_command):
        command.add_argument("--cache-dir", type=Path, default=Path.home() / ".cache/font-workbench")
    arguments = parser.parse_args()
    try:
        sources = catalog("sources")
        recipes = catalog("recipes")
        if arguments.command == "list":
            for source_id, source in sources.items():
                print(f"来源：{source_id} | {source['version']} | {source['license']}")
            for recipe_id, recipe in recipes.items():
                print(f"配方：{recipe_id} | {recipe['family']}")
        elif arguments.command == "download":
            directory = prepare_source(arguments.source, sources, arguments.cache_dir, online=True)
            print(f"已下载并校验：{directory}")
        else:
            output = arguments.output or Path.home() / "font-builds" / arguments.recipe
            build(arguments.recipe, recipes, sources, arguments.cache_dir, output)
    except ImportError:
        print("合成需要 fontTools，请先安装 requirements.txt 中的依赖。", file=sys.stderr)
        return 1
    except (FontError, OSError, KeyError, zipfile.BadZipFile) as error:
        print(f"失败：{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
