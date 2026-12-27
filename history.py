# -*- coding: utf-8 -*-
"""本地搜题记录：按设置保存最近 N 题，退出应用自动清空"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from config import app_data_dir, load_config

MAX_ITEMS = 100


def history_path() -> Path:
    return app_data_dir() / "history.json"


def current_limit() -> int:
    return max(1, min(MAX_ITEMS, int(load_config().get("history_limit", 1) or 1)))


def load_history() -> dict:
    p = history_path()
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("items"), list):
                return data
        except Exception:
            pass
    return {"items": [], "current": None, "previous": None}


def save_history(data: dict, limit: int | None = None) -> None:
    n = max(1, min(MAX_ITEMS, int(limit if limit is not None else current_limit())))
    items = data.get("items", [])[:n]
    out = {
        "items": items,
        "current": items[0] if items else None,
        "previous": items[1] if len(items) > 1 else None,
    }
    history_path().write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


def make_record(results: dict, fields: dict, cross_check: bool,
                check_text: str = "", failed: dict | None = None,
                image_path: str = "", qno: int = 1) -> dict:
    """results: {provider_key: parsed_dict}; qno: 本次运行内的题号（从 1 开始）"""
    now = datetime.now()
    return {
        "id": now.strftime("%Y%m%d_%H%M%S_%f"),
        "qno": int(qno),
        "time": now.strftime("%m-%d %H:%M:%S"),
        "image": image_path or "",
        "fields": dict(fields),
        "cross_check": bool(cross_check),
        "check_text": check_text,
        "failed": dict(failed or {}),
        "results": results,
    }


def add_record(record: dict, limit: int | None = None) -> dict:
    data = load_history()
    items = data.get("items", [])
    items.insert(0, record)
    data["items"] = items
    save_history(data, limit)
    return load_history()


def truncate_history(limit: int | None = None) -> dict:
    data = load_history()
    save_history(data, limit)
    return load_history()


def clear_history() -> None:
    """彻底删除本地记录文件"""
    try:
        history_path().unlink(missing_ok=True)
    except Exception:
        pass
