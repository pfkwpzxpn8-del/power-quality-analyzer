"""一键生成模拟测试数据（演示模式使用）

用法：
    python generate_test_data.py              # 直接生成 test_data.csv
或由 data_loader.DataLoader.load_demo_data() 自动调用。

生成数据为 12V 电源的 5 通道采样（电压/电流/谐波/频率/时间），
包含少量超限异常，用于向领导演示异常检测与图表功能。
"""

from data_loader import _build_demo_dataframe


def generate_demo_data(path: str = "test_data.csv") -> str:
    """生成含 电压/电流/谐波/频率/时间 的五通道模拟数据，返回文件路径"""
    df = _build_demo_dataframe()
    df.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"已生成模拟数据: {path}")
    print(f"  样本数: {len(df)} | 列: {list(df.columns)}")
    print("  （含电压/电流超限异常，供异常检测演示）")
    return path


if __name__ == "__main__":
    generate_demo_data("test_data.csv")
