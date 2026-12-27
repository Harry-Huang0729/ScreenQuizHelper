# -*- coding: utf-8 -*-
"""设置界面、快捷键输入框与置顶结果浮窗"""
from __future__ import annotations

from PySide6.QtCore import Qt, QPoint, QRectF, QSize, Signal
from PySide6.QtGui import (
    QBrush, QColor, QCursor, QFont, QKeySequence,
    QPainter, QPainterPath, QPalette, QPen,
)
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QFrame, QGridLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QApplication, QScrollArea, QSpinBox, QTextBrowser, QVBoxLayout, QWidget,
)

from config import CORE_KEYS, EXT_KEYS, PROVIDERS, save_config, set_autorun
from hotkey import format_hotkey

MOD_ORDER = ["ctrl", "alt", "shift", "win"]


def apply_app_theme(app: QApplication):
    """固定应用为高对比度浅色调，避免 Windows 深色主题导致原生控件与界面配色冲突"""
    app.setStyle("Fusion")
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor("#F5F7FB"))
    pal.setColor(QPalette.WindowText, QColor("#1E2430"))
    pal.setColor(QPalette.Base, QColor("#FFFFFF"))
    pal.setColor(QPalette.AlternateBase, QColor("#EEF3FC"))
    pal.setColor(QPalette.Text, QColor("#1E2430"))
    pal.setColor(QPalette.Button, QColor("#EAF1FF"))
    pal.setColor(QPalette.ButtonText, QColor("#1B4FCC"))
    pal.setColor(QPalette.Highlight, QColor("#1D4ED8"))
    pal.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
    pal.setColor(QPalette.Disabled, QPalette.WindowText, QColor("#98A4B8"))
    pal.setColor(QPalette.Disabled, QPalette.Text, QColor("#98A4B8"))
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor("#98A4B8"))
    app.setPalette(pal)


class ThemedCheckBox(QCheckBox):
    """自绘复选框：深/浅色系统主题下勾号与填充色均保持高对比、清晰可见"""

    SIZE = 16

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)

    def enterEvent(self, event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = self.height()
        size = self.SIZE
        x = 1.0
        y = (h - size) / 2.0
        box = QRectF(x, y, size, size)
        checked = self.isChecked()
        enabled = self.isEnabled()
        hover = enabled and self.underMouse()

        if not enabled:
            fill = QColor("#C7D3E8") if checked else QColor("#F2F5FA")
            border = QColor("#B3C0D6")
            tick = QColor("#FFFFFF")
            text_color = self.palette().color(QPalette.Disabled, QPalette.WindowText)
        elif checked:
            # 深蓝填充 + 纯白粗勾：在浅色和深色 Windows 主题下都醒目
            fill = QColor("#1A43C2") if hover else QColor("#1D4ED8")
            border = QColor("#163BA8")
            tick = QColor("#FFFFFF")
            text_color = self.palette().color(QPalette.WindowText)
        else:
            fill = QColor("#EAF2FF") if hover else QColor("#FFFFFF")
            border = QColor("#4F8DFF") if hover else QColor("#7D8CA6")
            tick = QColor(0, 0, 0, 0)
            text_color = self.palette().color(QPalette.WindowText)

        if self.hasFocus():
            p.setPen(QPen(QColor("#6DA0FF"), 2))
            p.drawRoundedRect(box.adjusted(-2, -2, 2, 2), 5, 5)

        p.setPen(QPen(border, 1.5))
        p.setBrush(QBrush(fill))
        p.drawRoundedRect(box, 4, 4)

        if checked:
            path = QPainterPath()
            path.moveTo(x + 3.0, y + 8.4)
            path.lineTo(x + 6.5, y + 11.9)
            path.lineTo(x + 13.0, y + 4.3)
            p.setPen(QPen(tick, 2.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)

        text_x = x + size + 7
        p.setPen(QPen(text_color))
        p.setFont(self.font())
        p.drawText(QRectF(text_x, 0, max(0.0, self.width() - text_x), h),
                   Qt.AlignVCenter | Qt.AlignLeft, self.text())


class HotKeyEdit(QLineEdit):
    changed = Signal(dict)

    def __init__(self, hotkey: dict, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setPlaceholderText("请按下快捷键组合，如 Ctrl + Alt + Q")
        self.setFocusPolicy(Qt.StrongFocus)
        self._mods = []
        self._key = ""
        self.set_hotkey(hotkey)

    def set_hotkey(self, hotkey: dict):
        self._mods = [m.lower() for m in hotkey.get("mods", [])]
        self._key = hotkey.get("key", "")
        self.setText(format_hotkey(self._mods, self._key) if self._key else "")

    def get_hotkey(self) -> dict:
        return {"mods": list(self._mods), "key": self._key}

    def keyPressEvent(self, e):
        k = e.key()
        mapping = {
            Qt.Key_Control: "ctrl", Qt.Key_Alt: "alt", Qt.Key_Shift: "shift",
            Qt.Key_Meta: "win",
        }
        if k in mapping:
            self._mods = [mapping[k]]
            self.setText(" + ".join(
                [{"ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "win": "Win"}[m] for m in self._mods]
            ) + " + ...")
            return
        if k == Qt.Key_Escape:
            return
        mods = []
        if e.modifiers() & Qt.ControlModifier:
            mods.append("ctrl")
        if e.modifiers() & Qt.AltModifier:
            mods.append("alt")
        if e.modifiers() & Qt.ShiftModifier:
            mods.append("shift")
        if e.modifiers() & Qt.MetaModifier:
            mods.append("win")
        key = self._key_name(k, e.text())
        if not key:
            return
        self._mods = mods
        self._key = key
        self.setText(format_hotkey(mods, key))
        self.changed.emit(self.get_hotkey())

    @staticmethod
    def _key_name(key: int, text: str) -> str:
        if Qt.Key_A <= key <= Qt.Key_Z:
            return chr(key)
        if Qt.Key_0 <= key <= Qt.Key_9:
            return chr(key)
        if Qt.Key_F1 <= key <= Qt.Key_F12:
            return f"F{key - Qt.Key_F1 + 1}"
        special = {
            Qt.Key_Space: "Space", Qt.Key_Insert: "Insert", Qt.Key_Delete: "Delete",
            Qt.Key_Home: "Home", Qt.Key_End: "End", Qt.Key_PageUp: "PageUp",
            Qt.Key_PageDown: "PageDown", Qt.Key_Left: "Left", Qt.Key_Right: "Right",
            Qt.Key_Up: "Up", Qt.Key_Down: "Down", Qt.Key_Tab: "Tab",
        }
        if key in special:
            return special[key]
        if text and text.strip() and len(text.strip()) == 1:
            return text.strip()
        seq = QKeySequence(key).toString()
        return seq if seq and len(seq) <= 10 else ""


STYLE = """
QDialog, QWidget#root { background: #F5F7FB; color: #1E2430; }
QGroupBox { background: white; border: 1px solid #E2E8F2; border-radius: 10px;
            margin-top: 14px; padding: 14px 12px 12px 12px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; color: #2C5BD8; }
QLabel { color: #1E2430; }
QLineEdit, QComboBox, QSpinBox { background: white; border: 1px solid #CFD8E8;
            border-radius: 6px; padding: 6px 8px; min-height: 24px; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border: 1px solid #4F8DFF; }
QPushButton { background: #EAF1FF; color: #1B4FCC; border: 1px solid #C7DAFF;
              border-radius: 6px; padding: 6px 12px; font-weight: 600; }
QPushButton:hover { background: #DCE8FF; }
QPushButton#primary { background: #2C5BD8; color: white; border: 1px solid #2C5BD8; }
QPushButton#primary:hover { background: #224BC0; }
QCheckBox { spacing: 6px; }
QTextBrowser { background: transparent; border: none; }
"""


class SettingsDialog(QDialog):
    def __init__(self, cfg: dict, on_apply_hotkey, on_login_browser, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.on_apply_hotkey = on_apply_hotkey
        self.on_login_browser = on_login_browser
        self.setWindowTitle("截图搜题助手 · 设置")
        self.setMinimumWidth(520)
        self.setStyleSheet(STYLE)
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 10, 12, 10)
        outer.setSpacing(6)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background: transparent;")
        content = QWidget()
        content.setObjectName("root")
        root = QVBoxLayout(content)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(6)

        # 快捷键
        gb_hot = QGroupBox("全局截图快捷键")
        lay = QVBoxLayout(gb_hot)
        row = QHBoxLayout()
        self.hotkey_edit = HotKeyEdit(self.cfg["hotkey"])
        row.addWidget(self.hotkey_edit, 1)
        btn_test = QPushButton("检测并应用")
        btn_test.clicked.connect(self._apply_hotkey_clicked)
        row.addWidget(btn_test)
        lay.addLayout(row)
        tip = QLabel("点击输入框后按下想要的组合键；若被其他程序占用或属于系统保留组合，会弹窗提示。")
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#667085; font-size:11px;")
        lay.addWidget(tip)
        root.addWidget(gb_hot)

        # AI 来源 / 交叉核对模式
        gb_ai = QGroupBox("搜题模式（可单选 / 多选）")
        v = QVBoxLayout(gb_ai)
        self.cb_doubao = ThemedCheckBox("豆包对话版  (doubao.com/chat)")
        self.cb_deepseek = ThemedCheckBox("DeepSeek 对话版  (chat.deepseek.com)")
        self.cb_cross = ThemedCheckBox("交叉核对（需选 ≥2 个来源；一致只显一个答案，不一致按答案归类标来源）")
        self.cb_doubao.setChecked("doubao" in self.cfg["providers"])
        self.cb_deepseek.setChecked("deepseek" in self.cfg["providers"])
        self.cb_cross.setChecked(bool(self.cfg.get("cross_check")))
        v.addWidget(self.cb_doubao)
        v.addWidget(self.cb_deepseek)
        v.addWidget(self.cb_cross)

        # 扩展来源（折叠面板）
        self.cb_expand_ext = ThemedCheckBox("▸ 扩展：联网搜索 / 国内主流免费 AI（点开选择）")
        self.cb_expand_ext.setStyleSheet("color:#2C5BD8; font-weight:700;")
        v.addWidget(self.cb_expand_ext)
        self.ext_panel = QWidget()
        eg = QGridLayout(self.ext_panel)
        eg.setContentsMargins(18, 4, 0, 4)
        eg.setSpacing(4)
        self.cb_ext = {}
        enabled = set(self.cfg.get("providers", []))
        for idx, key in enumerate(EXT_KEYS):
            c = ThemedCheckBox(PROVIDERS[key]["name"])
            c.setChecked(key in enabled)
            eg.addWidget(c, idx // 2, idx % 2)
            self.cb_ext[key] = c
        tip_ext = QLabel("扩展站点复用同一个专用浏览器登录态；联网搜索会开启 DeepSeek 联网搜索，优先查找网上现成题与答案解析，未找到时再用 DeepSeek AI 作答。")
        tip_ext.setWordWrap(True)
        tip_ext.setStyleSheet("color:#667085; font-size:11px;")
        eg.addWidget(tip_ext, (len(EXT_KEYS) + 1) // 2, 0, 1, 2)
        self.ext_panel.setVisible(False)
        v.addWidget(self.ext_panel)
        self.cb_expand_ext.toggled.connect(self._on_expand_ext)
        for c in [self.cb_doubao, self.cb_deepseek, *self.cb_ext.values()]:
            c.toggled.connect(self._refresh_cross)
        self._refresh_cross()
        root.addWidget(gb_ai)

        # 显示字段
        gb_field = QGroupBox("浮窗显示内容（可单选 / 多选）")
        h = QHBoxLayout(gb_field)
        self.cb_answer = ThemedCheckBox("答案")
        self.cb_options = ThemedCheckBox("选项内容（核对识图）")
        self.cb_analysis = ThemedCheckBox("解析")
        f = self.cfg.get("fields", {})
        self.cb_answer.setChecked(bool(f.get("answer", True)))
        self.cb_options.setChecked(bool(f.get("options", True)))
        self.cb_analysis.setChecked(bool(f.get("analysis", True)))
        h.addWidget(self.cb_answer)
        h.addWidget(self.cb_options)
        h.addWidget(self.cb_analysis)
        root.addWidget(gb_field)

        # 浏览器
        gb_browser = QGroupBox("浏览器与登录")
        form = QFormLayout(gb_browser)
        self.cb_browser = QComboBox()
        self.cb_browser.addItems(["自动检测（推荐）", "Google Chrome", "Microsoft Edge", "连接已打开的浏览器（CDP）"])
        mode = self.cfg.get("browser", "auto")
        self.cb_browser.setCurrentIndex({"auto": 0, "chrome": 1, "edge": 2, "cdp": 3}.get(mode, 0))
        form.addRow("运行方式", self.cb_browser)
        self.ed_cdp = QLineEdit(self.cfg.get("cdp_url", "http://127.0.0.1:9222"))
        self.cdp_row = QWidget()
        cr = QHBoxLayout(self.cdp_row)
        cr.setContentsMargins(0, 0, 0, 0)
        cr.addWidget(QLabel("CDP 地址"))
        cr.addWidget(self.ed_cdp, 1)
        form.addRow("", self.cdp_row)
        self.chk_show_cdp = ThemedCheckBox("显示 CDP 地址（高级，默认隐藏）")
        self.chk_show_cdp.setChecked(bool(self.cfg.get("show_cdp")) or mode == "cdp")
        self.chk_show_cdp.toggled.connect(self.cdp_row.setVisible)
        self.cdp_row.setVisible(self.chk_show_cdp.isChecked())
        self.cb_browser.currentIndexChanged.connect(self._on_browser_mode_changed)
        form.addRow("", self.chk_show_cdp)
        self.cb_show = ThemedCheckBox("显示浏览器窗口（首次登录 / 排查问题时勾选）")
        self.cb_show.setChecked(bool(self.cfg.get("show_browser")))
        form.addRow("", self.cb_show)
        btn_login = QPushButton("打开登录窗口（首次使用先登录所选网站）")
        btn_login.clicked.connect(self._login_clicked)
        form.addRow("", btn_login)
        root.addWidget(gb_browser)

        # 其他
        gb_other = QGroupBox("其他")
        ov = QVBoxLayout(gb_other)
        o = QHBoxLayout()
        o.addWidget(QLabel("单个来源等待上限（秒）"))
        self.sp_timeout = QSpinBox()
        self.sp_timeout.setRange(5, 300)
        self.sp_timeout.setValue(int(self.cfg.get("timeout", 20)))
        o.addWidget(self.sp_timeout)
        o.addSpacing(12)
        o.addWidget(QLabel("本地保存题数"))
        self.sp_history = QSpinBox()
        self.sp_history.setRange(1, 100)
        self.sp_history.setValue(max(1, min(100, int(self.cfg.get("history_limit", 1) or 1))))
        o.addWidget(self.sp_history)
        o.addStretch()
        self.cb_autorun = ThemedCheckBox("开机自动后台运行")
        self.cb_autorun.setChecked(bool(self.cfg.get("autorun")))
        o.addWidget(self.cb_autorun)
        ov.addLayout(o)
        o2 = QHBoxLayout()
        o2.addWidget(QLabel("联网搜索时间上限（秒）"))
        self.sp_web_timeout = QSpinBox()
        self.sp_web_timeout.setRange(5, 300)
        self.sp_web_timeout.setValue(int(self.cfg.get("web_timeout", 30)))
        o2.addWidget(self.sp_web_timeout)
        o2.addStretch()
        ov.addLayout(o2)
        root.addWidget(gb_other)
        tip_hist = QLabel("等待上限指每个来源各自的最长等待时间（不含首次登录）；联网搜索独立计时（含找现成题与 AI 兜底）；本地记录退出自动清空，重新打开题号从 1 开始。")
        tip_hist.setStyleSheet("color:#667085; font-size:11px;")
        root.addWidget(tip_hist)

        row_btn = QHBoxLayout()
        row_btn.addStretch()
        b_cancel = QPushButton("关闭（保存到托盘）")
        b_cancel.clicked.connect(self._save_and_close)
        b_save = QPushButton("保存设置")
        b_save.setObjectName("primary")
        b_save.clicked.connect(self._save_and_close)
        row_btn.addWidget(b_cancel)
        row_btn.addWidget(b_save)
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)
        outer.addLayout(row_btn)
        scr = QApplication.primaryScreen().availableGeometry()
        self.resize(560, min(820, max(520, scr.height() - 40)))

    def _on_expand_ext(self, checked: bool):
        self.ext_panel.setVisible(checked)
        self.cb_expand_ext.setText(("▾" if checked else "▸")
                                   + " 扩展：联网搜索 / 国内主流免费 AI（点开选择）")

    def _refresh_cross(self, *_args):
        """只有在勾选至少 2 个搜题来源时才允许交叉核对"""
        count = sum(1 for c in [self.cb_doubao, self.cb_deepseek, *self.cb_ext.values()]
                    if c.isChecked())
        enabled = count >= 2
        self.cb_cross.setEnabled(enabled)
        if not enabled:
            self.cb_cross.setChecked(False)

    def _on_browser_mode_changed(self, idx: int):
        if idx == 3:   # CDP 模式必须显示地址
            self.chk_show_cdp.setChecked(True)

    def _apply_hotkey_clicked(self):
        hk = self.hotkey_edit.get_hotkey()
        if not hk["key"]:
            QMessageBox.warning(self, "快捷键无效", "请先按下快捷键组合（例如 Ctrl + Alt + Q）。")
            return
        ok, msg = self.on_apply_hotkey(hk)
        if ok:
            QMessageBox.information(self, "快捷键可用", f"{msg}，已生效。")
        else:
            QMessageBox.warning(self, "快捷键冲突或无效", msg)

    def _login_clicked(self):
        self.on_login_browser()

    def collect(self) -> dict:
        cfg = dict(self.cfg)
        cfg["hotkey"] = self.hotkey_edit.get_hotkey()
        providers = []
        if self.cb_doubao.isChecked():
            providers.append("doubao")
        if self.cb_deepseek.isChecked():
            providers.append("deepseek")
        for key in EXT_KEYS:
            if self.cb_ext[key].isChecked():
                providers.append(key)
        cfg["providers"] = providers
        cfg["cross_check"] = self.cb_cross.isChecked() and len(providers) >= 2
        cfg["fields"] = {
            "answer": self.cb_answer.isChecked(),
            "options": self.cb_options.isChecked(),
            "analysis": self.cb_analysis.isChecked(),
        }
        cfg["browser"] = ["auto", "chrome", "edge", "cdp"][self.cb_browser.currentIndex()]
        cfg["cdp_url"] = self.ed_cdp.text().strip()
        cfg["show_browser"] = self.cb_show.isChecked()
        cfg["show_cdp"] = self.chk_show_cdp.isChecked()
        cfg["timeout"] = self.sp_timeout.value()
        cfg["web_timeout"] = self.sp_web_timeout.value()
        cfg["history_limit"] = self.sp_history.value()
        cfg["autorun"] = self.cb_autorun.isChecked()
        return cfg

    def _save_and_close(self):
        if not (any(c.isChecked() for c in self.cb_ext.values())
                or self.cb_doubao.isChecked() or self.cb_deepseek.isChecked()):
            QMessageBox.warning(self, "请选择模式", "至少勾选一个搜题来源（勾选 2 个及以上可启用交叉核对）。")
            return
        if not (self.cb_answer.isChecked() or self.cb_options.isChecked() or self.cb_analysis.isChecked()):
            QMessageBox.warning(self, "请选择显示内容", "至少勾选一项浮窗显示内容。")
            return
        cfg = self.collect()
        if not cfg["hotkey"]["key"]:
            QMessageBox.warning(self, "快捷键无效", "请设置全局截图快捷键。")
            return
        ok, msg = self.on_apply_hotkey(cfg["hotkey"], silent=True)
        if not ok:
            QMessageBox.warning(self, "快捷键冲突", msg)
            return
        set_autorun(cfg["autorun"])
        save_config(cfg)
        self.accept()


class ResultFloatingWindow(QWidget):
    """始终置顶、不抢焦点的结果浮窗"""
    cancel_requested = Signal()
    prev_requested = Signal()
    next_requested = Signal()
    cards_requested = Signal()
    temp_fields_changed = Signal(dict)

    def __init__(self, geometry: dict, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                            Qt.Tool | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setObjectName("root")
        self.setStyleSheet(STYLE + """
            QWidget#root { border: 1px solid #C7D6F2; border-radius: 12px; }
            QFrame#titlebar { background: #2C5BD8; border-top-left-radius: 11px;
                              border-top-right-radius: 11px; }
            QLabel#title { color: white; font-weight: 700; font-size: 13px; }
            QPushButton#tb { background: transparent; border: none; color: white;
                             padding: 2px 8px; font-size: 15px; }
            QPushButton#tb:hover { background: rgba(255,255,255,0.18); }
            QPushButton#stop { background:#FEF3F2; color:#B42318; border:1px solid #FECDCA;
                               border-radius:5px; padding:2px 8px; font-size:11px; font-weight:700; }
            QFrame#toolbar { background:#EDF3FF; border-bottom:1px solid #D7E3FA; }
            QPushButton#nav { background:white; color:#1B4FCC; border:1px solid #C7DAFF;
                              border-radius:5px; padding:2px 7px; font-size:11px; font-weight:600; }
            QPushButton#nav:disabled { color:#A9B8D4; border-color:#E2E8F2; }
            QCheckBox#field { font-size:11px; color:#1E2430; }
            QLabel#navlabel { color:#667085; font-size:11px; }
            .check { border-radius: 7px; padding: 8px 10px; margin-bottom: 10px; font-weight: 600; }
            .check.ok { background: #E7F8EE; color: #137333; border: 1px solid #B7E4C7; }
            .check.warn { background: #FFF3E0; color: #B45309; border: 1px solid #FCD9A8; }
            .source { background: #E8F0FE; color: #1B4FCC; border-radius: 6px;
                      padding: 5px 10px; font-weight: 700; margin-top: 8px; margin-bottom: 6px; }
            .label { color: #667085; font-size: 11px; font-weight: 700; margin-top: 6px; }
            .answer { background: #FFF8E6; border: 1px solid #FDE3A8; border-radius: 8px;
                      padding: 8px 10px; font-size: 20px; font-weight: 800; color: #B54708; }
            .block { background: white; border: 1px solid #E2E8F2; border-radius: 8px;
                     padding: 8px 10px; font-size: 12px; line-height: 1.55; }
            .muted { color: #667085; }
        """)
        w = max(480, int(geometry.get("width", 520)))
        h = max(380, int(geometry.get("height", 540)))
        self._expanded_height = h
        x, y = int(geometry.get("x", -1)), int(geometry.get("y", -1))
        if x < 0 or y < 0:
            x = 40
            y = 80
        self.setMinimumSize(480, 280)
        self.setGeometry(x, y, w, h)
        self._collapsed = False
        self._drag = None
        self._signals_blocked = False
        self._build()
        self.hide()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        bar = QFrame()
        bar.setObjectName("titlebar")
        bar.setFixedHeight(34)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(10, 0, 6, 0)
        self.title_label = QLabel("截图搜题结果")
        self.title_label.setObjectName("title")
        bl.addWidget(self.title_label)
        bl.addStretch()
        self.btn_cancel = QPushButton("终止")
        self.btn_cancel.setObjectName("stop")
        self.btn_cancel.clicked.connect(self.cancel_requested.emit)
        self.btn_cancel.hide()
        bl.addWidget(self.btn_cancel)
        b_copy = QPushButton("复制")
        b_copy.setObjectName("tb")
        b_copy.clicked.connect(self.copy_text)
        bl.addWidget(b_copy)
        self.btn_collapse = QPushButton("收起")
        self.btn_collapse.setObjectName("tb")
        self.btn_collapse.clicked.connect(self.toggle_collapse)
        bl.addWidget(self.btn_collapse)
        b_close = QPushButton("×")
        b_close.setObjectName("tb")
        b_close.clicked.connect(self.hide)
        bl.addWidget(b_close)
        lay.addWidget(bar)

        # 收起时整块隐藏（工具条 + 内容），避免工具条被标题栏裁切
        self.content = QWidget()
        cl = QVBoxLayout(self.content)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)

        # 工具条：答题卡 + 历史切换 + 本题临时显示字段
        self.toolbar = QFrame()
        self.toolbar.setObjectName("toolbar")
        self.toolbar.setFixedHeight(32)
        tl = QHBoxLayout(self.toolbar)
        tl.setContentsMargins(6, 2, 6, 2)
        tl.setSpacing(3)
        self.btn_cards = QPushButton("题卡")
        self.btn_cards.setObjectName("nav")
        self.btn_cards.setToolTip("打开答题卡，点选题号查看记录")
        self.btn_cards.clicked.connect(self.cards_requested.emit)
        tl.addWidget(self.btn_cards)
        self.btn_prev = QPushButton("◀ 上题")
        self.btn_prev.setObjectName("nav")
        self.btn_prev.clicked.connect(self.prev_requested.emit)
        self.lbl_nav = QLabel("0/0")
        self.lbl_nav.setObjectName("navlabel")
        self.btn_next = QPushButton("下题 ▶")
        self.btn_next.setObjectName("nav")
        self.btn_next.clicked.connect(self.next_requested.emit)
        tl.addWidget(self.btn_prev)
        tl.addWidget(self.lbl_nav)
        tl.addWidget(self.btn_next)
        tl.addStretch()
        self.chk_fields = {}
        for key, label in (("answer", "答案"), ("options", "选项"), ("analysis", "解析")):
            c = ThemedCheckBox(label)
            c.setObjectName("field")
            c.toggled.connect(self._on_field_toggled)
            tl.addWidget(c)
            self.chk_fields[key] = c
        cl.addWidget(self.toolbar)

        self.body = QWidget()
        bl2 = QVBoxLayout(self.body)
        bl2.setContentsMargins(0, 0, 0, 0)
        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(False)
        self.browser.setFont(QFont("Microsoft YaHei UI", 10))
        self.browser.document().setDefaultStyleSheet(
            "body { font-family: 'Microsoft YaHei UI'; font-size: 12px; color: #1E2430; }"
        )
        bl2.addWidget(self.browser)
        cl.addWidget(self.body, 1)
        lay.addWidget(self.content, 1)

    def _ensure_expanded(self):
        """展示结果前恢复展开高度，并限制在当前屏幕可用区域内"""
        from PySide6.QtWidgets import QApplication
        screen = QApplication.primaryScreen()
        avail = screen.availableGeometry() if hasattr(screen, "availableGeometry") else screen.geometry()
        h = min(max(self._expanded_height, 380), max(280, avail.height() - 60))
        w = min(max(self.width(), 480), max(480, avail.width() - 40))
        self._collapsed = False
        self.content.setVisible(True)
        self.toolbar.setVisible(True)
        self.btn_collapse.setText("收起")
        self.setMinimumHeight(280)
        self.resize(w, h)
        g = self.geometry()
        x = min(max(g.x(), avail.x()), max(avail.x(), avail.right() - w))
        y = min(max(g.y(), avail.y()), max(avail.y(), avail.bottom() - h))
        self.move(x, y)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.position().y() <= 34:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        self._drag = None

    def toggle_collapse(self):
        if not self._collapsed:
            self._expanded_height = max(self.height(), 380)
            self._collapsed = True
            self.content.setVisible(False)
            self.btn_collapse.setText("展开")
            self.setMinimumHeight(0)
            self.resize(self.width(), 36)
        else:
            self._ensure_expanded()

    def _on_field_toggled(self, *_args):
        if not self._signals_blocked:
            self.temp_fields_changed.emit(
                {k: c.isChecked() for k, c in self.chk_fields.items()}
            )

    def set_field_checks(self, fields: dict):
        """同步工具条复选框，不触发信号"""
        self._signals_blocked = True
        for k, c in self.chk_fields.items():
            c.setChecked(bool(fields.get(k, True)))
        self._signals_blocked = False

    def set_running(self, running: bool):
        self.btn_cancel.setVisible(running)
        if not running and not self._collapsed:
            self.toolbar.setVisible(True)

    def set_nav(self, pos: int, total: int, time_label: str = "", qno: int | None = None):
        """pos=1 为最新一条，pos 越大越早；qno 为本次运行内题号"""
        prefix = f"第{qno}题 · " if qno else ""
        self.lbl_nav.setText(prefix + f"{pos}/{total}" + (f" · {time_label}" if time_label else ""))
        self.btn_prev.setEnabled(pos < total)
        self.btn_next.setEnabled(pos > 1)
        if not self._collapsed:
            self.toolbar.setVisible(True)

    def show_status(self, text: str):
        self._ensure_expanded()
        self.set_running(True)
        self.toolbar.setVisible(False)
        self.title_label.setText("截图搜题 · 进行中")
        from parser import STYLES
        self.browser.setHtml(
            f'<div style="{STYLES["source"]}">正在处理</div>'
            f'<div style="{STYLES["block"]}">{text.replace(chr(10), "<br>")}</div>'
        )
        self.show()
        self.raise_()

    def show_html(self, html: str, title: str = "截图搜题结果"):
        self._ensure_expanded()
        self.set_running(False)
        self.title_label.setText(title)
        self.browser.setHtml(html)
        self.show()
        self.raise_()

    def copy_text(self):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.browser.toPlainText())

    def geometry_dict(self) -> dict:
        g = self.geometry()
        return {"x": g.x(), "y": g.y(), "width": g.width(),
                "height": self._expanded_height if self._collapsed else g.height()}


class AnswerCardDialog(QDialog):
    """答题卡：以网格卡片形式点选题号，查看本地保存的搜题记录"""

    def __init__(self, cards: list[dict], current_qno: int | None = None, parent=None):
        super().__init__(parent)
        self.selected: int | None = None
        self.setWindowTitle(f"答题卡 · 已保存 {len(cards)} 题")
        self.setStyleSheet(STYLE + """
            QPushButton#card { background:#FFFFFF; color:#1E2430; border:1px solid #CFD8E8;
                               border-radius:9px; padding:9px 4px; min-width:82px; min-height:58px;
                               font-size:12px; font-weight:600; }
            QPushButton#card:hover { background:#EAF1FF; border-color:#8FB2FF; }
            QPushButton#card[current="true"] { background:#2C5BD8; color:white; border-color:#2C5BD8; }
            QPushButton#card[current="true"]:hover { background:#224BC0; }
        """)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)
        tip = QLabel("点选任意题号查看该次结果；退出应用后本地记录会自动清空。")
        tip.setStyleSheet("color:#667085; font-size:11px;")
        root.addWidget(tip)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        panel = QWidget()
        grid = QGridLayout(panel)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(8)
        cols = 5
        for i, card in enumerate(cards):
            b = QPushButton()
            b.setObjectName("card")
            if current_qno is not None and card.get("qno") == current_qno:
                b.setProperty("current", "true")
            ans = (card.get("answer") or "").strip()
            ans_short = ans[:14] + ("…" if len(ans) > 14 else "")
            b.setText(f"第 {card.get('qno', i + 1)} 题\n{card.get('time', '')}"
                      + (f"\n答案 {ans_short}" if ans_short else ""))
            b.setToolTip(card.get("time", ""))
            b.clicked.connect(lambda _c=False, idx=card.get("index", i): self._pick(idx))
            grid.addWidget(b, i // cols, i % cols)
        grid.setRowStretch((len(cards) + cols - 1) // cols, 1)
        grid.setColumnStretch(cols, 1)
        scroll.setWidget(panel)
        root.addWidget(scroll, 1)

        row = QHBoxLayout()
        row.addStretch()
        b_close = QPushButton("关闭")
        b_close.clicked.connect(self.reject)
        row.addWidget(b_close)
        root.addLayout(row)
        used_cols = min(cols, max(1, len(cards)))
        rows = max(1, (len(cards) + cols - 1) // cols)
        self.resize(min(620, max(340, used_cols * 100 + 52)),
                    min(520, max(160, rows * 76 + 130)))

    def _pick(self, index: int):
        self.selected = index
        self.accept()
