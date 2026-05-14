"""
异常检测模块
自动识别超出规格上限/下限的异常数据点，并标记
"""

import pandas as pd
import numpy as np


def detect_anomalies(df: pd.DataFrame, usl: float, lsl: float,
                     value_col: str = "测试值(V)") -> pd.DataFrame:
    """检测并标记超出规格范围的数据点

    返回 df 副本，新增列:
      判定结果  : "合格" / "不合格"
      异常类型  : "正常" / "超上限" / "超下限"
      偏差量(V) : 偏离最近规格限的电压值
    """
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
