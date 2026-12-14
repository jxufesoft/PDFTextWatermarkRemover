#!/usr/bin/env bash
# PDF通用文字水印去除工具 —— Linux 启动脚本
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE" || exit 1

if [ -x "$HERE/.venv/bin/python" ]; then
    exec "$HERE/.venv/bin/python" "$HERE/main.py" "$@"
fi

# 未初始化环境时自动引导
echo "[run] 未找到运行环境，尝试自动初始化……"
PYTHON="$(command -v python3 || true)"
if [ -z "$PYTHON" ]; then
    echo "[run] 未找到 python3，请先安装 Python 3.8+" >&2
    exit 1
fi
"$PYTHON" "$HERE/bootstrap.py" || exit 1
exec "$HERE/.venv/bin/python" "$HERE/main.py" "$@"
