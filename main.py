"""
Power Quality Analyzer - 电源测试数据质量分析系统 主程序

运行方式:
    python main.py                       # 自动读取 data/ 目录内最新 CSV/Excel；目录为空则演示模式
    python main.py 数据.csv              # 显式指定文件
    python main.py 数据.csv --mapping "电压值=Voltage, 电流值=Current"
    python main.py --output 我的报告.html  # 自定义报告文件名（默认 quality_report.html）
"""

from __future__ import annotations   # 让 dict | None 等注解在 Python 3.8/3.9 下也可用

import sys
from pathlib import Path

from data_loader import DataLoader
from quality_metrics import QualityMetrics
from anomaly_detection import detect_anomalies, get_anomaly_summary, get_anomaly_details
from chart_generator import generate_histogram, generate_trend_chart
from report_generator import generate_html_report

# 默认输出目录
OUTPUT_DIR = "./output"


def run_analysis(file_path, usl: float = 12.2, lsl: float = 11.8,
                 column_mapping: dict | None = None,
                 report_name: str = "quality_report.html",
                 output_dir: str = "./output"):
    """执行完整的质量分析流程

    file_path   为 None → 演示模式，由 DataLoader 自动生成模拟数据。
    report_name 报告文件名（默认 quality_report.html），
                每次分析还会同时保存一份带时间戳的历史副本。
    output_dir  图表/报告的输出目录（Web 端可传临时目录实现任务隔离，默认 ./output）。
    """
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    # ========== 1. 加载数据（统一走 DataLoader）==========
    print("\n[1/5] 加载测试数据...")
    loader = DataLoader()
    df = loader.load_from_file(file_path, column_mapping=column_mapping)

    # ========== 2. 质量指标计算 ==========
    print("\n[2/5] 计算质量指标...")
    metrics = QualityMetrics(df["Voltage"], usl=usl, lsl=lsl)
    metrics.print_report()

    # ========== 3. 异常检测 ==========
    print("\n[3/5] 执行异常检测...")
    df_annotated = detect_anomalies(df, usl, lsl)
    anomaly_summary = get_anomaly_summary(df_annotated)
    anomaly_details = get_anomaly_details(df_annotated)

    print(f"  总样本: {anomaly_summary['总样本数']}")
    print(f"  不良数: {anomaly_summary['不良数']} ({anomaly_summary['不良率(%)']}%)")
    print(f"  超上限: {anomaly_summary['超上限数']}, 超下限: {anomaly_summary['超下限数']}")

    # ========== 4. 生成图表 ==========
    print("\n[4/5] 生成质量图表...")
    hist_path = generate_histogram(df["Voltage"], usl, lsl, output_dir)
    trend_path = generate_trend_chart(df, usl, lsl, batch_size=20, output_dir=output_dir)

    # ========== 5. 生成报告 ==========
    print("\n[5/5] 生成 HTML 报告...")
    report_path = generate_html_report(
        metrics_summary=metrics.summary(),
        anomaly_df=anomaly_details,
        histogram_path=hist_path,
        trend_path=trend_path,
        raw_df=df,
        output_dir=output_dir,
        report_name=report_name,
    )

    # ========== 完成 ==========
    print("\n" + "=" * 50)
    print("  分析完成！输出文件:")
    print(f"    HTML 报告 : {report_path}")
    print(f"    直方图     : {hist_path}")
    print(f"    趋势图     : {trend_path}")
    print("=" * 50)


def generate_sample_data(output_path: str = "test_data.csv"):
    """生成模拟测试数据（演示用），复用 generate_test_data.py"""
    from generate_test_data import generate_demo_data
    return generate_demo_data(output_path)


# 项目根目录
PROJECT_DIR = Path(__file__).resolve().parent

# 数据目录：Web 上传保存到 data/；config.EXTRA_DATA_DIRS 可追加其他产线数据目录
DATA_DIR = PROJECT_DIR / "data"


def get_data_dirs() -> list:
    """返回全部数据目录（data/ + config.EXTRA_DATA_DIRS 中配置的目录）"""
    dirs = [DATA_DIR]
    try:
        import config
        for name in getattr(config, "EXTRA_DATA_DIRS", []) or []:
            dirs.append(PROJECT_DIR / name)
    except Exception:
        pass
    return dirs


def ensure_data_dirs() -> None:
    """确保所有数据目录存在（不存在则创建）"""
    for d in get_data_dirs():
        d.mkdir(parents=True, exist_ok=True)


def pick_latest_data_file() -> Path | None:
    """扫描全部数据目录，返回最近修改的 CSV/Excel 文件；都没有则返回 None"""
    candidates = []
    for d in get_data_dirs():
        if not d.exists():
            continue
        for pattern in ("*.csv", "*.xlsx", "*.xls"):
            candidates.extend(d.glob(pattern))
    if not candidates:
        return None
    # 按文件修改时间取最新
    return max(candidates, key=lambda p: p.stat().st_mtime)


if __name__ == "__main__":
    print("=" * 50)
    print("  Power Quality Analyzer - 电源测试数据质量分析系统")
    print("=" * 50)

    # 命令行参数：位置参数为数据文件，--mapping 指定列名映射，--output 指定报告文件名
    argv = sys.argv[1:]
    mapping = {}
    report_name = "quality_report.html"
    while "--mapping" in argv:
        i = argv.index("--mapping")
        for pair in argv.pop(i + 1).split(","):
            if "=" in pair:
                k, v = pair.split("=", 1)
                mapping[k.strip()] = v.strip()
        argv.pop(i)
    if "--output" in argv:
        i = argv.index("--output")
        report_name = argv.pop(i + 1)
        argv.pop(i)

    data_file = argv[0] if argv else None   # 显式指定文件优先

    # 未指定文件 → 自动读取 data/ 目录内最新修改的 CSV/Excel；目录为空则演示模式
    if not data_file:
        ensure_data_dirs()
        latest = pick_latest_data_file()
        if latest:
            data_file = str(latest)
            print(f"  [自动识别] 读取数据目录最新文件: {latest}")
        else:
            print("  [演示模式] 数据目录为空，自动生成模拟数据。")
            print(f"              （把产线 CSV/Excel 放入 {[str(d) for d in get_data_dirs()]} 即可自动读取）")

    # 产品规格 — 12V电源
    USL = 12.2   # 规格上限
    LSL = 11.8   # 规格下限
    print(f"  产品规格: {LSL}V ~ {USL}V (12V电源)")

    # 执行分析
    run_analysis(data_file, USL, LSL, column_mapping=mapping, report_name=report_name)
