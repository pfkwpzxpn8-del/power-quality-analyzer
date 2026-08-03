@echo off
rem ============================================================
rem  电源质量实时监测系统 - Web 服务一键启动
rem  激活虚拟环境并运行 app.py（默认 http://0.0.0.0:5000）
rem  局域网访问需先放行防火墙 5000 端口，见 DEPLOY.md
rem ============================================================
chcp 65001 >nul
cd /d "%~dp0"
call venv\Scripts\activate.bat
python app.py
pause
