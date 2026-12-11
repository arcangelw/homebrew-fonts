# Font Workbench

自用字体的下载与本地合成工具。从固定官方来源获取字体，校验 SHA-256，再按配方生成合成字体。字体文件和生成物均保存在仓库外。

## 字体与配方

| 字体来源 | 固定版本 | 用途 |
| --- | --- | --- |
| Helix Mono | 1.0 | 下载原版的 12 种样式 |
| JetBrains Mono | 2.304 | 下载原版的 4 种样式，提供合成字体的西文部分 |
| Noto Sans SC | [固定提交](catalog/sources.json) | 下载简体中文可变字体，提供合成字体的中文部分 |

内置配方 `personal-cjk-mono` 将 JetBrains Mono 与 Noto Sans SC 合成为 **Personal CJK Mono**，输出 Regular、Bold、Italic、BoldItalic 四种样式，保留西文编程连字。中文占两个西文单元格，半角形式占一个单元格；斜体样式中的中文保持直立，未包含 Nerd Fonts 图标。

## 快速开始

需要 **Python 3.11 或更新版本**。以下使用 macOS / Linux 的 shell 命令。

### 1. 获取工具

```sh
git clone https://github.com/arcangelw/font-workbench.git
cd font-workbench
```

### 2. 下载原版字体

下载功能只使用 Python 标准库，无需安装额外依赖。以 Helix Mono 为例：

```sh
python3 scripts/fonts.py list
python3 scripts/fonts.py download helix-mono
```

### 3. 合成中西文字体

合成需要 fontTools。先创建虚拟环境、安装依赖，再下载配方需要的两种字体：

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/fonts.py download jetbrains-mono
.venv/bin/python scripts/fonts.py download noto-sans-sc
.venv/bin/python scripts/fonts.py build personal-cjk-mono
```

生成目录包含四个 TTF、两份上游许可证，以及记录配方、来源和文件摘要的 `build.json`。使用前，请在字体册与目标应用中检查显示、字宽和裁切效果。

## 文件存放

| 内容 | 默认目录 |
| --- | --- |
| 下载缓存与解包文件 | `~/.cache/font-workbench` |
| 合成字体与随包材料 | `~/font-builds/personal-cjk-mono` |

`~` 表示当前用户目录。缓存和输出须位于本仓库之外，符号链接也会检查。`build` 使用已校验缓存离线合成，输出目录已存在时会停止。工具只负责下载与合成，不安装字体或修改应用设置。

## 许可与维护

原创代码与文档使用 [MIT](LICENSE)。内置字体来源使用 OFL-1.1，合成字体保留版权与上游许可证，仍遵守 OFL；项目 MIT 不覆盖字体。

- [字体许可与收录标准](docs/licenses-and-risks.zh-CN.md)
- [自定义目录、常见问题与维护检查](CONTRIBUTING.md)
