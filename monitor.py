"""
实时数据质量监测脚本
=====================
每隔 MONITOR_INTERVAL 秒扫描 data/ 文件夹：
  - 记录 data/ 下所有文件的修改时间戳（快照）
  - 发现文件变化（新增文件 / 文件被更新）→ 自动执行一次完整分析（复用 main.run_analysis）
  - data/ 为空 → 不分析，仅打印 "等待数据..."

用法：
    python monitor.py                  # 启动监控（间隔取 config.MONITOR_INTERVAL，默认 60 秒）
    python monitor.py --interval 10    # 临时指定扫描间隔（秒，下限 5 秒）

与手动运行 main.py 完全兼容：监控只是"检测到变化自动调用一次分析"，原功能不受影响。
"""

from __future__ import annotations

import os
import sys
import time
from datetime import datetime

# 保证从任意目录启动都能 import 同目录的 main / config
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 复用 main.py 的分析函数与目录常量（monitor.py 与 main.py 同目录）
from main import run_analysis, DATA_DIR, pick_latest_data_file, get_data_dirs, ensure_data_dirs

# 默认监控间隔（秒）：config.py 未配置 MONITOR_INTERVAL 时使用
DEFAULT_INTERVAL = 60
# 扫描间隔下限（秒），避免过频扫描造成性能浪费
MIN_INTERVAL = 5


def _log(msg: str) -> None:
    """带时间戳的日志输出，例如：[2026-08-03 15:30:00] 检测到新数据，开始分析...

    flush=True：输出被重定向到日志文件时也立即写入，方便产线实时查看。
    """
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)


def scan_snapshot() -> dict:
    """扫描所有数据目录下的文件，返回 {完整路径: 修改时间戳} 快照（用于对比变化）

    用完整路径作 key，避免不同目录下同名文件互相干扰。
    """
    snap = {}
    for d in get_data_dirs():
        if not d.exists():
            continue
        for p in d.iterdir():
            if p.is_file():
                snap[str(p)] = p.stat().st_mtime
    return snap


def analyze_once() -> None:
    """执行一次完整分析：自动读取 data/ 下最新 CSV/Excel，生成报告（含时间戳历史副本）"""
    latest = pick_latest_data_file()
    if latest is None:
        _log("data/ 下没有可分析的 CSV/Excel，跳过本次分析")
        return
    _log(f"正在分析最新数据文件: {latest.name} ...")
    run_analysis(str(latest), report_name="quality_report.html")


def main() -> None:
    # ---- 读取监控间隔：命令行 --interval > config.MONITOR_INTERVAL > 默认 60 ----
    interval = DEFAULT_INTERVAL
    if "--interval" in sys.argv:
        i = sys.argv.index("--interval")
        interval = max(int(sys.argv[i + 1]), MIN_INTERVAL)
    else:
        try:
            import config
            interval = max(int(getattr(config, "MONITOR_INTERVAL", DEFAULT_INTERVAL)),
                           MIN_INTERVAL)
        except Exception:
            interval = DEFAULT_INTERVAL

    ensure_data_dirs()
    _log(f"实时数据质量监测已启动 | 扫描间隔 {interval} 秒 | 监控目录: {[str(d) for d in get_data_dirs()]}")
    _log("（按 Ctrl+C 退出监控）")

    # 启动时若已有数据，立即分析一次，避免等待第一个扫描周期
    if pick_latest_data_file() is not None:
        _log("检测到已有数据，立即执行首次分析...")
        try:
            analyze_once()
            _log("首次分析完成。")
        except Exception as exc:
            _log(f"首次分析失败: {exc}（继续监控）")
    else:
        _log("等待数据...")

    last_snapshot = scan_snapshot()

    # ---- 主监控循环：每隔 interval 秒扫描一次 ----
    while True:
        time.sleep(interval)
        snapshot = scan_snapshot()

        # 对比快照：新增文件 / 文件修改时间变化 都算"数据变化"
        changes = []
        for name, mtime in snapshot.items():
            if name not in last_snapshot:
                changes.append(f"新增:{name}")
            elif last_snapshot[name] != mtime:
                changes.append(f"更新:{name}")

        if changes:
            _log(f"检测到新数据，开始分析... 变化: {'，'.join(changes)}")
            try:
                analyze_once()
                _log("分析完成，报告已更新。")
            except Exception as exc:
                _log(f"分析失败: {exc}（继续监控）")
            last_snapshot = snapshot
        elif not snapshot:
            _log("等待数据...")
        else:
            _log("未检测到数据变化，继续监控...")


if __name__ == "__main__":
    main()
