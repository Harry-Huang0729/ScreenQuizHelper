# -*- coding: utf-8 -*-
"""截图搜题助手 —— 全局快捷键截图 → 豆包 / DeepSeek 对话版搜题 → 置顶浮窗"""
from __future__ import annotations

import ctypes
import subprocess
import sys
import traceback

from PIL import Image, ImageDraw
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QApplication, QMenu, QMessageBox, QSystemTrayIcon, QWidget,
)

from ai_worker import AIWorker, find_browser
from capture import CaptureOverlay
from config import (
    APP_NAME, APP_TITLE, CORE_KEYS, EXT_KEYS, PROVIDERS, app_data_dir,
    load_config, save_config, set_autorun, temp_dir,
)
from history import add_record, clear_history, load_history, make_record, truncate_history
from hotkey import GlobalHotKey, MSG, WM_HOTKEY, format_hotkey
from parser import STYLES, cross_check, parse_response, render_floating
from ui import AnswerCardDialog, ResultFloatingWindow, SettingsDialog, apply_app_theme


def make_icon() -> QIcon:
    path = temp_dir() / "icon.png"
    if not path.exists():
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((2, 2, 62, 62), radius=16, fill=(44, 91, 216, 255))
        d.rounded_rectangle((12, 20, 52, 48), radius=6, outline=(255, 255, 255, 255), width=3)
        d.rounded_rectangle((23, 14, 39, 22), radius=3, fill=(255, 255, 255, 255))
        d.ellipse((26, 27, 40, 41), outline=(255, 255, 255, 255), width=3)
        d.ellipse((30, 31, 36, 37), fill=(255, 255, 255, 255))
        img.save(path)
    return QIcon(str(path))


class App(QWidget):
    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        self.busy = False
        self.worker: AIWorker | None = None
        self.settings = None
        self.pending: dict[str, dict] = {}
        self.failed: dict[str, str] = {}
        self.current_image = ""

        clear_history()               # 每次启动清空上次残留，题号从 1 开始
        self.session_qno = 0          # 本次运行内的题号计数
        self.history = load_history()
        self.view_index = -1          # 浮窗当前展示的历史记录索引（0 = 最新）
        self.view_record = None
        self.view_fields = None       # 本题临时显示字段，None 表示用记录默认
        self._float_visible_before_capture = False

        self.setWindowTitle(APP_TITLE)
        self.hide()  # 仅作为全局热键消息宿主，常驻后台

        self.icon = make_icon()
        self.overlay = CaptureOverlay()
        self.overlay.captured.connect(self.on_captured)
        self.overlay.cancelled.connect(self._on_capture_cancelled)

        self.float_win = ResultFloatingWindow(self.cfg.get("float_geometry", {}))
        self.float_win.cancel_requested.connect(self.cancel_task)
        self.float_win.prev_requested.connect(lambda: self._navigate_history(-1))
        self.float_win.next_requested.connect(lambda: self._navigate_history(1))
        self.float_win.temp_fields_changed.connect(self._on_temp_fields)
        self.float_win.cards_requested.connect(self.show_answer_cards)

        self.hotkey = GlobalHotKey(int(self.winId()))
        ok, msg = self.hotkey.register(self.cfg["hotkey"]["mods"], self.cfg["hotkey"]["key"])
        if not ok:
            fallback = {"mods": ["ctrl", "alt"], "key": "S"}
            ok2, _ = self.hotkey.register(fallback["mods"], fallback["key"])
            if ok2:
                self.cfg["hotkey"] = fallback
                save_config(self.cfg)
                QTimer.singleShot(500, lambda: self.tray.showMessage(
                    APP_TITLE, f"原快捷键冲突（{msg}），已临时改为 Ctrl + Alt + S",
                    QSystemTrayIcon.Warning, 6000))
            else:
                QTimer.singleShot(500, lambda: self.tray.showMessage(
                    APP_TITLE, "默认快捷键均被占用，请双击托盘图标在设置中另选组合",
                    QSystemTrayIcon.Warning, 8000))

        self._build_tray()
        self.tray.show()
        save_config(self.cfg)

    def _build_tray(self):
        self.tray = QSystemTrayIcon(self.icon, self)
        self.tray.setToolTip(f"{APP_TITLE}（{format_hotkey(self.cfg['hotkey']['mods'], self.cfg['hotkey']['key'])} 截图搜题）")
        self.tray.activated.connect(self._on_tray_activated)
        menu = QMenu()
        act_cap = menu.addAction("立即截图搜题")
        act_cap.triggered.connect(self.start_capture)
        act_cards = menu.addAction("答题卡（查看记录）…")
        act_cards.triggered.connect(self.show_answer_cards)
        act_prev = menu.addAction("查看上一题结果")
        act_prev.triggered.connect(lambda: self._navigate_history(-1) if self.view_index != 0 else self._show_latest())
        act_set = menu.addAction("设置…")
        act_set.triggered.connect(self.show_settings)
        act_float = menu.addAction("显示 / 隐藏结果浮窗")
        act_float.triggered.connect(self.toggle_float)
        self.act_autorun = menu.addAction("开机自动后台运行")
        self.act_autorun.setCheckable(True)
        self.act_autorun.setChecked(bool(self.cfg.get("autorun")))
        self.act_autorun.triggered.connect(self._toggle_autorun)
        menu.addSeparator()
        act_quit = menu.addAction("退出")
        act_quit.triggered.connect(self.quit_app)
        self.tray.setContextMenu(menu)

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            self.show_settings()

    def _toggle_autorun(self, checked):
        self.cfg["autorun"] = checked
        set_autorun(checked)
        save_config(self.cfg)

    def toggle_float(self):
        if self.float_win.isVisible():
            self.float_win.hide()
            return
        if self.view_record is None and not self.busy:
            self._show_latest()
        else:
            self.float_win.show()
            self.float_win.raise_()

    def nativeEvent(self, eventType, message):
        try:
            msg_struct = ctypes.cast(int(message), ctypes.POINTER(MSG)).contents
            if self.hotkey.handle_message(msg_struct.message, msg_struct.wParam):
                QTimer.singleShot(0, self.start_capture)
                return True, 0
        except Exception:
            pass
        return super().nativeEvent(eventType, message)

    def apply_hotkey(self, hk: dict, silent: bool = False) -> tuple[bool, str]:
        old = dict(self.cfg["hotkey"])
        ok, msg = self.hotkey.register(hk["mods"], hk["key"])
        if not ok:
            self.hotkey.register(old["mods"], old["key"])
            return False, msg
        self.cfg["hotkey"] = hk
        save_config(self.cfg)
        self.tray.setToolTip(f"{APP_TITLE}（{format_hotkey(hk['mods'], hk['key'])} 截图搜题）")
        return True, "快捷键注册成功"

    def show_settings(self):
        if self.settings and self.settings.isVisible():
            self.settings.raise_()
            self.settings.activateWindow()
            return
        self.settings = SettingsDialog(
            self.cfg,
            on_apply_hotkey=self.apply_hotkey,
            on_login_browser=self.open_login_browser,
        )
        self.settings.accepted.connect(self._on_settings_saved)
        self.settings.show()

    def _on_settings_saved(self):
        self.cfg = load_config()
        self.history = truncate_history(self.cfg.get("history_limit", 1))
        if self.view_index >= len(self.history.get("items", [])):
            self.view_index = -1
            self.view_record = None
        self.tray.showMessage(APP_TITLE, "设置已保存", QSystemTrayIcon.Information, 2000)

    def open_login_browser(self):
        """用专用配置目录打开浏览器，让用户一次性登录豆包与 DeepSeek"""
        try:
            exe, _ = find_browser("auto")
            if not exe:
                QMessageBox.warning(self.settings, "未找到浏览器", "请先安装 Chrome 或 Edge。")
                return
            selected = set(self.cfg.get("providers", []))
            keys = list(CORE_KEYS) + [k for k in EXT_KEYS if k in selected]
            if "web_search" in selected:
                keys.append("deepseek")
            urls = list(dict.fromkeys(PROVIDERS[k]["url"] for k in keys
                                      if PROVIDERS[k].get("kind") == "web"))
            subprocess.Popen([exe, f"--user-data-dir={app_data_dir() / 'browser_profile'}",
                              "--no-first-run", *urls])
            QMessageBox.information(
                self.settings, "登录提示",
                "已打开独立浏览器窗口（不影响你平时用的浏览器）。\n"
                "请在窗口中分别登录所选网站，登录成功后直接关闭该窗口即可；\n"
                "之后搜题会自动复用这里的登录状态。",
            )
        except Exception as e:
            QMessageBox.warning(self.settings, "打开失败", str(e))

    def active_providers(self) -> list[str]:
        """只使用已勾选的来源；交叉核对需至少勾选 2 个来源才生效"""
        return list(self.cfg.get("providers", []))

    def start_capture(self):
        if self.busy:
            self.tray.showMessage(APP_TITLE, "上一题还在识别中，可点浮窗「终止」",
                                  QSystemTrayIcon.Information, 2000)
            return
        if not self.active_providers():
            self.tray.showMessage(APP_TITLE, "请先在设置中至少勾选一个搜题来源",
                                  QSystemTrayIcon.Warning, 3000)
            self.show_settings()
            return
        # 框选期间隐藏结果浮窗，避免遮挡要截取的题目区域
        self._float_visible_before_capture = self.float_win.isVisible()
        if self._float_visible_before_capture:
            self.float_win.hide()
        self.overlay.start_capture()

    def _on_capture_cancelled(self):
        """取消框选时恢复此前显示的结果浮窗"""
        if self._float_visible_before_capture:
            self._float_visible_before_capture = False
            self.float_win.show()
            self.float_win.raise_()

    def on_captured(self, image_path: str):
        self._float_visible_before_capture = False
        self.busy = True
        self.pending = {}
        self.failed = {}
        self.current_image = image_path
        self._ensure_worker()
        self.float_win.show_status("已截取题目，正在连接 AI …（可点「终止」）")
        self.worker.submit(self.cfg, image_path, self.active_providers())

    def _ensure_worker(self):
        if self.worker is not None:
            return
        self.worker = AIWorker()
        self.worker.progress.connect(self._on_progress)
        self.worker.result_ready.connect(self._on_result)
        self.worker.failed.connect(self._on_failed)
        self.worker.need_login.connect(self._on_need_login)
        self.worker.fatal.connect(self._on_fatal)
        self.worker.task_done.connect(self._on_finished)
        self.worker.cancelled.connect(self._on_cancelled)
        self.worker.start()

    def cancel_task(self):
        if self.busy and self.worker is not None:
            self.worker.cancel()
            self.float_win.show_status("正在终止本次任务 …")

    def _on_progress(self, text: str):
        self.float_win.show_status(text + "（可点「终止」）")

    def _on_need_login(self, key: str):
        name = PROVIDERS[key]["name"]
        self.tray.showMessage(APP_TITLE, f"请先在弹出的浏览器中登录 {name}",
                              QSystemTrayIcon.Warning, 6000)

    def _on_result(self, key: str, raw: str):
        self.pending[key] = parse_response(raw)

    def _on_failed(self, key: str, err: str):
        self.failed[key] = err

    def _on_fatal(self, msg: str):
        self.busy = False
        self.float_win.show_html(
            f'<div style="{STYLES["source"]}">启动失败</div>'
            f'<div style="{STYLES["block"]}">{msg}</div>', "截图搜题 · 失败"
        )

    def _on_cancelled(self):
        self.busy = False
        items = self.history.get("items", [])
        if items:
            self._show_record(items[0], 1, len(items), note="本次任务已终止，显示最近一次结果")
        else:
            self.float_win.set_running(False)
            self.float_win.show_html(
                f'<div style="{STYLES["block"]}">本次任务已终止</div>', "截图搜题 · 已终止"
            )

    def _on_finished(self):
        results = {k: p for k, p in self.pending.items()}
        if results:
            cross = bool(self.cfg.get("cross_check")) and len(results) >= 2
            ordered = [(PROVIDERS[k]["name"], results[k])
                       for k in PROVIDERS if k in results]
            check_text = cross_check(ordered) if cross else ""
            self.session_qno += 1
            record = make_record(results, self.cfg.get("fields", {}), cross,
                                 check_text, self.failed, self.current_image,
                                 qno=self.session_qno)
            self.history = add_record(record, self.cfg.get("history_limit", 1))
            self.view_index = 0
            self.view_record = record
            self.view_fields = None
            self._show_record(record, 1, len(self.history["items"]))
        else:
            failed_text = "\n".join(f"{PROVIDERS[k]['name']}：{v}" for k, v in self.failed.items())
            self.float_win.show_html(
                f'<div style="{STYLES["source"]}">识别失败</div>'
                f'<div style="{STYLES["block"]}">{failed_text or "未知错误"}</div>',
                "截图搜题 · 失败",
            )
        self.busy = False

    def _show_record(self, record: dict, pos: int, total: int, note: str = ""):
        fields = self.view_fields or record.get("fields") or self.cfg.get("fields", {})
        rec_results = record.get("results") or {}
        ordered = [(PROVIDERS[k]["name"], rec_results[k])
                   for k in PROVIDERS if k in rec_results]
        cross = bool(record.get("cross_check")) and len(ordered) >= 2
        check_text = record.get("check_text") or (cross_check(ordered) if cross else "")
        html = render_floating(ordered, fields, check_text, cross_check=cross)
        failed = record.get("failed") or {}
        if failed:
            failed_text = "；".join(f"{PROVIDERS[k]['name']}：{v}" for k, v in failed.items()
                                   if k in PROVIDERS)
            html += (f'<div style="{STYLES["label"]};color:#B42318">部分来源失败</div>'
                     f'<div style="{STYLES["block"]}">{failed_text}</div>')
        if note:
            html = f'<div style="{STYLES["check_ok"]}">{note}</div>' + html
        self.float_win.set_field_checks(fields)
        self.float_win.set_nav(pos, total, record.get("time", ""), record.get("qno"))
        self.float_win.show_html(html, "截图搜题结果")

    def _show_latest(self):
        items = self.history.get("items", [])
        if not items:
            self.float_win.show_html(
                f'<div style="{STYLES["block"]}">还没有搜题记录，按快捷键框选题目即可开始。</div>',
                "截图搜题结果",
            )
            return
        self.view_index = 0
        self.view_record = items[0]
        self.view_fields = None
        self._show_record(items[0], 1, len(items))

    def _navigate_history(self, delta: int):
        """delta=-1 查看更早一题（上一题），delta=+1 查看更新一题（下一题）"""
        items = self.history.get("items", [])
        if not items:
            return
        if self.view_index < 0:
            self.view_index = 0
        else:
            self.view_index = max(0, min(len(items) - 1, self.view_index - delta))
        self.view_record = items[self.view_index]
        self.view_fields = None
        self._show_record(self.view_record, self.view_index + 1, len(items))
        if not self.float_win.isVisible():
            self.float_win.show()
            self.float_win.raise_()

    def _on_temp_fields(self, fields: dict):
        """浮窗内临时切换答案/选项/解析，仅影响当前显示的这一题，不写配置"""
        if self.view_record is None:
            return
        self.view_fields = fields
        items = self.history.get("items", [])
        pos = self.view_index + 1 if self.view_index >= 0 else 1
        self._show_record(self.view_record, pos, max(1, len(items)))

    def show_answer_cards(self):
        """答题卡：点选题号查看本地保存的题目结果"""
        items = self.history.get("items", [])
        if not items:
            self.tray.showMessage(APP_TITLE, "暂无本地搜题记录，按快捷键框选题目即可开始。",
                                  QSystemTrayIcon.Information, 2500)
            return
        cards = []
        for i, rec in enumerate(items):
            res = rec.get("results") or {}
            ans = ""
            for k in PROVIDERS:
                if k in res and isinstance(res[k], dict) and res[k].get("answer"):
                    ans = str(res[k]["answer"]).strip()
                    break
            cards.append({
                "index": i,
                "qno": rec.get("qno", len(items) - i),
                "time": rec.get("time", ""),
                "answer": ans,
            })
        current_qno = (self.view_record or {}).get("qno")
        dlg = AnswerCardDialog(cards, current_qno=current_qno)
        if dlg.exec() == AnswerCardDialog.Accepted and dlg.selected is not None:
            idx = dlg.selected
            if 0 <= idx < len(items):
                self.view_index = idx
                self.view_record = items[idx]
                self.view_fields = None
                self._show_record(items[idx], idx + 1, len(items))
                self.float_win.show()
                self.float_win.raise_()

    def quit_app(self):
        try:
            if self.worker:
                self.worker.shutdown()
            save_config({**self.cfg, "float_geometry": self.float_win.geometry_dict()})
            clear_history()
            self.hotkey.unregister()
            self.tray.hide()
        except Exception:
            pass
        QApplication.quit()


def main():
    if "--selftest" in sys.argv:
        from selftest import run_selftest
        run_selftest()
        return

    server = QLocalServer()
    sock = QLocalSocket()
    sock.connectToServer(APP_NAME + "_SingleInstance")
    if sock.waitForConnected(300):
        sock.disconnectFromServer()
        ctypes.windll.user32.MessageBoxW(0, "截图搜题助手已经在后台运行了，请到右下角托盘图标操作。",
                                         APP_TITLE, 0x40)
        sys.exit(0)
    QLocalServer.removeServer(APP_NAME + "_SingleInstance")
    server.listen(APP_NAME + "_SingleInstance")

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    apply_app_theme(app)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName(APP_TITLE)
    try:
        win = App()
    except Exception:
        traceback.print_exc()
        ctypes.windll.user32.MessageBoxW(0, "启动失败：\n" + traceback.format_exc(),
                                         APP_TITLE, 0x10)
        sys.exit(1)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
