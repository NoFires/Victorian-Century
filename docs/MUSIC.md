# 维多利亚世纪音乐包

[Steam 工坊 3786340653](https://steamcommunity.com/sharedfiles/filedetails/?id=3786340653) 是独立模组，使用单独的播放列表、封面和本地化。仓库的 [music-pack/](../music-pack/) 对应它的模组根目录，主模组上传脚本只处理 [mod/](../mod/)。

## [中英文曲目表](MUSIC_TRACKS.md)

按播放器顺序查看曲名、曲目 ID、文件名和清单状态。修改曲目定义、播放器分类、翻译或校验清单后，在仓库根目录运行 `python tools/music_catalog.py` 重新生成曲目表，再运行 `python -m unittest discover -s tests -bv`。请修改来源文件，手动编辑曲目表会在下次生成时被覆盖。

## 工坊基线

清单 `4015025741628696338` 包含 13 个合集。仓库收录 32 个非音频文件和 [238 个 MP3 的 SHA-256 清单](../workshop/soundtrack.sha256)。清单路径以音乐包根目录为准。录音共 819,265,302 字节，保留在工坊，仓库没有上传这些录音。游玩请单独订阅音乐包。

[Git LFS 规则](../.gitattributes)覆盖 `music-pack/soundtrack/**`，[默认下载配置](../.lfsconfig)排除该目录。此设置用于节省流量，不能限制公开仓库的访问权限。测试只读取清单、配置和图文资源，不依赖 MP3。

## 原包待核对项

- 奥地利合集的《欧根亲王，高贵的骑士》和《蓝色多瑙，绿色莱茵》文件名不同，SHA-256 相同。
- 意大利合集引用 `Ta_pum.mp3`，原包缺少这个文件。
- 东欧合集定义了 `joi_eup_mood_tr_12`（Warszawianka），播放器分类未收录。
- 东欧目录中的 `Through_the_Steppes_and_Marshes_of_Russia.mp3` 与 `Vilniaus_marsas.mp3` 没有对应曲目定义。

以上差异保留原样。自动检查会报告新增的缺失引用、孤立曲目、封面和本地化问题。
