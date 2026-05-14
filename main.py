"""
Power Quality Analyzer - 电源测试数据质量分析系统 主程序
长城电源质量助理工程师面试展示项目

运行方式: python main.py
或指定文件: python main.py test_data.csv
"""

import sys
from pathlib import Path

from data_loader import load_test_data
from quality_metrics import QualityMetrics
from anomaly_detection import detect_anomalies, get_anomaly_summary, get_anomaly_details
from chart_generator import generate_histogram, generate_trend_chart
from report_generator import generate_html_report

# 默认输出目录
OUTPUT_DIR = "./output"


def run_analysis(file_path: str, usl: float = 12.2, lsl: float = 11.8):
    """执行完整的质量分析流程"""
    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)

    # ========== 1. 加载数据 ==========
    print("\n[1/5] 加载测试数据...")
    df = load_test_data(file_path)

    # ========== 2. 质量指标计算 ==========
    print("\n[2/5] 计算质量指标...")
    metrics = QualityMetrics(df["测试值(V)"], usl=usl, lsl=lsl)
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
    hist_path = generate_histogram(df["测试值(V)"], usl, lsl, OUTPUT_DIR)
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
    """生成模拟测试数据（200条12V电源输出电压数据）"""
    import numpy as np
    import pandas as pd

    np.random.seed(42)
    n_total = 200
    n_normal = int(n_total * 0.95)   # 190条正常
    n_anomaly = n_total - n_normal   # 10条异常

    # 正常数据：均值12.0V，标准差0.05V（合格范围11.8~12.2V）
    normal_data = np.random.normal(loc=12.0, scale=0.05, size=n_normal)

    # 异常数据：一半超上限(>12.2V)，一半超下限(<11.8V)
    n_over = n_anomaly // 2
    n_under = n_anomaly - n_over
    over_data = np.random.uniform(12.21, 12.40, size=n_over)
    under_data = np.random.uniform(11.60, 11.79, size=n_under)
    anomaly_data = np.concatenate([over_data, under_data])

    # 合并并打乱顺序
    all_data = np.concatenate([normal_data, anomaly_data])
    np.random.shuffle(all_data)

    # 构建 DataFrame
    df = pd.DataFrame({
        "样品编号": [f"PSU-{i + 1:04d}" for i in range(n_total)],
        "测试值(V)": [round(v, 4) for v in all_data],
        "备注": ["" for _ in range(n_total)],
    })

    # 为异常数据添加备注
    for i, val in enumerate(all_data):
        if val > 12.2:
            df.at[i, "备注"] = "异常：超规格上限"
        elif val < 11.8:
            df.at[i, "备注"] = "异常：低于规格下限"

    # 按样品编号重新排序
    df = df.sort_values("样品编号").reset_index(drop=True)

    df.to_csv(output_path, index=False, encoding="utf-8-sig")
    print(f"  模拟数据已生成: {output_path}")
    print(f"    总样本: {n_total} | 正常: {n_normal} | 异常: {n_anomaly}")
    return output_path


if __name__ == "__main__":
    print("=" * 50)
    print("  Power Quality Analyzer - 电源测试数据质量分析系统")
    print("  长城电源 质量助理工程师 面试展示项目")
    print("=" * 50)

    # 确定输入文件
    if len(sys.argv) > 1:
        data_file = sys.argv[1]
    else:
        # 默认使用模拟数据
        default_file = "test_data.csv"
        if not Path(default_file).exists():
            print(f"\n未找到 {default_file}，正在生成模拟测试数据...")
            generate_sample_data(default_file)
        data_file = default_file
        print(f"\n使用数据文件: {data_file}")

    # 产品规格 — 12V电源
    USL = 12.2   # 规格上限
    LSL = 11.8   # 规格下限

    print(f"  产品规格: {LSL}V ~ {USL}V (12V电源)")

    # 允许交互式选择文件
    if len(sys.argv) <= 1:
        choice = input(
            "\n请选择:\n"
            "  [1] 使用默认数据文件 (test_data.csv)\n"
            "  [2] 重新生成模拟数据\n"
            "  [3] 输入自定义文件路径\n"
            "请输入选项 (1/2/3): "
        ).strip()

        if choice == "2":
            data_file = generate_sample_data("test_data.csv")
        elif choice == "3":
            custom = input("请输入数据文件路径: ").strip()
            if Path(custom).exists():
                data_file = custom
            else:
                print(f"文件不存在: {custom}，回退到默认数据")
                if not Path(data_file).exists():
                    data_file = generate_sample_data(data_file)
        elif choice not in ("1", ""):
            print("无效选项，使用默认数据")

    # 执行分析
    run_analysis(data_file, USL, LSL)
