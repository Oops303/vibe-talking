# vibe-talking for Ubuntu

Ubuntu 26.04 LTS（amd64）、GNOME Wayland、NVIDIA GPU。通过 IBus 输入源使用，不需要以管理员权限监听键盘。文字直接提交给原输入法客户端，系统剪贴板不会被占用。

1. 安装与显卡匹配的 NVIDIA 驱动，确认 `nvidia-smi` 能检测到显卡。
2. 下载 `.deb`，在文件所在目录运行 `sudo apt install ./vibe-talking_*_amd64.deb`。
3. 注销并重新登录。在系统设置的键盘输入源中添加 **Vibe Talking**，必要时在「中文」或「其他」分类下查找，再用 `Super+Space` 切换到它。
4. 打开 GNOME 文本编辑器，点进文本区。首次启用输入源时会在后台选择并加载模型。按住 `F9` 或右 `Control` 说话，松开发送识别结果。焦点变化后会放弃尚未上屏的结果。首版仅在选中该输入源、且应用接受 IBus 输入时接收热键。

Ubuntu 可复用 Windows 版的 CUDA 模型选择和文本处理。用户缓存位于 `~/.cache/vibe-talking/models`，支持 `XDG_CACHE_HOME`。只有缺少完整模型时才下载。日志位于 `~/.local/state/vibe-talking/ubuntu.log`，可用 `XDG_STATE_HOME` 更改。日志仅记录状态、时长和字符数。自定义配置可写到 `~/.config/vibe-talking/config.json`，支持 `XDG_CONFIG_HOME`。

在 Ubuntu 26.04 amd64 上安装 `python3-venv`、`python3-gi`、`gir1.2-ibus-1.0` 和 `libportaudio2`，然后从仓库根目录运行 `bash ubuntu/build.sh`，产物在 `dist/ubuntu/`。包包含项目所需的 Python 库和 CUDA 运行库，使用 Ubuntu 的系统 Python、IBus 和 NVIDIA 驱动。

实机验收需覆盖 Text Editor 中按住和松开热键、密码框不启动录音、切焦点后不插入文字、断网后使用已有模型。
