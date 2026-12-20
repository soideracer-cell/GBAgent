# 致谢与第三方组件

## 设计与资料参考

感谢以下项目的作者和贡献者。这些链接说明设计思路和资料来源，运行 GBAgent 无需安装这些项目。

- [dmang-dev / mcp-mgba](https://github.com/dmang-dev/mcp-mgba) 提供了通过 MCP 控制模拟器的思路。GBAgent 使用 Python ctypes 调用 libretro 核心。
- [mscheren / pokemon-emerald-mcp](https://github.com/mscheren/pokemon-emerald-mcp) 展示了 Agent 观察游戏状态、执行动作再观察的交互流程。
- [GBurgardt / pokemon-emerald-lab](https://github.com/GBurgardt/pokemon-emerald-lab) 为存档快照和场景测试提供了参考。
- [NousResearch / pokemon-agent](https://github.com/NousResearch/pokemon-agent) 为实时观战与状态展示提供了参考。
- [pret / pokeemerald](https://github.com/pret/pokeemerald) 提供了理解绿宝石数据布局和字符编码的资料。改版游戏可能有不同的布局。

## Windows 便携包随附组件

- 感谢 endrift 和 [mGBA 贡献者](https://github.com/mgba-emu/mgba) 以及 [libretro](https://github.com/libretro/mgba)。便携包使用未经修改的 mGBA libretro 核心，适用 [MPL 2.0](core/LICENSE)。可获取[对应版本源码](https://github.com/libretro/mgba/tree/0756cfb071bf1031b60777cfa02efa360a015c32)。[Windows x64 构建下载](https://buildbot.libretro.com/nightly/windows/x86_64/latest/mgba_libretro.dll.zip) 会滚动更新。本次打包的 DLL 的 SHA-256 为 0df046ac63bb69c38770d77878b37c6e5f9f98530c9e5be722d24868a516c13c。
- [Python Software Foundation 和 CPython 贡献者](https://github.com/python/cpython) 提供 [Python 3.13.12 Windows 嵌入版](https://www.python.org/ftp/python/3.13.12/python-3.13.12-embed-amd64.zip)。便携包配置了模块搜索路径，许可见 runtime/LICENSE.txt。
- [Pillow 贡献者](https://github.com/python-pillow/Pillow) 提供 [Pillow 12.2.0](https://pypi.org/project/pillow/12.2.0/)，许可见 runtime/pillow-12.2.0.dist-info/licenses/LICENSE。

随附组件各自的许可仅适用于相应组件。仓库和便携包均不提供游戏 ROM。
