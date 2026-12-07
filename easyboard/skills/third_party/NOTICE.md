# 第三方 Skill 声明

本目录收录的 Skill 随 `easyboard skills install` 一同安装，供本项目的 Agent 调用。各自的许可证文件保留在其目录内。

| 目录 | 来源 | 版本 | 许可证 | 本项目的改动 |
| --- | --- | --- | --- | --- |
| `easyeda-cli/` | [easyeda/easyeda-cli-skill](https://github.com/easyeda/easyeda-cli-skill) | 提交 `c9435a3`（2026-12-06），即上游 `0b00b83` 加一处修复 | Apache-2.0 | `scripts/detect-easyeda-cli.sh`：按 App 包的可执行文件名识别客户端，使国内版 Mac 客户端（App 名为"嘉立创EDA(专业版).app"）能被检测到。已提交上游 [PR #1](https://github.com/easyeda/easyeda-cli-skill/pull/1) |
| `easyeda-schematic-review/` | [easyeda/easyeda-schematic-review-skill](https://github.com/easyeda/easyeda-schematic-review-skill) | 提交 `9158d0e`（2026-11-20） | Apache-2.0 | 未改动；未收录其 `tests/` 目录 |

已知问题：`easyeda-schematic-review` 在 macOS 上只在 `/Applications/lceda-pro.app` 等英文路径查找 CLI。使用 CLI 模式时传入 `--cli <可执行文件>`，路径可由 `easyboard doctor` 查到。
