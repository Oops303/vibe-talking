# Vibe Talking 0.4.0 · Windows 原生试用版

完整解压到可写目录，启动 VibeTalking.exe。请先从托盘退出旧版，避免两个程序同时监听 F9。适用于 Windows 11 x64，需 NVIDIA 显卡及兼容 CUDA 12 的驱动。已包含 .NET、Windows App SDK 和 Python。

完整版包含 CUDA 运行库。Lite 版优先复用本地相同版本的库，支持选择旧版 EXE 所在目录。同一 NTFS 卷优先使用硬链接，跨卷会复制。缺少组件时，经确认从 PyPI 下载最多约 1.33 GB，保存在 %LOCALAPPDATA%/VibeTalking/CUDA12-v1。请预留至少 3 GB 空间，另加语音模型所需空间。后续使用无需联网。默认构建 Lite，只有显式指定 -Full 时才打包完整运行库。

在模型管理中下载并启用模型，首次下载需要连接 Hugging Face。默认目录在 engine/.cache/trial-verification/hub。要复用 0.3 版缓存，选择「更改目录」，定位到旧版 .cache/trial-verification/hub，再点击启用。共享目录中的删除操作也会影响旧版。

在目标输入框中按住 F9 或右 Ctrl 说话，松开后等待粘贴。焦点切换时可能取消粘贴，可从首页复制。系统权限、密码框和禁用粘贴的窗口会限制输入。剪贴板只恢复纯文本。麦克风测试仅显示音量。

关闭窗口后程序留在托盘。按 Ctrl+Alt+Q 或选择退出。偏好设置保存到 preferences.json。输入历史默认关闭，启用后写入本地明文 history.jsonl。请勿分享这些文件。系统关闭透明效果时窗口可能显示纯色。

源码构建使用 .NET 10 SDK、Python 3.11+，在仓库根目录运行 powershell -ExecutionPolicy Bypass -File scripts/build_winui.ps1。旧的 build_trial.ps1 仍用于 Qt 版本。
