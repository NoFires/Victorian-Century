# COMPAT-001 开局与依赖

## G1 静态核对

对照本机 Victoria 3 **1.15.3** 与 [VC 主模组](../../vc/)工作区。[元数据](../../vc/.metadata/metadata.json)未声明外部模组依赖，支持版本为空。[dlc_vc](../../vc/dlc/dlc_vc/dlc_vc.dlc) 是 VC 自带标识。以下结果不能确定最低 DLC 组合或存档兼容性。

### 四国玩法

| 国家 | 功能条件 | 关闭对应内容时重点比对 |
| --- | --- | --- |
| 法国 | `voice_of_the_people_content` | `fra - france.txt` 的开局分支添加 `je_divided_monarchists`，`01_french_monarchism.txt` 另管大厅显示。天然疆界、巴黎公社的未激活显示条件也检查该功能。 |
| 印度 | `ip2_content` | [原版式自治日志](../../vc/common/journal_entries/04_india_home_rule.txt)检查印度侧未激活显示和英国侧大厅显示。另有 `princely_state_creation.1` 至 `.5` 的触发条件。需单独走下面的 VC 自治路线。 |
| 奥斯曼 | `ip3_content` | `tanzimat_centralisation` 分离进度超过 50% 的失败分支和 `joi_flavor_tur.4` 均可添加 `je_great_eastern_crisis`，还要求为奥斯曼且危机未发生。事件的提示与实际添加分别核对。 |
| 德意志 | `power_bloc_features` | [布鲁塞尔条约](../../vc/events/joi_flavor_ger.txt)事件 `joi_flavor_ger.32` 的 a、b、c 三个选项先创建集团，再按功能追加科研、运输、公司三项原则和 `eu_union_sepcial_modifier`。原版 `00_scripted_rules.txt` 也用该条件解锁原则槽位。 |

#### 四国 DLC 必要依赖与可选内容定稿核对表（1.15.3 静态审计）

依据原版 `1.15.3` `game/dlc_metadata/00_dlc_metadata.txt`（12 项元数据、`game/dlc/` 18 个子目录）：`dlc004_voice_of_the_people`（`2282100`）→ `voice_of_the_people_content`（原版 136 处、VC 9 处；**`voice_of_the_people_art` 在原版与 VC 中均为 0 处**）；`dlc011_ip2`（`3174360`）→ `ip2_content`（原版 105 处、VC 16 处）；`dlc014_ip3`（`3562730`，National Awakening）→ `ip3_content`（原版 139 处、VC 11 处）；`dlc010_ep1`（`2411231`，Sphere of Influence）→ `power_bloc_features`（原版 34 处、VC 3 处）；另额外牵涉 `dlc016_ip4`（`3562890`，Iberian Twilight）→ `ip4_content`（原版 216 处、VC 显式守卫 0 处）。`vc/` 全仓共 109 处 `has_dlc_feature`（含 MIL-001 为 `transfer_fleet_by_select_ship.txt` 补齐的 1 处 `ep2_content`），0 处 `is_dlc_active`/`has_dlc`；[metadata.json](../../vc/.metadata/metadata.json) 未声明 `relationships` 外部依赖，[dlc_vc.dlc](../../vc/dlc/dlc_vc/dlc_vc.dlc) 仅含自有标识（`steam_id = "3219394272"`）。

| 国家 / DLC 特性 | VC 位置（文件:行号） | 对象与原版 `1.15.3` 依据 | 守卫状态与定性 |
| --- | --- | --- | --- |
| 法国 `voice_of_the_people_content`（`dlc004`） | [fra - france.txt](../../vc/common/history/countries/fra - france.txt):161 | 开局添加 `je_divided_monarchists`；原版 `01_french_monarchism.txt:1,12` 标 `dlc004` + 同特性 | 可选（9 处显式守卫，已安全降级） |
| 法国 | [01_french_monarchism.txt](../../vc/common/journal_entries/01_french_monarchism.txt):11 | `is_shown_in_lobby` 守卫（`je_cement_the_rightful_dynasty` `:281` 与原版均无 `has_dlc_feature`，仅 `dlc004` 徽标） | 可选（靠上游不激活隔绝 `french_pretenders.1/.5/.6/.10`） |
| 法国 | [01_natural_borders_of_france.txt](../../vc/common/journal_entries/01_natural_borders_of_france.txt):13 | `je_french_natural_borders` 的 `is_shown_when_inactive`（原版 `:14` 同守卫；`je_confederation_of_the_rhine` 无门控） | 可选（已安全降级） |
| 法国 | [02_paris_commune.txt](../../vc/common/journal_entries/02_paris_commune.txt):16 | `je_the_paris_commune_display` 的 `is_shown_when_inactive`（`:5,108` 标 `dlc = dlc004`） | 可选（已安全降级） |
| 法国 | [joi_industrialists.txt](../../vc/common/interest_groups/joi_industrialists.txt):193、[joi_petty_bourgeoisie.txt](../../vc/common/interest_groups/joi_petty_bourgeoisie.txt):143、[joi_trade_unions.txt](../../vc/common/interest_groups/joi_trade_unions.txt):37 | 3 个 IG 的 `on_enable` 命名/风味条件 | 可选（已安全降级） |
| 法国 | [joi_country_gbr.txt](../../vc/common/character_templates/joi_country_gbr.txt):1449、[joi_templates.txt](../../vc/common/character_templates/joi_templates.txt):759 | `agitator_william_smith_o_brien`、`agitator_john_stuart_mill`（后者 `OR` 兼容 `ip2_content`） | 可选（已安全降级） |
| 法国（已核安全） | [01_french_monarchism.txt](../../vc/common/journal_entries/01_french_monarchism.txt):477、[joi_france_buttons.txt](../../vc/common/scripted_buttons/joi_france_buttons.txt):2477、[joi_flavor_fra.txt](../../vc/events/joi_flavor_fra.txt):6180,6229,6294 | 分别使用 `?=` 判空、`NOT` 判否、`if = { limit = { has_journal_entry = je_divided_monarchists } }` 守卫 | 安全（已核无绕过风险） |
| 法国（绕过门控） | [french_empire.txt](../../vc/common/journal_entries/french_empire.txt):301、[02_paris_commune.txt](../../vc/common/journal_entries/02_paris_commune.txt):11 | `french_empire.txt:301` 失败分支无守卫直调 `paris_commune.1`（原版 `paris_commune_events.txt:3-24` 仅标 `dlc = dlc004` 无特性门控）；`02_paris_commune.txt:11` 较原版 `01_paris_commune.txt` 多出无守卫 `is_shown_in_lobby` | 绕过门控 / 待实机禁用 VOTP 验证 |
| 印度 `ip2_content`（`dlc011`） | [04_india_home_rule.txt](../../vc/common/journal_entries/04_india_home_rule.txt):16,180 | `je_india_home_rule`（`:16` 另含 `always = no`）与 `je_india_nationalism_britain` 大厅显示（原版 `:18,192` 同守卫） | 可选（16 处显式守卫，已安全降级） |
| 印度 | [princely_state_creation.txt](../../vc/events/india_events/princely_state_creation.txt):26,313,453,636,757 | `.1`–`.5` 全部 `trigger` 守卫（与原版同文件文本一致） | 可选（已安全降级） |
| 印度 | [joi_companies.txt](../../vc/common/company_types/joi_companies.txt):2819,3055,7548 | `company_ralli_brothers`、`company_david_sassoon`、`company_wadia_shipbuilders`（`potential` 内） | 可选（已安全降级） |
| 印度 | [joi_country_gbr.txt](../../vc/common/character_templates/joi_country_gbr.txt):1743、[joi_templates.txt](../../vc/common/character_templates/joi_templates.txt):83,532,760；[joi_armed_forces.txt](../../vc/common/interest_groups/joi_armed_forces.txt):202、[joi_intelligentsia.txt](../../vc/common/interest_groups/joi_intelligentsia.txt):171 | 4 个人物模板与 2 个 IG 的 `on_enable` | 可选（已安全降级） |
| 印度（基础包与 VC 自建） | [bic - british east india company.txt](../../vc/common/history/countries/bic - british east india company.txt):27、[joi_ig_ideologies.txt](../../vc/common/ideologies/joi_ig_ideologies.txt):613-615,1851-1853、[joi_leader_ideologies.txt](../../vc/common/ideologies/joi_leader_ideologies.txt):43-45、[joi_flavor_raj.txt](../../vc/events/joi_flavor_raj.txt):76-80,3118-3174、[british_raj.txt](../../vc/common/journal_entries/british_raj.txt):1427、[joi_raj_buttons.txt](../../vc/common/scripted_buttons/joi_raj_buttons.txt):753；[joi_great_britain_buttons.txt](../../vc/common/scripted_buttons/joi_great_britain_buttons.txt):24-119、[joi_modifiers_02_gbr.txt](../../vc/common/static_modifiers/joi_modifiers_02_gbr.txt):289 | 原版种姓三法（`00_caste_hegemony.txt`）、`british_indian_caste_system`（`00_social_hierarchies.txt`）、自治进度条（`00_victoria_progress_bars.txt:1485`）、`04_india_buttons.txt` 及 5 枚印度公司图标（`ip2_assam_company`、`ip2_bombay_burmah_trading`、`ip2_david_sasson_and_co`、`ip2_ralli_brothers`、`ip2_wadia_shipbuilders`）均属基础包 `BASE_GFX`；`princely_state` 为 VC 自建 | 非 IP2 硬依赖（另注 `joi_flavor_raj.txt:3118/3133/3148` 读取 `je_india_home_rule_progressbar`，建议关闭 IP2 实机复核） |
| 印度（绕过门控） | [british_raj.txt](../../vc/common/journal_entries/british_raj.txt):2928,3249,3252,3304,3307、[joi_raj_buttons.txt](../../vc/common/scripted_buttons/joi_raj_buttons.txt):990,1192 | 未查 `ip2_content` 即直调 `je_india_nationalism_britain` 与 `india_home_rule_events.3/.7/.9/.10`（原版仅标 `dlc = dlc011` 无特性门控） | 逻辑绕过门控 / 待实机禁用 IP2 验证 |
| 奥斯曼 `ip3_content`（`dlc014` National Awakening，`3562730`） | [ottoman_empire.txt](../../vc/common/journal_entries/ottoman_empire.txt):448 | `tanzimat_centralisation` 失败分支添 `je_great_eastern_crisis`（原版 `05_great_eastern_crisis.txt:3,44,49` 标 `dlc014` + `ip3_content`） | 可选（11 处显式守卫，已安全降级） |
| 奥斯曼 | [joi_flavor_tur_01_reform_conquest.txt](../../vc/events/joi_flavor_tur_01_reform_conquest.txt):429,446,456 | `joi_flavor_tur.4`：`:429` `show_as_tooltip` 与 `:446` `custom_tooltip` 仅查 `ip3_content`；`:456` 实际添加另查 `c:TUR ?= this` 与 `NOT = { has_global_variable = eastern_crisis_happened }` | 可选（已安全降级）；轻度文案差异：`:429` 提示范围略宽于 `:456` 实际条件 |
| 奥斯曼 | [joi_companies.txt](../../vc/common/company_types/joi_companies.txt):6536,8061；[joi_industrialists.txt](../../vc/common/interest_groups/joi_industrialists.txt):181、[joi_landowners.txt](../../vc/common/interest_groups/joi_landowners.txt):413,442、[joi_petty_bourgeoisie.txt](../../vc/common/interest_groups/joi_petty_bourgeoisie.txt):220、[joi_rural_folk.txt](../../vc/common/interest_groups/joi_rural_folk.txt):147 | 2 家奥匈公司 `potential` 与 5 处 IG `on_enable` | 可选（已安全降级） |
| 奥斯曼（主体） | `joi_flavor_tur_01..05*.txt`（除 `.4`）、[ottoman_empire.txt](../../vc/common/journal_entries/ottoman_empire.txt)（除 `:448`）、大维齐尔与 `tur - ottoman empire.txt` | 坦志麦特/宫廷/大维齐尔主体零 `ip3_content` 硬依赖 | 非 IP3 硬依赖（基础包） |
| 德意志 `power_bloc_features`（`dlc010` SOI） | [joi_flavor_ger.txt](../../vc/events/joi_flavor_ger.txt):3021,3066,3111 | `joi_flavor_ger.32.a/.b/.c` 追加 `principle_advanced_research_3`/`transport_3`/`companies_3` 与 `eu_union_sepcial_modifier`（[joi_modifiers_05_ger.txt](../../vc/common/static_modifiers/joi_modifiers_05_ger.txt):613）；原版 `00_scripted_rules.txt:161-204` 仅对槽位 2–4 限该特性 | 可选（3 处额外原则已守卫，已安全降级） |
| 德意志（统一主线与原版关税同盟） | `00_german_unification.txt`、`prussia_kingdom.txt`、`joi_germany_scripted_effects.txt`、`joi_prussia_buttons.txt`、`joi_flavor_pru.txt`、`pru - prussia.txt`、[joi_frankfurt.gui](../../vc/gui/journal_entry_widgets/joi_frankfurt.gui):161；原版 `00_power_blocs.txt:52-99` | 统一主线 0 处权力集团/DLC 依赖；`ZOLLVEREIN` 未被覆盖且第 1 原则槽属基础包 | 非 SOI 硬依赖（基础包） |
| 德意志（跨 DLC 与空作用域风险） | [joi_flavor_ger.txt](../../vc/events/joi_flavor_ger.txt):3057-3063（`32.b`）、`:3102-3108`（`32.c`）、`:3146`（`32.e`）；[joi_germany_triggers.txt](../../vc/common/scripted_triggers/joi_germany_triggers.txt):232；[joi_power_blocs.txt](../../vc/common/history/power_blocs/joi_power_blocs.txt):3-18 | `32.b` 无守卫调 `identity_cultural`（原版 `00_power_bloc_identities.txt:839-884` `visible` 查 **`ip4_content` / `dlc016_ip4` Iberian Twilight**）；`32.c` 调 `identity_ideological_union`、大清 `TRIBUTARY_SYSTEM` 无守卫调 `identity_sovereign_empire`/`principle_vassalization_1`（原版 `visible` 均查 `power_bloc_features`）；`joi_germany_triggers.txt:232` 直读 `ROOT.power_bloc_leader` 未判 `is_in_power_bloc` 或 `?=`；另 `32.e:3146` 引用 `scope:eu_leader_scope`，而 `.32.b/.c`（`:3055/:3100`）保存 `eu_union_leader_scope`，不越界推断 `.32.e` 有效 | 待实机禁用对应 DLC 验证（含静态空作用域隐患） |

#### 跨国 35 种无守卫 DLC 事件视频（`.bk2`）静态回退核对

VC 事件直接引用 4 组 DLC 目录下的 `.bk2` 视频且未包裹 `has_dlc_feature`，共 **35 种**：

- **`dlc004_voice_of_the_people`（12 种、83 处）**：`votp_agitator_speaking`(13)、`votp_agitators_sneaking`(2)、`votp_barricade`(5)、`votp_conspiring`(3)、`votp_cops_march`(7)、`votp_french_algeria`(8)、`votp_garibaldi`(5)、`votp_gunboat_diplomacy`(8)、`votp_hostile_court`(9)、`votp_monarch_holding_court`(17)、`votp_prison`(3)、`votp_realist_household`(3)。
- **`dlc010_ep1`（12 种、87 处）**：`ep1_ca_mountain_pass_civilian`(2)、`ep1_ca_mountain_pass_military`(3)、`ep1_central_asian_city`(4)、`ep1_clandestine_meeting`(22)、`ep1_cossacks`(4)、`ep1_donghak_rebellion`(2)、`ep1_octopus`(3)、`ep1_persian_court`(7)、`ep1_power_blocs`(15)、`ep1_printing_press`(7)、`ep1_redcoats`(5)、`ep1_transfer_of_authority`(13)。
- **`dlc011_ip2`（5 种、26 处）**：`ip2_india_countryside`(3)、`ip2_india_protest`(5)、`ip2_telegraph_dictate`(7)、`ip2_unruly_soldiers`(5)、`ip2_india_urban_scene`(6，对应 `dlc011_ip2/.../ip2_india_urban.bk2`)。
- **`dlc014_ip3`（6 种、97 处）**：`ip3_agitator_reading_manifesto`(13)、`ip3_angry_mob_raiding_minorities`(20)、`ip3_officer_inspecting_peasant_conscripts`(15)、`ip3_official_reading_dictate`(29)、`ip3_police_raid`(9，对应 `dlc014_ip3/.../ip3_policeraid.bk2`)、`ip3_village_school`(11，对应 `dlc014_ip3/.../ip3_villageschool.bk2`)。

**严格证据口径**：静态核实：35/35 种无守卫 DLC 视频在原版基础包 `game/gfx/media_aliases/media_aliases.txt` 中均配置了最终落回基础包 `.bk2` 的 `fallback` 回退链（设计上支持降级；其中 4 条经二跳跨 DLC 链再落回基础包：`ep1_clandestine_meeting → votp_conspiring`、`ep1_donghak_rebellion → votp_barricade`、`ep1_persian_court → votp_monarch_holding_court`、`ip3_angry_mob_raiding_minorities → ip2_intercommunal_tensions`）。本结论仅覆盖原版回退配置，不据此推断关闭 DLC 时零 `error.log` 报错或无画面缺失；禁用 `dlc004`/`dlc010`/`dlc011`/`dlc014`/`dlc016` 时的实机表现统一标为 **`待实机禁用对应 DLC 验证`**。

**印度自治。** [巩固殖民统治](../../vc/common/journal_entries/british_raj.txt)失败或超时会给印度添加 `indian_home_rule`，给宗主国添加 `je_india_nationalism_britain`。宗主国原先只认 `je_india_home_rule`。现在也接受 VC 自治谈判标记 `indian_home_rule_success_var`，两条路线均须有批准标记 `india_home_rule` 才能完成。已核对 `joi_flavor_raj.23` 和 `.24` 的拒绝与批准选项，待实机走完谈判。

### 其余条件和统计口径

去掉注释后，`vc/common` 和 `vc/events` 的 TXT 共 109 处 `has_dlc_feature`，九种标识均在原版脚本中有用例。四国表中四项依次为 9、16、11、3 处，包含其他国家复用。其余五项如下。

| 标识 | 处数 | 检查位置 |
| --- | ---: | --- |
| `ep1_content` | 35 | 34 处人物模板条件及 `company_anglo_persian_oil` |
| `mp1_content` | 21 | 10 处人物模板、11 处公司条件，含 `USA_william_cramp`、`company_colt_firearms` |
| `rp1_content` | 7 | 英国开局 `je_aberdeen_act`、五处利益集团条件及 `company_fundicao_ipanema` |
| `ep2_content` | 6 | 日本开局锁国和天保危机、伊藤博文、两家公司、[单舰移交](../../vc/common/treaty_articles/31_ship_transfer.txt)及[整支舰队移交](../../vc/common/treaty_articles/transfer_fleet_by_select_ship.txt)可见性（MIL-001 已在 `visible` 补齐此项）。 |
| `ip5_content` | 1 | 俄国开局 `tsarpoints_events.14`、`rlit.001`、`rlit.052` 和革命阵营初始化 |

原版 `common/journal_entries/journal_entries.md` 第 17–23、28–31、48–51 行说明，日志的 `dlc` 字段用于徽标，直接 `add_journal_entry` 会绕过 `is_shown_when_inactive` 和 `possible`。单凭徽标、大厅显示或某个选项的限制无法推断整条路线的依赖。

### 同路径覆盖

按相对路径逐文件对比原版 `game/`，共 62 个同路径文件。地图 17、历史 14、日志条目 11、事件 6、政党 4、界面 3，决议、外交行动、日志分组、脚本值、舰名、条约、纹章模板各 1。

- 统一 BOM 和换行后，`99_seas.txt`、`princely_state_creation.txt` 与原版文本相同。另有跨文件按键覆盖，例如 VC 的 `02_paris_commune.txt` 对应原版 `01_paris_commune.txt`，不计入上述同路径数量。
- [昭昭天命决议](../../vc/common/decisions/manifest_destiny.txt)和[加拿大与澳大利亚日志](../../vc/common/journal_entries/00_canada_australia.txt)仅含 `#nothing`。核对美国同名日志、原版决议及 `je_canada`、`je_australia` 的实际加载结果。

## 1.15.3 实机开局与修复

### 最终复跑

以 `1c80a9b` 为起点，测试未提交的工作树。使用英文、观察模式，同一安装和缓存，1836 年 1 月 1 日至 2 月 3 日。除对照组外只启用 VC。各次均记录到 132 次更新并正常退出。检查每次运行产生的完整日志及轮转分卷，将同一条诊断的多行正文合并，去掉时间戳并统一空白，保留来源和对象名。

| 组别 | 去重后 | 与关闭 VC 组相同 | 仅在该组出现 |
| --- | ---: | ---: | ---: |
| 关闭全部播放集模组 | 197 | 197 | 0 |
| 修复前复测 | 602 | 192 | 410 |
| 首批修复 | 213 | 187 | 26 |
| 上一轮两次独立开局 | 207 | 187 | 20 |
| 修复文职兼任与科隆启动条件后 | 210 | 192 | 18 |

修复前两次开局分别多出 411、410 条。上一轮两次耗时 60.95、63.04 秒，原始日志 3,541、3,542 条，去重后的差异逐条相同。本轮耗时 59.89 秒。两轮比较，新增的 5 条预设读取记录均见于关闭 VC 组，VC 独有的诊断只减少了下述两条。已核对播放集和设置还原、存档目录无变化。

两轮各有 689 个文件。按相对路径排序，依次拼接 UTF-8 路径、零字节和文件 SHA-256 的二进制摘要，再计算 SHA-256。上一轮为 `2fd4571afc0cbec2da147e20c1ae3811e7d0f7a345953f11d369bdf4b10023cc`，本轮为 `7e80a193f0c76b87de81bf7e98523805d4bf0304ad85f9d11d977f1ca2a5f6bd`。工作树指纹不能代替游戏校验和。

已消失的诊断包括 25 条开局日志重复添加、12 条总督兼任利益集团领袖冲突、英属西非的政体例外、朝廷进度未初始化、英国旗帜触发器重名、属国无效字段、文本缺键与引号转义。删除了 7 个德意志空模板、2 个已被 VC 取代的事件段和无入口的日本事件 `.2`。恢复了俄国继承事件兜底。3,379 个直接引用的事件文本均有非空中英文。

开局日志改由游戏按条件激活。2 月 1 日的新档中，按国家编号、条目类型和 `active=yes` 核对 9 国原有的 25 处入口。24 处已激活，包括英印双方的公司股权、英国济贫法、俄国伏特加专营、法国葡萄酒公司、美国最高法院及国会。英国谷物法已登记但未激活，仍受保护主义、谷价等条件限制。每次测试中 `database_conflicts.log` 都没有新增内容，不能据此断言没有覆盖冲突。

### 科隆、将领兼任与英国事件

以下为带临时追踪的定位结果。上表只统计去掉追踪后的正常开局。[回归步骤](../TESTING.md#vc-开局回归)和[自动化检查](../../tests/test_scope_guards.py)分别覆盖实机表现与脚本条件。

- `NGameState::GameStateAccess` 出现在政党创建后、VC 开局效果之前。仅将美国法律改回集会权时，法律提示消失，断言仍在。逐组排查后，只跳过[修复科隆大教堂](../../vc/common/journal_entries/prussia_kingdom.txt)的 `has_healthy_economy` 即可消除断言。现用 `has_game_started` 限制检查时机，保留北莱茵归属及经济条件。实测激活日从 1 月 1 日变为 1 月 8 日。未修改修建按钮和进度。
- 原版 `retire_commander` 在 `00_character_interactions.txt:1318` 报告对象没有军职。上加拿大的 John Colborne 在保有将军身份和编队时，依次兼任 VC 首相、总理和大维齐尔，三次任内检查均报错，任命前及三次卸任后均正常。给[三个文职](../../vc/common/character_roles/)显式设置 `type = other` 后，七次检查均未报错。未更改军职、头衔优先级、任免规则或原版交互。未手动执行退役。
- 定位中另遇到[英国事件](../../vc/events/joi_flavor_gbr_04_government.txt) `joi_flavor_gbr.112` 对在野利益集团检查执政排名。调整为先确认执政资格，主动触发时两个冷却标记均已写入，未再报错。这条偶发诊断未计入上一轮的 20 条。

### 延长到 1836 年 4 月 3 日

关闭模组的一局与仅加载修复版 VC 的三局均正常退出。关闭组推进 369 次，VC 依次推进 368、368、369 次，分别结束于当日零时或 6 时。三局均未出现退役交互报错或开局阶段的游戏状态断言。

第一局 VC 在 2 月 2 日英国大选结束的日志之后出现一次同名断言，未附脚本位置。随后两局和关闭组均未复现。另一次临时追踪记录了 183 次经济健康条件求值，也未复现。现有证据只确认科隆条目引发的开局断言已修复，不能确定后续断言与大选或经济检查有关。

三局 VC 还分别报告德州、德州、特拉凡哥尔总部找不到可用海岸航行点。大平原 15 州的省份、港口与海军出口均与 1.15.3 一致，特拉凡哥尔在此前原版对照中也出现过。尚未核对报错时的港口控制权，未改地图。

### 截至 2 月 3 日剩余 18 条

| 条数 | 来源与处理 |
| ---: | --- |
| 1 | 美国 `law_protected_speech` 的科技前提。两次修复后复跑都只在进入首个时间步之前报告一次。2 月 1 日存档仍为 `active=yes`，生效日 1 月 1 日。按负责人意见保留。未验证多年运行与政策变化。 |
| 1 | `small_arms` 的名品数量触及引擎限制。按负责人意见保留全部品牌。仍需核对各公司实际可生产的名品。 |
| 4 | 德法宿敌旧档的 `achieve_erbfeind_goal*_var` 待结转奖励。保留原有读取，当前写入使用 `erbfeind_pending_score`。 |
| 6 | VC 替换了原版触发路径，游戏仍加载 `can_aus.5–8`、`meiji.1`、`sick_man.1`。定义在原版文件中，未覆盖整个事件文件。 |
| 2 | 原版重建相关的 `acw_keep_dixie` 与 `je_acw_reconstruction_goal`。前者在 VC 源码中的写入已移除，后者因 VC 保留旧日志迁移入口而多余。 |
| 4 | 规则预设引用失败的分组差异。逐键核对，关闭 VC 时也报告了全部对应缺键，未修改玩家预设。 |

### 人物与事件文件复核

三组重名均可追溯到工坊基线。指挥官通过 `commander_usage` 进入候选池，不能只凭没有直接引用判定无效。先在新局按旧键指定创建，核实实际生效版本，再按修改后的四个模板分别创建。

- 饶勒斯的旧键实际载入 Charles。保留旧键，给 Benjamin 单独的 `fra_admiral_benjamin_jaures`，沿用其招募条件。出生日期分别为 1808 年 12 月 5 日与 1823 年 2 月 3 日。[Charles 生平](https://www.appl-lachaise.net/jaures-charles-1808-1870/)、[法国参议院 Benjamin 档案](https://www.senat.fr/senateur-3eme-republique/jaures_benjamin1487r3.html)
- 梅利内保留法国专表中实际载入的特质、外观与招募年份。其生日为 1798 年 6 月 1 日。[法国参议院档案](https://www.senat.fr/senateur-2nd-empire/mellinet_emile0290e2.html)
- 斋藤实保留一份模板。两份英文名相同，测试时用不同名字标记区分，临时提前出生年份以便开局创建。正式脚本保留原生日，专用名字键 `Makotojp` 的简中译名改为“实”。[日本国立国会图书馆](https://www.ndl.go.jp/portrait/datas/87/)

一次写入重复正文的试验已作废。修正后重新验证四个模板，加入正文重复 BOM 检查。未推进至四人各自的自然招募年份。

[英国与奥斯曼事件](../VC.md#英国与奥斯曼事件)各分五份。去掉重复命名空间声明和空行、忽略行首尾空白后，130 和 101 个事件的内容、顺序与拆分前的工作树一致。指定触发英国 `.112` 成功，未逐项触发全部 231 个事件。

### 法国北非博弈与跨月诊断

修改前，四个开局目标均能由引擎识别。推进至 1836 年 7 月 2 日的一局出现针对图古尔特的 `Attacker 'NULL_OBJ'`。只去掉第四场后，同期未复现。保留四场的另一局也未复现，无法据此确定唯一成因。

按负责人决定，保留法国对 CON、AIT、MAS 的三场开局博弈。图古尔特开局处于内陆。法国拥有君士坦丁州区的一部分，但与图古尔特的东撒哈拉领土不相邻。[月度检查](../../vc/common/on_actions/joi_code_on_actions.txt)要求法属君士坦丁地块实际接壤，沿用原博弈类型与升级值。仅新局登记一次。图古尔特失去目标领土或成为属国时取消，两国停战或参与同一场战争或博弈时等待。

| 追踪场景 | 结果 |
| --- | --- |
| 正常开局，追踪至 1836 年 9 月 2 日 | 开局确认前三个目标。1 至 7 月保留待办，8 月 24 日满足陆界条件，执行一次发起操作。日期随战局变化。 |
| 临时移除对 CON 的博弈并将其君士坦丁领土转交法国 | 1 月 26 日图古尔特成为博弈对方，待办清除，至 4 月 3 日无重复。 |
| 同上，另设两个月双向停战 | 前两次检查均保留待办，停战结束后发起并清除，至 5 月 3 日无重复。未单独模拟同阵营参战、目标消失及附庸化。 |

### 推进至 1837 年 1 月 2 日

沿用 1.15.3 英文观察模式与上文去重口径，以下三局均无临时追踪。使用原安装与现有着色器缓存，正常退出后核对设置和播放集已还原，存档文件名、大小和修改时间未变。

| 组别 | 时间步 | 去重后 | 与原版相同 | VC 组额外诊断 |
| --- | ---: | ---: | ---: | --- |
| 关闭全部播放集模组 | 1,465 | 198 | 198 | 无 |
| 第四场延期，临时外交限制仍会取消待办 | 1,465 | 213 | 192 | 上述 18 条及马斯卡拉、君士坦丁、特拉凡哥尔总部 |
| 最终版，临时外交限制解除后复查 | 1,464 | 213 | 192 | 上述 18 条及马斯卡拉、君士坦丁、大帕拉总部 |

最终 VC 工作树共 697 个文件，按上文方法计算的指纹为 `6aeba17749a3a27174c09303fbe648ef3377b18f2240cbc178eff089fea8abe5`。两局 VC 均未复现图古尔特进攻方为空、退役交互和游戏状态断言。跨月 `NGameState::GameStateAccess` 在部分追踪局中出现，既有发生在第四场之前的记录，也有只保留三场时的记录。

北非 14 州、巴西 18 州的省份、港口和海军出口与原版一致。大帕拉（PRA）开局拥有指定的港口省份。另一次原版对照推进到 7 月也报告了德州和特拉凡哥尔的总部航行点问题。尚未确认各次报错当时的港口控制权，未改地图。

美国重建的旧日志入口仍用于迁移。试验中恢复旧进度显示字段、移除显式隐藏条件均未消除多余文本提示，未保留试验改动。临时在新局加入两点旧进度，1 月 4 日新条目保留两点。未用真实旧档验收。

### 1.15.3 日志界面与简中对照

日志改版后 VC 共 697 个文件，指纹为 `8e873904409ce8741dbcb73ef847e1cc67cf3f4f1e87310b7a27ea917d17d304`。[界面检查](../../tests/test_journal_ui.py)覆盖 27 个自定义控件的挂载、23 个议程及其 134 个子项的分组、三个职务和 20 个修正案按钮。俄国 `joi_flavor_rus.10` 同时添加城建与蒙古任务，原界面漏列前者，已补入筛选。亚历山大改革的 `alexander_reform_display` 只作大厅展示，不列入议程。

继续使用原安装与缓存。最终版两次英文独立复跑和一次简中观察局各推进 132 个时间步，至 1836 年 2 月 3 日。两种语言均无新增日志控件加载错误。`gui.log` 中仍有前端 DLC 控件 `dlc_collection` 与 `dlc_button` 的两条既有重名记录。另尝试简中普通启动，未获得可交互窗口，主动结束该次测试并核对设置、播放集和存档。[实际排版和操作](../TESTING.md#日志界面回归)待验证，尤其是无子项时仍可展开的议程标题。

| 语言 | 原版去重 | VC 去重 | 仅 VC |
| --- | ---: | ---: | ---: |
| 英文 | 197 | 210 | 18 |
| 简中 | 200 | 222 | 27 |

121 份本地化文件内容未变。简中另有 9 处与原版重名。总参谋部、昭昭天命、爪哇咖啡和亚马逊河、杜罗河、密苏里河的文本相同。`Joffre`、`state_trait_rio_grande_river` 与 `failed_sick_man_main_tt` 涉及译名或改革提示差异，保留原文，待核对实际显示。另有三条简中引号转义提示，在原版同样出现。

一次连续对照中，关闭模组的简中局正常退出，随后英文 VC 局在首个时间步前发生 `C0000005`。最后的调试记录为政党创建，异常栈没有函数名，不能据此认定政党脚本或 UI 是原因。相同配置两次独立复跑均正常退出，诊断集合相同。失败局未计入上表。

#### 2027-01-01 前台验证与复跑

基于 `1c80a9b` 的本地工作树。VC 共 702 个文件，指纹为 `b56773c4d8db590b981e4b3358f1bbd718370174311c83406364ed55543778f4`。使用同一份 1.15.3 安装和着色器缓存，未另设运行目录。按此前异常退出的顺序先跑简中原版，再跑英文 VC，均正常到达 1836 年 2 月 3 日。未复现崩溃，原因未定。

[简中覆盖](../../vc/localization/simp_chinese/replace/joi_overrides_l_simp_chinese.yml)集中保留 9 个键的 VC 原文。迁移前后 12,231 个简中键值一致。未逐个打开人名、河流和改革提示。

最终撤下临时条件后，简中与英文 VC 各冷启动一次，均推进 132 个时间步，正常退出。简中去重数由 222 降至 213，消失的 9 条全是重名键。英文仍为 210，两组各比同语言原版多出 18 条独有诊断。两组均无新增诊断，数据库冲突为零，前端 DLC 的两条既有 GUI 重名记录仍在。设置和播放集已还原，存档文件名、大小和修改时间未变。自动化测试 70 项通过。

本轮另有一次英文观察局在加入空议程检查与柏林预览修复前运行至 1836 年 7 月 2 日，728 个时间步。新增四个总部航行点提示，涉及特拉凡哥尔、君士坦丁、马斯卡拉和大帕拉，尚缺报错时的港口控制权证据。

前台为 2048 × 1152，使用原有界面缩放。除英国外，测试在暂停的新局中提前开启会议，使用临时数据验证界面。所有临时脚本均按字节还原，未保存测试局。

| 场景 | 实测结果 |
| --- | --- |
| 英国，简中正常开局 | 威斯敏斯特显示威廉·兰姆、利益集团、六个按钮和四条席位进度。收起议会事务仅隐藏重建议会所在地，重新展开后显示一项可执行操作。滚动条可拖到末行。 |
| 普鲁士，英文 | 保守秩序可收起三项子任务，主进度仍为 0/3。德意志邦联没有单一所属国，按所属国检查曾报作用域错误。改用当前玩家后重新打开，卡尔斯巴德法令和一项操作正常显示，未再连续报错。重新加载 GUI 时另有一次游戏状态断言。无子项的隐藏条件已静态核对，待实机复核空列表。 |
| 法兰克福，简中及英文 | 自由派为 90/100，显示 20、70 两个门槛。四行三列中仅列强支持自由派。离席 0/2、拒冠 1/2 与设置一致，原生退出按钮和三条进度均可见。 |
| 柏林会议，简中及英文 | 主日志显示划分阿尔及尔议程、英法普三个提案。普鲁士支持英国后从 0 变为 2 票，三项操作均禁用，跳转分项后数值一致。早期试验遗漏了参会修正，补齐后复查。德国未成立时改从可选国家一侧比较，结果预览先检查临时计票变量。英文复查主日志、分项和超时提示均未重报上述问题。 |
| 改革，简中组件试验 | 原肖像绑定因只读作用域报错，改用原版沙皇的统治者绑定。临时在测试页显示洋务运动组件，值为 3 时六枚印章恰好勾选三枚，姓名和肖像可见。正式文件只挂载到三份改革日志，未实测改革事件链。 |

另一次受控结算直接调用[柏林计票效果](../../vc/common/scripted_effects/joi_colony_scripted_effects.txt)。实机确认普鲁士占第 5 席，第 15 轮英法各两票时仅英国获胜，第 14 轮普鲁士三票对英国两票时仅普鲁士获胜。未连续运行全部 15 轮。

### 1.15.3 议会、王冠与朝廷

复核沿用 Steam 安装和原缓存。原本的本地化文件未改，法国四个联盟的中英文短标签取自原说明，分别放入独立文件。

- 前端改用原版的 `gui/frontend/frontend_dlc.gui` 路径，内容按字节保留。两条控件重名记录均已从 `gui.log` 消失，主菜单可见普通 DLC 与一枚 VC 图标。未打开商店。
- 奥地利事件 `joi_flavor_aus.2.a` 创建匈牙利王冠时，子日志已创建贵族任务。按该选项的日志顺序执行，实机复现 `journal_entry_manager.cpp:372` 重复创建 `hungarian_nobles_problem`。移除选项内第二次添加，保留子日志入口。修前和修后均确认王冠、贵族、联邦议会、朝廷都已激活，奥地利为 200 席。两次对照只少了这一条重复创建诊断。替换事件入口产生的孤立事件提示仅在临时测试中出现。
- 美国旧重建日志只在退出时清除已无读取方的 `acw_keep_dixie`。直接注入旧日志会与未激活实例重复，改为在新局临时开放原条目的激活条件。2 月 2 日旧条目和旧标记均已消失，`american_reconstraction` 保留 2 点进度、导入标记及 `acw_gain_african_american`。未加载真实旧档。

前台首次在简中 2048 × 1152 看到 VC 徽标遮挡席位名称和部分王冠图案。重排时为原生徽标的 10 点偏移和 50 点宽度留出左边距。首次预置议会跳过了 `joi_flavor_aus.16` 中的六个初始化变量，触发未赋值提示。后续对照补全这些变量，正式事件保留原样。

全仓库 83 项自动化测试通过。[界面复查](../TESTING.md#日志界面回归)曾两次卡在主菜单，前台控制返回 `foreground window did not report a process id`。两次手动结束的测试进程未计入自动观察局。英文复查时再次遇到该错误，仅重置 Computer Use 会话后，同一游戏进程、同一窗口恢复读取和点击。具体原因未定。

复查时在 2048 × 1152 的暂停新局中临时为奥地利开启日志并设置测试数值。朝堂按本局首都显示为维也纳，使用奥地利统治者肖像。以下结果仅覆盖界面和操作，不代表各国事件自然触发。

| 场景 | 实机结果 |
| --- | --- |
| 简中 1.1，联邦议会 | 六行依次为 200、150、150、50、50、50，与正文一致。徽标未遮挡首两行，四个原按钮可见。 |
| 简中 1.1，王冠 | 主项显示 0/6，六地依次为 100、60、80、60、80、60。匈牙利子项可以返回主项，从总览再次进入并打开贵族特权。未激活的布达佩斯入口未显示。 |
| 简中 1.1，朝堂 | 299.99 和 0 未勾选，300 和 689.35 勾选。点击“裁撤后宫”后内廷降至 50，勾选消失，按钮进入冷却。 |
| 英文 1.3，议会 | 在奥地利议会下临时挂载另外三组控件。四组共 15 行，含零席和 Social Democratic Party，文字与数值均可见。美、法、德仅验证标签和读数，量表随奥地利议会使用 650 上限。 |
| 英文 1.3，王冠 | 六地数据与简中一致，最长的 Crown of Galicia and Lodomeria 显示完整。点击后显示自治度 80，可从子项返回总览。 |
| 英文 1.3，朝堂 | 外廷 299.99 与八旗 0 未勾选，内廷 300 和宦官 1000.25 勾选。宦官量表填满，保留超出上限的读数。徽标没有遮挡人物面部。 |

英文首次复查发现奥地利分组和朝堂结束修正直接显示脚本键。对照 1.15.3 原版和 VC 已使用的分组，又发现德法对抗的全局与国家分组均缺英文名。[回归测试](../../tests/test_journal_ui.py)修前报出四个英文缺键，补入[独立英文文件](../../vc/localization/english/joi_journal_ui_l_english.yml)后通过。重进英文局，议会和王冠主、子项显示 House of Habsburg，朝堂提示显示 End of the Imperial Court。德法两处分组仅做静态核对。

三次前台新局均正常退出，临时脚本、设置和播放集已恢复，存档未变。简中与修后英文对比各自正式观察局，均多 152 条 Steam 成就提示和 1 条临时跳过事件入口造成的孤立提示。修前英文另有一条 `PdxDebugConstants` 未找到的记录，重复同组操作未复现，未找到指向 VC 的脚本路径。

正式脚本分别以简中和英文推进至 1836 年 2 月 3 日，两次均 132 个时间步、正常退出、数据库冲突为零。简中去重诊断由 213 降至 212，英文由 210 降至 209，分别与上一轮同语言原版对比均余 17 条独有诊断。两种语言都只少了 `acw_keep_dixie`，没有新增诊断。四条德法旧标记读取、六个原版孤立事件、一条重建旧文本、四组预设键与两个已确认保留的玩法提示不变。测试期间没有复制游戏或另建着色器缓存，未写入存档。

#### 半年对照

两次英文观察局加临时每日记录，分开检查指定港口所在分州和所属国实际控制的分州，按时间戳与 `hq.cpp:435` 对照。3 月 30 日德州港口转交墨西哥，5 月 12 日君士坦丁的分州改由法国控制，6 月 8 日马斯卡拉失去阿尔及尔的控制，次日归属法国。三处提示时间都落在易手前后。另一局相应日期为 4 月 2 日、5 月 31 日及 6 月 23 日。时间戳只有秒级精度，每秒可推进多个游戏日。

德州在原版也报过同样的提示。北非战争由 VC 启动，尚不能据此判断地图缺失海军连接。两局的游戏状态断言都紧邻 1 月 2 日的首次临时输出，无法凭这些记录推断正式脚本触发断言。未改港口、战争或领土。

### 首轮对照记录

两次均使用本机安装 `95a042d0b25`、现有缓存、英文、调试模式和观察模式，未指定玩家国家。第一组播放集为空，第二组仅启用当前 `vc/`。本机保留既有扩展组件，不能据此证明纯原版兼容。没有指定额外规则或禁用 DLC。未逐项确认保存的规则偏好。调试日志含 `BLOCK_MP_AND_IRONMAN`，未取得可用于联机的最终校验和。

| 观察组 | 实际推进 | 进程总耗时 | 去重诊断 |
| --- | --- | ---: | ---: |
| 关闭全部播放集模组 | 1836.1.1 06 时至 2.3 零时，132 次更新 | 56.23 秒 | 197 |
| 仅 VC | 同区间，同次数 | 58.60 秒 | 598 |

均正常退出。VC 组额外写入一次月度存档，耗时不用于推断性能变化。[同档重复计时](QA-002.md)另列。VC 存档中的 DLC 为 Voice of the People Preorder、State and Revolution、Pivot of Empire、National Awakening、The Great Wave、Region Pack 1、Sphere of Influence、Charters of Commerce、Voice of the People、American Buildings Pack、Iberian Twilight。两组启动时枚举的 DLC 一致，枚举不证明分支已实际触发。

### 首轮日志差异

按每次启动期间写入的 `error.log` 和轮转分卷，合并每条诊断的多行正文，去掉时间戳、统一空白，保留来源、行号、类型与对象标识。关闭 VC 有 3,531 条原始记录，开启 VC 有 3,945 条。去重后共有 187 条相同，VC 组独有 411 条，关闭组独有 10 条。包含警告及同一根因的不同报错，不能按条数推算缺陷数。`database_conflicts.log` 两次均无本轮新记录，无法确认覆盖的实际胜方。

| 证据 | 结论 |
| --- | --- |
| `lexer.cpp`、`jomini_eventtarget.cpp`、`jomini_dynamicdescription.cpp` | 首轮分别发现未带 BOM 的 TXT、舰队条约的 `input_ship` 作用域错误、59 条英文缺键。修复后这三类均未再报告。未实际操作舰队条约。 |
| `jomini_script_system.cpp`、`jomini_trigger.cpp`、`jomini_effect.cpp` | VC 组独有 60、42、106 条。涉及未知提示键、未读取的变量等。检查 `joi_aus_buttons.txt` 和 `joi_gbr_decisions.txt` 的自定义提示。 |
| `journal_entry_type.cpp`、`journal_entry_manager.cpp` | 分别独有 40、25 条。包括 `je_acw_reincorporate` 有多个无效结局、东印度公司重复添加 `bic_company_debts`。 |
| `pdx_data_localize.cpp`、`jomini_eventmanager.cpp` | 分别独有 67、17 条。涉及引号转义和未调用事件，含德国七个空模板。 |
| 其他 | `coa_def_british_ensign_trigger` 重名，`joi_china_scripted_effects.txt` 有空值。其他诊断与 DLC 关闭组合仍需复核。 |

另以独立原版组件对照过一次无模组开局，`STATE_PANAMA` 港口锚点与特拉凡哥尔的 South India 总部航行位置均有报错。该次运行环境与上表不同，未混入统计，临时文件已清理。

## 正式校验和（Checksum）与阶段 5 增量比对回填

### 非 `-debug_mode` 校验和采集规范

- 当前本机 `logs/checksum.log` 为 0 字节，`debug.log` 仅记录 `Starting checksum calculation` 而无校验和值；`system.log` 与 `code_revisions.log` 均不含联机校验和。
- 原版 `1.15.3` UI 绑定位于 `gui/frontend/frontend_mp_game_setup.gui:557` 与 `gui/multiplayer_types.gui:1447` 的 `JOMINI_MULTIPLAYER_GUI_CHECKSUM`（`gui/frontend/frontend_load.gui:846,852` 校验 `IsGameChecksumOk`）。
- 采集步骤：**去除 `-debug_mode`** 启动游戏 → 进入多人创建房间界面读取 `JOMINI_MULTIPLAYER_GUI_CHECKSUM`（关闭播放集原版组与仅启用候选 VC 组各记录一次）。**严禁**以 `-debug_mode` 输出或工作树文件 SHA-256 指纹冒充联机校验和。
- 隔离挂载前提：1.15.3 本机无 `dlc_load.json`，现行播放集配置为 `<USER_DOCS>/Paradox Interactive/Victoria 3/content_load.json`；`<USER_DOCS>/Paradox Interactive/Victoria 3/mod/victorian_century_dev` 为指向主仓的 Junction，候选树实机验证严禁沿用，须使用独立隔离描述符并提前备份/事后还原配置。

| 组别 | 游戏版本 / 构建号 | 候选提交 | 启动模式 | `JOMINI_MULTIPLAYER_GUI_CHECKSUM` | 状态 |
| --- | --- | --- | --- | --- | --- |
| 关闭全部播放集模组（原版对照） | 1.15.3 / `95a042d0b25` | 不适用 | 非 `-debug_mode` | `待填` | 待验证 |
| 仅启用候选 VC | 1.15.3 / `95a042d0b25` | `待填` | 非 `-debug_mode` | `待填` | 待验证 |

### 阶段 5 候选树 `1836.2.3` 增量日志比对结果（2027-01-02 实测）

离线只读比对工具：[compat_log_diff.py](../../tools/compat_log_diff.py)（合成单测：[test_compat_tools.py](../../tests/test_compat_tools.py)）。支持 `--vanilla-logs`、`--vc-logs`、`--min-mtime`、`--format markdown|json`，自动聚合 `error.log` / `error.*.log` 与 `database_conflicts.log`（含分卷）、剥离时间戳、合并多行诊断、脱敏 `<USER_DIR>` 与 `<WORKTREE>`，分列 `added` / `common` / `removed` 与覆盖对象清单；原始日志留在本地，不入库。

按日志类型分别判断。任一侧缺少本轮分卷时，该项显示“无法比较”，JSON 的 `summary` 为 `null`。缺少错误日志返回退出码 1，仅缺少数据库冲突日志仍可比较错误日志。纳入的空文件按零条记录处理。

- **实测配置**：Victoria 3 **1.15.3**（构建 `95a042d0b25`），分支 `fix/vc-m1-issues-3-to-8` 基线提交 `9459e8c`（未提交候选工作树，`vc/` 共 709 个文件，工作树指纹 `27f0a3878966221079c3a3d5f5e2f568d6cb9e583c0fd5c7536c7cab2244e532`，不替代联机校验和）；本机 18 个 DLC 全部启用；参数 `-gdpr-compliant -debug_mode -handsoff -noaudio -nofilewatcher`；临时设定 `autosave="never"`、`save_on_exit=false`；使用仓外独立临时 Junction 隔离挂载候选 `vc/`（禁用 `victorian_century_dev`），跑后已彻底删除挂载、逐字节还原 `content_load.json` / `pdx_settings.json` / `continue_game.json` 并通过 `save_hash_check.py verify` 确认原有 20 份 `.v3` 存档零变动。

| 组别 / 语言 | 观察区间与步数 | 纳入分卷 | `error.log` 原版 / VC 去重（原始） | 新增（added） | 既有（common） | 消失（removed） | `database_conflicts.log` 覆盖对象 | 结论 |
| --- | --- | --- | --- | ---: | ---: | ---: | --- | --- |
| Wave-1 候选树 · 英文观察局 | 原版 `1836.1.1 → 1836.2.4`（138 步）<br>VC `1836.1.1 → 1836.2.3`（132 步） | 原版 `error.log`<br>VC `error.log` | `20`（242） / `34`（256） | 19（23 频次） | 15 | 5 | 无（原版 0 / VC 0） | 通过（零新增回归；兼证 #8 英文开局零新增本地化报错） |
| Wave-1 候选树 · 简中观察局 | 原版 `1836.1.1 → 1836.2.3`（132 步）<br>VC `1836.1.1 → 1836.2.3`（134 步） | 原版 `error.log`<br>VC `error.log` | `23`（245） / `37`（259） | 19（23 频次） | 18 | 5 | 无（原版 0 / VC 0） | 通过（零新增回归，19 条新增与英文组逐条一致） |
| Wave-2 候选树（`Q1_v2`）· 英文观察局 | 原版 `1836.1.1 → 1836.2.4`（138 步）<br>VC `1836.1.1 → 1836.2.3`（134 步） | 原版 `error.log`<br>VC `error.log` | `20`（242） / `31`（253） | **16**（20 频次） | 15 | 5 | 无（原版 0 / VC 0） | 通过（Wave-2 清零 `joi_flavor_values.txt:598` 与 2 条奥斯曼未用变量，净降 3 条；`07_zaibatsu.txt` 与新增 201 活跃英文键 + 3 空串零报错） |
| Wave-2 真禁用 6 核心 DLC 专项（`Q4_disabledDLC`） | 禁 `dlc004`/`dlc010`/`dlc011`/`dlc014`/`dlc016`/`dlc018`；`1836.1.1 → 1836.2.4`（136 步） | 对照全开 `Q1_v2` `error.log` | 全开 `31`（253） / 禁 6 DLC `34`（256） | 相对全开 `+3`（1 农田网格 + 2 探针直触 `paris_commune.1` 空值） | 31 | 0 | 无（0 / 0） | 无界面开局与探针零崩溃、35/35 `.bk2` 零 `error.log` 报错；逐项单禁组合与前台弹窗视觉画面仍**待验证** |

- **Wave-2 `Q1_v2` 16 条 `added` 逐项核验结论（`vc/` 树指纹 `8b9fc7f0108dbf72289537368297eb0fdae6ef6a6f26ef465f9da7db1e47872b`）**：
  1. **Wave-2 实证清零项（-3 条）**：[joi_flavor_values.txt](../../vc/common/script_values/joi_flavor_values.txt):598 块式 `REPLACE_OR_CREATE` 修复后 `[jomini_eventtarget.cpp:704] Link replace` 归零；[ottoman_empire.txt](../../vc/common/journal_entries/ottoman_empire.txt) 删除 2 处死写入后 `completed_sick_man_economic_je` 与 `completed_sick_man_railways_je` 未读变量提示归零；`07_zaibatsu.txt` 与 Wave-2 新增 201 个活跃英文键 + 3 空串在引擎加载中零语法/BOM/重复键/断链报错。
  2. **本机游戏规则预设缺键分组差异（3 条，7 频次）**：`pdx_persistent_reader.cpp:268` 对本机既有第三方 Mod 规则预设键的报错分组差异（原版 `removed` 亦有对应 4 条）。
  3. **既有已知/保留记录（13 条，13 频次）**：美国 `law_protected_speech` 科技前提（1）、`small_arms` 名品上限提示（1）、德法宿敌旧档兼容读取 `achieve_erbfeind_goal*_var`（4）、原版孤立事件 `can_aus.5–8`/`meiji.1`/`sick_man.1`（6）、重建旧日志冗余本地化 `je_acw_reconstruction_goal`（1）。
  4. **零新增回归确认**：**零 `NGameState::GameStateAccess`（科隆大教堂开局断言归零）**、**零新增本地化报错**、**零 `gui.log` 前端 DLC 重名报错**、**零本轮修改脚本报错**。
- **Wave-2 `Q4_disabledDLC` 真禁用 6 款核心 DLC 实测边界（2027-01-02）**：
  1. **防假禁用自证**：使用 Paradox Launcher 官方 `content_load.json` `disabledDLC` `paradoxAppId` 对象数组（`dlc004_voice_of_the_people`、`dlc010_ep1`、`dlc011_ip2`、`dlc014_ip3`、`dlc016_ip4`、`dlc018_ep2`）；实测 `debug.log` `Mounted Data` 从 18 款 DLC 降至 **12 款**，仓外探针 `has_dlc_feature` 6 项（`voice_of_the_people_content`、`power_bloc_features`、`ip2_content`、`ip3_content`、`ip4_content`、`ep2_content`）全部返回 **`DISABLED`**。
  2. **实机探针观测**：(a) 卸载 6 款 DLC 后开局加载全部 VC 事件并触发 4 组代表事件（含跨 DLC 二跳回退链 `ep1_clandestine_meeting` 与 `ip3_angry_mob_raiding_minorities`），**`error.log` 零 `.bk2` / `media_aliases` 报错**（仅证无界面媒体解析零报错，前台弹窗画面呈现仍待人工确认）；(b) 大清 `joi_power_blocs.txt` 无 SOI 时正常处于朝贡权力集团（`IN_POWER_BLOC`），零报错；(c) 印度绕过门控点直调 `je_india_nationalism_britain`（`ADDED`）与 `india_home_rule_events.3`（`TRIGGERED`）、德意志 `32.b`（`identity_cultural`）与 `32.c`（`identity_ideological_union`）均被引擎放行且零 `error.log` 报错（脚本创建绕过 UI `visible` 门控、不崩溃）；(d) 法国直调 `paris_commune.1` 触发未崩溃（`02_paris_commune.txt:146-147` 2 条 `Got value of type 'none'` 在全开 DLC 强触 `.1` 时同现，属跳过前置变量所致而非禁用 VOTP 独有）；(e) 唯一禁用 6 DLC 独有新增为 1 条地图模型提示 `jomini_mapobject_database.cpp:894: european_province_farm_01_nobillboards_mesh`（0 崩溃、0 脚本报错）。
  3. **仍保留 `待验证`**：单 DLC 组合细粒度矩阵、无 VOTP/IP2/SOI/IP4/EP2 下的前台 UI/按钮/视频弹窗视觉呈现，以及去 `-debug_mode` 后多人房间 `JOMINI_MULTIPLAYER_GUI_CHECKSUM`。
