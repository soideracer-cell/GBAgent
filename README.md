# GBAgent

> 旁观台顶部点击「指令模式」可切换为「实时运行」，再次点击恢复。实时模式下 Agent 思考时游戏按原速继续，点击音频可听声音。可能错过限时事件，操作前请重新观察。重启默认回到指令模式，优先复用上次端口。

让 Agent 自己玩 GBA 游戏，你可以在浏览器里观战，随时接过手柄。

**Windows x64 · 本地运行 · 命令行 / MCP · 自备游戏 ROM 和 Agent**

[下载 Windows 便携包](https://github.com/soideracer-cell/GBAgent/releases/latest/download/GBAgent-Tools-x64.zip) · [给 Agent 的操作说明](AGENTS.md) · [参考项目与第三方许可](CREDITS.md)

GBAgent 把 mGBA 模拟器连接到你的 Agent。平时用文字读取游戏状态，遇到特殊界面或想看看风景时可以主动截图。Agent 自己决定往哪走、和谁说话、培养哪些伙伴。游戏按指令推进，默认在 Agent 思考时静止。

> **冒险记录保存在本机。** 任务、承诺、战斗经历和地点回忆可以跨会话使用。外部日记插件可选，GBAgent 不附带模型、API 密钥或外部记忆服务。

## 第一次玩

1. 下载上面的便携 ZIP，完整解压到可写的本地文件夹。GitHub 自动生成的 Source code 压缩包不含运行环境。
2. 将你有权使用的 GBA ROM 复制到解压目录的 `data/game.gba`。确认文件名没有重复的扩展名。发布包不含 ROM、BIOS、存档或游戏截图。
3. 双击 **Start.cmd**。它会打开本机观战室，点击声音按钮可开启音频。推荐用 1× 听音。
4. 让支持本地命令和看图的 Agent 打开解压目录，把下面这段话发给它。

> 先读 AGENTS.md，再从当前进度开始玩。你自己决定冒险风格，日常操作优先看文字，想看画面就截图。先核对上次记录，结束时存档并记下冒险经历和下一步。如果没有长期记忆插件，就写到本地日记。请勿作弊或提前读取剧情。

5. 想亲自操作时点“接管控制”，操作后交还。离开时双击 **Stop.cmd**，只关网页不会结束模拟器。

## 能玩哪些游戏

| 场景 | 支持程度 |
| --- | --- |
| 《漆黑的魅影 5.0EX+ DP》指定 ROM | 有专用文字适配，涵盖坐标、局部地图、中文对白、常用菜单、背包、队伍和部分单打、双打信息。已在此版本实玩至第一枚徽章。 |
| 仓库、学习机、特殊剧情 | 可主动截图并按键。隔离测试中已完成电脑存取、居合斩学习、替换招式和砍树。部分界面仅显示 special。 |
| 其他 GBA ROM | 可尝试通用按键与截图。未逐款验证，其他版本没有相同的文字适配保证。 |

适配器按文件 SHA-256 识别。已测试的版本为 `943ca7d59a85bd5d2d9d7b11c5d502669871ef229ad32fa5ef1aa89959d5aaf5`。在 PowerShell 用 `Get-FileHash .\data\game.gba` 核对。仅改文件名不会改变识别结果。汉化版、改版或不同补丁可能对应不同的内存布局。

## 命令行

在解压目录打开 PowerShell。第一次调用会自动启动本地服务。

    .\gba.cmd start
    .\gba.cmd observe
    .\gba.cmd inspect
    .\gba.cmd screenshot
    .\gba.cmd press START
    .\gba.cmd sequence DOWN DOWN
    .\gba.cmd timeline B+RIGHT:20 B+UP:12 WAIT:2

- observe 返回简短信息，inspect 补充当前界面详情。截图命令返回 PNG 路径，必须由能读取本机图片的 Agent 打开。
- 指定 EX+ DP 版本可用 talk 发起一次地图交互，advance 继续已识别的对话。CLI 与 MCP 同名。每次最多 900 帧、12 次翻页，遇到已识别的选择或离开对话时停下。返回 dialogue、state、stop、elapsed（帧）和 turns（翻页按键数）。
- 取名界面（naming 且 ready=true）用 `.\gba.cmd type_name Luna7`，MCP 用 `{"op":"type_name","target":"Luna7"}`。仅输入英文字母和数字，保留大小写。按 capacity 限长，开场训练师最多 7 位，已识别的宝可梦昵称最多 10 位。已有名字必须是目标的前缀。typed 仅表示输入完毕，核对 name 后，未满时按 START 移到 OK，输满会自动移到 OK，再单按 A 确认。其他取名界面仍用截图和手动按键。
- 房间调钟时，clock 返回 24 小时制 time。用 `.\gba.cmd set_clock 14:35` 或 MCP `{"op":"set_clock","target":"14:35"}` 调到指定时间。adjusted 表示指针已停稳。核对后单按 A 打开确认框，再用 select 是 或 select 否。
- look 的 objects 列出附近人物或物体的绝对坐标。用 `.\gba.cmd approach 9 6` 或 MCP `{"op":"approach","x":9,"y":6}` 走到目标旁并面向它，确认 reached 后自行决定是否 talk。walk 和 approach 每次最多 48 步，避开非目标出口；target_moved 表示目标移动，重新 look。
- 已从 look 的 objects 选好目标时，可直接 `.\gba.cmd talk 9 6`（MCP 用 x、y），自动接近并交互一次。no_target 或 target_moved 时重新 look。选择框问题可能已在 dialogue 里，按 options 决定。用 `.\gba.cmd atlas reachable`（MCP 用 target=reachable）只看有往返或单向去程记录的可达地图编号。
- 跨地图返回已去过的地方，用 `.\gba.cmd navigate 1.1` 或 MCP `{"op":"navigate","target":"1.1"}`。地图编号取自自己的探索记录。每次最多 24 步、3 次切图。limit 时检查状态后可续走；no_route 表示缺少可靠路线，旧记录或长按经过的出口可能需重新走一次。遇敌、剧情或路线异常时停下。
- 单打指令页用 `switch 拉鲁拉丝`、`use_item 疗伤药 小火猴`、`use_item 精灵球`。地图上可用常用药、`give_item 奇迹果 小火猴`、`take_item 小火猴`、`reorder 小火猴 拉鲁拉丝`（交换位置）。成员同名时用带引号的 "#2"（第 2 位）。MCP 用 member 指定成员，target 指定物品或交换对象。sent 只表示已按确认，遇到替换、招式选择或提示请先核对，必要时截图。
- 地图、主菜单或普通队伍页执行 `.\gba.cmd details`，通过概况页依次查询队伍成员，返回累计经验 exp、招式与剩余 PP。可指定 `details 索罗亚` 或 `details "#2"`，MCP 用 member。成功返回 read，停在最后查看的概况页，按 B 返回。战斗中不自动打开概况。
- 精灵中心电脑先按 terminal 的 options 选电脑，再用 advance 到 storage_menu。选择存放精灵后，用 `select 索罗亚` 或 `select "#2"` 打开操作菜单，核对 selected，再用 `select 存放` 打开目标盒选择框。核对后用 `select 盒子2` 按编号确认，B 取消。取出精灵模式同样先选名字或槽位，再 `select 取出`。sent 表示已按确认，请核对队伍和盒子，遇到 storage_message 用 A 关闭提示。
- storage 内 box 和 slot 从 1 起，occupants 列出当前盒的非空槽位。area=box 且 ready 时用 box_list 移动光标读取等级，成功后回到原槽位。要换盒，在首行按 UP 进入标题栏，再按 A、select 跳至、select 盒子2，按 DOWN 回网格。按 B 退出时若询问是否继续操作，选否返回仓库菜单。整理模式、标记和放生等操作请核对画面手动处理。
- 地图或战斗中，背包列表显示“合上背包”时可用 `select 合上背包`，只发送一次 B。道具操作菜单、给予模式和未就绪列表不会代选。
- 指定 ROM 的 stable 是当前帧的提示。true 表示识别到停留界面或输入点，仍需看 scene、options 和控制权。false 可能是淡入淡出、行走、脚本、打印或未知界面。普通过渡可用 advance，未知界面先截图。
- advance 保留原有 stop。limit 时查看 reason 与 unchanged_frames（可读状态连续未变的帧数，不计算像素变化）。text_printing 表示还在打印，animation 表示动画，script_busy 表示脚本运行，turn_limit 表示已到翻页上限。no_visible_change 或 unrecognized_prompt 需看图核对，stalled 配合 page_not_advanced 表示翻页后仍停在等待状态，避免重复确认。
- 背包列表打开时用 `.\gba.cmd find_item 疗伤药`，MCP 参数 target 使用完整物品名。自动翻分类，found 表示已定位，不会确认。按 A 后看 bag_actions 的 action_cursor 和 options；未识别选项时先截图。卧室电脑 pc、pc_items 支持 select。pc_withdraw 是取出列表，pc_discard 是丢弃列表，核对界面后再手动操作。
- 单打由玩家决定行动。等待战斗动画用 advance；在指令或招式阶段可直接 `.\gba.cmd select 利爪`（MCP 用 target），按名称使出一次招式并等到下一次决策或上限。先读返回，不要重复提交。双打、目标和未知询问请自行操作。队伍操作菜单 party_actions 仅在返回 options 时支持 select。
- look 中 G 表示已识别的草丛。plan、walk、approach 可加 `--avoid-grass`（MCP 用 `avoid_grass:true`），没有绕行路径就停止，不保证其他地形不会遇敌。encounter 是遇敌转场，advance 等到战斗指令；战斗结束后重新查看位置，不自动续走。
- select 按当前 options 的完整名称选择主菜单或是非框选项，例如 `.\gba.cmd select 背包`。MCP 参数为 target。光标异常、选项变化或接管时停止。
- press 接受按住帧数和松开帧数。sequence 最多 12 个按键，识别到事件可能提前停止。timeline 精确执行，无自动剧情保护，勿用于盲目确认选项。
- look 显示局部地图。~ 表示已识别水面，D 表示门，^ v < > 表示跳台方向，跳台需要指定落点。高度有变化时，heights 每行用十六进制数字逐格对应 rows。
- plan、walk 和 approach 使用同一地图的绝对坐标，可指定视野外已经观察过的目标。路线按方向输入计步，跳台一步跨两格。plan 无路时返回 path 为空值及 reason。walk 返回 limit 时，先核对当前位置，再用同一目标续走。切换地图请用 navigate。
- 查看地形与寻路时，程序在当前存档目录按地图写入 terrain-地图编号.json，只记录观察到的地形、高度和出口。旧版足迹可以用于连接已走过的路，避草模式会绕开地形未确认的旧足迹。移动时逐步校验人物和地形，结束或中断时自动保存。
- 画面停在黑屏或过渡动画时，尝试 ` .\gba.cmd timeline WAIT:60 `。单纯重复观察不会推进帧。

## MCP 客户端

支持 stdio。把示例中的路径换成实际解压目录，客户端配置格式可能不同。无需预设端口。

    {
      "mcpServers": {
        "gbagent": {
          "command": "D:/Games/GBAgent/runtime/python.exe",
          "args": ["-B", "-X", "utf8", "D:/Games/GBAgent/portable.py", "mcp"]
        }
      }
    }

工具名为 **gba**。参数示例为 {"op":"observe"}、{"op":"press","key":"A"}、{"op":"screenshot"}。截图直接返回 PNG 图片块。客户端若不支持图片，请改用命令行截图。工具协议版本为 2024-11-05。

## 直播模式

在旁观台顶部点击「直播模式」，新窗口会打开本机的 `/live` 页面。游戏、六个队伍位置和最新解说固定在同一个 16:9 画面内。移动鼠标可显示全屏和声音按钮，离开后自动隐藏。页面没有游戏操作入口，不读取任务、笔记或操作日志，画面里的游戏文字、昵称和玩家解说会公开显示。

在 OBS 添加「浏览器」来源，粘贴直播页地址，尺寸设为 1920×1080 或 1280×720。需要声音时在该来源的「交互」窗口点「开启声音」，避免同时采集普通旁观台的声音。浏览器源在本机读取游戏，推流交给 OBS。不要将游戏服务端口暴露到公网。

## 玩家解说

在游戏命令末尾加 `--say "这片草丛里会有什么呢？"`，或单独运行 `.\gba.cmd say "终于赢了！"`。MCP 和 Python 脚本可以在游戏动作中附加 say 字符串，也可以单独发送 `{"op":"say","say":"出发！"}`。单独解说不按键、不推进指令模式的游戏时间。解说由玩家主动提供，不自动生成，不额外调用模型。

观众在普通观战模式下可以回看最近 6 条，纯净模式隐藏。每条限 120 字，保存在当前运行目录的 commentary.json，跨服务重启保留，同一目录内读档不会回退。解说对本机观众可见，不录入任务、日记或长期记忆。不要发布私人信息。

## 操作与运行环境

- `map` 默认按地图统计足迹，`map 1.1` 查指定地图，`map full` 保留原完整坐标输出。MCP 用 target 传地图编号或 full。导航优先使用已实走的连接。若没有记录返程，且向上进入时的落点是已观察到的横向双格出口，可尝试向下离开。切图后核对地图和坐标，异常时停止。单格通道等仍需手动探索。
- 背包和商店列表用 `select 物品名` 选择当前列表中的唯一项。进入操作菜单后核对选项。购买数量出现后用 `select 2` 调整并确认数量，在最终确认框核对后再选是或否。出售用 `select 出售`，在 trade=sell 时选择物品。出现 quantity 时同样按数字提交数量，单件可能直接出现报价，须另行确认。丢弃仍手动。已识别的道具、买卖和赠品结果提示可用 `advance` 关闭一次，遇询问自行选择。
- Windows 便携版启动前可在当前 PowerShell 设置 `$env:GBA_SPEED='2'`、`'4'` 或 `'10'`，默认 1。只影响新启动服务。运行中 Agent 可用 `speed 1|2|4|10` 调速。观众点击具体倍速会固定本次服务的速度，点「自动」才允许 Agent 再调速。解除不限速时回到 1 倍。接管和暂停期间 Agent 不可调速。
- 部分宿主在每次命令结束时回收整个子进程树。辅助脚本与服务应在同一次调用中运行。在便携目录用 `.\gba.cmd run helper.py` 运行自己信任的本地脚本，可追加参数。脚本用 `from portable import call` 和 `call(op='observe')`。每次调用核对本副本服务，缺失时从自动存档重启。服务更换或响应中断后，先重新观察再决定下一步，未确认的动作不会自动重放。宿主关闭时仍可回收服务，外部 HTTP 客户端不要缓存端口。倍速是执行按键时的目标速度，受模拟器性能限制。

## 存档、记忆和隐私

- `save 1` 成功会返回 saved 和 slot。用 `memory review` 查复盘的 note_id，`memory edit 3 "修正内容"` 或 `memory delete 3` 管理笔记。删除从当前视图及后续召回移除，原文仍保留在本地追加日志中。任务和笔记分别编号。


- 每个解压目录独立运行。换玩家或重新开局建议解压一份新副本。不要让两个 Agent 同时操纵同一份进度。
- 自动即时存档位于 data 下按 ROM 哈希分开的目录。` .\gba.cmd save 1 ` 建立手动快照，编号 1–99，已占用的槽位不会覆盖。load 1 会切换进度，请先确认。
- 每个运行目录独立保存操作日志 events.jsonl 和任务笔记 plans.jsonl。启动时重建，之后按动作更新。快照槽位共享该运行目录的历史，读档会标记分界，不会撤销已写的任务。请以存档为准。普通笔记和任务对本机观战台可见。journal 和外部插件原日记不会复制到观战台。
- `memory context` 查看当前目标、队伍、最近战败和当地回忆。`memory tasks` 包含已结束的任务。`memory battles` 可附地图编号、训练师名或精灵名，返回匹配数和最近八场。`memory world` 查看探索区域、已接触的坐标、商店、治疗地点、部分当地对白和野生遭遇。自动记录受实际采样限制，未能判定胜负的对战标为 ended。HP 变化只代表两个指令页的观测值。
- 创建目标 goal、计划 plan、待办 task、承诺 promise 后使用返回的 id 管理。现场笔记可用 fact、hypothesis、guide、training、review、failure、diary。review 和 failure 关联最近一次读档以来的最后一场失败。返回原地图或再次面对同一首发时，动作结果可附带一次 recall。按地图和首发统计的历史战败可能包含不同训练师。
- 例如 `memory goal "拿到下一枚徽章"`、`memory update 1 "探索道馆入口"`、`memory done 1`、`memory reopen 1`、`memory abandon 1`。MCP 使用 `{"op":"memory","category":"update","target":"1","note":"探索道馆入口"}`。复盘时记录输在哪里、替代方案和验证条件，战斗决策仍由玩家做出。
- 游戏启动和任务笔记写入时生成 adventure-brief.json，含每类最新进行中事项和最近复盘的摘要。可选的 [DeepSeek 冒险日记适配](integrations/deepseek/README.md) 仅供已有对应插件的本地项目。
- 移动或备份前先停止服务。建议整目录备份。跨模拟器或核心版本的快照兼容性不保证。不要上传使用过的 data 目录，其中含 ROM、进度、截图和日志。
- 服务绑定本机回环地址，不提供多用户认证。不要映射到公网。使用云端 Agent 或记忆插件时，由你决定允许它读取哪些本地信息。模型调用可能产生额度消耗。

## 从源码运行

源码仓库只放程序和文档。Windows x64 开发环境可使用 Python 3.13、Pillow 12.2.0。根据 [第三方组件说明](CREDITS.md) 获取 Windows x64 的 mGBA libretro 核心，放在 core/mgba_libretro.dll。创建 data 目录，放入自己的 game.gba，然后在项目根目录执行以下命令。

    python -m pip install Pillow==12.2.0
    python -X utf8 portable.py open
    python -X utf8 portable.py observe
    python -X utf8 portable.py stop

便携包内的 CMD 脚本要求 runtime/python.exe。源码用户可直接运行上述 Python 命令。如果启动失败请先核对目录层级和 ROM 路径，再检查 data/session.log。提交问题时请只提供必要的文字和复现步骤。
