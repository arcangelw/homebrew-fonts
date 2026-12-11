import hashlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile


ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("font_workbench", ROOT / "scripts/fonts.py")
fonts = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fonts)


class DownloadTests(unittest.TestCase):
    def test_verified_cache_does_not_use_network(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "source.bin"
            destination.write_bytes(b"source")
            artifact = {"url": "https://example.invalid/source", "sha256": hashlib.sha256(b"source").hexdigest()}
            with patch.object(fonts.urllib.request, "urlopen") as request:
                fonts.fetch(artifact, destination, online=True)
            request.assert_not_called()

    def test_bad_download_is_not_published(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "source.bin"
            artifact = {"url": "https://example.invalid/source", "sha256": "0" * 64}
            with patch.object(fonts.urllib.request, "urlopen", return_value=io.BytesIO(b"wrong")):
                with self.assertRaisesRegex(fonts.FontError, "摘要不符"):
                    fonts.fetch(artifact, destination, online=True)
            self.assertFalse(destination.exists())
            self.assertEqual(list(Path(temporary).iterdir()), [])

    def test_offline_download_fails_when_cache_is_missing(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(fonts.FontError, "缓存缺失"):
                fonts.fetch({"sha256": "0" * 64}, Path(temporary) / "missing", online=False)

    def test_only_selected_archive_members_are_extracted(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "example"
            directory.mkdir()
            archive_path = directory / "source.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("selected.txt", "selected")
                archive.writestr("unselected.txt", "unselected")
            sources = {
                "example": {"artifacts": [{
                    "file": "source.zip",
                    "sha256": fonts.digest_file(archive_path),
                    "extract": ["selected.txt"],
                }]}
            }
            fonts.prepare_source("example", sources, Path(temporary), online=False)
            self.assertEqual((directory / "selected.txt").read_text(), "selected")
            self.assertFalse((directory / "unselected.txt").exists())

    def test_archive_cannot_traverse_parent(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "example"
            directory.mkdir()
            archive_path = directory / "source.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("../escaped.txt", "escaped")
            sources = {
                "example": {"artifacts": [{
                    "file": "source.zip",
                    "sha256": fonts.digest_file(archive_path),
                    "extract": ["../escaped.txt"],
                }]}
            }
            with self.assertRaisesRegex(fonts.FontError, "不安全"):
                fonts.prepare_source("example", sources, Path(temporary), online=False)
            self.assertFalse((Path(temporary) / "escaped.txt").exists())


class BoundaryTests(unittest.TestCase):
    def test_repository_and_children_cannot_hold_fonts(self):
        for path in (ROOT, ROOT / "ignored-font-cache"):
            with self.subTest(path=path):
                with self.assertRaisesRegex(fonts.FontError, "仓库外"):
                    fonts.outside_repository(path)

    def test_symlink_into_repository_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            link = Path(temporary) / "linked"
            link.symlink_to(ROOT, target_is_directory=True)
            with self.assertRaisesRegex(fonts.FontError, "仓库外"):
                fonts.outside_repository(link / "cache")

    def test_unsafe_member_names_are_rejected(self):
        for name in ("../file", "/absolute", "nested/../../file", "nested\\file"):
            with self.subTest(name=name):
                with self.assertRaises(fonts.FontError):
                    fonts.safe_relative(name)

    def test_unknown_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(fonts.FontError, "未知来源"):
                fonts.prepare_source("oppo-sans", fonts.catalog("sources"), Path(temporary), online=False)

    def test_unknown_recipe_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(fonts.FontError, "未知配方"):
                fonts.build("unknown-recipe", fonts.catalog("recipes"), fonts.catalog("sources"), Path(temporary), Path(temporary) / "result")

    def test_non_ofl_sources_cannot_enter_build(self):
        recipes = {"example": {"latin": "restricted", "cjk": "restricted"}}
        sources = {"restricted": {"license": "proprietary"}}
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(fonts.FontError, "OFL"):
                fonts.build("example", recipes, sources, Path(temporary), Path(temporary) / "result")

    def test_existing_output_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "result"
            output.mkdir()
            sentinel = output / "keep.txt"
            sentinel.write_text("keep")
            with self.assertRaisesRegex(fonts.FontError, "已存在"):
                fonts.build("personal-cjk-mono", fonts.catalog("recipes"), fonts.catalog("sources"), Path(temporary), output)
            self.assertEqual(sentinel.read_text(), "keep")


class GlyphTests(unittest.TestCase):
    def test_shared_fullwidth_and_halfwidth_glyphs_are_separated(self):
        from fontTools.fontBuilder import FontBuilder
        from fontTools.pens.ttGlyphPen import TTGlyphPen

        builder = FontBuilder(1000, isTTF=True)
        builder.setupGlyphOrder([".notdef", "shared"])
        builder.setupCharacterMap({0x3131: "shared", 0xFFA1: "shared"})
        empty = TTGlyphPen(None)
        outline = TTGlyphPen(None)
        outline.moveTo((0, 0))
        outline.lineTo((1000, 0))
        outline.lineTo((1000, 700))
        outline.lineTo((0, 700))
        outline.closePath()
        builder.setupGlyf({".notdef": empty.glyph(), "shared": outline.glyph()})
        builder.setupHorizontalMetrics({".notdef": (1000, 0), "shared": (1000, 0)})
        fonts.center_cjk(builder.font, 600)
        cmap = builder.font.getBestCmap()
        self.assertEqual(len(builder.font["glyf"]), 3)
        self.assertNotEqual(cmap[0x3131], cmap[0xFFA1])
        self.assertEqual(builder.font["hmtx"][cmap[0x3131]][0], 1200)
        self.assertEqual(builder.font["hmtx"][cmap[0xFFA1]][0], 600)
        self.assertEqual(builder.font["glyf"][cmap[0x3131]].xMin, 100)
        self.assertEqual(builder.font["glyf"][cmap[0xFFA1]].xMin, 0)
        self.assertEqual(builder.font["glyf"][cmap[0xFFA1]].xMax, 600)


if __name__ == "__main__":
    unittest.main()
