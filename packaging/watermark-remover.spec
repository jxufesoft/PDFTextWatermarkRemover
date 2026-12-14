# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：生成单文件可执行程序。

构建（在项目根目录）：
    pyinstaller packaging/watermark-remover.spec --noconfirm --clean

产物：dist/watermark-remover（Linux/macOS）/ dist/watermark-remover.exe（Windows）
"""

import os
import sys

ROOT = os.path.abspath(os.path.join(os.getcwd(), "."))
if not os.path.isfile(os.path.join(ROOT, "main.py")):
    ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

EXCLUDES = [
    # 打包产物不需要 setuptools/pkg_resources；它们的运行期钩子会引入
    # setuptools 内嵌的 jaraco.*，进而依赖未安装的 backports，导致启动即崩溃
    "setuptools",
    "pkg_resources",
    "jaraco",
    "backports",
    "tkinter",
    "_tkinter",
    "unittest",
    "pydoc",
    "doctest",
    "pytest",
    "pdb",
    "PySide6.QtNetwork",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuick3D",
    "PySide6.QtMultimedia",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.QtDBus",
    "PySide6.QtHelp",
    "PySide6.QtOpenGL",
    "PySide6.QtOpenGLWidgets",
    "PySide6.QtPositioning",
    "PySide6.QtBluetooth",
    "PySide6.QtDesigner",
]

a = Analysis(
    [os.path.join(ROOT, "main.py")],
    pathex=[ROOT],
    binaries=[],
    datas=[],
    hiddenimports=["pikepdf", "app.ui.icons"],
    hookspath=[],
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="watermark-remover",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
