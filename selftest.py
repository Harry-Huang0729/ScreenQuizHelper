# -*- coding: utf-8 -*-
"""exe 自检：验证打包后 Playwright 驱动与两个对话版站点可访问"""
import ctypes
from pathlib import Path

from playwright.sync_api import sync_playwright

from ai_worker import open_browser_context
from config import PROVIDERS, load_config, temp_dir


def run_selftest():
    lines = ["截图搜题助手 · 环境自检"]
    try:
        with sync_playwright() as p:
            context, owned = open_browser_context(p, load_config())
            for key, info in PROVIDERS.items():
                page = context.new_page()
                try:
                    page.goto(info["url"], wait_until="domcontentloaded", timeout=45000)
                    page.wait_for_timeout(2500)
                    files = page.locator('input[type="file"]').count()
                    lines.append(f"[{key}] OK  title={page.title()!r}  url={page.url}  file_inputs={files}")
                except Exception as e:
                    lines.append(f"[{key}] FAIL: {e}")
                finally:
                    page.close()
            if owned:
                context.close()
    except Exception as e:
        lines.append("浏览器启动失败: " + repr(e))
    out = temp_dir() / "selftest.txt"
    out.write_text("\n".join(lines), encoding="utf-8")
    ctypes.windll.user32.MessageBoxW(0, "\n".join(lines), "截图搜题助手 · 自检结果", 0x40)
    return lines
