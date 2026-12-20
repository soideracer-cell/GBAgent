# GBAgent

> 旁观台顶部点击「指令模式」可切换为「实时运行」，再次点击恢复。实时模式下 Agent 思考时游戏按原速继续，点击音频可听声音。可能错过限时事件，操作前请重新观察。重启默认回到指令模式，优先复用上次端口。

让 Agent 自己玩 GBA 游戏，你可以在浏览器里观战，随时接过手柄。

**Windows x64 · 本地运行 · 命令行 / MCP · 自备游戏 ROM 和 Agent**

[下载 Windows 便携包](https://github.com/soideracer-cell/GBAgent/releases/latest/download/GBAgent-Tools-x64.zip) · [给 Agent 的操作说明](AGENTS.md) · [参考项目与第三方许可](CREDITS.md)

GBAgent 把 mGBA 模拟器连接到你的 Agent。平时用文字读取游戏状态，遇到特殊界面或想看看风景时可以主动截图。Agent 自己决定往哪走、和谁说话、培养哪些伙伴。游戏按指令推进，默认在 Agent 思考时静止。

> **长线游玩建议给 Agent 配备长期记忆插件。** 游戏存档能保留队伍和进度，但不会告诉新会话为什么要绕路、答应过谁什么事。插件可选，由玩家自行选择和授权。GBAgent 不附带模型、API 密钥或外部记忆服务。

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
- press 接受按住帧数和松开帧数。sequence 最多 12 个按键，识别到事件可能提前停止。timeline 精确执行，无自动剧情保护，勿用于盲目确认选项。
- look 显示局部地图，plan 和 walk 使用地图绝对坐标。地图连接来自实际足迹，特殊地形、NPC 和单向跳台可能让路线失效。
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

## 存档、记忆和隐私

- 每个解压目录独立运行。换玩家或重新开局建议解压一份新副本。不要让两个 Agent 同时操纵同一份进度。
- 自动即时存档位于 data 下按 ROM 哈希分开的目录。` .\gba.cmd save 1 ` 建立手动快照，编号 1–99，已占用的槽位不会覆盖。load 1 会切换进度，请先确认。
- 使用可信的记忆插件时，只需保存少量文字，例如“在卡那兹市，已拿岩石徽章，下一步准备学习居合斩”。未启用插件时可用 journal 和 memory 查看本地记录。历史记录可能包含读档前的经历，当前游戏状态以存档为准。
- 移动或备份前先停止服务。建议整目录备份。跨模拟器或核心版本的快照兼容性不保证。不要上传使用过的 data 目录，其中含 ROM、进度、截图和日志。
- 服务绑定本机回环地址，不提供多用户认证。不要映射到公网。使用云端 Agent 或记忆插件时，由你决定允许它读取哪些本地信息。模型调用可能产生额度消耗。

## 从源码运行

源码仓库只放程序和文档。Windows x64 开发环境可使用 Python 3.13、Pillow 12.2.0。根据 [第三方组件说明](CREDITS.md) 获取 Windows x64 的 mGBA libretro 核心，放在 core/mgba_libretro.dll。创建 data 目录，放入自己的 game.gba，然后在项目根目录执行以下命令。

    python -m pip install Pillow==12.2.0
    python -X utf8 portable.py open
    python -X utf8 portable.py observe
    python -X utf8 portable.py stop

便携包内的 CMD 脚本要求 runtime/python.exe。源码用户可直接运行上述 Python 命令。如果启动失败请先核对目录层级和 ROM 路径，再检查 data/session.log。提交问题时请只提供必要的文字和复现步骤。
