# vibe-talking — 离线语音输入

| 平台 | 安装产物 | 试用范围 |
|---|---|---|
| Windows | `vibe-talking-windows-x64.zip` | Windows 10/11 x64，NVIDIA CUDA。见下方。 |
| macOS | `vibe-talking-macos-arm64.zip` | Apple Silicon、macOS 14+，Metal。[使用与构建](macos/README.md) |
| Ubuntu | `vibe-talking_<版本>_amd64.deb` | Ubuntu 26.04、GNOME Wayland、NVIDIA CUDA。[使用与构建](ubuntu/README.md) |

`master` 维护三端源码。平台改动在各自开发分支通过验证后合入。GitHub Actions 分别构建三个安装包，`vX.Y.Z` 标签让三个包使用同一版本号。实机验证通过后，将同一构建的三个包放进一个 GitHub Release。

## Windows 使用说明

> 命名约定（跨 Windows / macOS / Linux 统一）：仓库、目录、发行名、CLI 命令、日志文件名用**中横线** `vibe-talking`；
> 可导入的 Python 包与模块内标识符用**下划线** `vibe_talking`（中横线在 import 语法里非法）；环境变量用 `VIBE_TALKING_*`。

按住热键说话，松开后在本机识别并把文字粘贴到原输入目标。首次使用需要联网下载语音模型，下载完成后可离线识别，语音音频不上传。

- 识别引擎：[faster-whisper](https://github.com/SYSTRAN/faster-whisper)（OpenAI Whisper 的 CTranslate2 加速实现）
- 识别速度：约 1 秒（RTX 4050 + medium 模型，短句）
- 系统要求：64 位 Windows 10/11、支持 CUDA 12 的 NVIDIA 显卡和驱动。源码版需要 Python 3.11+。

## 快速开始

### Windows 便携试用版

1. 下载 `vibe-talking-windows-x64.zip` 并完整解压。如果从 GitHub Releases 下载，请在 Assets 里选这个 ZIP。
2. 在可写目录双击 `vibe-talking.exe`。进入「模型管理」，点击「下载并启用」或对已有模型点击「启用」。首次下载需连接 Hugging Face。看到「就绪」后即可使用。试用版包含 CUDA 运行库，需要电脑已安装 NVIDIA 显卡驱动。
3. 光标放在记事本等可编辑窗口里，按住 `F9` 说话，松开后等待粘贴。按 `Ctrl+Alt+Q` 退出。
4. 关闭主窗口会最小化到托盘。右键托盘图标可切换模型、暂停或退出。按键会同时传给前台应用，如有冲突请在偏好设置里更改。
5. 桌面设置保存在程序旁的 `desktop.ini`，优先于同名配置项。首页保留本次运行的最近一条结果，可手动复制或清空。历史默认关闭，开启后以明文保存到 `history.db`。请勿分享这些文件。

### 从源码试用

安装 Python 3.11 或更新版本后，双击 `start.bat`。它会创建项目专用的 `.venv`、安装包含 CUDA 运行库的依赖并在控制台启动。初次配置成功后，可双击 `start.vbs` 在后台启动。

```powershell
# 仅安装和检查依赖，然后录 3 秒并在控制台显示结果
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start.ps1 -SetupOnly
.\.venv\Scripts\python.exe run.py --test
```

## 使用方法

| 操作 | 说明 |
|---|---|
| **按住 `F9` 或 `右Ctrl` 说话** | 松开后自动识别并输入到当前光标处 |
| 中音"滴"（880Hz） | 开始录音 |
| 高音"滴"（1320Hz） | 识别成功，已向目标窗口发送粘贴快捷键 |
| 低音"滴"（330Hz） | 按太短、未识别到内容、目标或剪贴板已变化，或操作失败 |
| `Ctrl+Alt+Q` | 退出程序 |

> 笔记本注意：F 键可能是多媒体键模式，`F9` 需按 `Fn+F9`，或按 `Fn+Esc` 开启 Fn-lock。

## 开机自启（源码版）

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_autostart.ps1    # 安装（写入 Startup\vibe-talking.vbs）
powershell -ExecutionPolicy Bypass -File scripts\uninstall_autostart.ps1  # 卸载并结束进程（含旧名 voice_input.vbs）
powershell -ExecutionPolicy Bypass -File scripts\start.ps1               # 立即后台启动
```

## 配置（config.json）

| 键 | 默认值 | 说明 |
|---|---|---|
| `model_size` | `auto` | 根据显存选模型，也可指定 `tiny`、`base`、`small`、`medium`、`large-v3-turbo` 或 `large-v3` |
| `device` | `cuda` | 使用 NVIDIA GPU |
| `compute_type` | `auto` | 优先使用显卡支持的 `int8_float16` |
| `language` | `zh` | `zh`/`en`，留空自动检测 |
| `initial_prompt` | 中文提示句 | 引导语种、标点风格 |
| `hotkeys` | `["f9", "right ctrl"]` | 按住说话的键（列表，可多个） |
| `quit_key` | `ctrl+alt+q` | 退出键 |
| `min_record_sec` | `0.4` | 短于此视为误触 |
| `paste_restore_delay` | `0.4` | 粘贴后恢复剪贴板的延迟（秒） |

命令行可临时覆盖：`python run.py --hotkey "right alt"`、`python run.py --config D:\my.json`。

自动模式选择显存较多且支持所需计算模式的 CUDA 显卡。常见的 2、3、4、6、8、12 GB 显卡依次选用 `tiny`、`base`、`small`、`medium`、`large-v3-turbo`、`large-v3`。如果显存被其他程序占用导致加载失败，可以在 `config.json` 指定更小的模型。检测不到可用显卡时，程序会提示检查驱动并退出。

## 项目结构

```
vibe-talking/            # 目录/仓库名：中横线
├── run.py               # 入口：python run.py [--test] [--hotkey ...]
├── pyproject.toml       # 发行名 vibe-talking + CLI 命令 vibe-talking
├── config.json          # 配置（改这里，不用动代码）
├── requirements.txt     # 运行依赖（版本已锁定）
├── start.vbs / start.bat # 双击后台启动（路径相对自身，改名后仍可用）
├── vibe_talking/        # 核心包（包名：下划线）
│   ├── bootstrap.py     # 环境引导（OpenMP/GPU DLL）
│   ├── config.py        # 配置加载
│   ├── audio.py         # 麦克风录音
│   ├── transcriber.py   # faster-whisper 封装
│   ├── text.py          # 文本规范化
│   ├── output.py        # 剪贴板粘贴上屏
│   ├── feedback.py      # 声音提示
│   └── app.py           # 热键调度主逻辑
├── scripts/             # 启动、自启管理、试用版打包
├── tools/               # 运维自检（gpu_check / mic_check）
├── tests/               # 单元测试
└── logs/                # 运行日志 vibe-talking.log（自动创建，已 gitignore）
```

## 日志与排障

日志位于程序旁边的 `logs/vibe-talking.log`（1MB × 3 自动轮转）。新版只记录识别字符数和耗时，已有日志仍可能含旧版本记录的全文。

| 症状 | 处理 |
|---|---|
| 按热键无反应 | 看日志有无记录；进程可能没启动（任务管理器查 `pythonw.exe`，并确认只有一个实例）；笔记本试 `Fn+Esc` 切换 Fn-lock |
| 热键不触发 | 先用默认的 `F9` 测试，再检查 `config.json` 中的按键名。左右 Ctrl 按 Windows 按键事件名区分 |
| 录音后识别为空 | 运行 `python tools/mic_check.py` 检查麦克风电平/静音；靠近点说 |
| OMP Error #15 | bootstrap 已处理（`KMP_DUPLICATE_LIB_OK`）；若仍出现，检查是否有多个 numpy |
| CUDA 报错 | 用 `nvidia-smi` 检查驱动和显存，再用 `.\.venv\Scripts\python.exe tools\gpu_check.py` 验证识别 |
| cuDNN/cuBLAS 找不到 | 完整解压试用包。源码版运行 `start.bat` 补齐 `.venv` 依赖 |
| 模型下载慢/失败 | 检查 Hugging Face 连接后重启。需要使用镜像时，可自行设置环境变量 `HF_ENDPOINT` |
| PyAV 报 `metadata_errors` | 必须 `av<19`（requirements 已锁 18.1.1） |
| 管理员窗口打不进字 | 系统安全策略（UIPI）；用任务计划程序以最高权限运行本程序 |
| 密码框无法输入 | 系统禁止向密码框粘贴，正常现象 |
| 中文识别差/标点怪 | 调整 `initial_prompt` 或换更大的模型，用 `--test` 在控制台比较识别结果 |

## 维护指南

### 升级/更换模型
在「模型管理」中切换。源码版和本项目 `dist` 内的程序共用项目根目录下的 `.cache/trial-verification/hub`。单独解压的便携版会使用程序所在目录下的同名缓存。可更改模型目录，已有文件不会自动移动。下载取消后保留部分文件供续传。删除旧版共享缓存中的模型可能影响使用同一目录的其他程序。

### 发布流程
1. 改代码 → 跑测试 `pytest`
2. `python run.py --test` 实测
3. 更新 `CHANGELOG.md` 与 `vibe_talking/__init__.py` 中的版本号（`pyproject.toml` 从此处自动读取）
4. `git commit` + `git tag v0.x.y`

在 Windows x64 上运行 `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_trial.ps1`，生成 `dist/vibe-talking-windows-x64.zip`。构建脚本会先运行打包后的 `--check`。发布前应在没有预装 Python 的 Windows 电脑上验证首次下载模型和实际录音粘贴。

### 测试
```bash
pytest                # 单元测试（文本规范化、配置加载）
python tools/gpu_check.py   # GPU + 识别链路自检
python tools/mic_check.py   # 麦克风自检
```

## 已知限制

- 仅支持 Windows（依赖 winsound/keyboard）
- 通过剪贴板粘贴上屏（粘贴后自动恢复原剪贴板）
- 仅恢复剪贴板里的纯文本。切换到其他 Windows 输入目标会取消粘贴，同一个窗口控件内部的页面切换可能无法识别。
- 不支持语音命令/连续听写（规划中）

## License

MIT
