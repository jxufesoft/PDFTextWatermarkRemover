@echo off
rem PDF通用文字水印去除工具 —— Windows 启动脚本
setlocal
cd /d "%~dp0"

if exist "%~dp0.venv\Scripts\pythonw.exe" (
    start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0main.py"
    exit /b 0
)
if exist "%~dp0.venv\Scripts\python.exe" (
    start "" "%~dp0.venv\Scripts\python.exe" "%~dp0main.py"
    exit /b 0
)

echo [run] 未找到运行环境，尝试自动初始化……
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 "%~dp0bootstrap.py" || goto :error
) else (
    python "%~dp0bootstrap.py" || goto :error
)
if exist "%~dp0.venv\Scripts\pythonw.exe" (
    start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0main.py"
) else (
    start "" "%~dp0.venv\Scripts\python.exe" "%~dp0main.py"
)
exit /b 0

:error
echo [run] 环境初始化失败，请查看上面的错误信息。
pause
exit /b 1
