#!/usr/bin/env bash
# ============================================================
#  实时数据质量监测 - Mac / Linux 一键启动
#  激活虚拟环境并运行 monitor.py，每隔 60 秒扫描 data/ 文件夹
#  （修改 config.py 的 MONITOR_INTERVAL 可调整扫描间隔）
#  用法：./start_monitor.sh            # 默认间隔 60 秒
#       ./start_monitor.sh --interval 10
# ============================================================
cd "$(dirname "$0")"
source venv/bin/activate
python monitor.py "$@"
