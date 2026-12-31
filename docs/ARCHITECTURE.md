# 总体架构

模块编号用于任务分工。游戏按引擎目录组织，多个模块可以共同使用同一目录。各国日志、事件、按钮和共享脚本见 [VC 主模组维护](VC.md)。各模块负责人待定。

| 编号 | 职责 | 设计或记录位置 |
| --- | --- | --- |
| CORE | 公共变量、作用域、触发器、效果 | architecture/ |
| POL | 政体、法律、选举、利益集团 | designs/politics/ |
| ECO | 商品、建筑、生产方式、市场 | designs/economy/ |
| MIL | 陆海军、动员、战争 | designs/military/ |
| DIP | 外交行动、条约、国际关系 | designs/diplomacy/ |
| SOC | 人口、文化、宗教、阶层 | designs/society/ |
| TEC | 科技树、研究与扩散 | designs/technology/ |
| HIS | 国家、人物、事件与日志条目 | designs/countries/ |
| AI | 建设、战略与决策权重 | designs/ai/ |
| UI | 界面交互、信息层级 | 对应玩法设计 |
| ART | 图标、插画与视觉资源 | 对应玩法设计 |
| LOC | 术语与各语言文本 | 对应玩法设计 |
| PERF | 高频计算与性能对照 | results/ |
| COMPAT | 游戏版本、依赖、覆盖与加载顺序 | architecture/ |
| QA | 验收与回归记录 | results/ |

## 共享文件与接口

每项跨模块变更指定一位整合人。修改公共接口前列出定义位置、所有调用者、输入作用域、读写变量、生命周期及旧档影响。变更后由受影响模块复核。

例如新增生产方式时，ECO 负责定义与产出，TEC 核对解锁，AI 检查采用条件，LOC 和 UI 核对显示，QA 对照切换前后的投入与产出。
