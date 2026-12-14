#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""环境初始化 / 一键安装脚本。

用途：在没有打包版可执行文件（.deb / .exe / .app）的环境里，用系统 Python 建虚拟环境、
安装依赖（pikepdf + PySide6），并创建启动器。可离线部署：把 wheel 包放进 wheels/ 目录即可。

用法：
    python3 bootstrap.py            # 交互式安装/修复
    python3 bootstrap.py --check    # 只检查环境
    python3 bootstrap.py --offline  # 只用 wheels/ 目录安装
    python3 bootstrap.py --mirror https://pypi.tuna.tsinghua.edu.cn/simple

注意（银河麒麟 V10 / KySec 执行控制）：
    若提示「Permission denied by kysec」，说明系统禁止在用户目录运行新程序。
    此时请改用 .deb 安装包（安装到 /opt 后由系统策略放行），或让管理员在
    麒麟安全中心把本程序加入可执行白名单。
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys

APP_NAME = "watermark-remover"
APP_TITLE = "PDF通用文字水印去除工具"
REQUIRED_PYTHON = (3, 8)
MIRRORS = [
    "https://pypi.org/simple",
    "https://pypi.tuna.tsinghua.edu.cn/simple",
    "https://mirrors.aliyun.com/pypi/simple",
]
GET_PIP_URL = "https://bootstrap.pypa.io/pip/{version}/get-pip.py"

ROOT = os.path.dirname(os.path.abspath(__file__))
REQ_FILE = os.path.join(ROOT, "requirements.txt")


def log(message: str) -> None:
    print("[bootstrap] " + message, flush=True)


def fail(message: str, code: int = 1) -> None:
    print("[bootstrap] 错误: " + message, file=sys.stderr, flush=True)
    sys.exit(code)


def python_version() -> tuple:
    return sys.version_info[:3]


def check_python() -> None:
    version = python_version()
    if version < REQUIRED_PYTHON:
        fail("需要 Python %d.%d 及以上，当前为 %s" % (REQUIRED_PYTHON + (".".join(map(str, version)),)))
    log("Python 版本 %s 检查通过" % ".".join(map(str, version)))


def venv_dir() -> str:
    return os.path.join(ROOT, ".venv")


def venv_python(base: str = None) -> str:
    base = base or venv_dir()
    if os.name == "nt":
        return os.path.join(base, "Scripts", "python.exe")
    return os.path.join(base, "bin", "python")


def create_venv(offline: bool) -> str:
    target = venv_dir()
    python = venv_python(target)
    if os.path.isfile(python):
        log("已存在虚拟环境：%s" % target)
        return python

    log("创建虚拟环境：%s" % target)
    import venv

    try:
        builder = venv.EnvBuilder(with_pip=False, symlinks=(os.name != "nt"), clear=False)
        builder.create(target)
    except OSError as exc:
        fail("创建虚拟环境失败（%s）。若在麒麟系统上，可能是文件系统不允许符号链接，"
             "请改用 .deb 安装包。" % exc)
    return venv_python(target)


def has_pip(python: str) -> bool:
    try:
        subprocess.check_call([python, "-m", "pip", "--version"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except subprocess.CalledProcessError:
        return False


def install_pip(python: str, mirror: str) -> None:
    if has_pip(python):
        return
    version = "%d.%d" % (sys.version_info[0], sys.version_info[1])
    url = GET_PIP_URL.format(version=version)
    script = os.path.join(venv_dir(), "get-pip.py")
    log("安装 pip（%s）……" % url)
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        import urllib.request

        urllib.request.urlretrieve(url, script)
    except Exception as exc:  # noqa: BLE001
        fail("下载 get-pip.py 失败：%s（可手动下载放到 %s 后重试）" % (exc, script))
    run([python, script, "--no-warn-script-location"] + (["-i", mirror] if mirror else []),
        "安装 pip")


def run(command, title: str) -> None:
    log(title)
    log("$ " + " ".join(command))
    try:
        code = subprocess.call(command)
    except OSError as exc:
        fail("%s 无法执行：%s" % (title, exc))
    if code != 0:
        fail("%s 失败（退出码 %d）" % (title, code))


def pip_install(python: str, mirror: str = "", offline: bool = False) -> None:
    wheels = os.path.join(ROOT, "wheels")
    requirement = REQ_FILE if os.path.isfile(REQ_FILE) else None
    base = [python, "-m", "pip", "install", "--no-warn-script-location", "--upgrade"]
    if offline or (os.path.isdir(wheels) and os.listdir(wheels)):
        log("使用离线安装包目录：%s" % wheels)
        target = base + ["--no-index", "--find-links", wheels]
    else:
        target = base + (["-i", mirror] if mirror else [])
    if requirement:
        run(target + ["-r", requirement], "安装依赖")
    else:
        run(target + ["pikepdf>=9", "PySide6-Essentials>=6.5"], "安装依赖")


VERIFY_SNIPPET = (
    "# -*- coding: utf-8 -*-
"
    "import pikepdf
"
    "print('pikepdf', pikepdf.__version__)
"
    "import PySide6
"
    "print('PySide6', PySide6.__version__)
"
)


def verify(python: str) -> bool:
    """用脚本文件方式验证依赖（麒麟 KySec 会拦截 python -c，脚本文件不受影响）。"""
    script = os.path.join(venv_dir(), "verify_env.py")
    try:
        with open(script, "w", encoding="utf-8") as handle:
            handle.write(VERIFY_SNIPPET)
        done = subprocess.run([python, script], capture_output=True, text=True)
    except OSError as exc:
        log("验证失败：%s" % exc)
        return False
    except Exception as exc:  # noqa: BLE001
        log("验证失败：%s" % exc)
        return False
    if done.returncode != 0:
        log("验证失败：%s" % (done.stderr or done.stdout).strip()[-400:])
        return False
    for line in done.stdout.strip().splitlines():
        log("  " + line)
    return True


def install_linux_launcher(python: str) -> None:
    """创建 .desktop 启动器（不需要 root）。"""
    apps_dir = os.path.join(os.path.expanduser("~"), ".local", "share", "applications")
    try:
        os.makedirs(apps_dir, exist_ok=True)
        run_main = os.path.join(ROOT, "run.sh")
        entry = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=" + APP_TITLE + "\n"
            "Comment=去除 PDF 中的文字水印\n"
            "Exec=" + run_main + "\n"
            "Icon=" + APP_NAME + "\n"
            "Terminal=false\n"
            "Categories=Office;Utility;\n"
            "StartupNotify=true\n"
        )
        entry_path = os.path.join(apps_dir, APP_NAME + ".desktop")
        with open(entry_path, "w", encoding="utf-8") as handle:
            handle.write(entry)
        os.chmod(entry_path, 0o755)
        log("已创建启动器：%s" % entry_path)
    except OSError as exc:
        log("跳过创建启动器：%s" % exc)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="初始化 PDF通用文字水印去除工具运行环境")
    parser.add_argument("--check", action="store_true", help="只检查环境，不安装")
    parser.add_argument("--offline", action="store_true", help="只使用 wheels/ 目录离线安装")
    parser.add_argument("--mirror", default="", help="pip 镜像地址")
    parser.add_argument("--no-launcher", action="store_true", help="不创建桌面启动器")
    args = parser.parse_args(argv)

    log("== " + APP_TITLE + " 环境初始化 ==")
    check_python()

    python = venv_python()
    if args.check:
        if os.path.isfile(python) and verify(python):
            log("环境正常，可以直接运行 ./run.sh 或 python main.py")
            return 0
        log("尚未安装运行环境，请运行 python3 bootstrap.py")
        return 1

    python = create_venv(offline=args.offline)
    mirror = args.mirror
    if not mirror and not args.offline:
        mirror = MIRRORS[0]
        for candidate in MIRRORS:
            log("尝试镜像：%s" % candidate)
            mirror = candidate
            try:
                install_pip(python, candidate)
                pip_install(python, candidate, offline=False)
                if verify(python):
                    break
            except SystemExit:
                raise
            except Exception as exc:  # noqa: BLE001
                log("镜像 %s 失败：%s" % (candidate, exc))
                continue
        else:
            fail("所有镜像均失败，请检查网络，或把依赖 wheel 放到 wheels/ 后使用 --offline")
    else:
        install_pip(python, mirror)
        pip_install(python, mirror, offline=args.offline)
        if not verify(python):
            fail("安装后验证失败，请检查网络或依赖版本")

    log("依赖安装完成")
    if os.name != "nt" and not args.no_launcher:
        install_linux_launcher(python)
    log("全部完成。启动方式：")
    if os.name == "nt":
        log("  run.bat")
    else:
        log("  ./run.sh   或   python3 main.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
