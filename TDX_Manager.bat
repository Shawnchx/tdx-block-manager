@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

title TongDaXin Block Manager

set "SCRIPT_DIR=%~dp0"
set "SCRIPT_DIR=%SCRIPT_DIR:~0,-1%"
set "CONFIG_FILE=%SCRIPT_DIR%\.tdx_path"

:: ===== check python ========================================
:check_env
cls
echo ============================================================
echo         TongDaXin Block Manager - 通达信板块管理器
echo ============================================================
echo.

python --version >nul 2>&1
if errorlevel 1 goto :no_python
goto :check_textual

:no_python
echo [错误] 未找到 Python！
echo 请安装 Python 3.8+: https://www.python.org/downloads/
echo 安装时务必勾选 "Add Python to PATH"。
echo.
pause
exit /b 1

:check_textual
python -c "import textual" >nul 2>&1
if errorlevel 1 goto :install_textual
goto :select_path

:install_textual
echo [信息] 首次运行，安装 Textual 框架...
echo.
pip install textual
if errorlevel 1 goto :pip_failed
echo Textual 安装成功！
timeout /t 2 >nul
goto :select_path

:pip_failed
echo.
echo 安装失败。请手动执行: pip install textual
pause
exit /b 1

:: ===== select TDX directory ===================================
:select_path
cls
echo ============================================================
echo         TongDaXin Block Manager - 通达信板块管理器
echo ============================================================
echo 脚本目录: %SCRIPT_DIR%
echo.

python --version

echo.
echo [1] 使用当前目录
echo [2] 手动输入路径
echo [3] 使用上次保存的路径
echo.

set /p "path_choice=请选择 (1/2/3): "

if "%path_choice%"=="1" set "TDX_PATH=%SCRIPT_DIR%"

if "%path_choice%"=="2" (
    echo.
    set /p "TDX_PATH=请输入路径: "
    if "!TDX_PATH!"=="" goto :select_path
)

if "%path_choice%"=="3" (
    if exist "%CONFIG_FILE%" (
        set /p TDX_PATH=<"%CONFIG_FILE%"
        if not exist "!TDX_PATH!\blocknew.cfg" (
            echo.
            echo 保存的路径无效 - 未找到 blocknew.cfg。
            pause
            goto :select_path
        )
    ) else (
        echo.
        echo 未找到上次保存的路径。
        pause
        goto :select_path
    )
)

if "%TDX_PATH%"=="" goto :select_path

echo %TDX_PATH%>"%CONFIG_FILE%"
cd /d "%SCRIPT_DIR%"

:: ===== main menu =============================================
:main_menu
cls

echo ============================================================
echo         TongDaXin Block Manager - 通达信板块管理器
echo ============================================================
echo  目标目录: %TDX_PATH%
echo ------------------------------------------------------------
python batch_helper.py overview "%TDX_PATH%"
echo ------------------------------------------------------------
echo  [1] TUI界面   - 图形化管理器
echo  [2] 扫描诊断  - 检测CFG空洞/异常
echo  [3] 软修复    - 清理空洞记录
echo  [4] 硬修复    - 压缩CFG + 清理孤儿.blk
echo  [5] 统计信息  - 详细板块分布
echo.
echo  [P] 切换通达信版本目录
echo  [Q] 退出
echo ============================================================
echo.

set /p "menu_choice=请选择 (1-5, P, Q): "

if "%menu_choice%"=="1" goto :launch_tui
if "%menu_choice%"=="2" goto :scan_cfg
if "%menu_choice%"=="3" goto :fix_cfg
if "%menu_choice%"=="4" goto :fix_hard
if "%menu_choice%"=="5" goto :show_stats
if /i "%menu_choice%"=="P" goto :select_path
if /i "%menu_choice%"=="Q" goto :exit_prog
goto :main_menu

:: ===== launch TUI ============================================
:launch_tui
cls
echo ============================================================
echo              启动 通达信板块管理器 TUI
echo ============================================================
echo.
echo  目标目录: %TDX_PATH%
echo.
echo  快捷键:
echo   方向键 = 导航    空格 = 选中/取消
echo   D = 批量删除        F2 = 重命名
echo   F3 = 合并           F4 = 删除单个
echo   F8 = 新建板块       F5 = 刷新
echo   / = 搜索           S = 统计
echo   C = 复制股票       M = 移动股票
echo.
pause

python blocknew_tui.py "%TDX_PATH%"

echo.
pause
goto :main_menu

:: ===== scan CFG ==============================================
:scan_cfg
cls
echo ============================================================
echo                   CFG 诊断扫描
echo ============================================================
echo.

python clean_blocks.py "%TDX_PATH%" scan

echo.
echo -----------------------------------------------------------
echo  图例说明:
echo    [空洞] 全零记录   - 占用空间但不可见
echo    [异常] 有ID无名   - 导致通达信显示空白占位
echo    [孤儿] 无CFG记录  - 通达信无法识别
echo.
pause
goto :main_menu

:: ===== soft fix ==============================================
:fix_cfg
cls
echo ============================================================
echo                   CFG 软修复 - 清理空洞
echo ============================================================
echo.
echo  操作内容:
echo    1. 备份 blocknew.cfg 和 blocknew.clr
echo    2. 清理有ID无名称的记录（置零）
echo    3. 保留所有 .blk 文件不动
echo.
echo  备份位置: %TDX_PATH%\_blocknew_backup\
echo.

set /p "confirm=确认执行? (Y/N): "
if /i not "%confirm%"=="Y" goto :main_menu

python clean_blocks.py "%TDX_PATH%" fix

echo.
echo 完成！备份已保存到 _blocknew_backup。
echo.
pause
goto :main_menu

:: ===== hard fix ==============================================
:fix_hard
cls
echo ============================================================
echo                   硬修复 - 压缩CFG
echo ============================================================
echo.
echo  注意：该操作将完全重建 CFG 文件！
echo.
echo  操作内容:
echo    1. 备份所有文件到 _blocknew_backup
echo    2. 移除所有全零记录（压缩CFG）
echo    3. 将孤儿 .blk 文件移至备份目录
echo    4. 仅保留有效记录
echo.
echo  目标目录: %TDX_PATH%
echo.

set /p "confirm=确认执行? (Y/N): "
if /i not "%confirm%"=="Y" goto :main_menu

python clean_blocks.py "%TDX_PATH%" fix-hard

echo.
echo 完成！备份已保存到 _blocknew_backup。
echo.
pause
goto :main_menu

:: ===== stats =================================================
:show_stats
cls
echo ============================================================
echo                   详细统计信息
echo ============================================================
echo.

python batch_helper.py stats "%TDX_PATH%"

echo.
pause
goto :main_menu

:: ===== exit ==================================================
:exit_prog
cls
echo ============================================================
echo           感谢使用 通达信板块管理器
echo ============================================================
echo.
echo  再见！
echo.
timeout /t 2 >nul
exit /b 0
