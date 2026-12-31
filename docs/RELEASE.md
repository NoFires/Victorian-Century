# 发布流程

1. 确定候选提交、版本号、目标游戏版本、依赖和旧档兼容性。核对阻塞问题，列明未验证项。
2. 更新模组元数据和[更新日志](../CHANGELOG.md)，说明玩家可见变化、安装要求与已知问题。
3. 每次使用全新暂存目录，从候选提交的 `mod/` 内容生成本地 `dist/` 产物。包根目录应含 `.metadata/metadata.json`，排除 .gitkeep、开发工具、测试数据、私有资料与日志。
4. 解压到空目录，将文件清单与候选提交的可发布内容逐项比对，确认无遗漏、旧版本残留或测试脚本。按[验收规范](TESTING.md)验证干净安装，记录候选包、适用存档、上一稳定版本及回退办法。
5. 向负责人提交审查，明确发布渠道、目标条目和版本。获准后再推送、打标签或发布至指定渠道。核对线上版本与下载包。

出现严重问题时暂停发布，保留复现记录。回退前核对存档兼容性与上一个可用版本，经确认后再执行。首次发布没有旧版本时须明确说明。

## 手动更新 Steam 创意工坊

[发布脚本](../tools/workshop.py)固定更新[维多利亚世纪](https://steamcommunity.com/sharedfiles/filedetails/?id=3219394272)。分支、标签和 PR 均不会上传。发布者在本机运行脚本，无需把 Steam 凭据交给 GitHub。

在仓库根目录使用 Python 3.12 或更高版本。以下以 v1.2.3 为例，实际版本取自 `mod/.metadata/metadata.json` 的 `version` 字段（如 `1.2.3`）。在 `CHANGELOG.md` 添加唯一的 `## v1.2.3` 小节，正文会作为工坊改动说明。

### 先检查和预览

```powershell
python -m unittest discover -s tests -bv
python tools/workshop.py v1.2.3
```

预览只写入 `dist/v1.2.3/content/` 和 `changenote.txt`。已有目录不会覆盖，重复预览可指定新目录，例如 `python tools/workshop.py v1.2.3 dist/review-2`。确认文件清单、改动说明与本地工作区一致，避免混入未提交的改动。

### 获准后上传

在 Windows 上用 64 位 Python，启动桌面 Steam 并登录有权编辑该条目的账号。以下两条命令只选一条。核对提示后输入 `3219394272` 确认，其他输入取消。

```powershell
# 更新模组文件与改动说明，保留工坊介绍
python tools/workshop.py v1.2.3 --upload

# 仅在中文介绍也需要更新时使用，覆盖整个简体中文介绍
python tools/workshop.py v1.2.3 --upload --description
```

上传时从当前 `mod/` 重新暂存，直接替换条目内容。额外的介绍取自[中文 BBCode](../workshop/description_zh_CN.bbcode)。脚本不更改标题、图片、标签和可见性。若无法定位游戏，在 Steam 游戏属性中浏览已安装文件，将其中的 game 文件夹作为 `--game` 参数传入。超时或回执异常时先查线上改动记录，再决定是否重试。
