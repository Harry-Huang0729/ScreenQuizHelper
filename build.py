# -*- coding: utf-8 -*-
"""打包为 D 盘单文件 exe"""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).parent
DIST = HERE / "dist"
TMP = HERE / "build_tmp"
DIST.mkdir(parents=True, exist_ok=True)
TMP.mkdir(parents=True, exist_ok=True)

# 生成 exe 图标
sys.path.insert(0, str(HERE))
from config import temp_dir
icon_ico = TMP / "icon.ico"
if not icon_ico.exists():
    png = temp_dir() / "icon.png"
    if not png.exists():
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((2, 2, 62, 62), radius=16, fill=(44, 91, 216, 255))
        d.rounded_rectangle((12, 20, 52, 48), radius=6, outline=(255, 255, 255, 255), width=3)
        d.rounded_rectangle((23, 14, 39, 22), radius=3, fill=(255, 255, 255, 255))
        d.ellipse((26, 27, 40, 41), outline=(255, 255, 255, 255), width=3)
        d.ellipse((30, 31, 36, 37), fill=(255, 255, 255, 255))
        img.save(png)
    Image.open(png).save(icon_ico, format="ICO", sizes=[(64, 64), (48, 48), (32, 32), (16, 16)])

cmd = [
    sys.executable, "-m", "PyInstaller",
    "--noconfirm", "--clean",
    "--onefile", "--windowed",
    "--name", "截图搜题助手",
    "--icon", str(icon_ico),
    "--distpath", str(DIST),
    "--workpath", str(TMP / "work"),
    "--specpath", str(TMP),
    "--collect-all", "playwright",
    "--hidden-import", "PIL.ImageGrab",
    str(HERE / "main.py"),
]
print(" ".join(cmd), flush=True)
subprocess.run(cmd, check=True, cwd=str(HERE))
print("BUILD DONE:", DIST / "截图搜题助手.exe")
