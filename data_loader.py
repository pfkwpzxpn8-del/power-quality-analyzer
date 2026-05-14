"""
电源测试数据加载模块
支持 CSV 和 Excel 格式，自动检测编码，统一输出 DataFrame
"""

import pandas as pd
from pathlib import Path


def load_test_data(file_path: str) -> pd.DataFrame:
    """读取测试数据文件，返回标准化的 DataFrame

    要求数据文件包含列: 样品编号, 测试值(V), 备注(可选)
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"文件不存在: {file_path}")

    ext = path.suffix.lower()

    if ext == ".csv":
        # 尝试常见编码
        for enc in ["utf-8-sig", "utf-8", "gbk", "gb2312"]:
            try:
                df = pd.read_csv(file_path, encoding=enc)
                break
            except (UnicodeDecodeError, UnicodeError):
                continue
        else:
            raise ValueError("无法识别CSV文件编码，请转为UTF-8后重试")
    elif ext in (".xlsx", ".xls"):
        df = pd.read_excel(file_path)
    else:
        raise ValueError(f"不支持的文件格式: {ext}，请使用 .csv / .xlsx / .xls")

    # 列名标准化：去除两端空格
    df.columns = df.columns.str.strip()

    # 检测并映射常见列名
    col_map = {}
    for col in df.columns:
        low = col.lower()
        if "编号" in low or "id" in low or "样品" in low or "sample" in low:
            col_map[col] = "样品编号"
        elif "测试" in low or "电压" in low or "value" in low or "v" == low or "值" in low:
            col_map[col] = "测试值(V)"
        elif "备注" in low or "remark" in low or "note" in low:
            col_map[col] = "备注"

    if col_map:
        df = df.rename(columns=col_map)

    # 确保必要的列存在
    if "测试值(V)" not in df.columns:
        raise ValueError(
            "数据文件中未找到测试值列，请确保包含'测试值(V)'或类似列名"
        )

    # 清洗数据：移除空值行
    before = len(df)
    df = df.dropna(subset=["测试值(V)"])
    if len(df) < before:
        print(f"  已移除 {before - len(df)} 行空值数据")

    # 确保数值类型
    df["测试值(V)"] = pd.to_numeric(df["测试值(V)"], errors="coerce")
    df = df.dropna(subset=["测试值(V)"])

    print(f"  成功加载 {len(df)} 条测试数据")
    return df
