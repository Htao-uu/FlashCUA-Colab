# FlashCUA · Windows + Colab L4

**[下载 Windows 客户端 EXE](https://github.com/Htao-uu/FlashCUA-Colab/releases/latest/download/FlashCUA-Colab-Windows-x64.exe)**　[发布说明](https://github.com/Htao-uu/FlashCUA-Colab/releases/latest)

只需一台 Colab L4。Windows 客户端连接你自己的 Google 账号，自动部署 FlashCUA Live、Qwen4-35B-A3B 和 SenseVoiceSmall。浏览器只用于授权。客户端自带 Python、中文悬浮栏、截图和网络组件，本机无需 CUDA、编译器或手动下载分片。

## 首次连接

1. 在 Windows x64 下载并打开 `FlashCUA-Colab-Windows-x64.exe`。程序未签名，请核对发布页的 SHA-256。确保你的 Google 账号可用标准 L4(免费版不行)，并有足够的 Colab 计算单元(约2.71CU/h)。
2. 在 [Google Cloud 控制台](https://console.cloud.google.com/) 选择自己的项目，启用 [Colab API](https://console.cloud.google.com/apis/library/colaboratory.googleapis.com)，配置 Google Auth Platform 的受众和数据访问权限，使用 `https://www.googleapis.com/auth/colaboratory`。如处于测试状态，将自己的账号加入测试用户。在 [客户端](https://console.cloud.google.com/auth/clients) 创建 **桌面应用** OAuth 客户端，下载 JSON 放在仓库外。
3. 选择下载的 JSON，勾选 **授权后自动创建并部署专用 L4**，点击 **保存并连接**，在浏览器中完成授权。默认使用同一实例的 CPU 识别中文，语音设置可留空。配置不完整时不会申请 GPU。
4. 保持启动窗口打开。首次部署会下载数十 GB 权重，并在云端虚拟桌面检查点击功能。预编译包不可用时会尝试从源码构建，可能超过一小时。出现悬浮栏后可输入任务或点击麦克风，按 Esc 停止任务。

以后直接打开 EXE，沿用本机设置并完成 Google 授权。按住 **Shift** 直到设置窗口出现可更改配置，也可用 `--settings`。配置保存在 `%LOCALAPPDATA%\FlashCUA-Colab\settings.json`，包含所选文件路径。客户端只在内存中保留 Google 令牌。

**桌面权限**　执行任务时屏幕截图和指令会通过认证通道发往自己的 Colab，模型可操作鼠标和键盘。请关闭敏感窗口并监督操作。不要分享凭据、令牌或任务报告。

## 实例管理

客户端通过 [Google Colab MCP](https://developers.google.com/colab/api/reference/mcp) 只管理名为 `flashcua-l4` 的专用实例。请勿将此名称用于其他任务。已存在时会复用，缺失时仅在开启自动部署且有 L4 权限时创建。关闭自动部署后只能连接已部署成功的专用实例。

- **立即释放**　点击悬浮栏电源按钮并确认。若连接失败，按住 Shift 启动，点「仅关闭云端实例」，授权后输入 YES。释放会删除云端临时文件。
- **空闲释放**　右键悬浮栏可选 15、30、60、120、240 分钟或永不。默认 60 分钟，设置中 0 表示永不。退出客户端只断开通道，云端计时继续。Google 自身仍可能回收实例。
- **断线恢复**　重新打开 EXE。实例仍在时复用服务和缓存，已释放则按设置重建。监控根据模型推理日志和有效语音转写时间判断空闲，静音和连接心跳不重置计时，重新连接或调整设置会重置计时。部署期间最多预留三小时。监控异常或网络故障可能导致继续计费，请核实实例状态。
- **日志**　云端可查 `/content/flashcua-deploy.log`、`/content/server35.log`、`/content/flashcua-idle.log`，语音日志位于 `/content/flash-speech/setup.log` 和 `worker.log`。本机报告位于 `%LOCALAPPDATA%\FlashCUA-Colab\runs`。

## 语音输入

**默认使用云端 SenseVoiceSmall。** 客户端会自动安装 CPU 版 sherpa-onnx，下载并校验 [SenseVoiceSmall INT8 与 Silero VAD](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models)。使用同一台 L4 实例的系统内存，推理进程显式使用 CPU。首次部署要下载模型归档，本机无需安装语音环境。

点击麦克风，等到「云端 · 正在聆听」再说话。语音按 16 kHz 单声道采集，以 24 kbps Opus 经现有认证通道发送到自己的 Colab。说话时显示中间字幕，停顿约 0.65 秒后进行整句识别，**最终结果会自动作为任务提交**。请用短句，分开说较长的指令。再次点击麦克风停止采集，Esc 可停止任务。网络中断时可重连，或改用键盘。

### 可选的本地 SenseVoiceSmall

如果希望音频留在电脑上，按住 Shift 启动，配置下方两项。进入悬浮栏后，**右键勾选「使用 SenseVoice 本地听写」再打开麦克风**。本地模式仅将任务文字交给云端，不上传麦克风音频。取消勾选可切回云端。每次启动默认选择云端。两种模式都需要系统允许桌面应用访问麦克风。

已有 FunASR 环境时，在设置中选择该环境的 `python.exe` 和两个模型的共同父目录。需要 funasr、torch、torchaudio、sounddevice、soundfile、numpy。模型目录下应有 `SenseVoiceSmall` 和 `speech_fsmn_vad_zh-cn-16k-common-pytorch` 两个完整模型文件夹，各含 model.pt 和配置。也支持 `iic/模型名` 或 `iic--模型名/snapshots/master` 布局。右键悬浮栏可切换识别引擎。

新建可选的语音环境时，先安装 Python 3.12 x64，在 PowerShell 中运行以下命令。下载前请查看各模型的使用许可。

```powershell
$dir = Join-Path $env:LOCALAPPDATA "FlashCUA-Colab\voice"
py -3.12 -m venv $dir
$python = Join-Path $dir "Scripts\python.exe"
& $python -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
& $python -m pip install funasr modelscope sounddevice soundfile numpy
$models = Join-Path $dir "models"
& $python -c "import sys, pathlib; from modelscope import snapshot_download; [snapshot_download('iic/'+n, local_dir=str(pathlib.Path(sys.argv[1])/n)) for n in ('SenseVoiceSmall','speech_fsmn_vad_zh-cn-16k-common-pytorch')]" $models
Write-Output $python
Write-Output $models
```

按住 Shift 重新打开 EXE，在「选择 Python」和「模型目录」中分别填入最后输出的两个路径。若无法加载，检查麦克风权限和依赖，或点「清空本地配置」。

## 各组件运行在哪里

| 位置 | 组件 |
| --- | --- |
| Windows 本机 | 中文悬浮栏、实时字幕、大号指针、8 秒批注、截图、输入控制、Opus 编码、可选本地识别 |
| 同一台 Colab L4 | CPU 运行 SenseVoiceSmall 和 Silero VAD，Live 连接同一实例中的 NInfer，GPU 运行 Qwen4-35B-A3B |

Live 服务也能在本地运行。当前 [NInfer 后端](https://github.com/Pranjal2041/flashcua/blob/ab2b1b1c75772b096aa3be47298cc58234c6056d/live/backends/ninfer.py) 使用共享内存传递画面，因此这套方案将 Live 服务和模型放在一起。要全部本地运行可参考 [上游 Windows 入口](https://github.com/Pranjal2041/flashcua/blob/ab2b1b1c75772b096aa3be47298cc58234c6056d/live/windows.py)，并准备本机推理硬件。此 EXE 只提供 Colab 模式。

## 上下文与实测

**本版本 35B 的上下文窗口为 16,384 tokens（16K）**。启动参数为 `--max-context 16384`，实测 NInfer 的 `/v1/models` 返回 `max_model_len=16384`。系统提示、画面、历史和输出共享窗口。按固定版本的 [Live 后端](https://github.com/Pranjal2041/flashcua/blob/ab2b1b1c75772b096aa3be47298cc58234c6056d/live/backends/ninfer.py#L510)，默认单轮生成上限 1,500 tokens，另预留 2,500，历史预算上限 12,384 tokens。实际保留的轮数随画面与指令变化。

在一台真实 Colab L4 上，FlashCUA Live 成功点击云端 X11 虚拟桌面中的随机绿色目标。Windows 端使用合成中文语音样本代替真人麦克风，经 Opus 和实际 Colab WebSocket 传输，收到中间字幕和完整转写「今天天气很好，请帮我打开计算器。」。同一次并发测试中，点击任务 2.2 秒完成，采样到 GPU 使用率 100% 时显存占用 21,500 MiB，语音进程在采样期内最高常驻内存约 343 MiB。此数据仅代表该次样本。转写测试未在本机执行指令。EXE 另经离线依赖检查。

## 从源码构建客户端（仅开发者）

装好 Git、Python 3.12（含 Tk）、Rust MSVC、Visual Studio C++ Build Tools 和带 fxc 的 Windows SDK。运行 `py -3.12 windows/setup.py`，再用 `flash-src/.venv/Scripts/python.exe` 安装 `pyinstaller==6.22.3` 并运行 `windows/package_exe.py`。输出在 dist 下。发布前请检查原生库中的编译路径。运行 EXE 加 `--self-check` 可离线检查依赖，不会申请 GPU。

## 构建与来源

[FlashCUA](https://github.com/Pranjal2041/flashcua/tree/ab2b1b1c75772b096aa3be47298cc58234c6056d) 的 Live 服务配合 [NInfer-all](https://github.com/iamwavecut/ninfer-all) 的 Linux 适配，使用 IQ4_XS 权重、主机内存中的 n-gram 表、16384 上下文与 BF16 KV。视觉模块先尝试常驻，启动失败再尝试 overlay。另参考 [Colab-qwen4-35b-a3b](https://github.com/luodaoyi/Colab-qwen4-35b-a3b)。本项目是独立适配，模型权重由脚本从 Hugging Face 下载，适用各自许可。

[发布页](https://github.com/Htao-uu/FlashCUA-Colab/releases/tag/l4-v1) 的 ninfer-L4.gz.01 至 .17 由脚本按序合并。压缩包 SHA-256 为 `7d1a6e835a5febfc932a3390694041c812f4f1633ac3b083a48f5d74d9a1a234`。仅用于 Colab L4 / SM 89。需要自己构建时，在全新 L4 实例运行 `FORCE_SOURCE=1 bash deploy.sh`。

详见 [LICENSE](LICENSE) 和 [NOTICE](NOTICE)。包含 FFmpeg（LGPL 2.1 或更高版本）。按顺序合并 media-source.tar.gz.01 至 .03 并解压即可取得媒体库对应源码和 FFmpeg 构建配置。重链接时按 deploy.sh 的源码流程准备上游及补丁，替换 .build/ninfer/src/third_party/media-sources 中相应归档，按需更新 cmake/MediaSources.cmake 的校验值，在干净构建目录重新执行脚本中的 CMake 和 Ninja 命令。
