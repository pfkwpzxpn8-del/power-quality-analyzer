"""
异常检测模块
自动识别超出规格上限/下限的异常数据点，并标记
"""

import pandas as pd
import numpy as np


def detect_anomalies(df: pd.DataFrame, usl: float, lsl: float,
                     value_col: str = None) -> pd.DataFrame:
    """检测并标记超出规格范围的数据点

    参数
    ----
    df        : DataLoader 返回的 DataFrame（含 Voltage / Current 等标准列）
    usl, lsl  : 规格上限 / 规格下限
    value_col : 要检测的测量列。缺省自动识别：优先标准列 "Voltage"，
                兼容旧列名 "测试值(V)"。
                检测电流传 value_col="Current"，检测谐波传 value_col="THD" 等。

    返回 df 副本，新增列:
      判定结果  : "合格" / "不合格"
      异常类型  : "正常" / "超上限" / "超下限"
      偏差量(V) : 偏离最近规格限的数值
    """
    if value_col is None:                                  # 自动识别测量列
        value_col = "Voltage" if "Voltage" in df.columns else "测试值(V)"
    if value_col not in df.columns:
        raise KeyError(
            f"value_col={value_col!r} 不存在于 DataFrame，可用列: {list(df.columns)}"
        )

    result = df.copy()
    values = result[value_col]

    # 判定
    result["判定结果"] = values.apply(
        lambda v: "不合格" if (v < lsl or v > usl) else "合格"
    )

    # 异常类型
    def classify(v):
        if v > usl:
            return "超上限"
        elif v < lsl:
            return "超下限"
        return "正常"

    result["异常类型"] = values.apply(classify)

    # 偏差量: 超上限 = 实际值 - USL, 超下限 = LSL - 实际值
    def deviation(v, anomaly_type):
        if anomaly_type == "超上限":
            return round(v - usl, 4)
        elif anomaly_type == "超下限":
            return round(lsl - v, 4)
        return 0.0

    result["偏差量(V)"] = result.apply(
        lambda row: deviation(row[value_col], row["异常类型"]), axis=1
    )

    return result


def get_anomaly_summary(df: pd.DataFrame) -> dict:
    """返回异常数据统计摘要"""
    total = len(df)
    defect = int((df["判定结果"] == "不合格").sum())
    over_upper = int((df["异常类型"] == "超上限").sum())
    over_lower = int((df["异常类型"] == "超下限").sum())

    return {
        "总样本数": total,
        "不良数": defect,
        "不良率(%)": round(defect / total * 100, 2) if total else 0,
        "超上限数": over_upper,
        "超下限数": over_lower,
    }


def get_anomaly_details(df: pd.DataFrame) -> pd.DataFrame:
    """返回仅包含异常数据的明细表"""
    return df[df["判定结果"] == "不合格"].sort_values(
        by="偏差量(V)", key=abs, ascending=False
    )
