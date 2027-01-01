# 发布流程

1. 确定候选提交、版本号、目标游戏版本、依赖和旧档兼容性。核对阻塞问题，列明未验证项。
2. 更新模组元数据和[更新日志](../CHANGELOG.md)，说明玩家可见变化、安装要求与已知问题。
3. 将改动提交后，用 Git 和 Python 3.12+ 预览候选包。`--commit` 默认指向 `HEAD`。脚本解析出完整提交号，从该提交导出所选模组、更新日志、许可及按需上传的介绍。工作区和暂存区内未提交的修改不会打包。
4. 确认产物根目录含项目 [LICENSE](../LICENSE)，保留第三方署名与授权。将文件清单与候选提交的可发布内容逐项比对，确认无遗漏、旧版本残留或测试脚本。按[验收规范](TESTING.md)验证干净安装，记录候选包、适用存档、上一稳定版本及回退办法。
5. 向负责人提交审查，明确发布渠道、目标条目和版本。获准后再推送、打标签或发布至指定渠道。核对线上版本与下载包。

出现严重问题时暂停发布，保留复现记录。回退前核对存档兼容性与上一个可用版本，经确认后再执行。首次发布没有旧版本时须明确说明。

每次预览使用全新目录，已有目录不会覆盖。核对 `content/.metadata/metadata.json`、`content/LICENSE` 和 `changenote.txt`，排除开发工具、测试数据与私人资料。将预览目录下的 `commit.txt` 与审查通过的提交号核对一致，上传时用该提交号重新生成内容。提交记录只保存在本地预览目录。

## 资源独立版

[真实资源储量与耕地](https://steamcommunity.com/sharedfiles/filedetails/?id=3459869359)（Explorable Real-World Resources）独立维护版本、日志、产物和工坊条目。源目录为 [real-resources/](../real-resources/)。保留原版资源、地块特质、人口参数以及基础劳动力比例选项。与 VC 共用部分地区定义，修改时按需核对两边差异，禁止直接覆盖整个目录。

发布前填写资源版自己的 [metadata.json](../real-resources/.metadata/metadata.json) 与[更新日志](../workshop/real-resources.md)。例如版本号为 `1.2.3` 时，日志小节标题为 `## v1.2.3`。原工坊基线没有版本号，不能直接发布。

```powershell
python tools/workshop.py v1.2.3 --resources
# 审查 dist/real-resources/v1.2.3 后，仅在独立版获准发布时执行
$candidate = Get-Content -LiteralPath dist/real-resources/v1.2.3/commit.txt
python tools/workshop.py v1.2.3 --resources --commit $candidate --upload
```

上传确认值为 `3459869359`，保留原工坊介绍。禁止传入主模组的 `--description`。两个版本可以采用不同版本号，发布任一版本不会同步另一版本。

## 主模组手动更新 Steam 创意工坊

[发布脚本](../tools/workshop.py)默认更新[维多利亚世纪](https://steamcommunity.com/sharedfiles/filedetails/?id=3219394272)。分支、标签和 PR 均不会上传。发布者在本机运行脚本，无需把 Steam 凭据交给 GitHub。

在仓库根目录使用 Python 3.12 或更高版本。以下以 v1.2.3 为例，实际版本取自 `vc/.metadata/metadata.json` 的 `version` 字段（如 `1.2.3`）。在 `CHANGELOG.md` 添加唯一的 `## v1.2.3` 小节，正文会作为工坊改动说明。

### 先检查和预览

```powershell
python -m unittest discover -s tests -bv
python tools/workshop.py v1.2.3
```

主模组默认预览目录为 `dist/v1.2.3/`。也可以指定其他提交和预览目录，例如 `python tools/workshop.py v1.2.3 dist/review-2 --commit dev`。上传时从实际预览目录读取提交号。

### 获准后上传

在 Windows 上用 64 位 Python，启动桌面 Steam 并登录有权编辑该条目的账号。以下两条命令只选一条。核对提示后输入 `3219394272` 确认，其他输入取消。

```powershell
$candidate = Get-Content -LiteralPath dist/v1.2.3/commit.txt

# 更新模组文件与改动说明，保留工坊介绍
python tools/workshop.py v1.2.3 --commit $candidate --upload

# 仅在中文介绍也需要更新时使用，覆盖整个简体中文介绍
python tools/workshop.py v1.2.3 --commit $candidate --upload --description
```

上传会直接替换条目内容，额外的介绍取自同一提交的[中文 BBCode](../workshop/description_zh_CN.bbcode)。脚本不更改标题、图片、标签和可见性。若无法定位游戏，在 Steam 游戏属性中浏览已安装文件，将其中的 game 文件夹作为 `--game` 参数传入。超时或回执异常时先查线上改动记录，再决定是否重试。

## 音乐包独立版脚本更新

[维多利亚世纪官方音乐包](https://steamcommunity.com/sharedfiles/filedetails/?id=3786340653) 同样可通过 [发布脚本](../tools/workshop.py) 的 `--music-pack` 模式在本机调用桌面 Steam 直推，音频文件无需进入 GitHub 仓库。

```powershell
# 1. 离线校验 12 语标题与 BBCode 描述（不连 Steam）
python tools/workshop.py --music-pack --locales

# 2. 仅同步全部 12 语标题与描述（不重传 1.7 GB 音频本体；按提示输入 3786340653 确认）
python tools/workshop.py --music-pack --locales --upload

# 3. 同步本地完整音乐包目录 + 经典封面 + 多语言（按已审候选提交原地比对非音频清单/内容，并校验 620 个 OGG 与曲目定义及 soundtrack.sha256 一致；支持 --commit <提交号>）
python tools/workshop.py --music-pack --content "$env:USERPROFILE\Documents\Paradox Interactive\Victoria 3\mod\vc_music_pack_merged" --preview music-pack/thumbnail.png --locales --changenote "v2.0.0: ..." --upload
```

多语言清单位于 [workshop/music-pack/locales.json](../workshop/music-pack/locales.json)，`--content` 与 `--locales` 默认按 `HEAD`（或 `--commit` 指定提交）校验，工作区未提交修改不会混入候选基准。缺失必要资源、内容错版、混入未批准文件、空清单或重复/未对齐清单路径均会在连接 Steam 前拒绝；支持同时更新主缩略图（`--preview`）或追加预览画廊图片（`--add-previews <目录>`）。讨论区置顶帖由工坊网页维护，不在 Steamworks UGC API 范围内。
