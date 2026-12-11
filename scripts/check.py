import argparse
import json
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parent.parent
PAYLOAD_SUFFIXES = {".ttf", ".otf", ".ttc", ".woff", ".woff2", ".zip", ".gz", ".xz", ".7z", ".pdf", ".png"}


def git(*arguments):
    return subprocess.check_output(["git", "-C", str(ROOT), *arguments])


def main():
    parser = argparse.ArgumentParser(description="本地检查公开源码，禁止字体载荷、设备记录和自动化入口")
    parser.add_argument("--staged", action="store_true")
    arguments = parser.parse_args()
    revision = "" if arguments.staged else "HEAD"
    paths = (
        git("ls-files", "-z") if arguments.staged
        else git("ls-tree", "-r", "--name-only", "-z", revision)
    ).split(b"\x00")
    errors = []
    contents = {}
    for raw_path in filter(None, paths):
        path = raw_path.decode("utf-8")
        data = git("show", f"{revision}:{path}")
        if Path(path).suffix.lower() in PAYLOAD_SUFFIXES or b"\x00" in data:
            errors.append(f"禁止提交字体或二进制：{path}")
            continue
        if path.startswith((".github/", ".githooks/", "Casks/", "private/", "local/")):
            errors.append(f"不属于下载与合成源码：{path}")
        try:
            text = data.decode("utf-8")
            contents[path] = text
            if re.search(r"/Users/[A-Za-z0-9_.-]+/|[A-Za-z]:\\\\Users\\\\", text):
                errors.append(f"包含个人绝对路径：{path}")
        except UnicodeDecodeError:
            errors.append(f"不是 UTF-8 文本：{path}")
    try:
        sources = json.loads(contents["catalog/sources.json"])
        recipes = json.loads(contents["catalog/recipes.json"])
        for source_id, source in sources.items():
            if source["license"] != "OFL-1.1" or not source["license_files"]:
                errors.append(f"来源未完成 OFL 许可记录：{source_id}")
            for artifact in source["artifacts"]:
                if not artifact["url"].startswith("https://") or not re.fullmatch(r"[0-9a-f]{64}", artifact["sha256"]):
                    errors.append(f"来源地址或摘要不符：{source_id}")
        for recipe_id, recipe in recipes.items():
            if recipe["latin"] not in sources or recipe["cjk"] not in sources:
                errors.append(f"配方引用了未知来源：{recipe_id}")
    except (KeyError, ValueError, TypeError) as error:
        errors.append(f"来源清单错误：{error}")
    for error in errors:
        print(error, file=sys.stderr)
    if errors:
        return 1
    print(f"通过：{len(contents)} 个文本文件，无字体载荷、Actions 或设备路径。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
