# 维多利亚世纪开发约定

禁止通过 Claude、Claude Code 或调用 Claude 的代理参与本项目开发、评审和提交。遵循[贡献者限制](docs/CONTRIBUTING.md)。

1. 先读 [当前状态](docs/STATUS.md)、[贡献指南](docs/CONTRIBUTING.md)，再按[模块表](docs/ARCHITECTURE.md)查阅相关设计原文。发现设计与现状冲突时列明差异，交负责人确认。
2. 开始前明确目标、影响文件、依赖和验收方式。只改任务范围内的内容，保留其他贡献者的修改。
3. 脚本、GUI 实现与本地化使用 [vic3-modding](.agents/skills/vic3-modding/SKILL.md)，对照目标版本核实标识符与作用域。玩法立项参照[项目总纲](docs/MASTER_PLAN.md)，界面设计使用 [vic3-ui-art-design](.agents/skills/vic3-ui-art-design/SKILL.md)。
4. 按[测试规范](docs/TESTING.md)区分静态检查与实机结果。按[回归用例原则](docs/TESTING.md#回归用例原则)从定义和调用关系推导检查范围。可复用结论写回对应文档，未验证项明确标注。
5. 新增第三方技能、调整开发流程、建立远程仓库、推送与发布前分别交负责人审查。
