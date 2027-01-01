# 维多利亚世纪音乐包

[Steam 工坊 3786340653](https://steamcommunity.com/sharedfiles/filedetails/?id=3786340653) 是独立模组，使用单独的播放列表、封面、主菜单徽章和本地化。仓库的 [music-pack/](../music-pack/) 对应它的非音频模组文件，音频实体不进 GitHub；主模组上传脚本默认处理 [vc/](../vc/)，音乐包 12 语（13 个 Steam 语言项，含拉美西语 `latam`）标题与描述由 [workshop/music-pack/locales.json](../workshop/music-pack/locales.json) 与对应 `.bbcode` 文件统一维护，可通过 [tools/workshop.py](../tools/workshop.py) 的 `--music-pack` 模式在本地直接同步至 Steam。

## [中英文曲目表](MUSIC_TRACKS.md)

按播放器顺序查看曲名、曲目 ID、文件名和清单状态。修改曲目定义、播放器分类、翻译或校验清单后，在仓库根目录运行 `python tools/music_catalog.py` 重新生成曲目表，再运行 `python -m unittest discover -s tests -bv`。请修改来源文件，手动编辑曲目表会在下次生成时被覆盖。

## 工坊基线（v2.0.0 融合版）

当前版本为 **v2.0.0（24 个区域合集 · 620 首 OGG 终极融合版）**，保留原包 13 个合集全部 237 首有效曲目并叠入 383 首公版纯器乐（含 11 个全新区域合集）、24 张 800×448 定制艺术封面、主菜单专属徽章 `dlc_vc_music`（无 `gui/` 冲突文件）、经典原封面缩略图、6 档动态双源权重与统一 -18 LUFS / 48 kHz 母带。本地化已迁移至 `music-pack/localization/*/replace/vc_music_pack_l_*.yml`，避免与 VC 主模组产生加载顺序冲突。完整曲目署名与合规溯源见 [CREDITS.md](../music-pack/CREDITS.md)。

仓库收录 60 个非音频文件和 [620 个 OGG 的 SHA-256 清单](../workshop/soundtrack.sha256)。清单路径以音乐包根目录为准。录音共 1,704,930,581 字节，保留在工坊发行，仓库没有上传这些录音。游玩请单独订阅音乐包。

[Git LFS 规则](../.gitattributes)覆盖 `music-pack/soundtrack/**`，[默认下载配置](../.lfsconfig)排除该目录。此设置用于节省流量，不能限制公开仓库的访问权限。测试只读取清单、配置和图文资源，不依赖音频实体文件。

## 已修复的原包历史问题（v2.0.0）

- 移出奥地利合集与《欧根亲王，高贵的骑士》音频完全相同的重复空壳文件（`Blaue_Donau_gruner_Rhein.mp3`）。
- 补齐意大利合集原缺失的《嗒—砰！》（`Ta_pum`）曲目。
- 将东欧合集原漏列于播放器分类的《华沙曲》（`Warszawianka`）与孤儿曲目《维尔纽斯进行曲》（`Vilniaus_marsas`）正式纳入曲库，并清理未注册的二战孤儿文件。
- 统一全库 620 首音频为 `soundtrack/joi_<code>_music/joi_<code>_NN.ogg` 极简编号命名。自动检查现要求曲目定义、播放器分类、SHA-256 清单、封面与双语本地化 100% 严格对齐。
