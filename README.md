# FlashCUA · Colab L4

[![在 Colab 打开](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Htao-uu/FlashCUA-Colab/blob/main/FlashCUA.ipynb)　[下载源码](https://github.com/Htao-uu/FlashCUA-Colab/archive/refs/heads/main.zip)　[预编译文件](https://github.com/Htao-uu/FlashCUA-Colab/releases/latest)

在自己的 Google Colab 上运行 Qwen4-35B-A3B 和 FlashCUA Live。先用笔记本体验云端桌面，想控制本机再安装 Windows 客户端。两种入口各自使用独立实例，同时开启会分别消耗额度。

## 三步运行

1. 点上方 **在 Colab 打开**，登录自己的 Google 账号，无需提供密钥、共享账号或挂载云盘。
2. 在 **运行时 → 更改运行时类型** 选择 **L4 GPU**。请使用空白实例，确保账号有 L4 权限、足够的计算单元和数十 GB 可用磁盘。
3. 点 **全部运行**。脚本会校验预编译文件、下载并校验模型，在云端虚拟桌面点击随机位置的绿色矩形。看到 `PASS Qwen4-35B-A3B FlashCUA Live` 和前后截图就完成了。运行时没有 L4 会停止。

断线后重新连接并运行同一单元。原实例仍在时复用服务和下载缓存，实例被回收后会重新部署。首次下载耗时取决于网络。预编译文件不可用时会尝试从源码编译，耗时更长。

**用完请选择「运行时 → 断开连接并删除运行时」**。关闭网页或停止模型进程不能确认 GPU 已释放。释放会清空实例的临时磁盘，先保存需要的结果。

## Windows 中文客户端（可选，自动部署功能为实验性）

使用 [Google Colab MCP](https://developers.google.com/colab/api/reference/mcp) 在自己的账号管理专用实例 `flashcua-l4`。请保留这个名称给客户端。它不会接管浏览器中打开的笔记本。

1. Windows 11 x64 上安装 Git、Python 3.12（含 py 启动器及 Tk）、Rust MSVC、Visual Studio C++ Build Tools 和 Windows SDK（含 fxc）。解压上方源码包，双击 `windows/start.cmd`。首次会下载指定版本的 FlashCUA，应用中文补丁并编译本地客户端，本地无需 CUDA。
2. 在 [Google Cloud 控制台](https://console.cloud.google.com/) 选择自己的项目，启用 [Colab API](https://console.cloud.google.com/apis/library/colaboratory.googleapis.com)，配置 Google Auth Platform 的受众和数据访问权限，使用 `https://www.googleapis.com/auth/colaboratory`。如处于测试状态，将自己的账号加入测试用户。在 [客户端](https://console.cloud.google.com/auth/clients) 创建 **桌面应用** OAuth 客户端，下载 JSON 放在仓库外。
3. 在设置窗口选择 JSON，选择空闲时间。需要首次自动部署时勾选自动创建并部署，保存并用浏览器完成 Google 授权。之后打开 `start.cmd` 会沿用设置，仍需完成 Google 授权。令牌只保存在进程内存中。设置保存在 `%LOCALAPPDATA%\FlashCUA-Colab\settings.json`，可用 `settings.cmd` 修改。
4. 授权成功后，已有专用实例会被复用。仅在配置完成、启用自动部署且账号有权限时创建缺失的标准 L4。未开启自动部署时只连接已经部署成功的专用实例。首次部署请保持窗口打开。看到悬浮栏后输入任务，按 Esc 停止。

**桌面权限**　任务运行时，屏幕截图和指令会经认证通道发送到自己的 Colab，模型可以操作鼠标和键盘。请关闭敏感窗口，监督执行过程。不要分享凭据、令牌或包含屏幕内容的报告。

浮窗支持中文听写、实时字幕、大号指针和批注。文字批注 8 秒后消失，新任务开始时清空。默认使用 Windows 语音识别。可选的 SenseVoice 需要另装含 funasr、sounddevice 的 Python，并设置 `FLASHCUA_ASR_PYTHON` 指向该解释器。模型缓存位于解释器同目录的 `modelscope_cache/models/iic--模型名/snapshots/master`，需要 SenseVoiceSmall 和 speech_fsmn_vad_zh-cn-16k-common-pytorch。

## 关闭与恢复

- 点悬浮栏电源按钮并确认可释放专用实例。若客户端无法启动，可运行 `windows/shutdown.cmd`，授权后输入 YES。退出助手只断开本地通道。
- 右键悬浮栏设置空闲 15、30、60、120、240 分钟后释放，或永不自动关闭。默认 60 分钟。笔记本中 0 表示永不。此选项不会改变 Google 自身的运行时限制。
- 云端监控进程根据推理日志更新时间判断空闲，修改设置会重新计时。部署期间最多预留三小时。客户端退出后计时仍继续。监控进程异常或释放接口失败时可能继续计费，请核实运行状态。部署尚未启动时发生断网也应检查实例。
- 查看 `/content/server35.log`、`/content/flashcua-idle.log` 和 `/content/flash35-current` 指向的目录。Windows 自动部署另写入 `/content/flashcua-deploy.log`。重新打开客户端可重建断开的通道。
- 在已下载本仓库的 Colab 里也可运行 `!bash /content/FlashCUA-Colab/deploy.sh`。仅运行 shell 脚本不会开启空闲监控。`MODE=stop` 只停止模型服务。

## 构建与来源

[FlashCUA](https://github.com/Pranjal2041/flashcua/tree/ab2b1b1c75772b096aa3be47298cc58234c6056d) 的 Live 服务配合 [NInfer-all](https://github.com/iamwavecut/ninfer-all) 的 Linux 适配，使用 IQ4_XS 权重、主机内存中的 n-gram 表、16384 上下文与 BF16 KV。视觉模块先尝试常驻，启动失败再尝试 overlay。另参考 [Colab-qwen4-35b-a3b](https://github.com/luodaoyi/Colab-qwen4-35b-a3b)。本项目是独立适配，模型权重由脚本从 Hugging Face 下载，适用各自许可。

[发布页](https://github.com/Htao-uu/FlashCUA-Colab/releases/tag/l4-v1) 的 ninfer-L4.gz.01 至 .17 由脚本按序合并。压缩包 SHA-256 为 `7d1a6e835a5febfc932a3390694041c812f4f1633ac3b083a48f5d74d9a1a234`。仅用于 Colab L4 / SM 89。需要自己构建时，在全新 L4 实例运行 `!FORCE_SOURCE=1 bash /content/FlashCUA-Colab/deploy.sh`。

详见 [LICENSE](LICENSE) 和 [NOTICE](NOTICE)。包含 FFmpeg（LGPL 2.1 或更高版本）。按顺序合并 media-source.tar.gz.01 至 .03 并解压即可取得媒体库对应源码和 FFmpeg 构建配置。重链接时按 deploy.sh 的源码流程准备上游及补丁，替换 .build/ninfer/src/third_party/media-sources 中相应归档，按需更新 cmake/MediaSources.cmake 的校验值，在干净构建目录重新执行脚本中的 CMake 和 Ninja 命令。