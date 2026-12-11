# 字体许可与收录标准

## 项目与字体

根目录 [MIT](../LICENSE) 仅覆盖本项目原创代码和文档。字体、字形及其衍生版本遵守各自的上游许可，不因生成脚本开源而获得新的修改或分发权限。

仓库只保存工具、来源信息与配方。字体原件、压缩包、合成品及随包许可证保存在仓库外，不通过 Git、LFS、Releases 或附件分发。

## 支持的来源

| 来源 | 固定版本 | 许可依据 |
| --- | --- | --- |
| Helix Mono | 1.0 | [官方仓库](https://github.com/HelixDB/helix-mono)与下载包内的 OFL.txt |
| JetBrains Mono | 2.304 | [对应标签的 OFL](https://github.com/JetBrains/JetBrainsMono/blob/v2.304/OFL.txt) |
| Noto Sans SC | `a85815a42757630ce188fdad368c2dfc444d4773` | [对应提交的 OFL](https://github.com/google/fonts/blob/a85815a42757630ce188fdad368c2dfc444d4773/ofl/notosanssc/OFL.txt) |

当前仅收录已核查为 OFL-1.1 的来源。[SIL OFL 1.1](https://openfontlicense.org/open-font-license-official-text/)允许按条件修改与合并，须保留版权和许可、遵守适用的保留名称约束，不得暗示上游作者背书；字体本体不能单独出售，分发原版或修改版字体仍须采用 OFL。

内置配方使用独立名称 `Personal CJK Mono`，保留输入版权字段，输出附带准确输入版本的两份许可证和来源记录 `build.json`。新增配方前须核对实际输入及许可兼容性。

## OPPO Sans

[OPPO Sans 官方条款](https://www.coloros.com/article/A00000074/)允许列明范围内的免费使用，含商业用途，同时限制改编或二次开发、对外售卖字体、另设下载渠道与违法用途。

**不上传只能减少分发方面的问题，不能自动解决修改授权。** 条款没有为自用合成提供明确豁免，提取字形、调整字宽、合并生成新字体仍存在许可风险。因此，当前项目不提供 OPPO 下载或合成。

如需保留 OPPO 外观，可在支持的应用中组合使用独立的原版字体，并遵守各自条款。如需生成包含 OPPO 字形的合成字体，先取得覆盖实际修改与用途的适用授权，再核对与其他输入字体的许可兼容性。这里的收录标准不构成对个案的法律认定。
