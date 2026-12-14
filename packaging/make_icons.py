# -*- coding: utf-8 -*-
"""生成应用图标：PNG（各尺寸）与 .ico / .icns 素材。

用法（需要在装有 PySide6 的环境）：
    QT_QPA_PLATFORM=offscreen python packaging/make_icons.py
"""

import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from app.ui import icons  # noqa: E402

ASSETS = os.path.join(BASE, "assets")


def main() -> int:
    os.makedirs(ASSETS, exist_ok=True)
    app = QApplication(sys.argv[:1])  # noqa: F841 - QPixmap 需要 QGuiApplication
    written = []
    for size in (16, 24, 32, 48, 64, 128, 256, 512):
        path = os.path.join(ASSETS, "app-%d.png" % size)
        icons.write_png(path, size)
        written.append(path)
    # 主图标名
    icons.write_png(os.path.join(ASSETS, "watermark-remover.png"), 256)
    icons.write_png(os.path.join(ASSETS, "watermark-remover-64.png"), 64)
    written.append(os.path.join(ASSETS, "watermark-remover.png"))

    # 生成 Windows .ico（需要 Pillow）
    try:
        from PIL import Image

        source = os.path.join(ASSETS, "app-256.png")
        img = Image.open(source)
        ico_path = os.path.join(ASSETS, "watermark-remover.ico")
        img.save(ico_path, format="ICO",
                 sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
        written.append(ico_path)
    except Exception as exc:  # noqa: BLE001
        print("跳过生成 .ico：%s" % exc)

    for path in written:
        print("写入 " + path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
