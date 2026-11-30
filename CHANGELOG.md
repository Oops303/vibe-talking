# Changelog

本项目遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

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
