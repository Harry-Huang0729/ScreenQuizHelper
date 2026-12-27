# -*- coding: utf-8 -*-
"""通过常驻 Playwright 浏览器驱动豆包与 DeepSeek 对话版；支持随时终止当前任务"""
from __future__ import annotations

import base64
import queue
import time
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from playwright.sync_api import sync_playwright

from config import DEFAULT_PROMPT, PROVIDERS, WEB_SEARCH_PROMPT, profile_dir

# 各站点的候选选择器（按优先级排列，网站改版时只需调整这里）
SITE_SELECTORS = {
    "doubao": {
        "inputs": [
            'div[contenteditable="true"][role="textbox"]',
            'div[contenteditable="true"]',
            'textarea[placeholder]',
            "textarea",
        ],
        "answers": [
            '[class*="markdown"]',
            '[class*="message-content"]',
            '[class*="bot-message"]',
            '[class*="assistant"]',
        ],
        "stop": ['button:has-text("停止")', '[aria-label*="停止"]'],
    },
    "deepseek": {
        "inputs": [
            'textarea[id="chat-input"]',
            'div[contenteditable="true"][role="textbox"]',
            'div[contenteditable="true"]',
            "textarea",
        ],
        "answers": [
            ".ds-markdown",
            '[class*="markdown"]',
            '[class*="assistant-message"]',
            '[class*="message-content"]',
        ],
        "stop": ['button:has-text("停止生成")', 'button:has-text("停止")', '[aria-label*="停止"]'],
    },
    "yuanbao": {
        "inputs": ['div.ql-editor[contenteditable="true"]', 'div[contenteditable="true"]', "textarea"],
        "answers": ['[class*="markdown"]', '[class*="assistant"]', '[class*="message-content"]', '[class*="answer"]'],
        "stop": ['button:has-text("停止")', '[aria-label*="停止"]'],
    },
    "qwen": {
        "inputs": ['textarea.message-input-textarea', 'div[contenteditable="true"]', "textarea"],
        "answers": ['[class*="markdown"]', '[class*="assistant"]', '[class*="message-content"]'],
        "stop": ['button:has-text("停止")', '[aria-label*="停止"]'],
    },
    "kimi": {
        "inputs": ['div.chat-input-editor[contenteditable="true"]', 'div[contenteditable="true"]', "textarea"],
        "answers": ['[class*="markdown"]', '[class*="assistant"]', '[class*="message-content"]'],
        "stop": ['button:has-text("停止")', '[aria-label*="停止"]'],
    },
    "chatglm": {
        "inputs": ['textarea.el-textarea__inner', 'div[contenteditable="true"]', "textarea"],
        "answers": ['[class*="markdown"]', '[class*="assistant"]', '[class*="message-content"]', '[class*="glm"]'],
        "stop": ['button:has-text("停止")', '[aria-label*="停止"]'],
    },
    "yiyan": {
        "inputs": ['textarea.ci-textarea', 'div[contenteditable="true"]', "textarea"],
        "answers": ['[class*="markdown"]', '[class*="assistant"]', '[class*="message-content"]', '[class*="answer"]'],
        "stop": ['button:has-text("停止")', '[aria-label*="停止"]'],
    },
    "xinghuo": {
        "inputs": ['div.ql-editor[contenteditable="true"]', 'div[contenteditable="true"]', "textarea"],
        "answers": ['[class*="markdown"]', '[class*="assistant"]', '[class*="message-content"]', '[class*="answer"]'],
        "stop": ['button:has-text("停止")', '[aria-label*="停止"]'],
    },
}

GENERIC_SELECTORS = {
    "inputs": [
        'div[contenteditable="true"][role="textbox"]',
        'div[contenteditable="true"]',
        'textarea[placeholder]',
        "textarea",
    ],
    "answers": [
        '[class*="markdown"]',
        '[class*="message-content"]',
        '[class*="assistant-message"]',
        '[class*="assistant"]',
        '[class*="bot-message"]',
        '[class*="answer-content"]',
        '[class*="reply"]',
    ],
    "stop": ['button:has-text("停止")', 'button:has-text("停止生成")', '[aria-label*="停止"]'],
}


def _selectors(key: str) -> dict:
    return SITE_SELECTORS.get(key, GENERIC_SELECTORS)

SEND_SELECTORS = [
    'button:has-text("发送")',
    '[aria-label*="发送"]',
    '[data-testid*="send"]',
    'button[type="submit"]',
    '[class*="send-btn"]',
    '[class*="sendBtn"]',
    '[class*="send-button"]',
]

# DeepSeek 联网搜索开关：新版叫「智能搜索」，旧版叫「联网搜索」
WEB_TOGGLE_SELECTORS = [
    '.ds-toggle-button:has-text("智能搜索")',
    '.ds-toggle-button:has-text("联网搜索")',
    '[role="button"]:has-text("智能搜索")',
    '[role="button"]:has-text("联网搜索")',
    'button:has-text("智能搜索")',
    'button:has-text("联网搜索")',
]

BROWSER_PATHS = {
    "chrome": [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ],
    "edge": [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ],
}


class TaskCancelled(Exception):
    """用户主动终止当前搜题任务"""


def find_browser(mode: str = "auto") -> tuple[str | None, str]:
    order = ["chrome", "edge"] if mode in ("auto", "chrome") else ["edge", "chrome"]
    if mode in ("chrome", "edge"):
        order = [mode]
    for name in order:
        for p in BROWSER_PATHS[name]:
            if Path(p).exists():
                return p, name
    return None, "未找到 Chrome 或 Edge 浏览器"


def open_browser_context(p, cfg: dict):
    """打开/连接浏览器上下文，返回 (context, owned)"""
    mode = cfg.get("browser", "auto")
    if mode == "cdp":
        url = cfg.get("cdp_url", "http://127.0.0.1:9222").strip()
        context = p.chromium.connect_over_cdp(url)
        if not context.contexts:
            raise RuntimeError("CDP 已连接但没有浏览器上下文")
        return context.contexts[0], False

    exe, _ = find_browser(mode)
    if not exe:
        raise RuntimeError("未找到 Chrome / Edge，请在设置里选择 CDP 模式或安装 Chrome")
    args = [
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-popup-blocking",
    ]
    context = p.chromium.launch_persistent_context(
        user_data_dir=str(profile_dir()),
        executable_path=exe,
        headless=False,
        args=args,
        viewport=None,
        accept_downloads=False,
    )
    return context, True


class AIWorker(QThread):
    """常驻后台线程：浏览器只启动一次，之后每次搜题复用同一会话"""

    progress = Signal(str)
    result_ready = Signal(str, str)     # provider_key, raw_text
    failed = Signal(str, str)           # provider_key, error_text
    need_login = Signal(str)            # provider_key
    fatal = Signal(str)                 # 浏览器无法启动
    task_done = Signal()                # 一次任务正常结束
    cancelled = Signal()                # 一次任务被用户终止

    def __init__(self, parent=None):
        super().__init__(parent)
        self._queue: queue.Queue = queue.Queue()
        self._stop = False
        self._quit = False
        self.cfg: dict = {}
        self.image_path: str = ""
        self.providers: list[str] = []

    def submit(self, cfg: dict, image_path: str, providers: list[str]):
        self.cfg = dict(cfg)
        self.image_path = image_path
        self.providers = list(providers)
        self._stop = False
        self._queue.put((self.cfg, self.image_path, self.providers))

    def cancel(self):
        self._stop = True

    def shutdown(self):
        self._quit = True
        self._stop = True
        self._queue.put(None)
        self.wait(6000)

    def _check_cancel(self):
        if self._stop:
            raise TaskCancelled()

    def _sleep_cancel(self, page, ms: int):
        """分段等待，保证终止按钮在 100ms 内响应"""
        left = ms
        while left > 0:
            self._check_cancel()
            step = min(100, left)
            page.wait_for_timeout(step)
            left -= step
        self._check_cancel()

    def run(self):
        context = None
        try:
            with sync_playwright() as p:
                while not self._quit:
                    item = self._queue.get()
                    if item is None:
                        break
                    cfg, image_path, providers = item
                    self.cfg, self.image_path, self.providers = cfg, image_path, providers
                    self._stop = False
                    if context is None:
                        try:
                            context, _ = open_browser_context(p, cfg)
                        except Exception as e:
                            self.fatal.emit(f"浏览器启动失败：{e}")
                            continue
                    self._run_task(context, cfg, image_path, providers)
        finally:
            if context is not None:
                try:
                    context.close()
                except Exception:
                    pass

    def _run_task(self, context, cfg: dict, image_path: str, providers: list[str]):
        was_cancelled = False
        for key in providers:
            self._check_cancel()
            info = PROVIDERS.get(key, {})
            name = info.get("name", key)
            self.progress.emit(f"正在提交到 {name} …")
            try:
                raw = self._ask(context, key)
                self._check_cancel()
                self.result_ready.emit(key, raw)
            except TaskCancelled:
                was_cancelled = True
                break
            except Exception as e:
                if self._stop:
                    was_cancelled = True
                    break
                self.failed.emit(key, str(e))
        if was_cancelled:
            self.cancelled.emit()
        else:
            self.task_done.emit()

    def _minimize(self, context, page):
        if self.cfg.get("show_browser"):
            return
        try:
            cdp = context.new_cdp_session(page)
            win = cdp.send("Browser.getWindowForTarget")
            cdp.send("Browser.setWindowBounds", {
                "windowId": win["windowId"],
                "bounds": {"windowState": "minimized"},
            })
        except Exception:
            pass

    def _restore(self, context, page):
        try:
            cdp = context.new_cdp_session(page)
            win = cdp.send("Browser.getWindowForTarget")
            cdp.send("Browser.setWindowBounds", {
                "windowId": win["windowId"],
                "bounds": {"windowState": "normal"},
            })
            page.bring_to_front()
        except Exception:
            pass

    def _visible(self, locator):
        try:
            return locator.is_visible(timeout=300)
        except Exception:
            return False

    def _find_input(self, page, key):
        for sel in _selectors(key)["inputs"]:
            loc = page.locator(sel)
            cnt = loc.count()
            for i in range(cnt - 1, -1, -1):
                item = loc.nth(i)
                if self._visible(item):
                    return item
        return None

    def _need_login(self, page, key: str) -> bool:
        try:
            if any(s in page.url.lower() for s in ("sign_in", "login", "passport")):
                return True
            for sel in ('button:has-text("登录")', 'a:has-text("登录")', '[class*="login-btn"]'):
                loc = page.locator(sel)
                for i in range(min(loc.count(), 3)):
                    if self._visible(loc.nth(i)):
                        return True
        except Exception:
            pass
        return False

    def _set_search_toggle(self, page, enabled: bool) -> bool:
        """切换 DeepSeek 的联网搜索（新版名为「智能搜索」）开关"""
        for sel in WEB_TOGGLE_SELECTORS:
            loc = page.locator(sel)
            for i in range(min(loc.count(), 3)):
                el = loc.nth(i)
                if not self._visible(el):
                    continue
                try:
                    pressed = (el.get_attribute("aria-pressed") or "").lower()
                    cls = (el.get_attribute("class") or "").lower()
                    on = pressed == "true" or "selected" in cls
                    if on != enabled:
                        el.click(timeout=2500)
                        self._sleep_cancel(page, 300)
                    return True
                except TaskCancelled:
                    raise
                except Exception:
                    continue
        return False

    def _open_chat(self, context, key: str):
        """打开站点并等待登录完成，返回 page 与输入框定位器"""
        name, url = PROVIDERS[key]["name"], PROVIDERS[key]["url"]
        page = context.new_page()
        self._minimize(context, page)
        page.goto(url, wait_until="domcontentloaded", timeout=45000)
        self._check_cancel()
        inp, need_login_shown = None, False
        for _ in range(200):
            self._check_cancel()
            inp = self._find_input(page, key)
            login_needed = self._need_login(page, key)
            if inp and not login_needed:
                break
            if (not inp or login_needed) and not need_login_shown:
                need_login_shown = True
                self.need_login.emit(key)
                self.progress.emit(f"请在弹出的浏览器中登录 {name}（登录后会自动继续）…")
                self._restore(context, page)
            self._sleep_cancel(page, 700)
        self._check_cancel()
        if not inp or self._need_login(page, key):
            page.close()
            raise RuntimeError(f"未能进入 {name} 已登录的对话页；请先双击托盘图标 →「打开登录窗口」完成登录")
        if need_login_shown:
            self._minimize(context, page)
        return page, inp

    def _submit_prompt(self, page, inp, key: str, prompt: str):
        name = PROVIDERS[key]["name"]
        try:
            inp.click(timeout=5000)
            page.keyboard.insert_text(prompt)
        except Exception:
            try:
                inp.fill(prompt, timeout=5000)
            except Exception as e:
                raise RuntimeError(f"无法向 {name} 输入框写入题目提示：{e}")
        self._check_cancel()
        if not self._click_send(page, inp, key):
            raise RuntimeError(f"未找到 {name} 的发送按钮，请勾选「显示浏览器窗口」检查页面")

    def _ask(self, context, key: str) -> str:
        if PROVIDERS[key].get("web_search"):
            return self._ask_web_search(context)
        name = PROVIDERS[key]["name"]
        page, inp = self._open_chat(context, key)
        try:
            # 普通 DeepSeek 关闭联网搜索，与「联网搜索」来源区分开并加快响应
            if key == "deepseek":
                self._set_search_toggle(page, False)
            uploaded = self._upload_image(page, key)
            if not uploaded:
                raise RuntimeError(f"未能把截图上传到 {name}，请勾选「显示浏览器窗口」后在页面中检查上传入口")
            self._sleep_cancel(page, 1200)
            inp = self._find_input(page, key) or inp
            self._submit_prompt(page, inp, key, self.cfg.get("prompt") or DEFAULT_PROMPT)
            text = self._wait_answer(page, key, int(self.cfg.get("timeout", 20)))
            self._check_cancel()
            if not text:
                raise RuntimeError(f"{name} 没有返回可读取的回答，请检查页面是否被风控/验证码拦截")
            return text
        finally:
            try:
                page.close()
            except Exception:
                pass

    def _ask_web_search(self, context) -> str:
        """DeepSeek 联网搜索：优先找网上现成题与答案解析，找不到再用 AI 作答"""
        deadline = time.time() + max(8, int(self.cfg.get("web_timeout", 30)))
        page, inp = self._open_chat(context, "deepseek")
        try:
            self.progress.emit("正在联网查找现成题与答案解析 …")
            self._set_search_toggle(page, True)
            if not self._upload_image(page, "deepseek"):
                raise RuntimeError("未能把截图上传到 DeepSeek，请勾选「显示浏览器窗口」检查上传入口")
            self._sleep_cancel(page, 1000)
            inp = self._find_input(page, "deepseek") or inp
            self._submit_prompt(page, inp, "deepseek", WEB_SEARCH_PROMPT)
            first = self._wait_answer(
                page, "deepseek", max(5, deadline - time.time()),
                fast_markers=("【现成题】", "【未找到现成题】"),
            )
            self._check_cancel()
            if "【现成题】" in first:
                return first

            # 未找到现成题：用 DeepSeek AI 作答，剩余时间内完成
            prefix = "【未找到现成题】\n"
            left = deadline - time.time()
            if left >= 7:
                self.progress.emit("未找到现成题，改用 DeepSeek AI 作答 …")
                self._set_search_toggle(page, False)
                inp = self._find_input(page, "deepseek") or inp
                self._submit_prompt(page, inp, "deepseek",
                                    self.cfg.get("prompt") or DEFAULT_PROMPT)
                ai_text = self._wait_answer(page, "deepseek", left, skip=first)
                self._check_cancel()
                if ai_text:
                    return prefix + ai_text
            return prefix + (first or "未能检索到现成题或生成答案，请稍后重试。")
        finally:
            try:
                page.close()
            except Exception:
                pass

    def _upload_image(self, page, key: str) -> bool:
        files = page.locator('input[type="file"]')
        count = files.count()
        best_idx, best_score = -1, -1
        for i in range(count):
            el = files.nth(i)
            accept = (el.get_attribute("accept") or "").lower()
            hint = " ".join(filter(None, [
                accept, el.get_attribute("class"), el.get_attribute("id"),
                el.get_attribute("name"),
            ])).lower()
            try:
                hint += " " + (el.evaluate("e => e.parentElement ? e.parentElement.className : ''") or "").lower()
            except Exception:
                pass
            score = 2 if "image" in accept or any(x in accept for x in (".png", ".jpg", ".jpeg", ".webp")) else 1
            if any(x in hint for x in ("upload", "attach", "chat", "input", "mode-select", "file-input")):
                score += 1
            if any(x in hint for x in ("avatar", "profile", "head-img", "portrait")):
                score -= 4
            if score > best_score:
                best_idx, best_score = i, score
        if best_idx >= 0:
            try:
                files.nth(best_idx).set_input_files(self.image_path, timeout=20000)
                self._sleep_cancel(page, 1000)
                return True
            except TaskCancelled:
                raise
            except Exception:
                pass

        # 兜底 1：点击上传/图片按钮并接管弹出的文件选择框
        upload_buttons = [
            '[aria-label*="上传"]', '[title*="上传"]',
            '[aria-label*="图片"]', '[title*="图片"]',
            '[data-testid*="upload"]', '[class*="upload-btn"]',
            'button:has-text("上传")', 'button:has-text("图片")',
            'button[class*="attach"]', '[role="button"][class*="upload"]',
            '[class*="upload-attachment"]', '[class*="attach-btn"]',
            '[aria-label*="上传图片"]', '[title*="上传图片"]',
            '[data-testid*="image"]', '[class*="image-upload"]',
            '[class*="mode-select"]',
        ]
        for sel in upload_buttons:
            self._check_cancel()
            loc = page.locator(sel)
            for i in range(min(loc.count(), 4)):
                btn = loc.nth(i)
                if not self._visible(btn):
                    continue
                try:
                    with page.expect_file_chooser(timeout=4000) as fc_info:
                        btn.click(timeout=2500)
                    fc_info.value.set_files(self.image_path)
                    self._sleep_cancel(page, 1000)
                    return True
                except TaskCancelled:
                    raise
                except Exception:
                    continue

        # 兜底 2：向输入区域派发带图片文件的 drop 事件
        try:
            data = base64.b64encode(Path(self.image_path).read_bytes()).decode("ascii")
            js = """
            (b64) => {
              const bin = atob(b64);
              const arr = new Uint8Array(bin.length);
              for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
              const file = new File([arr], 'question.png', {type: 'image/png'});
              const dt = new DataTransfer();
              dt.items.add(file);
              const targets = Array.from(document.querySelectorAll(
                'textarea, [contenteditable="true"], [class*="input"], [class*="upload"], [class*="drop"]'));
              for (const el of targets) {
                el.dispatchEvent(new DragEvent('dragenter', {bubbles:true, dataTransfer:dt}));
                el.dispatchEvent(new DragEvent('dragover', {bubbles:true, dataTransfer:dt}));
                el.dispatchEvent(new DragEvent('drop', {bubbles:true, dataTransfer:dt}));
              }
              return true;
            }
            """
            return bool(page.evaluate(js, data))
        except Exception:
            return False

    def _click_send(self, page, inp, key) -> bool:
        for sel in SEND_SELECTORS:
            loc = page.locator(sel)
            for i in range(loc.count() - 1, -1, -1):
                btn = loc.nth(i)
                if self._visible(btn) and btn.is_enabled():
                    try:
                        btn.click(timeout=3000)
                        return True
                    except Exception:
                        continue
        try:
            inp.press("Enter")
            return True
        except Exception:
            return False

    def _generating(self, page, key) -> bool:
        for sel in _selectors(key)["stop"]:
            if self._visible(page.locator(sel)):
                return True
        return False

    def _extract_answer_text(self, page, key, skip: str = "") -> str:
        sels = _selectors(key)["answers"]
        js = """
        (selectors) => {
          const out = [];
          for (const sel of selectors) {
            for (const el of document.querySelectorAll(sel)) {
              const clone = el.cloneNode(true);
              clone.querySelectorAll('[class*="think"], [class*="reasoning"], [class*="fold"]').forEach(n => n.remove());
              const t = (clone.innerText || clone.textContent || '').trim();
              if (t.length > 15) out.push(t);
            }
          }
          return out;
        }
        """
        try:
            texts = page.evaluate(js, sels)
        except Exception:
            return ""

        def is_skip(t):
            return bool(skip) and (t == skip or (len(skip) > 20 and t.startswith(skip[:20])))

        marker = (self.cfg.get("prompt") or "").strip()[:10]
        for t in reversed(texts):
            if is_skip(t) or (marker and marker in t):
                continue
            if "【答案】" in t or "【选项】" in t or "【解析】" in t:
                return t
        for t in reversed(texts):
            if is_skip(t) or (marker and marker in t):
                continue
            return t
        return ""

    def _wait_answer(self, page, key, timeout: int, fast_markers=(), skip: str = "") -> str:
        deadline = time.time() + max(1, float(timeout))
        started = time.time()
        last, stable = "", 0
        while time.time() < deadline:
            self._check_cancel()
            self._sleep_cancel(page, 700)
            generating = self._generating(page, key)
            text = self._extract_answer_text(page, key, skip=skip)
            if text and text == last:
                stable += 1
            else:
                stable = 0
                last = text
            if not text or generating:
                continue
            if fast_markers and any(m in text for m in fast_markers) and stable >= 2:
                return text
            if stable >= 3 and time.time() - started >= 5:
                return text
        return last
