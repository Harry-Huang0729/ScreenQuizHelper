# -*- coding: utf-8 -*-
"""Windows 全局热键注册与冲突检测"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.RegisterHotKey.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT]
user32.RegisterHotKey.restype = wintypes.BOOL
user32.UnregisterHotKey.argtypes = [wintypes.HWND, wintypes.UINT]
user32.UnregisterHotKey.restype = wintypes.BOOL
user32.GetDesktopWindow.restype = wintypes.HWND
user32.VkKeyScanW.argtypes = [wintypes.WCHAR]
user32.VkKeyScanW.restype = ctypes.c_short
user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR,
                                   wintypes.DWORD, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, wintypes.HWND,
                                   wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
user32.CreateWindowExW.restype = wintypes.HWND
user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.DestroyWindow.restype = wintypes.BOOL


def _probe_hwnd(hwnd: int | None) -> tuple[int, bool]:
    """RegisterHotKey 要求 hWnd 属于调用线程；未提供时创建临时窗口"""
    if hwnd:
        return int(hwnd), False
    tmp = user32.CreateWindowExW(0, "STATIC", "ScreenQuizHelperHotkeyProbe", 0,
                                 0, 0, 0, 0, 0, 0, 0, 0)
    return int(tmp), True

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
ERROR_HOTKEY_ALREADY_REGISTERED = 1409


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", wintypes.WPARAM),
        ("lParam", wintypes.LPARAM),
        ("time", wintypes.DWORD),
        ("pt", wintypes.POINT),
    ]

MOD_MAP = {
    "alt": MOD_ALT,
    "ctrl": MOD_CONTROL,
    "control": MOD_CONTROL,
    "shift": MOD_SHIFT,
    "win": MOD_WIN,
    "meta": MOD_WIN,
    "super": MOD_WIN,
}

MOD_LABEL = {"ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "win": "Win"}

SPECIAL_KEYS = {
    "space": 0x20, "insert": 0x2D, "delete": 0x2E,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
    "backspace": 0x08, "tab": 0x09, "enter": 0x0D, "esc": 0x1B,
    "caplock": 0x14, "numlock": 0x90, "scrolllock": 0x91,
    "printscreen": 0x2C, "pause": 0x13,
    "numpad0": 0x60, "numpad1": 0x61, "numpad2": 0x62, "numpad3": 0x63,
    "numpad4": 0x64, "numpad5": 0x65, "numpad6": 0x66, "numpad7": 0x67,
    "numpad8": 0x68, "numpad9": 0x69, "multiply": 0x6A, "add": 0x6B,
    "subtract": 0x6D, "decimal": 0x6E, "divide": 0x6F,
}
for _i in range(1, 13):
    SPECIAL_KEYS[f"f{_i}"] = 0x6F + _i

# 系统级保留或极易被系统截获的组合（RegisterHotKey 可能返回成功但功能被系统抢先）
RESERVED_COMBOS = {
    ("ctrl", "alt", "delete"), ("alt", "tab"), ("win", "l"),
    ("win", "d"), ("win", "r"), ("win", "e"), ("win", "tab"),
    ("win", "space"), ("win", "shift", "s"), ("ctrl", "shift", "esc"),
    ("alt", "f4"), ("win", "x"), ("win", "p"), ("win", "v"),
    ("win", "i"), ("win", "a"), ("win", "g"), ("win", "h"), ("win", "k"),
}


def key_to_vk(key: str) -> int:
    k = (key or "").strip().lower()
    if k in SPECIAL_KEYS:
        return SPECIAL_KEYS[k]
    if len(k) == 1:
        if "a" <= k <= "z":
            return ord(k.upper())
        if "0" <= k <= "9":
            return ord(k)
        vk = user32.VkKeyScanW(ord(k)) & 0xFF
        if vk != 0xFF:
            return vk
    raise ValueError(f"不支持的按键: {key}")


def normalize_hotkey(mods: list[str], key: str) -> tuple[int, int]:
    mod_bits = 0
    for m in mods:
        m = m.lower()
        if m in MOD_MAP and MOD_MAP[m] not in (0,):
            mod_bits |= MOD_MAP[m]
    return mod_bits | MOD_NOREPEAT, key_to_vk(key)


def format_hotkey(mods: list[str], key: str) -> str:
    order = ["ctrl", "alt", "shift", "win"]
    parts = [MOD_LABEL[m.lower()] for m in order if m.lower() in [x.lower() for x in mods]]
    k = key.strip().upper() if len(key.strip()) == 1 else key.strip().capitalize()
    return " + ".join(parts + [k])


def check_conflict(mods: list[str], key: str, test_hwnd: int | None = None) -> tuple[bool, str]:
    """检测快捷键是否冲突。返回 (是否可用, 说明)"""
    combo = tuple(sorted([m.lower() for m in mods] + [key.lower()]))
    if combo in RESERVED_COMBOS:
        return False, f"「{format_hotkey(mods, key)}」是 Windows 系统保留组合，会被系统优先拦截，请换一个。"

    try:
        mod_bits, vk = normalize_hotkey(mods, key)
    except ValueError as e:
        return False, str(e)

    # 用临时 ID 尝试注册，成功则立即释放
    hwnd, temp_created = _probe_hwnd(test_hwnd)
    ok = user32.RegisterHotKey(hwnd, 0x7FFF, mod_bits, vk)
    if ok:
        user32.UnregisterHotKey(hwnd, 0x7FFF)
        if temp_created:
            user32.DestroyWindow(hwnd)
        return True, "可用"
    err = ctypes.get_last_error()
    if temp_created:
        user32.DestroyWindow(hwnd)
    if err == ERROR_HOTKEY_ALREADY_REGISTERED:
        return False, f"「{format_hotkey(mods, key)}」已被其他程序占用，请换一个组合（如 Ctrl + Alt + Shift + S）。"
    return False, f"无法注册该快捷键（Windows 错误码 {err}），可能被系统保护，请换一个组合。"


class GlobalHotKey:
    """把 WM_HOTKEY 绑定到指定窗口句柄，由 Qt nativeEvent 转发回调"""

    def __init__(self, hwnd: int, hotkey_id: int = 0xB001):
        self.hwnd = int(hwnd)
        self.hotkey_id = hotkey_id
        self.registered = False

    def register(self, mods: list[str], key: str) -> tuple[bool, str]:
        # 先注销自己：否则重复应用相同组合时 check_conflict 会检测到自身占用
        self.unregister()
        ok, msg = check_conflict(mods, key, self.hwnd)
        if not ok:
            return False, msg
        mod_bits, vk = normalize_hotkey(mods, key)
        if not user32.RegisterHotKey(self.hwnd, self.hotkey_id, mod_bits, vk):
            err = ctypes.get_last_error()
            return False, f"注册快捷键失败（错误码 {err}）"
        self.registered = True
        return True, "已注册"

    def unregister(self) -> None:
        if self.registered and self.hwnd:
            user32.UnregisterHotKey(self.hwnd, self.hotkey_id)
            self.registered = False

    def handle_message(self, msg: int, wparam: int) -> bool:
        return msg == WM_HOTKEY and int(wparam) == self.hotkey_id
