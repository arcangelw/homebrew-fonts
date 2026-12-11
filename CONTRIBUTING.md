# 维护约定

## 新增与修改

- 仓库只负责字体下载与本地合成，文档使用简体中文，必要技术名称和上游许可保留原文。
- 不加入设备清单、用户名、绝对个人路径、应用设置、字体安装、Cask、Actions 或自动发布流程。
- 字体文件、压缩包、生成物与个人输入全部位于仓库外；Git、LFS、附件和 Releases 都不用于分发字体。
- 当前只收录已核查为 OFL-1.1 的来源。新增前核对准确版本的版权、修改权限、保留名称与许可兼容性，不能只依据字体内嵌标签。
- 来源记录必须包含官方出处、固定版本或提交、SHA-256 和对应许可文件，不使用浮动 `latest`；合成品保留版权和许可证，不能改标为项目 MIT。
- 修改下载、合成或提交检查时，运行相关本地测试和 `python3 scripts/check.py --staged`。

来源记录位于 [catalog/sources.json](catalog/sources.json)，配方位于 [catalog/recipes.json](catalog/recipes.json)。许可要求见 [字体许可与收录标准](docs/licenses-and-risks.zh-CN.md)。

## 自定义目录

下载与合成须指定相同的缓存目录，缓存和输出均须位于仓库外：

```sh
.venv/bin/python scripts/fonts.py download jetbrains-mono --cache-dir ~/font-cache
.venv/bin/python scripts/fonts.py download noto-sans-sc --cache-dir ~/font-cache
.venv/bin/python scripts/fonts.py build personal-cjk-mono \
  --cache-dir ~/font-cache --output ~/font-builds/personal-cjk-mono-test
```

## 本地检查

安装 `requirements.txt` 中的依赖后执行：

```sh
.venv/bin/python -m unittest discover -s tests -v
```

暂存拟提交文件后执行：

```sh
python3 scripts/check.py --staged
```

提交检查辅助发现意外载荷、个人路径与来源格式问题，不能代替字体许可审查，也不能阻止手动绕过检查或从仓库外上传文件。

## 常见问题

| 情况 | 处理方式 |
| --- | --- |
| 缓存缺失或 SHA-256 不符 | 重新执行对应来源的 `download`，并确保下载与合成使用相同的 `--cache-dir`；不要跳过校验或随意修改预期摘要 |
| 输出目录已存在 | 使用 `--output` 指定新的仓库外目录，保留原有生成物 |
| 缓存或输出指向仓库 | 改用仓库外目录，同时检查符号链接的实际目标 |
| 提示缺少 fontTools | 在执行合成的同一 Python 环境中安装 `requirements.txt` |
