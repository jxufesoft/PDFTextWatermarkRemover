# -*- coding: utf-8 -*-
"""构建 Debian / 银河麒麟 .deb 安装包。

前置：先执行 PyInstaller 打包（WR_ONEDIR=1），生成 dist/watermark-remover/
目录（目录式安装，启动时无需把运行时解压到 /tmp）。若只有单文件
dist/watermark-remover，也会回退为单文件打包。

用法：
    python3 packaging/linux/build_deb.py --version 1.0.0

产物：dist/watermark-remover_1.0.0_amd64.deb 与 dist/watermark-remover-1.0.0-portable.tar.gz
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import tarfile

BASE = os.path.dirname(os.path.abspath(__file__))
# 允许把本脚本复制到可执行目录后仍以原项目目录为根（受 KySec 限制的机器需要）
ROOT = os.environ.get("WR_PROJECT_ROOT") or os.path.dirname(os.path.dirname(BASE))
DIST = os.path.join(ROOT, "dist")
ASSETS = os.path.join(ROOT, "packaging", "assets")
APP = "watermark-remover"
APP_TITLE = "PDF通用文字水印去除工具"

MAINTAINER = "watermark-remover <noreply@example.com>"
DEPENDS = (
    "libc6 (>= 2.28), libgl1, libegl1, libxkbcommon0, libxkbcommon-x11-0, "
    "libdbus-1-3, libfontconfig1, libfreetype6, libglib2.0-0, zlib1g, "
    "fonts-noto-cjk | fonts-wqy-zenhei"
)

DESKTOP_ENTRY = """[Desktop Entry]
Type=Application
Name=__TITLE__
GenericName=PDF 去水印工具
Comment=批量去除 PDF 中倾斜、浅色的文字水印
Exec=/usr/bin/__APP__ %F
Icon=__APP__
Terminal=false
MimeType=application/pdf;
Categories=Office;
StartupNotify=true
StartupWMClass=__APP__
"""

WRAPPER = """#!/bin/sh
exec /opt/__APP__/__APP__ "$@"
"""

POSTINST = """#!/bin/sh
set -e
if [ -x /usr/bin/update-desktop-database ]; then
    update-desktop-database -q /usr/share/applications || true
fi
if [ -x /usr/bin/gtk-update-icon-cache ]; then
    gtk-update-icon-cache -q -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi
exit 0
"""

PRERM = """#!/bin/sh
set -e
if [ -x /usr/bin/update-desktop-database ]; then
    update-desktop-database -q /usr/share/applications || true
fi
exit 0
"""


def run(command, **kwargs):
    print("+ " + " ".join(command))
    return subprocess.check_call(command, **kwargs)


def arch() -> str:
    try:
        done = subprocess.run(["dpkg", "--print-architecture"], capture_output=True, text=True)
        text = done.stdout.strip()
        if text:
            return text
    except OSError:
        pass
    return "amd64"


def find_binary():
    """返回 (模式, 路径)，模式为 "dir"（目录式）或 "file"（单文件）。"""
    directory = os.path.join(DIST, APP)
    if os.path.isdir(directory) and os.path.isfile(os.path.join(directory, APP)):
        return "dir", directory
    for candidate in (directory, os.path.join(DIST, APP + ".exe")):
        if os.path.isfile(candidate):
            return "file", candidate
    raise SystemExit("未找到 dist/%s，请先执行 pyinstaller packaging/%s.spec" % (APP, APP))


def tree_size_kb(path: str) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            full = os.path.join(root, name)
            if os.path.islink(full):
                total += os.lstat(full).st_size
            elif os.path.isfile(full):
                total += os.path.getsize(full)
    return total // 1024 + 1


def stage_package(version: str, workdir: str) -> str:
    root = os.path.join(workdir, "deb")
    os.makedirs(root, exist_ok=True)
    opt = os.path.join(root, "opt", APP)
    bindir = os.path.join(root, "usr", "bin")
    apps = os.path.join(root, "usr", "share", "applications")
    icons = os.path.join(root, "usr", "share", "icons", "hicolor", "256x256", "apps")
    control = os.path.join(root, "DEBIAN")
    for path in (opt, bindir, apps, icons, control):
        os.makedirs(path, exist_ok=True)

    mode, source = find_binary()
    if mode == "dir":
        shutil.copytree(source, opt, dirs_exist_ok=True, symlinks=True)
        os.chmod(os.path.join(opt, APP), 0o755)
        installed_kb = tree_size_kb(opt)
    else:
        shutil.copy2(source, os.path.join(opt, APP))
        os.chmod(os.path.join(opt, APP), 0o755)
        installed_kb = os.path.getsize(os.path.join(opt, APP)) // 1024 + 1

    wrapper = os.path.join(bindir, APP)
    with open(wrapper, "w", encoding="utf-8") as handle:
        handle.write(WRAPPER.replace("__APP__", APP))
    os.chmod(wrapper, 0o755)

    desktop = DESKTOP_ENTRY.replace("__TITLE__", APP_TITLE).replace("__APP__", APP)
    with open(os.path.join(apps, APP + ".desktop"), "w", encoding="utf-8") as handle:
        handle.write(desktop)
    os.chmod(os.path.join(apps, APP + ".desktop"), 0o644)

    png = os.path.join(ASSETS, "watermark-remover.png")
    if os.path.isfile(png):
        target_png = os.path.join(icons, APP + ".png")
        shutil.copy2(png, target_png)
        os.chmod(target_png, 0o644)
    else:
        print("警告：缺少 packaging/assets/watermark-remover.png，桌面图标将为空")

    control_text = (
        "Package: " + APP + "\n"
        "Version: " + version + "\n"
        "Section: utils\n"
        "Priority: optional\n"
        "Architecture: " + arch() + "\n"
        "Depends: " + DEPENDS + "\n"
        "Maintainer: " + MAINTAINER + "\n"
        "Installed-Size: %d\n"
        "Description: " + APP_TITLE + "\n"
        " 批量去除 PDF 中倾斜、浅色文字水印的桌面工具，\n"
        " 支持拖拽多个 PDF、可选输出目录、自带日志与自动清理。\n"
    ) % installed_kb
    with open(os.path.join(control, "control"), "w", encoding="utf-8") as handle:
        handle.write(control_text)
    for name, content in (("postinst", POSTINST), ("prerm", PRERM)):
        path = os.path.join(control, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.chmod(path, 0o755)
    return root


def build_portable(version: str) -> str:
    target = os.path.join(DIST, "%s-%s-portable.tar.gz" % (APP, version))
    mode, source = find_binary()
    with tarfile.open(target, "w:gz") as archive:
        if mode == "dir":
            archive.add(source, arcname=APP)
        else:
            archive.add(source, arcname=APP + "/" + APP)
        archive.add(os.path.join(ROOT, "run.sh"), arcname=APP + "/run.sh")
        archive.add(os.path.join(ROOT, "bootstrap.py"), arcname=APP + "/bootstrap.py")
        archive.add(os.path.join(ROOT, "requirements.txt"), arcname=APP + "/requirements.txt")
        archive.add(os.path.join(ROOT, "main.py"), arcname=APP + "/main.py")
        archive.add(os.path.join(ROOT, "app"), arcname=APP + "/app")
    print("便携包: " + target)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description="构建 Linux .deb")
    parser.add_argument("--version", default="1.0.0")
    parser.add_argument("--skip-portable", action="store_true")
    args = parser.parse_args()
    if not shutil.which("dpkg-deb"):
        print("dpkg-deb 不可用，无法构建 .deb（可在 Debian/Ubuntu/麒麟上执行）")
        return 1
    os.makedirs(DIST, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="watermark-remover-deb-") as workdir:
        root = stage_package(args.version, workdir)
        deb = os.path.join(DIST, "%s_%s_%s.deb" % (APP, args.version, arch()))
        run(["dpkg-deb", "--build", "--root-owner-group", root, deb])
        print("安装包: " + deb)
    if not args.skip_portable:
        build_portable(args.version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
