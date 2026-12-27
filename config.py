# -*- coding: utf-8 -*-
"""配置管理与默认参数"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

APP_NAME = "ScreenQuizHelper"
APP_TITLE = "截图搜题助手"

PROVIDERS = {
    "doubao": {
        "name": "豆包", "url": "https://www.doubao.com/chat/",
        "group": "core", "kind": "web",
    },
    "deepseek": {
        "name": "DeepSeek", "url": "https://chat.deepseek.com/",
        "group": "core", "kind": "web",
    },
    # 联网搜索：开启 DeepSeek 智能搜索/联网搜索，优先找网上现成题与答案解析
    "web_search": {
        "name": "联网搜索（DeepSeek）", "url": "https://chat.deepseek.com/",
        "group": "ext", "kind": "web", "web_search": True,
    },
    "yuanbao": {
        "name": "腾讯元宝", "url": "https://yuanbao.tencent.com/chat",
        "group": "ext", "kind": "web",
    },
    "qwen": {
        "name": "通义千问 Qwen", "url": "https://chat.qwen.ai/",
        "group": "ext", "kind": "web",
    },
    "kimi": {
        "name": "Kimi", "url": "https://www.kimi.com/",
        "group": "ext", "kind": "web",
    },
    "chatglm": {
        "name": "智谱清言", "url": "https://chatglm.cn/",
        "group": "ext", "kind": "web",
    },
    "yiyan": {
        "name": "文心一言", "url": "https://chat.baidu.com/",
        "group": "ext", "kind": "web",
    },
    "xinghuo": {
        "name": "讯飞星火", "url": "https://xinghuo.xfyun.cn/dialog",
        "group": "ext", "kind": "web",
    },
}

CORE_KEYS = [k for k, v in PROVIDERS.items() if v.get("group") == "core"]
EXT_KEYS = [k for k, v in PROVIDERS.items() if v.get("group") == "ext"]

# 简短提示词：减少输入 token 与响应时间
DEFAULT_PROMPT = "解图题，按【答案】【选项】【解析】输出，选项照抄原题。"
# 联网搜索专用短提示词：先查现成题，找不到时再交给 DeepSeek AI 作答
WEB_SEARCH_PROMPT = "联网找这题现成答案与解析：有则按【现成题】【答案】【选项】【解析】输出；无则回【未找到现成题】。"


def app_data_dir() -> Path:
    """配置与浏览器登录态目录（优先使用 exe 同目录的 portable.json 便携模式）"""
    exe_dir = Path(getattr(sys, "_MEIPASS", "")).parent if getattr(sys, "frozen", False) else Path(__file__).parent
    if getattr(sys, "frozen", False) and (exe_dir / "portable.json").exists():
        return exe_dir
    base = os.environ.get("APPDATA") or str(Path.home())
    d = Path(base) / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def config_path() -> Path:
    return app_data_dir() / "config.json"


def profile_dir() -> Path:
    d = app_data_dir() / "browser_profile"
    d.mkdir(parents=True, exist_ok=True)
    return d


def temp_dir() -> Path:
    import tempfile
    d = Path(tempfile.gettempdir()) / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


DEFAULT_CONFIG = {
    # 全局快捷键：修饰键 + 主键
    "hotkey": {"mods": ["ctrl", "alt"], "key": "S"},
    # 启用的 AI 来源：doubao / deepseek，可单选或多选
    "providers": ["doubao", "deepseek"],
    # 是否交叉核对（需勾选至少 2 个来源）
    "cross_check": True,
    # 浮窗显示的字段，可单选或多选
    "fields": {"answer": True, "options": True, "analysis": True},
    # 浏览器模式：auto（自动选 Chrome/Edge） / chrome / edge / cdp
    "browser": "auto",
    "cdp_url": "http://127.0.0.1:9222",
    # 显示浏览器窗口（首次登录或调试时打开）
    "show_browser": False,
    # 是否在设置中显示 CDP 地址（高级选项，默认隐藏）
    "show_cdp": False,
    # 单个来源最长等待秒数（非总时长）
    "timeout": 20,
    # 联网搜索（找现成题 + AI 兜底）独立时间上限
    "web_timeout": 30,
    # 自定义提示词
    "prompt": DEFAULT_PROMPT,
    # 开机自启
    "autorun": False,
    # 本地最多保存的搜题记录数（关闭应用自动清空，下次打开题号从 1 开始）
    "history_limit": 1,
    # 浮窗位置与尺寸
    "float_geometry": {"x": -1, "y": -1, "width": 460, "height": 540},
}


def deep_merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config() -> dict:
    p = config_path()
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            cfg = deep_merge(DEFAULT_CONFIG, data)
            changed = False
            # 旧版长提示词自动迁移为简短提示词；用户自定义提示词保持不动
            if "请识别并解答图片中的题目" in (cfg.get("prompt") or ""):
                cfg["prompt"] = DEFAULT_PROMPT
                changed = True
            limit = max(1, min(100, int(cfg.get("history_limit", 1) or 1)))
            if limit != cfg.get("history_limit"):
                cfg["history_limit"] = limit
                changed = True
            # 旧版默认 100 秒迁移为新版默认 20 秒（用户自定义的值保持不动）
            if int(cfg.get("timeout", 20) or 20) == 100:
                cfg["timeout"] = 20
                changed = True
            # 清除失效的扩展来源键（含已移除的作业帮）
            cfg["providers"] = [k for k in (cfg.get("providers") or []) if k in PROVIDERS]
            wt = max(5, min(300, int(cfg.get("web_timeout", 30) or 30)))
            if wt != cfg.get("web_timeout"):
                cfg["web_timeout"] = wt
                changed = True
            # 交叉核对必须至少勾选 2 个来源，旧版独立勾选配置自动降级
            if cfg.get("cross_check") and len(cfg["providers"]) < 2:
                cfg["cross_check"] = False
                changed = True
            if changed:
                save_config(cfg)
            return cfg
        except Exception:
            pass
    return json.loads(json.dumps(DEFAULT_CONFIG))


def save_config(cfg: dict) -> None:
    p = config_path()
    p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def set_autorun(enabled: bool, exe_path: str | None = None) -> bool:
    """写入/删除 HKCU Run 开机自启项"""
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Run",
                             0, winreg.KEY_SET_VALUE)
        if enabled:
            if not exe_path:
                exe_path = sys.executable
            if " " in exe_path:
                exe_path = f'"{exe_path}"'
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, exe_path)
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
        return True
    except Exception:
        return False
