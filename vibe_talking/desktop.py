"""Windows tray and model manager. Only Qt's main thread touches widgets."""
import logging
import sqlite3
import sys
import threading
import time
import winreg
from dataclasses import replace
from pathlib import Path

import keyboard
import sounddevice as sd
from PySide6.QtCore import Qt, QTimer, Signal, QSettings, QLockFile
from PySide6.QtGui import QIcon, QPainter, QPixmap, QColor, QCursor
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QScrollArea, QStackedWidget, QButtonGroup, QComboBox, QCheckBox, QProgressBar,
    QFileDialog, QMessageBox, QSystemTrayIcon, QMenu, QListWidget, QTextEdit,
)

from . import __version__
from .app import PROJECT_ROOT, VibeTalkingApp
from .catalog import MODELS, download, local
from .model_cache import cache_directory
from .gpu import select_gpu

BASE = Path(PROJECT_ROOT)
STYLE = """
QWidget {font:14px "Microsoft YaHei UI"; color:#242424}
#main, QScrollArea, #page {background:#f7f8fa; border:none}
#rail {background:#edf1f6; border-right:1px solid #e0e4ea}
#title {font-size:28px; font-weight:600; padding:0 0 8px 0}
#brand {font-size:17px; font-weight:600}
#caption {font-size:12px; color:#525e6c}
#subtitle {font-size:16px; font-weight:600}
#hero {font-size:23px; font-weight:600; color:#004578}
#panel, #guide, QTextEdit, QListWidget {background:white; border:1px solid #e2e5e9; border-radius:8px}
#guide {background:#eaf4ff; border-color:#d2e6fa}
QTextEdit, QListWidget {padding:12px; selection-background-color:#cce4ff; selection-color:#202020}
QComboBox, QPushButton {background:white; border:1px solid #d1d5da; border-bottom-color:#bbc0c6;
 border-radius:4px; padding:5px 12px; min-height:22px}
QPushButton:hover, QComboBox:hover {background:#f1f5f9}
QPushButton:pressed {background:#e1e7ee}
QPushButton#primary {background:#0f6cbd; border-color:#0f6cbd; color:white}
QPushButton#primary:hover {background:#115ea3}
QPushButton#primary:pressed {background:#0c3b5e}
QPushButton:disabled, QPushButton#primary:disabled {background:#f2f3f5; color:#72777d; border-color:#e5e7eb}
QPushButton#nav {text-align:left; background:transparent; border:none; border-left:3px solid transparent; padding:9px 12px}
QPushButton#nav:hover {background:#e1e7ef}
QPushButton#nav:checked {background:#dae8f7; border-left-color:#0f6cbd; color:#003e73; font-weight:600}
QPushButton:focus, QPushButton#nav:focus, QComboBox:focus, QTextEdit:focus {border:2px solid #005a9e}
QCheckBox {spacing:10px; min-height:28px}
QProgressBar {background:#dce4ee; border:none; border-radius:3px; text-align:center}
QProgressBar::chunk {background:#68b1f1; border-radius:3px}
QLabel#hud {background:#112d39; color:#76ffdf; padding:16px; font-size:17px; font-weight:600}
"""


def panel(parent, guide=False):
    frame = QWidget()
    frame.setObjectName("guide" if guide else "panel")
    parent.addWidget(frame)
    layout = QVBoxLayout(frame) if guide else QHBoxLayout(frame)
    layout.setContentsMargins(16, 16 if guide else 8, 16, 16 if guide else 8)
    layout.setSpacing(8)
    return layout


def nav_icon(code):
    pix = QPixmap(40, 40)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    font = painter.font()
    font.setFamily("Segoe MDL2 Assets")
    font.setPixelSize(34)
    painter.setFont(font)
    painter.setPen(QColor("#334963"))
    painter.drawText(pix.rect(), Qt.AlignCenter, chr(code))
    painter.end()
    return QIcon(pix)


def label(layout, text, style=""):
    item = QLabel(text)
    item.setObjectName(style)
    item.setTextFormat(Qt.PlainText)
    layout.addWidget(item)
    return item


def button(layout, text, action, primary=False):
    item = QPushButton(text)
    if primary:
        item.setObjectName("primary")
    item.clicked.connect(lambda: action())
    layout.addWidget(item)
    return item


def row(layout):
    line = QHBoxLayout()
    layout.addLayout(line)
    return line


def icon():
    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#0f6cbd"))
    painter.drawRoundedRect(0, 0, 64, 64, 16, 16)
    painter.setBrush(QColor("white"))
    for i, h in enumerate([14, 30, 46, 24, 12]):
        painter.drawRoundedRect(9+i*10, 32-h//2, 6, h, 3, 3)
    painter.end()
    return QIcon(pix)


class Window(QWidget):
    finished = Signal(object, str)
    progress = Signal(int, str)
    speech = Signal(str, str)
    quit_requested = Signal()

    def __init__(self, cfg, testing=False):
        super().__init__()
        self.cfg = cfg
        self.ini = QSettings(str(BASE / "desktop.ini"), QSettings.IniFormat)
        self.read_options()
        self.testing = False
        self.root = Path(self.ini.value("directory", str(cache_directory())))
        self.engine = self.unhook = None
        self.gate = threading.Lock()
        self.busy = self.paused = self.closing = False
        self.cancel = threading.Event()
        self.recommended = self.active = ""
        self.setObjectName("main")
        self.setWindowTitle("Vibe Talking  ·  本地语音输入")
        self.setWindowIcon(icon())
        self.resize(980, 744)
        self.setMinimumSize(680, 480)
        shell = QHBoxLayout(self)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        rail = QWidget()
        rail.setObjectName("rail")
        nav = QVBoxLayout(rail)
        self.rail = rail
        rail.setFixedWidth(188)
        nav.setContentsMargins(12, 24, 12, 16)
        nav.setSpacing(4)
        shell.addWidget(rail)
        body = QVBoxLayout()
        shell.addLayout(body, 1)
        body.setContentsMargins(24, 24, 24, 16)
        body.setSpacing(12)
        brand = row(nav)
        brand.setContentsMargins(8, 0, 0, 0)
        label(brand, "").setPixmap(self.windowIcon().pixmap(28, 28))
        self.brand = label(brand, "Vibe Talking", "brand")
        brand.addStretch()
        nav.addSpacing(24)
        self.stack = QStackedWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.stack)
        body.addWidget(scroll, 1)
        self.stack.currentChanged.connect(lambda: scroll.verticalScrollBar().setValue(0))
        self.gpu = label(body, "正在检测 NVIDIA 显卡…", "caption")
        self.tabs = QButtonGroup(self)
        pages = []
        for i, title in enumerate(["语音输入", "模型管理", "输入历史", "偏好设置"]):
            page = QWidget()
            page.setObjectName("page")
            self.stack.addWidget(page)
            layout = QVBoxLayout(page)
            layout.setContentsMargins(0, 0, 4, 0)
            layout.setSpacing(12)
            label(layout, title, "title")
            pages.append(layout)
            tab = button(nav, title, lambda index=i: self.stack.setCurrentIndex(index))
            tab.setObjectName("nav")
            tab.setIcon(nav_icon([0xE720, 0xE896, 0xE81C, 0xE713][i]))
            tab.setText("  " + title)
            tab.setToolTip(title)
            tab.setAccessibleName(title)
            tab.setCheckable(True)
            self.tabs.addButton(tab, i)
        self.tabs.button(0).setChecked(True)
        nav.addStretch()
        self.pause_btn = button(nav, "暂停输入", self.pause)
        self.exit_btn = button(nav, "退出程序", self.shutdown)
        self.exit_btn.setObjectName("nav")
        self.version = label(nav, f"   Windows   ·   {__version__}", "caption")
        self.status = label(body, "请选择一个模型")
        self.status.setWordWrap(True)
        home, models, history, prefs = pages
        guide = panel(home, True)
        self.current = label(guide, "尚未启用模型", "caption")
        self.hint = label(guide, "", "hero")
        self.hint.setWordWrap(True)
        self.instructions = label(guide, "")
        self.instructions.setWordWrap(True)
        self.level = QProgressBar()
        self.level.setTextVisible(False)
        self.level.setFixedHeight(6)
        guide.addWidget(self.level)
        line = row(home)
        button(line, "选择语音模型", lambda: self.tabs.button(1).click(), True)
        self.test_btn = button(line, "测试麦克风 · 3 秒", self.test_mic)
        line.addStretch()
        home.addSpacing(8)
        line = row(home)
        label(line, "最近一次识别", "subtitle")
        line.addStretch()
        label(line, "仅本次运行保留", "caption")
        self.last = QTextEdit()
        self.last.setReadOnly(True)
        self.last.setPlaceholderText("识别后可在这里检查文字，或在自动粘贴失败时手动复制。")
        home.addWidget(self.last)
        line = row(home)
        line.addStretch()
        button(line, "清空", self.last.clear)
        button(line, "复制文字", lambda: self.copy(self.last.toPlainText()))
        self.rows = {}
        models.setSpacing(8)
        label(models, "根据显存推荐模型。下载后可离线使用，切换模型会暂停语音输入。", "caption")
        self.details = {}
        for name in MODELS:
            line = panel(models)
            info = QVBoxLayout()
            info.setSpacing(4)
            line.addLayout(info)
            title = label(info, "", "subtitle")
            self.details[name] = label(info, "", "caption")
            line.setStretch(0, 1)
            use = button(line, "下载", lambda n=name: self.activate(n))
            use.setFixedWidth(116)
            remove = button(line, "删除", lambda n=name: self.remove(n))
            line.removeWidget(remove)
            line.insertWidget(1, remove)
            self.rows[name] = title, use, remove
        self.bar = QProgressBar()
        models.addWidget(self.bar)
        line = row(models)
        self.folder = label(line, "", "caption")
        self.folder.setWordWrap(True)
        line.setStretch(0, 1)
        self.change = button(line, "更改目录", self.directory)
        self.stop = button(line, "取消下载", self.cancel.set)
        models.addStretch()
        label(history, "仅保存开启历史功能之后的文字，双击可复制。")
        self.entries = QListWidget()
        self.entries.itemDoubleClicked.connect(lambda item: self.copy(item.data(Qt.UserRole)))
        history.addWidget(self.entries)
        button(history, "清空本地历史", self.clear_history)
        if (BASE / "history.db").exists():
            with self.database() as db:
                for stamp, text in db.execute("SELECT stamp, content FROM history ORDER BY rowid"):
                    self.entry(stamp, text)

        def combo(key, title, choices, default):
            line = panel(prefs)
            label(line, title).setFixedWidth(104)
            box = QComboBox()
            for title, value in choices:
                box.addItem(title, value)
            box.setCurrentIndex(max(0, box.findData(self.ini.value(key, default))))
            line.addWidget(box, 1)
            return box

        keys = ["f9,right ctrl", "f9", "right ctrl", "f8", "f10", "f12"]
        default = ",".join(cfg.hotkeys)
        if default not in keys:
            keys.append(default)
        self.keys = combo("keys", "按住说话", [(k.upper().replace(",", " 或 ") , k) for k in keys], default)
        self.language = combo("language", "识别语言", [("普通话", "zh"), ("英语", "en"), ("自动检测", "")], cfg.language)
        devices = [("系统默认", "")]
        if not testing:
            devices += [(f"{i}  {d['name']}", str(i)) for i, d in enumerate(sd.query_devices())
                        if d["max_input_channels"]]
        self.mic = combo("mic", "麦克风", devices, "")
        self.boxes = {}
        for key, title, default in [
            ("overlay", "显示录音悬浮窗", True), ("punctuation", "保留识别标点", True),
            ("history", "在本机保存输入历史（明文）", False),
            ("hidden", "启动时最小化到托盘", False), ("startup", "登录 Windows 时启动", False)
        ]:
            box = QCheckBox(title)
            box.setChecked(self.ini.value(key, default, type=bool))
            self.boxes[key] = box
            prefs.addWidget(box)
        prefs.addStretch()
        self.apply_btn = button(prefs, "保存并应用", self.save, True)
        self.hud = QLabel(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                          Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        self.hud.setObjectName("hud")
        self.hud.setAttribute(Qt.WA_ShowWithoutActivating)
        self.hide_timer = QTimer(self, singleShot=True)
        self.hide_timer.timeout.connect(self.hud.hide)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(80)
        self.finished.connect(self.complete)
        self.progress.connect(self.update_progress)
        self.speech.connect(self.show_speech)
        self.quit_requested.connect(self.shutdown)
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.menu = QMenu(self)
        for i, title in enumerate(["打开首页", "切换模型", "输入历史", "麦克风与设置"]):
            self.menu.addAction(title, lambda checked=False, index=i: self.open_page(index))
        self.menu.addAction("暂停 / 恢复输入", self.pause)
        self.menu.addAction("退出", self.shutdown)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(lambda reason: self.open_page(0) if reason == QSystemTrayIcon.Trigger else None)
        self.refresh()
        if testing:
            return
        self.tray.show()
        self.quit_hook = keyboard.add_hotkey(cfg.quit_key, self.quit_requested.emit)
        try:
            gpu, self.recommended, mode = select_gpu("auto", cfg.compute_type)
            self.gpu.setText(f"●   {gpu.name}    /    {gpu.memory_mib / 1024:.1f} GB    /    CUDA   {mode}")
        except Exception as exc:
            self.gpu.setText(str(exc))
            self.gpu.setWordWrap(True)
        self.refresh()
        name = self.ini.value("model", cfg.model_size)
        if name == "auto":
            name = self.recommended
        if name in MODELS and local(self.root, name) and self.recommended:
            self.activate(name)
        else:
            self.tabs.button(1).click()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = self.width() < 832
        self.rail.setFixedWidth(84 if compact else 188)
        self.brand.setVisible(not compact)
        self.version.setVisible(not compact)
        for tab in self.tabs.buttons():
            tab.setText("" if compact else "  " + tab.toolTip())
        self.exit_btn.setText("退出" if compact else "退出程序")
        self.update_pause_label()

    def update_pause_label(self):
        verb = "恢复" if self.paused else "暂停"
        self.pause_btn.setText(verb if self.width() < 832 else verb + "输入")

    def open_page(self, index):
        self.tabs.button(index).click()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def refresh(self):
        self.folder.setText(str(self.root))
        for name, (title, use, remove) in self.rows.items():
            size, gb, desc = MODELS[name]
            exists = local(self.root, name)
            recommended = name == self.recommended
            badge = "    ·    推荐" if recommended else ""
            title.setText("Whisper " + name.replace("-", " ").title() + badge)
            self.details[name].setText(f"约 {size}    ·    建议 {gb} GB 显存    ·    {desc}")
            use.setObjectName("primary" if recommended else "")
            use.style().unpolish(use)
            use.style().polish(use)
            remove.setVisible(bool(exists))
            use.setText("使用中" if self.active == name else "启用" if exists else "下载并启用")
            use.setEnabled(not self.busy and self.active != name)
            remove.setEnabled(bool(exists and not self.busy))
        self.change.setEnabled(not self.busy)
        self.apply_btn.setEnabled(not self.busy)
        self.test_btn.setEnabled(not self.busy and bool(self.engine) and not self.paused)
        self.current.setText(("已暂停" if self.paused else "就绪") + "   /   " + self.active if self.engine else "尚未启用模型")
        self.tray.setToolTip("Vibe Talking · " + self.current.text())
        keys = " 或 ".join(self.cfg.hotkeys).upper().replace("RIGHT CTRL", "右 Ctrl")
        if self.engine and not self.paused:
            self.hint.setText(f"按住 {keys} 说话")
            self.instructions.setText("先点一下目标输入框，说完松开按键，文字会自动粘贴到光标处。")
        elif self.engine:
            self.hint.setText("语音输入已暂停")
            self.instructions.setText("点击左下方的「恢复输入」即可继续使用快捷键。")
        else:
            self.hint.setText("正在准备模型…" if self.busy else "选择语音模型")
            self.instructions.setText("模型就绪后，在任意可编辑的输入框内按住 " + keys + " 说话。")
        self.stop.setVisible(self.busy and self.downloading)
        self.bar.setVisible(self.busy and self.downloading)

    def idle(self):
        if self.busy or (self.engine and (self.engine._recording_key or self.engine._busy)):
            self.status.setText("请等待当前操作结束")
            return False
        return True

    def detach(self):
        if self.unhook:
            self.unhook()
            self.unhook = None
        if self.engine:
            self.engine.recorder.stream.close()
        self.engine = None
        self.active = ""

    def activate(self, name):
        with self.gate:
            if not self.idle():
                return
            path = local(self.root, name)
            self.busy = True
            self.downloading = not path
            self.cancel.clear()
            self.detach()
        self.bar.setValue(0)
        self.status.setText(f"正在下载并校验 {name}…" if not path else f"正在加载 {name}…")
        mic = self.ini.value("mic", "")
        self.refresh()

        def worker():
            try:
                directory = path or download(self.root, name, self.cancel, self.progress.emit)
                if self.cancel.is_set():
                    raise InterruptedError()
                self.progress.emit(100, "正在加载 GPU 模型…")
                cfg = replace(self.cfg, model_size=str(directory.resolve()))
                engine = VibeTalkingApp(cfg, int(mic) if mic else None)
                self.finished.emit(engine, name)
            except InterruptedError:
                self.finished.emit(None, "下载已取消，再次下载可续传")
            except Exception as exc:
                logging.exception("模型或麦克风启动失败")
                self.finished.emit(None, f"请检查网络、显存和麦克风，或选择较小模型。{str(exc)[:155]}")

        threading.Thread(target=worker, daemon=True).start()

    def update_progress(self, value, message):
        self.bar.setValue(value)
        self.status.setText(message)
        if value == 100:
            self.stop.hide()

    def complete(self, engine, message):
        self.busy = False
        if self.closing:
            self.engine = engine
            self.shutdown()
            return
        if engine:
            self.engine = engine
            self.active = message
            self.ini.setValue("model", message)
            engine.notify = self.notify
            self.unhook = keyboard.hook(self.key)
            self.status.setText("模型已就绪 · 关闭窗口后可在系统托盘找到我")
            self.tabs.button(0).click()
        else:
            self.status.setText(message)
            self.showNormal()
        self.refresh()

    def notify(self, status, text=''):
        self.speech.emit(status, text)

    def key(self, event):
        with self.gate:
            if self.engine and not self.paused and not self.testing:
                if event.event_type == keyboard.KEY_DOWN:
                    self.engine.start_record(event)
                elif event.event_type == keyboard.KEY_UP:
                    self.engine.stop_record(event)

    def test_mic(self):
        with self.gate:
            if self.idle() and self.engine:
                self.testing = True
                self.engine._recording_key = "test"
                self.engine.recorder.start()
                self.show_speech("录音中", "")
                QTimer.singleShot(3000, self.end_test)

    def end_test(self):
        if self.engine and getattr(self, "testing", False):
            with self.gate:
                self.engine.recorder.stop()
                self.engine._recording_key = None
                self.testing = False
            self.show_speech("测试结束 · 未保存录音", "")

    def show_speech(self, message, text):
        self.status.setText(message)
        if text:
            self.last.setPlainText(text)
            if self.ini.value("history", False, type=bool):
                stamp = time.strftime("%m-%d  %H:%M")
                with self.database() as db:
                    db.execute("INSERT INTO history VALUES (?,?)", (stamp, text))
                self.entry(stamp, text)
        self.hide_timer.stop()
        if message == "录音中":
            self.started = time.monotonic()
            self.wave = "▁" * 12
        elif message != "正在识别":
            self.hide_timer.start(1700)
        if self.ini.value("overlay", True, type=bool):
            self.hud.setText(message)
            self.hud.setFixedSize(330, 62)
            self.hud.setAlignment(Qt.AlignCenter)
            area = (QApplication.screenAt(QCursor.pos()) or self.screen()).availableGeometry()
            self.hud.move(area.center().x()-165, area.bottom()-105)
            self.hud.show()

    def tick(self):
        if self.engine and self.engine.recorder.active and hasattr(self, "started"):
            frames = self.engine.recorder.frames
            peak = min(100, int(abs(frames[-1]).max()*350)) if frames else 0
            self.level.setValue(peak)
            self.wave = self.wave[1:] + "▁▂▃▄▅▆▇█"[peak*7//100]
            self.hud.setText(f"●  {self.wave}     {time.monotonic()-self.started:.1f} s")
        else:
            self.level.setValue(0)

    def pause(self):
        with self.gate:
            if not self.idle():
                return
            self.paused = not self.paused
        self.update_pause_label()
        self.refresh()

    def directory(self):
        directory = QFileDialog.getExistingDirectory(self, "选择模型目录（原文件保留）")
        if directory:
            with self.gate:
                if not self.idle():
                    return
                self.detach()
            self.root = Path(directory)
            self.ini.setValue("directory", directory)
            self.status.setText("目录已更新，原文件未移动，请重新选择模型")
            self.refresh()

    def remove(self, name):
        path = local(self.root, name)
        if not path or not self.idle():
            return
        if QMessageBox.question(self, "移除模型", f"删除 {name} 的模型文件？如正在使用，将停止输入。\n{path}", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                if not path.resolve().is_relative_to(self.root.resolve()):
                    raise ValueError("路径超出模型目录")
                with self.gate:
                    if not self.idle():
                        return
                    if name == self.active:
                        self.detach()
                        self.ini.setValue("model", "")
                        self.refresh()
                        self.status.setText("已停止输入，请选择模型")
                for file in ("model.bin", "tokenizer.json", "config.json", "vocabulary.json",
                             "vocabulary.txt", "preprocessor_config.json"):
                    (path / file).unlink(missing_ok=True)
                if not any(path.iterdir()):
                    path.rmdir()
                self.refresh()
            except Exception as exc:
                self.status.setText(str(exc))

    def save(self):
        with self.gate:
            if not self.idle():
                return
            startup = self.boxes["startup"].isChecked()
            if startup != self.ini.value("startup", False, type=bool):
                try:
                    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                                           r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
                        if startup:
                            command = f'"{sys.executable}"'
                            if not getattr(sys, "frozen", False):
                                command += f' "{BASE / "run.py"}"'
                            winreg.SetValueEx(key, "VibeTalking", 0, winreg.REG_SZ, command)
                        else:
                            try:
                                winreg.DeleteValue(key, "VibeTalking")
                            except FileNotFoundError:
                                pass
                except OSError as exc:
                    self.status.setText(str(exc))
                    return
            for name, box in self.boxes.items():
                self.ini.setValue(name, box.isChecked())
            for name, box in [("keys", self.keys), ("language", self.language), ("mic", self.mic)]:
                self.ini.setValue(name, box.currentData())
            self.ini.sync()
            self.read_options()
            active = self.active
        if active:
            self.activate(active)
        else:
            self.refresh()
            self.status.setText("设置已保存")

    def read_options(self):
        self.cfg.hotkeys = self.ini.value("keys", ",".join(self.cfg.hotkeys)).split(",")
        self.cfg.language = self.ini.value("language", self.cfg.language)
        self.cfg.punctuation = self.ini.value("punctuation", True, type=bool)

    def database(self):
        db = sqlite3.connect(BASE / "history.db")
        db.execute("CREATE TABLE IF NOT EXISTS history(stamp TEXT, content TEXT)")
        return db

    def entry(self, stamp, text):
        self.entries.insertItem(0, stamp + "    " + text)
        self.entries.item(0).setData(Qt.UserRole, text)

    def clear_history(self):
        if QMessageBox.question(self, "输入历史", "清空全部历史记录？") == QMessageBox.Yes:
            with self.database() as db:
                db.execute("DELETE FROM history")
            self.entries.clear()

    def copy(self, text):
        if text:
            QApplication.clipboard().setText(text)
            self.status.setText("已复制")

    def closeEvent(self, event):
        if self.tray.isVisible() and QSystemTrayIcon.isSystemTrayAvailable():
            event.ignore()
            self.hide()
        else:
            self.shutdown()

    def shutdown(self):
        with self.gate:
            if self.busy:
                self.cancel.set()
                self.closing = True
                self.status.setText("正在结束当前操作…")
                return
            if self.engine and self.engine._busy:
                QTimer.singleShot(200, self.shutdown)
                return
            self.detach()
        self.tray.hide()
        self.hud.hide()
        QApplication.quit()


def check():
    from .config import Config
    app = QApplication([])
    app.setStyleSheet(STYLE)
    window = Window(Config(), testing=True)
    window.ensurePolished()
    app.processEvents()


def launch(cfg):
    app = QApplication([])
    lock = QLockFile(str(BASE / "desktop.lock"))
    if not lock.tryLock(0):
        QMessageBox.information(None, "Vibe Talking", "程序已在运行，请从系统托盘打开。")
        return 0
    app.setStyleSheet(STYLE)
    app.setQuitOnLastWindowClosed(False)
    window = Window(cfg)
    if not (window.busy and window.ini.value("hidden", False, type=bool)
            and QSystemTrayIcon.isSystemTrayAvailable()):
        window.show()
    return app.exec()
