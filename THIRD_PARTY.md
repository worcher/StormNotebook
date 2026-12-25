# 组件和许可

风暴小本本自己写的代码使用 MIT 许可，见 LICENSE。第三方组件保留各自的作者、版权和许可，随包一起提供。这个工具由玩家制作，与暴雪没有隶属关系。

| 组件 | 用来做什么 | 许可文件 |
|---|---|---|
| [heroprotocol 2.55.4.91756](https://github.com/Blizzard/heroprotocol) | 读取录像事件 | licenses/heroprotocol.txt |
| [mpyq 0.2.5](https://github.com/arkx/mpyq) | 打开录像容器 | licenses/mpyq.txt |
| [six 1.17.0](https://github.com/benjaminp/six) | Python 兼容层 | licenses/six.txt |
| [Heroes.StormReplayParser 2.5.0](https://github.com/HeroesToolChest/Heroes.StormReplayParser) | 解析加载阵容、聊天 | licenses/Heroes.StormReplayParser.txt |
| [Heroes.MpqTool 1.5.0](https://github.com/HeroesToolChest/Heroes.MpqTool) | 解析库的 MPQ 支持 | licenses/Heroes.MpqTool.txt |
| [HeroesDecode 1.7.0](https://github.com/HeroesToolChest/HeroesDecode) | 早期版本解析库的来源，本版直接从 NuGet 构建，保留原目录名和声明 | licenses/HeroesDecode.txt |
| [heroes-images](https://github.com/HeroesToolChest/heroes-images) | 英雄头像素材（micro、leaderboard） | licenses/heroes-images.txt |
| [NumPy 2.3.5](https://github.com/numpy/numpy) | 局势计算和决策树推理，包含随轮子分发的库 | licenses/numpy.txt |
| [LightGBM](https://github.com/microsoft/LightGBM) | 训练时使用，成品包只带导出的模型，由本地代码推理 | licenses/LightGBM.txt |

两个包都移除了 NumPy 配置里构建机器的临时路径，保留了版本和依赖说明。

Windows 免安装包和当前源码包都附带以下 Windows x64 运行组件。下列路径以源码包根目录为准，在免安装包中请先进入 program 目录。

- [Python 3.13.12 x64](https://www.python.org/ftp/python/3.13.12/amd64/) 和随附的 Tcl/Tk、OpenSSL、SQLite、Microsoft C 运行库等。许可和声明在 runtime/LICENSE.txt、runtime/tcl/tk8.6/license.terms。
- [.NET 10 x64](https://dotnet.microsoft.com/download/dotnet/10.0) 的 Microsoft 软件许可和第三方声明在 dotnet/LICENSE.txt、dotnet/ThirdPartyNotices.txt。请按随附条款使用和再分发这些组件。

## 英雄头像素材

`assets/heroes/micro` 与 `assets/heroes/leaderboard` 两套图片整理自 [HeroesToolChest/heroes-images](https://github.com/HeroesToolChest/heroes-images) 的 `heroesimages/heroportraits`。上游说明这些图片由 [HeroesDataParser](https://github.com/HeroesToolChest/HeroesDataParser) 从《风暴英雄》客户端提取，并按补丁持续更新；本次核对的上游 `main` 为提交 [`779ff21`](https://github.com/HeroesToolChest/heroes-images/commit/779ff210fc75f5520ddc4064c4bc09771a1d2fa4)（2026-12-24）。

- `micro/`：92×93 PNG，按 `hero-portraits.json` / `hero-attributes.json` 的 slug 命名，供网页、OBS 与原生浮窗的常用英雄和微缩头像使用。
- `leaderboard/`：100×56 PNG，供当前英雄栏和英雄榜使用；卡西娅、琪拉的源 ID 为 `d2amazonf`、`nexus2`，文件名为 `amazon`、`nexushunter`。
- 打包范围：只随包分发上述两套图片；`avatar`、`badge`、`target` 已移除。发布包不含游戏客户端、模型、配乐或玩家录像。
- 分发依据：上游仓库以 MIT 许可发布，许可全文见 `licenses/heroes-images.txt`；上游 README 同时声明“Heroes of the Storm and all images in this repository are the property of Blizzard Entertainment, Inc.”。本项目是非商业粉丝工具，只在录像与阵容中标注英雄时使用这些头像，不单独售卖，也不暗示暴雪背书；头像版权仍归 Blizzard Entertainment，若权利方要求会移除相关文件。

英雄和地图的名字用来标明录像里的内容。OBS 背景用代码绘制，兵线示意图使用汇总后的位置点。
