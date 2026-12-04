# vibe-talking — Windows 离线语音输入工具

> 命名约定（跨 Windows / macOS / Linux 统一）：仓库、目录、发行名、CLI 命令、日志文件名用**中横线** `vibe-talking`；
> 可导入的 Python 包与模块内标识符用**下划线** `vibe_talking`（中横线在 import 语法里非法）；环境变量用 `VIBE_TALKING_*`。

按住热键说话，松开后**本地 GPU 离线识别**并自动把文字输入到当前窗口。不联网、不上传语音。

- 识别引擎：[faster-whisper](https://github.com/SYSTRAN/faster-whisper)（OpenAI Whisper 的 CTranslate2 加速实现）
- 识别速度：约 1 秒（RTX 4050 + medium 模型，短句）
- 系统要求：Windows 10/11，NVIDIA GPU（可改用 CPU），Python 3.11+

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt      # 有 NVIDIA 显卡
pip install -r requirements-dev.txt  # 开发/测试（含 pytest）

# 2. 自测（录 3 秒并识别，验证麦克风+模型+识别链路）
python run.py --test     # 等价写法：python -m vibe_talking --test
# 3. 启动（后台运行，无窗口）
pythonw run.py        # 或双击 start.vbs
```

## 使用方法

| 操作 | 说明 |
|---|---|
| **按住 `F9` 或 `右Ctrl` 说话** | 松开后自动识别并输入到当前光标处 |
| 中音"滴"（880Hz） | 开始录音 |
| 高音"滴"（1320Hz） | 识别成功，文字已上屏 |
| 低音"滴"（330Hz） | 按太短 / 未识别到内容 |
| `Ctrl+Alt+Q` | 退出程序 |

> 笔记本注意：F 键可能是多媒体键模式，`F9` 需按 `Fn+F9`，或按 `Fn+Esc` 开启 Fn-lock。

## 开机自启

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_autostart.ps1    # 安装（写入 Startup\vibe-talking.vbs）
powershell -ExecutionPolicy Bypass -File scripts\uninstall_autostart.ps1  # 卸载并结束进程（含旧名 voice_input.vbs）
powershell -ExecutionPolicy Bypass -File scripts\start.ps1               # 立即后台启动
```

## 配置（config.json）

| 键 | 默认值 | 说明 |
|---|---|---|
| `model_size` | `medium` | tiny/base/small/medium/large-v3；越大越准但越慢 |
| `device` | `cuda` | `cuda` 或 `cpu` |
| `compute_type` | `float16` | GPU 用 `float16`，CPU 用 `int8` |
| `language` | `zh` | `zh`/`en`，留空自动检测 |
| `initial_prompt` | 中文提示句 | 引导语种、标点风格 |
| `hotkeys` | `["f9", "right ctrl"]` | 按住说话的键（列表，可多个） |
| `quit_key` | `ctrl+alt+q` | 退出键 |
| `min_record_sec` | `0.4` | 短于此视为误触 |
| `paste_restore_delay` | `0.4` | 粘贴后恢复剪贴板的延迟（秒） |

命令行可临时覆盖：`python run.py --hotkey "right alt"`、`python run.py --config D:\my.json`。

## 项目结构

```
vibe-talking/            # 目录/仓库名：中横线
├── run.py               # 入口：python run.py [--test] [--hotkey ...]
├── pyproject.toml       # 发行名 vibe-talking + CLI 命令 vibe-talking
├── config.json          # 配置（改这里，不用动代码）
├── requirements.txt     # 运行依赖（版本已锁定）
├── start.vbs / start.bat # 双击后台启动（路径相对自身，改名后仍可用）
├── vibe_talking/        # 核心包（包名：下划线）
│   ├── bootstrap.py     # 环境引导（OpenMP/GPU dll/HF 镜像）
│   ├── config.py        # 配置加载
│   ├── audio.py         # 麦克风录音
│   ├── transcriber.py   # faster-whisper 封装
│   ├── text.py          # 文本规范化
│   ├── output.py        # 剪贴板粘贴上屏
│   ├── feedback.py      # 声音提示
│   └── app.py           # 热键调度主逻辑
├── scripts/             # 开机自启安装/卸载 + start.ps1
├── tools/               # 运维自检（gpu_check / mic_check）
├── tests/               # 单元测试
└── logs/                # 运行日志 vibe-talking.log（自动创建，已 gitignore）
```

## 日志与排障

日志：`logs/vibe-talking.log`（1MB × 3 自动轮转）。

| 症状 | 处理 |
|---|---|
| 按热键无反应 | 看日志有无记录；进程可能没启动（任务管理器查 `pythonw.exe`，并确认只有一个实例）；笔记本试 `Fn+Esc` 切换 Fn-lock |
| 左Ctrl 误触发/不触发 | 左右 Ctrl 扫描码相同，靠事件名区分（vibe_talking/keys.py）；如遇本地化名称问题，把日志中 `忽略按键事件` 的名称告诉我 |
| 录音后识别为空 | 运行 `python tools/mic_check.py` 检查麦克风电平/静音；靠近点说 |
| OMP Error #15 | bootstrap 已处理（`KMP_DUPLICATE_LIB_OK`）；若仍出现，检查是否有多个 numpy |
| CUDA 报错 | 运行 `python tools/gpu_check.py`；或 config 改 `device: "cpu"`, `compute_type: "int8"` |
| cuDNN/cuBLAS 找不到 | `pip install nvidia-cudnn-cu12 nvidia-cublas-cu12` |
| 模型下载慢/失败 | bootstrap 已设 HF 镜像；或设置环境变量 `HF_ENDPOINT=https://hf-mirror.com` |
| PyAV 报 `metadata_errors` | 必须 `av<19`（requirements 已锁 18.1.1） |
| 管理员窗口打不进字 | 系统安全策略（UIPI）；用任务计划程序以最高权限运行本程序 |
| 密码框无法输入 | 系统禁止向密码框粘贴，正常现象 |
| 中文识别差/标点怪 | config 调 `initial_prompt`；换 `large-v3`；查看 logs 中 `▶` 行对比 |

## 维护指南

### 升级/更换模型
改 `config.json` 的 `model_size` 重启即可。模型首次使用自动下载到
`~/.cache/huggingface/hub`（small≈460MB，medium≈1.5GB，large-v3≈3.1GB）。

### 发布流程
1. 改代码 → 跑测试 `pytest`
2. `python run.py --test` 实测
3. 更新 `CHANGELOG.md` 与 `vibe_talking/__init__.py` 中的版本号（`pyproject.toml` 从此处自动读取）
4. `git commit` + `git tag v0.x.y`

### 测试
```bash
pytest                # 单元测试（文本规范化、配置加载）
python tools/gpu_check.py   # GPU + 识别链路自检
python tools/mic_check.py   # 麦克风自检
```

## 已知限制

- 仅支持 Windows（依赖 winsound/keyboard）
- 通过剪贴板粘贴上屏（粘贴后自动恢复原剪贴板）
- 不支持语音命令/连续听写（规划中）

## License

MIT
