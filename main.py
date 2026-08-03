"""
Power Quality Analyzer - 电源测试数据质量分析系统 主程序
长城电源质量助理工程师面试展示项目

运行方式:
    python main.py                       # 演示模式（自动生成模拟数据）
    python main.py 数据.csv              # 加载真实产线数据
    python main.py 数据.csv --mapping "电压值=Voltage, 电流值=Current"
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
                 column_mapping: dict | None = None):
    """执行完整的质量分析流程

    file_path 为 None → 演示模式，由 DataLoader 自动生成模拟数据。
    """
    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)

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
    hist_path = generate_histogram(df["Voltage"], usl, lsl, OUTPUT_DIR)
    trend_path = generate_trend_chart(df, usl, lsl, batch_size=20, output_dir=OUTPUT_DIR)

    # ========== 5. 生成报告 ==========
    print("\n[5/5] 生成 HTML 报告...")
    report_path = generate_html_report(
        metrics_summary=metrics.summary(),
        anomaly_df=anomaly_details,
        histogram_path=hist_path,
        trend_path=trend_path,
        raw_df=df,
        output_dir=OUTPUT_DIR,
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


if __name__ == "__main__":
    print("=" * 50)
    print("  Power Quality Analyzer - 电源测试数据质量分析系统")
    print("  长城电源 质量助理工程师 面试展示项目")
    print("=" * 50)

    # 命令行参数：位置参数为数据文件，--mapping 指定列名映射
    argv = sys.argv[1:]
    mapping = {}
    while "--mapping" in argv:
        i = argv.index("--mapping")
        for pair in argv.pop(i + 1).split(","):
            if "=" in pair:
                k, v = pair.split("=", 1)
                mapping[k.strip()] = v.strip()
        argv.pop(i)

    data_file = argv[0] if argv else None   # None → 演示模式

    # 产品规格 — 12V电源
    USL = 12.2   # 规格上限
    LSL = 11.8   # 规格下限
    print(f"  产品规格: {LSL}V ~ {USL}V (12V电源)")

    # 允许交互式选择（仅演示模式/无参数时）
    if not data_file:
        choice = input(
            "\n请选择:\n"
            "  [1] 使用演示数据（自动生成，向领导展示推荐）\n"
            "  [2] 重新生成模拟数据文件\n"
            "  [3] 输入真实数据文件路径\n"
            "请输入选项 (1/2/3): "
        ).strip()
        if choice == "2":
            data_file = generate_sample_data("test_data.csv")
        elif choice == "3":
            custom = input("请输入数据文件路径: ").strip()
            data_file = custom if Path(custom).exists() else None
            if data_file is None:
                print(f"文件不存在: {custom}，回退到演示模式")

    # 执行分析
    run_analysis(data_file, USL, LSL, column_mapping=mapping)
