# 贡献指南

## 贡献者限制

三个模组及工具的设计、代码、翻译、素材、文档、测试与评审均禁止 Claude 参与，包括 Claude Code、API 和第三方代理中的 Claude 模型。不得提交由其生成、修改或评审的成果。该要求属于本项目协作规范。

贡献者须如实确认工具使用情况。CI 检查提交作者、提交者和 `Co-Authored-By` 署名中的 Claude 或 Anthropic 身份。CI 无法判断未披露的工具使用，维护者须在合入前复核。不得通过删除署名掩盖来源。

## 任务与分工

使用[需求模板](../.github/ISSUE_TEMPLATE/feature.md)或[问题模板](../.github/ISSUE_TEMPLATE/bug.md)在 [Issues](https://github.com/NoFires/Victorian-Century/issues) 记录任务。维护者按模块和顺序编号，例如 `[ECO-001]`，补齐优先级、经办人和适用的里程碑。分别用 `vc`、`real-resources`、`music-pack` 标记主模组、资源独立版和音乐包，跨包改动可选多个。

| 优先级 | 判断依据 |
| --- | --- |
| P0 | 崩溃、无法启动、坏档、严重失步 |
| P1 | 核心功能失效或阻塞版本 |
| P2 | 计划内功能、一般缺陷 |
| P3 | 体验、文案、美术细节 |
| P4 | 储备创意与研究 |

开放的 Issue 自动进入[开发总览](https://github.com/users/NoFires/projects/2/views/1)。[VC 主模组视图](https://github.com/users/NoFires/projects/2/views/2)按 `vc` 标签筛选。看板仅限获授权成员，公开进度见各 Issue 和里程碑。

| 看板列 | 操作 |
| --- | --- |
| 待处理 | 评估范围，立项后写明验收条件 |
| 进行中 | 关联分支或 PR，记录阻塞原因 |
| 待验收 | 附候选提交、审查意见、测试证据与未验证项。退回时附复现方式，移回进行中 |
| 已完成 | 通过验收后关闭 Issue，重复或取消时注明原因。正式发布另记入对应更新日志 |

## 脚本开发环境

项目内的 [vic3-modding](../.agents/skills/vic3-modding/SKILL.md) 来自 [spanti/paradox-mod-skills 固定版本](https://github.com/spanti/paradox-mod-skills/tree/bb2216b418dd276aea9dd36862e7bf714fdc0912/skills/vic3-modding)，保留[上游许可证](../.agents/skills/vic3-modding/LICENSE)。仅用于开发，更新时复核来源与脚本变更。

在仓库根目录用 Python 3 检查游戏版本和文档覆盖范围。

```powershell
python -X utf8 .agents/skills/vic3-modding/scripts/vic3_docs.py stats
python -X utf8 .agents/skills/vic3-modding/scripts/vic3_docs.py find add_modifier
```

若自动定位失败，可用环境变量 `VIC3_GAME` 指向游戏的 game 目录，`VIC3_DOCS` 指向含 effects.log 的导出目录。缺少导出时先查同版本原版用例，记录尚未核实的标识符。需要重新导出时，在目标版本调试控制台执行 `script_docs` 和 `dump_data_types`。个人路径不入库。

## 变更流程

- 先查[模块边界](ARCHITECTURE.md)，确定整合人、涉及文件和验收条件。重大玩法先按[总纲](MASTER_PLAN.md)评审。
- 日常分支从 `dev` 派生，如 `feature/ECO-001`、`fix/AI-008`，通过 PR 集成到 `dev`。版本验收后从 `dev` 向 `main` 提 PR。紧急修复从 `main` 派生，合并后同步 `dev`。
- `main` 要求 PR 分支跟上目标分支，且 GitHub Actions 的 `tests` 通过。管理员同样受限，禁止强推和删除。合并不触发工坊发布，发布按[独立流程](RELEASE.md)审查。
- 提交示例为 `feat(ECO): 调整生产方式`。可用 fix、balance、loc、perf、docs 等类型。每次提交只包含当前任务相关文件。
- 新标识符沿用模块前缀，覆盖原版定义时记录原始位置和覆盖理由。本地化使用 UTF-8 BOM，核对语言头、键、变量、格式标记与实际显示宽度。
- 提交前检查 diff，排除私人存档、日志、个人路径和未经许可的素材。公共接口与跨模块变更须由相关负责人审查。
