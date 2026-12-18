#!/usr/bin/env bash
# ============================================================
# 构建 macOS 应用（.app + .dmg）
# 需要在 macOS 上运行，依赖：Python 3.9+、Xcode Command Line Tools
# 用法：bash packaging/macos/build_macos.sh [版本号]
# ============================================================
set -euo pipefail

VERSION="1.0.0"
if [ $# -ge 1 ]; then VERSION="$1"; fi
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
cd "$ROOT"

PYTHON_BIN="${PYTHON:-}"
if [ -z "$PYTHON_BIN" ]; then PYTHON_BIN="python3"; fi

echo "[build] 安装依赖..."
"$PYTHON_BIN" -m pip install --upgrade pip wheel
"$PYTHON_BIN" -m pip install -r requirements.txt -r requirements-dev.txt

echo "[build] 生成图标..."
QT_QPA_PLATFORM=offscreen "$PYTHON_BIN" packaging/make_icons.py

echo "[build] 生成 .icns..."
ICONSET="packaging/assets/app.iconset"
rm -rf "$ICONSET"
mkdir -p "$ICONSET"
for size in 16 32 128 256 512; do
    sips -z "$size" "$size" packaging/assets/app-512.png --out "$ICONSET/icon_"$size"x"$size".png" >/dev/null
    double=$((size * 2))
    sips -z "$double" "$double" packaging/assets/app-512.png --out "$ICONSET/icon_"$size"x"$size"@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o packaging/assets/watermark-remover.icns

echo "[build] PyInstaller 打包..."
"$PYTHON_BIN" -m PyInstaller packaging/watermark-remover.spec --noconfirm --clean

echo "[build] 组装 .app..."
APP_DIR="dist/watermark-remover.app"
rm -rf "$APP_DIR"
mkdir -p "$APP_DIR/Contents/MacOS" "$APP_DIR/Contents/Resources"
cp "dist/watermark-remover" "$APP_DIR/Contents/MacOS/watermark-remover"
chmod +x "$APP_DIR/Contents/MacOS/watermark-remover"
cp packaging/assets/watermark-remover.icns "$APP_DIR/Contents/Resources/app.icns"

cat > "$APP_DIR/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key>
    <string>PDF通用文字水印去除工具</string>
    <key>CFBundleDisplayName</key>
    <string>PDF通用文字水印去除工具</string>
    <key>CFBundleIdentifier</key>
    <string>com.watermark.remover</string>
    <key>CFBundleVersion</key>
    <string>$VERSION</string>
    <key>CFBundleShortVersionString</key>
    <string>$VERSION</string>
    <key>CFBundleExecutable</key>
    <string>watermark-remover</string>
    <key>CFBundleIconFile</key>
    <string>app.icns</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>NSHighResolutionCapable</key>
    <true/>
    <key>LSApplicationCategoryType</key>
    <string>public.app-category.productivity</string>
</dict>
</plist>
PLIST

echo "[build] 生成 DMG..."
DMG="dist/watermark-remover-$VERSION.dmg"
rm -f "$DMG"
hdiutil create -volname "watermark-remover" -srcfolder "$APP_DIR" -ov -format UDZO "$DMG"

echo "[build] 完成：$DMG"
