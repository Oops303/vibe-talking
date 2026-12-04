# Changelog

本项目遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [0.2.0] - 2026-12-04

### Changed
- 项目改名 `voice-input` → `vibe-talking`，并统一命名约定（跨 Windows/macOS/Linux）：
  目录/仓库/发行名/CLI/日志名用中横线 `vibe-talking`，可导入包用下划线 `vibe_talking`
- Python 包 `voice_input/` → `vibe_talking/`（中横线不能用于 import）；类 `VoiceInputApp` → `VibeTalkingApp`
- 日志文件 `logs/voice_input.log` → `logs/vibe-talking.log`（旧日志已改名保留）；logger 名、argparse prog 同步
- 开机自启改为 `Startup\vibe-talking.vbs`；`uninstall_autostart.ps1` 兼容清理旧名 vbs 与旧路径进程
- `start.vbs` / `start.bat` 改为相对自身目录解析路径，目录再改名/搬家不会失效
- 新增 `pyproject.toml`（发行名 `vibe-talking`、`vibe-talking` 命令行入口、版本单源为 `vibe_talking/__version__`）与 `scripts/start.ps1`
- 修复脚本编码兼容：`.ps1` 改为 UTF-8 **带 BOM** 保存，`start.vbs` 注释改为纯 ASCII（Windows PowerShell 5.1 / WSH 会按 GBK 解读无 BOM 的 UTF-8，中文注释会吃掉换行导致语法错误）

### Removed
- 删除家目录兼容入口 `C:\Users\teadr\voice_input.py`（已由 start.vbs / 自启代替）

## [0.1.1] - 2026-11-30

### Fixed
- 左 Ctrl 不再误触发语音输入：keyboard 库对左右 Ctrl 返回相同扫描码导致热键匹配过宽，
  现按事件名精确区分左右侧按键（新增 voice_input/keys.py）

## [0.1.0] - 2026-11-30

### Added
- 按住热键说话 → GPU 离线识别（faster-whisper medium）→ 剪贴板粘贴上屏
- 双热键支持：`F9` / `右Ctrl`（可在 config.json 修改），退出键 `Ctrl+Alt+Q`
- 声音提示：开始（880Hz）/ 成功（1320Hz）/ 失败（330Hz）
- 剪贴板自动恢复（仅当粘贴内容未被覆盖时）
- 识别文本生僻标点规范化；保留句尾 。？！…，剥掉首部幻觉标点与尾部未完句逗号
- 环境引导模块：OpenMP 冲突、cuDNN/cuBLAS dll、HF 镜像
- config.json 外置配置 + CLI 覆盖（--hotkey / --config / --test）
- RotatingFileHandler 日志（logs/voice_input.log，1MB × 3）
- 开机自启安装/卸载脚本（scripts/）
- 自测工具：tools/gpu_check.py、tools/mic_check.py
- 单元测试（tests/）
