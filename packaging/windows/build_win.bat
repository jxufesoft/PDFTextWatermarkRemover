@echo off
rem ============================================================
rem  构建 Windows 单文件 exe，并尝试用 Inno Setup 生成安装程序
rem  需要：Python 3.9+（含 pip）、PyInstaller；可选 Inno Setup 6 (ISCC.exe)
rem ============================================================
setlocal enabledelayedexpansion
cd /d "%~dp0..\.."

where py >nul 2>nul
if %errorlevel%==0 (set PY=py -3) else (set PY=python)

echo [build] 安装依赖...
%PY% -m pip install --upgrade pip wheel
%PY% -m pip install -r requirements.txt -r requirements-dev.txt || goto :error

echo [build] 生成图标...
%PY% packaging\make_icons.py || goto :error

echo [build] PyInstaller 打包...
%PY% -m PyInstaller packaging\watermark-remover.spec --noconfirm --clean || goto :error

if exist "dist\watermark-remover.exe" (
    echo [build] 已生成 dist\watermark-remover.exe
) else (
    echo [build] 打包失败：未找到 dist\watermark-remover.exe
    goto :error
)

set ISCC=
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe
if not "%ISCC%"=="" (
    echo [build] 生成安装程序...
    "%ISCC%" /DMyVersion=1.0.0 packaging\windows\installer.iss || goto :error
) else (
    echo [build] 未找到 Inno Setup 6，跳过安装程序（可安装后重新运行本脚本，或直接分发 exe）。
)
echo [build] 完成。
exit /b 0

:error
echo [build] 构建失败。
exit /b 1
