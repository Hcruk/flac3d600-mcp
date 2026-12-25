@echo off
setlocal
pushd "%~dp0" || exit /b 1
chcp 65001 >nul
set "PYTHONDONTWRITEBYTECODE=1"
set "action=%~1"
if not defined action (
  echo 1. 安装    2. 检查    3. 从本包更新    4. 卸载    5. 退出
  choice /c 12345 /n /m "请选择操作 [1-5] "
  if errorlevel 5 goto done
  if errorlevel 4 (set "action=uninstall") else if errorlevel 3 (set "action=update") else if errorlevel 2 (set "action=check") else (set "action=install")
)
if /i "%action%"=="uninstall" (
  choice /c YN /n /m "解除服务注册并清理安装文件，保留模型。确认 [Y/N] "
  if errorlevel 2 goto done
)
if exist "runtime.json" goto portable
if exist "runtime" goto portable
for %%P in ("py -3.13" "py -3.12" "python") do (
  %%~P -c "import sys,struct;sys.exit(not(sys.version_info >= (3,12) and struct.calcsize('P')==8))" >nul 2>&1
  if not errorlevel 1 (
    %%~P -B -X utf8 manage.py "%action%"
    if errorlevel 1 goto fail
    goto done
  )
)
echo 未找到 64 位 Python 3.12 或更新版本，请让安装助手检查。
goto fail
:portable
if not exist "runtime\python.exe" goto broken
if not exist "runtime.json" goto broken
"runtime\python.exe" -B -X utf8 manage.py "%action%"
if errorlevel 1 goto fail
goto done
:broken
echo 便携版文件不完整，请完整解压并校验安装包。
:fail
popd
if "%~1"=="" pause
exit /b 1
:done
popd
if "%~1"=="" pause
exit /b 0
