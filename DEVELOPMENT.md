# GBAgent 开发交接

这里开发 Windows 便携版 GBAgent，重点适配《漆黑的魅影 EX+ DP》。根目录 AGENTS.md 是随包发给游戏玩家的操作说明。开发时请保持原有 CLI、MCP、按需截图、人类接管、音频、实时和指令模式、即时存档都能用。中文沟通。用户希望节省模型额度，让 Agent 自己玩、自己决策。长期记忆由用户提供。

## 基线和安全

- 公开仓库 https://github.com/soideracer-cell/GBAgent 为 v0.1.0。本地 dev/agent-tools 已合入 v0.1.1 的旁观台改进。未推送。
- runtime、core 下 DLL 和 data/game.gba 仅本机使用，已忽略。测试只用独立目录的副本，不读写玩家当前游戏进程和存档。不要发布 ROM、运行数据、截图或私有路径。公开发布需用户明确要求。
- 从 portable.py、agent.py、server.py 追踪 CLI/MCP 与模拟器交互。先核对 adapter.py、emerald.py、presentation.py、player.py、atlas.py 的现状再改，避免重复实现。只通过正常输入玩，不写游戏内存。
- 优先脚本化小规模回归。用户偏好将繁琐实机测试委托给 DeepSeek Harness CLI，只收简报。避免重新长时间通关。

## 用户反馈与下一版

970 条动作日志中有 795 次 press、145 次 timeline，其中 144 次为纯等待。记录不是模型调用计数。取名与调钟只看到 special，调钟持续近 11 分钟。field 偶尔残留文本框，连续按 A 又会重开对话。walk 受局部视野限制，改版和原作地图、图鉴存在差异。

1. 优先验证对话结束与文本框状态。区分历史 last_text 与可推进的文本框，未知时明确返回未知。完善操作说明，不要把固定多按一次 A 当通用规则。
2. 增强菜单、命名、调钟的可读状态，提供光标、可选项、输入内容等。保留按需截图。
3. 增加有界 advance、talk、select、type_name，遇到选择、异常、人工接管立即停，收集去重后的剧情。CLI 和 MCP 共用实现。
4. 改善局部地图、已探索出口连接和 navigate，遇敌停止。暂不做自动战斗策略。衡量无效动作、截图需求、返回文字长度，通关速度不作硬指标。
