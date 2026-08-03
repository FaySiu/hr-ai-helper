@echo off
chcp 65001 >nul
cd /d "%~dp0"

REM ---- 探测 Python 解释器（优先 python，其次 py 启动器）----
where python >nul 2>nul
if %errorlevel%==0 (
  set "PY=python"
) else (
  where py >nul 2>nul
  if %errorlevel%==0 (
    set "PY=py"
  ) else (
    echo ============================================
    echo  未检测到 Python。请先安装 Python 3.8+ 并勾选
    echo  "Add Python to PATH"，再双击本文件启动。
    echo ============================================
    pause
    exit /b 1
  )
)

echo 正在启动「人力行政 AI 小助手」邮件代发服务……
echo （关闭此窗口即停止服务；启动后保持窗口打开）
echo.
"%PY%" serve.py
pause
