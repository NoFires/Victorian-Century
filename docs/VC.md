# 维多利亚世纪主模组

[源码](../vc/) · [公开任务](https://github.com/NoFires/Victorian-Century/issues?q=is%3Aissue+is%3Aopen+label%3Avc) · [团队看板](https://github.com/users/NoFires/projects/2/views/2) · [基线验收](https://github.com/NoFires/Victorian-Century/milestone/1) · [更新日志](../CHANGELOG.md)

主模组对应工坊 `3219394272`，使用 `vc` 标签。音乐包和资源版分别定版。改动涉及两套资源时，先对比州区和地块特质，分别验证两个包，保留主模组专属的玩法差异。

## 当前目标

先在 Victoria 3 **1.15.3** 建立可复现的对照，再决定首版支持范围。该版本是本轮检查环境，尚未承诺兼容范围。认领任务时在 Issue 中指定经办人，跨模块改动注明整合人。

| 任务 | 要交付的证据 |
| --- | --- |
| [COMPAT-001 开局与依赖](https://github.com/NoFires/Victorian-Century/issues/3) | [同一安装开关 VC 与真禁用 6 DLC 实测、覆盖与依赖](results/COMPAT-001.md)，待补非 debug 联机校验和与前台弹窗核查 |
| [QA-001 国家事件链](https://github.com/NoFires/Victorian-Century/issues/4) | 按[首轮与 Wave-2 回归用例](results/QA-001.md)已实机证美法院/禁酒终止与法兰克福三分支，待补前台存读档与双缩放 UI |
| [QA-002 稳定性](https://github.com/NoFires/Victorian-Century/issues/5) | [旧档盘点与 3 次冷启动计时](results/QA-002.md)，待补手工另存重载、工坊旧档与双端同步 |
| [HIS-001 柏林会议](https://github.com/NoFires/Victorian-Century/issues/6) | [闭幕锁与实机复核](results/HIS-001.md)、[15 轮计票回归](../tests/test_berlin.py)，已实机证平票排名与 4 类闭幕，全 15 轮与 UI 待补 |
| [MIL-001 舰队移交](https://github.com/NoFires/Victorian-Century/issues/7) | [条约守卫与实机清单](results/MIL-001.md)、[选择、批准及交割检查](../tests/test_fleet.py)，已探针证空闲/无港跳过/战争态非海战，真实海战混合编队与 UI 待验 |
| [LOC-001 英文事件](https://github.com/NoFires/Victorian-Century/issues/8) | [双语引用检查](../tests/test_mod.py)、[英文事件单事件级闭包断言](../tests/test_loc_events_en.py)，新增 201 活跃键与 3 单事件 Scope 已实机证零报错，英文界面动态排版待人工复核 |

## 文件划分

先按引擎目录找类型，再按国家或机制找文件。跨国改动从共享脚本追到调用者。新增内容优先放入同国同系统的现有文件。

- [指挥官模板](../vc/common/character_templates/)中的 `joi_commander_templates_01_gbr` 至 `15_trn_can_ast` 按国家分为 15 份。法国、普鲁士另有专用文件，改人物前先检索完整模板名。
- [静态修正](../vc/common/static_modifiers/)中的 `joi_modifiers_01_common` 至 `14_shared_events` 分为通用、国家和共用事件共 14 份。普鲁士与德意志分别是 `04_pru` 和 `05_ger`。数字保留旧定义的先后顺序。
- 原 485 条指挥官定义去掉两处重复后，15 份分表共 483 条。原 1,776 条修正去掉日本无入口事件的 3 条专用修正后，14 份分表共 1,773 条。
- [法国专表](../vc/common/character_templates/joi_fra_commander_templates.txt)保留 Charles 的旧键 `fra_admiral_jaures` 和梅利内的 `fra_general_mellinet`。[法国分表](../vc/common/character_templates/joi_commander_templates_02_fra.txt)用 `fra_admiral_benjamin_jaures` 表示 Benjamin。[日本分表](../vc/common/character_templates/joi_commander_templates_09_jap.txt)的斋藤实使用 `jap_admiral_saito_makoto` 和人名键 `Makotojp`。
- 原版同路径覆盖、GUI、地图及历史文件保留路径，升级时逐个对照。外部补丁若按旧路径替换整份指挥官、修正或事件表，需按新路径或标识符适配。

### 英国与奥斯曼事件

每份文件首行声明原命名空间。按表内编号定位，调用者和本地化沿用原事件 ID。新事件放入对应主题文件，先查全命名空间有无重号。

| 英国 `joi_flavor_gbr` | 主题 | 奥斯曼 `joi_flavor_tur` | 主题 |
| --- | --- | --- | --- |
| [1–43](../vc/events/joi_flavor_gbr_01_empire.txt) | 帝国、属地与外交 | [1–37](../vc/events/joi_flavor_tur_01_reform_conquest.txt) | 改革、扩张与东方危机 |
| [44–82](../vc/events/joi_flavor_gbr_02_parliament_reform.txt) | 议会、立法与社会运动 | [38–51](../vc/events/joi_flavor_tur_02_court.txt) | 皇子、宫廷与大维齐尔 |
| [83–101](../vc/events/joi_flavor_gbr_03_crisis_society.txt) | 经济危机与社会风尚 | [52–73](../vc/events/joi_flavor_tur_03_nationalism_religion.txt) | 民族与宗教 |
| [102–122](../vc/events/joi_flavor_gbr_04_government.txt) | 政府与文官 | [74–92](../vc/events/joi_flavor_tur_04_arab_revolt.txt) | 阿拉伯起义 |
| [123–130](../vc/events/joi_flavor_gbr_05_royal_family.txt) | 王室与联姻 | [93–101](../vc/events/joi_flavor_tur_05_corsairs_debt.txt) | 海盗、债务与阿塔图尔克 |

## 各国玩法入口

从[日志条目](../vc/common/journal_entries/)查激活条件、脉冲和结局，再跟踪[事件](../vc/events/)、[按钮](../vc/common/scripted_buttons/)与[进度条](../vc/common/scripted_progress_bars/)。表中省略 `.txt`，例如英国按钮对应 `joi_great_britain_buttons.txt`。

| 国家或专题 | 日志文件 | 事件 `joi_flavor_*` | 按钮 `joi_*_buttons` |
| --- | --- | --- | --- |
| 英国 | `united_kingdom`、`british_empire` | [gbr 分表](#英国与奥斯曼事件) | great_britain |
| 印度 | `british_raj`、`04_india_home_rule`、`04_sepoy_mutiny` | raj | raj |
| 普鲁士 | `prussia_kingdom` | pru | prussia |
| 德意志 | `deutsch_vaterland`、`deutsch_reich` | ger | deutschland |
| 法兰克福国民议会 | `expand_journal` | expand | expand |
| 奥地利 | `austrian_empire` | aus | aus |
| 法国 | `french republic`、`french_empire` | fra | france |
| 美国 | `united_states`、`01_prohibition_laws` | usa | usa |
| 俄罗斯 | `russia_mother`、`joi_replace_russia` | rus | russia |
| 大清 | `china_dynasty` | chi | china |
| 日本 | `japan_empire` | jap | jap |
| 奥斯曼 | `ottoman_empire` | [tur 分表](#英国与奥斯曼事件) | tur |
| 柏林会议 | `berlin_conference` | colony | colony |

改动前按标识符查找全部调用，尤其注意[共享脉冲](../vc/common/on_actions/)、[脚本效果](../vc/common/scripted_effects/)、[触发器](../vc/common/scripted_triggers/)和[共用日志组件](../vc/gui/journal_entry_widgets/tsarpoints_widgets.gui)。法兰克福进度条在[德意志文件](../vc/common/scripted_progress_bars/joi_ger_scripted_progress_bars.txt)。原版同路径下仅有 `#nothing` 的文件也会覆盖原版内容。

英国事件文件也供其他系统调用。[经济危机](../vc/common/journal_entries/economic_crisis.txt)使用 `joi_flavor_gbr.84` 至 `.90`，[俄国脚本效果](../vc/common/scripted_effects/joi_rus_scripted_effects.txt)调用 `joi_flavor_gbr.128`。

### 日志界面

[共用组件](../vc/gui/journal_entry_widgets/tsarpoints_widgets.gui)前段保留沙皇日志与亚历山大改革入口。升级时先对照原版同路径文件，再查 VC 的 `joi_journal_widgets`。

- `joi_agenda_list` 管理 23 个可折叠议程，默认展开。新增子项时，同步核对事件入口、实际分组、行筛选和[空议程检查](../vc/common/scripted_guis/joi_agendas.txt)。标题按主日志键检查活动子项，折叠状态只控制列表。
- `joi_agenda_entry` 继承原版日志行，沿用点击、置顶、悬停与期限提示。非空状态、可执行操作和进度条按实际情况出现。不要把整个分组的数量当成筛选后的议程数量。
- `joi_officeholder` 供英国首相、美国首席大法官和奥斯曼大维齐尔共用。肖像沿用 1.15 的沙皇人物控件，空缺时回退到日志图标。
- [美国最高法院](../vc/common/journal_entries/united_states.txt)用 `custom_widget_container_buttons` 挂载 `widget_joi_amendments`。标题显示可执行的操作数。已实施的修正案数量仍看原进度条。按钮顺序、条件和效果由原脚本决定。
- [改革](../vc/gui/journal_entry_widgets/joi_reforms.gui)共用统治者肖像和进度印章。亚历山大改革、洋务运动、戊戌变法分别读取原有的 4、6、3 项进度。印章只表示完成数量，玩家可以自行选择顺序。
- [法兰克福国民议会](../vc/gui/journal_entry_widgets/joi_frankfurt.gui)按国家等级显示四派的临时支持状态，列出自由派门槛、离席与拒冠次数。原生进度条和退出条件保留。
- [柏林会议](../vc/gui/journal_entry_widgets/joi_berlin.gui)从 15 个分项中筛选当前议程。主日志中的投票按钮使用分项的上下文，票数和投票资格沿用原脚本。
- [议会席位](../vc/gui/journal_entry_widgets/joi_assemblies.gui)直接读取美国国会、法国国民议会、德意志帝国议会和奥地利联邦议会各方的席位。每条量表以该日志的总目标为上限，原有进度条和多数派判定不变。法国联盟的简称取自现有说明，另存于两种语言的 `fra/joi_assembly_l_*.yml`。
- [奥地利王冠](../vc/gui/journal_entry_widgets/joi_crowns.gui)以主日志变量显示完成数，六项自治度可点击查看。失地导致子项退出时不增加完成数。匈牙利另列尚在进行的贵族和布达佩斯任务。
- [北京朝廷](../vc/gui/journal_entry_widgets/joi_qing_court.gui)显示四方影响力与各自的 300 点干预门槛。勾选仅表示该数值达标，掌权方由原日志决定。

## 开局对照

本次与原版 1.15.3 逐路径比对，VC 有 62 个同路径文件，包括 17 份地图、14 份历史、11 份日志条目、6 份事件和 3 份界面文件。[前端 DLC 栏](../vc/gui/frontend/frontend_dlc.gui)与原版同路径，升级时复核普通按钮和 VC 专用图标。升级游戏后先对照这些覆盖，再查新增标识符。同路径不等于加载冲突，最终以游戏日志为准。

法国北非战局分两处维护。[开局历史](../vc/common/history/diplomatic_plays/joi_france_invasion_of_algiers.txt)发起前三场博弈，登记图古尔特待办。[法国月度检查](../vc/common/on_actions/joi_code_on_actions.txt)在君士坦丁方向与图古尔特接壤后发起第四场。旧档没有待办，不会补发。

1. 使用同一游戏构建、语言和 DLC 清单，1836 年分别以原版和仅启用 VC 开局。美国用于最高法院，普鲁士用于德意志路线。保存各自的初始档副本，记录日期、国家、提交号、规则和校验和。两个播放集分别留档，避免交叉覆盖。
2. [六项规则](../vc/common/game_rules/joi_game_rules.txt)沿用默认值。显示全部小新闻，关闭柏林会议和功能决议，普通 AI 强化，仅投资已有建筑，开启经济危机。验证柏林会议时只切换该项。
3. [元数据](../vc/.metadata/metadata.json)没有声明外部模组依赖。[dlc_vc](../vc/dlc/dlc_vc/dlc_vc.dlc) 是模组自带标识。逐项核对法国 `voice_of_the_people_content`、印度 `ip2_content`、奥斯曼 `ip3_content` 和德意志 `power_bloc_features` 分支，记录对应内容启用与关闭时的实际差异。
4. 每次运行分别留存日志。按[测试规范](TESTING.md)记录新增、既有、消失的问题和存档兼容性。原始日志和存档只留本地，Issue 附脱敏摘要。发布时以[审查通过的提交](RELEASE.md)生成主模组包。

脚本中另有五种 DLC 功能条件。复查人物模板时覆盖 `ep1_content`、`mp1_content` 和 `ep2_content`，公司覆盖 `rp1_content`，俄国开局历史覆盖 `ip5_content`。这些条件只说明对应分支可能不同，仍需实机确认能否在缺少相关内容时正常开局。
