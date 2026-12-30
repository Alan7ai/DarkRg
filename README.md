# DarkRg 开发源码

对应 `DarkRg-20261229` 本机面板版。需要自行准备匹配的游戏目录。这里收录项目新增的客户端玩法、本地服务端和启动器，游戏本体、玩家存档和第三方工具不随源码提供。

[肉鸽规则](shipping/3745-rglike-1/rglike/)和[三层废墟框架](shipping/3745-rglike-1/framework/)位于 `shipping/3745-rglike-1`。[本地服务端](shipping/3745-rglike-1/runtime/lower-floor-3744/backend/src/)配合[启动器与服务入口](tools/player3745/)使用。[面板版差异](panel-build/3745-rglike-1/)会合并到工作目录的 `src/panel-build/3745-rglike-1`，共用修改见 [shared_gameplay](collaboration/dnd-local/shared_gameplay/)。

在 Windows x64 上安装 Python 3.11 或更高版本、.NET 8 SDK 和 PowerShell 7。关闭游戏，修改下方两个路径并在源码根目录执行。工作目录须是源码和游戏目录之外的新目录。

```powershell
python devkit/rebuild.py --game "D:\Games\DarkRg-20261229" --work "D:\Builds\DarkRg-01" --test
```

命令只读检查本体，重建本地服务端和启动器，运行隔离测试。通过后将工作目录下 `overlay/Core` 中的两个文件一起放进**游戏副本**的 `Core`。客户端玩法脚本可离线生成，完整重编客户端和烘焙关卡另需 UE 5.8 编辑工程、资源和历史构建输入。请勿提交工作目录。
