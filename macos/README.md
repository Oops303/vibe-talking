# vibe-talking for macOS

Apple Silicon（M 系列）、macOS 14 或更新版本的菜单栏听写应用。按住 `F9` 或右 `Control` 录音，松开后使用 whisper.cpp 的 Metal 后端识别，并向原输入框发送 `⌘V`。

## 使用

1. 完整解压 `vibe-talking-macos-arm64.zip`，打开 `vibe-talking.app`。点击菜单栏波形图标查看模型和状态。
2. 从菜单授权麦克风、输入监控和辅助功能。授权后点击「重新检查」。如果 macOS 要求重启应用，退出后重新打开。
3. 等到菜单显示「就绪」，在文本编辑中点进一个文本区，按住 `F9` 说话，松开后等文字出现。如果键盘把 `F9` 当作媒体键，试 `Fn+F9` 或右 `Control`。菜单里可以改为英语或自动检测语言。

程序按 Metal 建议的可用显存预算选 `base`、`small` 或 `large-v3-turbo`。模型缓存在 `~/Library/Application Support/vibe-talking/ModelCache`。首次启动时如果已有完整模型，会校验并直接使用。只有模型缺失或校验失败时才下载。录音和识别在本机完成。切换输入焦点后会跳过粘贴，其他程序期间写入的新剪贴板内容会保留。

## 构建

在 Apple Silicon Mac 上安装 Xcode 和 CMake，然后从仓库根目录运行：

```bash
bash macos/build.sh
```

输出为 `dist/macos/vibe-talking.app` 和 `dist/macos/vibe-talking-macos-arm64.zip`。脚本构建并内置固定版本的 whisper.cpp，验证临时签名，并运行模型缓存自测。遇到 Xcode Metal 编译器缺失时，运行 `xcodebuild -downloadComponent MetalToolchain` 后重试。

统一的 GitHub Actions 工作流 **Build platform packages** 会在 Apple Silicon runner 上构建并上传 macOS ZIP。这个试用包只有临时签名，正式分发需用 Developer ID 签名并公证。

## 实机验收

- 在 TextEdit 中分别用 `F9` 和右 `Control` 听写。
- 已缓存模型后断网重启，确认可继续识别。
- 识别时切换窗口，确认文字不会粘贴到新窗口。
- 预先复制一段内容，听写后确认剪贴板恢复。
