# DarkRg 开发源码

本仓库收录 `DarkRg-20261229` 面板版新增的客户端玩法、本地服务端和启动器源码。**本仓库不包含任何原版游戏资源。** 请自行准备合法取得且版本匹配的游戏文件。玩家存档和第三方工具也不随源码提供。

[肉鸽规则](shipping/3745-rglike-1/rglike/)和[三层废墟框架](shipping/3745-rglike-1/framework/)位于 `shipping/3745-rglike-1`。[本地服务端](shipping/3745-rglike-1/runtime/lower-floor-3744/backend/src/)配合[启动器与服务入口](tools/player3745/)使用。[面板版差异](panel-build/3745-rglike-1/)会合并到工作目录的 `src/panel-build/3745-rglike-1`，共用修改见 [shared_gameplay](collaboration/dnd-local/shared_gameplay/)。

在 Windows x64 上安装 Python 3.11 或更高版本、.NET 8 SDK 和 PowerShell 7。关闭游戏，修改下方两个路径并在源码根目录执行。工作目录须是源码和游戏目录之外的新目录。

```powershell
python devkit/rebuild.py --game "D:\Games\DarkRg-20261229" --work "D:\Builds\DarkRg-01" --test
```

命令只读检查本体，重建本地服务端和启动器，运行隔离测试。通过后将工作目录下 `overlay/Core` 中的两个文件一起放进**游戏副本**的 `Core`。客户端玩法脚本可离线生成，完整重编客户端和烘焙关卡另需 UE 5.8 编辑工程、资源和历史构建输入。请勿提交工作目录。

## 许可、版权与免责声明

1. [GNU AGPL 第 3 版](LICENSE)（`AGPL-3.0-only`）仅适用于 DarkRg 有权授权的自研代码。
2. 《Dark and Darker》的游戏程序、地图、模型、动画、音效等原版内容的权利归各自权利人所有。本项目不授予使用或分发这些内容的权利。
3. DarkRg 是独立的非官方项目，与 IRONMACE 没有隶属或合作关系，也未获其官方背书。
4. 本项目按现状提供，不保证运行稳定、版本兼容或存档安全。请先备份存档，在游戏副本中测试。详见[免责声明](DISCLAIMER.md)。
