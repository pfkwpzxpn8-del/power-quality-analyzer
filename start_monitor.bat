@echo off
rem ============================================================
rem  实时数据质量监测 - Windows 一键启动
rem  激活虚拟环境并运行 monitor.py，每隔 60 秒扫描 data/ 文件夹
rem  （修改 config.py 的 MONITOR_INTERVAL 可调整扫描间隔）
rem ============================================================
chcp 65001 >nul
cd /d "%~dp0"
call venv\Scripts\activate.bat
python monitor.py %*
pause
