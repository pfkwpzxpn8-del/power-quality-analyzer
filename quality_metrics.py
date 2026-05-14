"""
质量指标计算模块
计算电源测试数据的核心质量指标:
  均值、标准差、极差、CPK、不良率、合格率
"""

import numpy as np
import pandas as pd
from scipy import stats


class QualityMetrics:
    """电源测试数据质量指标计算器"""

    def __init__(self, data: pd.Series, usl: float, lsl: float):
        """
        data  : 测试值序列
        usl   : 规格上限 (Upper Spec Limit)
        lsl   : 规格下限 (Lower Spec Limit)
        """
        self.data = data.dropna()
        self.usl = usl
        self.lsl = lsl
        self.n = len(self.data)
        self._calculate()

    def _calculate(self):
        d = self.data
        self.mean_val = float(d.mean())           # 均值
        self.std_val = float(d.std(ddof=1))       # 样本标准差
        self.range_val = float(d.max() - d.min())  # 极差
        self.min_val = float(d.min())
        self.max_val = float(d.max())
        self.median_val = float(d.median())        # 中位数

        # 合格/不合格判定
        self.defect_mask = (d < self.lsl) | (d > self.usl)
        self.defect_count = int(self.defect_mask.sum())
        self.pass_count = self.n - self.defect_count

        self.defect_rate = self.defect_count / self.n       # 不良率
        self.yield_rate = self.pass_count / self.n           # 合格率

        # CPK - 制程能力指数
        # Cpk = min((USL - μ) / (3σ), (μ - LSL) / (3σ))
        if self.std_val > 0:
            self.cpu = (self.usl - self.mean_val) / (3 * self.std_val)
            self.cpl = (self.mean_val - self.lsl) / (3 * self.std_val)
            self.cpk = min(self.cpu, self.cpl)
        else:
            self.cpu = self.cpl = self.cpk = float("inf")

        # CP - 制程精度
        self.cp = (self.usl - self.lsl) / (6 * self.std_val) if self.std_val > 0 else float("inf")

        # 偏移度 k = |μ - T| / ((USL - LSL) / 2)，T 为规格中心
        self.target = (self.usl + self.lsl) / 2
        self.k = abs(self.mean_val - self.target) / ((self.usl - self.lsl) / 2) if self.usl != self.lsl else 0

    def summary(self) -> dict:
        """返回指标汇总字典"""
        return {
            "样本数": self.n,
            "均值(V)": round(self.mean_val, 4),
            "标准差(V)": round(self.std_val, 4),
            "极差(V)": round(self.range_val, 4),
            "最小值(V)": round(self.min_val, 4),
            "最大值(V)": round(self.max_val, 4),
            "中位数(V)": round(self.median_val, 4),
            "规格下限(V)": self.lsl,
            "规格上限(V)": self.usl,
            "规格中心(V)": self.target,
            "不良数量": self.defect_count,
            "合格数量": self.pass_count,
            "不良率(%)": round(self.defect_rate * 100, 2),
            "合格率(%)": round(self.yield_rate * 100, 2),
            "CP": round(self.cp, 4),
            "CPK": round(self.cpk, 4),
            "偏移度k": round(self.k, 4),
        }

    def print_report(self):
        """打印控制台质量报告"""
        s = self.summary()
        print("\n" + "=" * 50)
        print("          电源测试数据质量分析报告")
        print("=" * 50)
        print(f"  样本数量      : {s['样本数']}")
        print(f"  均值          : {s['均值(V)']} V")
        print(f"  标准差        : {s['标准差(V)']} V")
        print(f"  极差          : {s['极差(V)']} V")
        print(f"  最小值 / 最大值: {s['最小值(V)']} / {s['最大值(V)']} V")
        print(f"  中位数        : {s['中位数(V)']} V")
        print(f"  规格范围      : {s['规格下限(V)']} ~ {s['规格上限(V)']} V")
        print("-" * 50)
        print(f"  合格数量      : {s['合格数量']}")
        print(f"  不良数量      : {s['不良数量']}")
        print(f"  合格率        : {s['合格率(%)']}%")
        print(f"  不良率        : {s['不良率(%)']}%")
        print("-" * 50)
        print(f"  CP  (制程精度)   : {s['CP']}")
        print(f"  CPK (制程能力)   : {s['CPK']}")
        print(f"  偏移度 k        : {s['偏移度k']}")

        # CPK 等级判定
        if self.cpk >= 1.33:
            grade = "A级 - 制程能力充足"
        elif self.cpk >= 1.00:
            grade = "B级 - 制程能力尚可，需持续监控"
        elif self.cpk >= 0.67:
            grade = "C级 - 制程能力不足，需改善"
        else:
            grade = "D级 - 制程能力严重不足，立即改善"
        print(f"  CPK 等级判定   : {grade}")
        print("=" * 50)

    def get_cpk_grade(self) -> str:
        """返回 CPK 等级"""
        if self.cpk >= 1.67:
            return "A+级 - 制程能力优秀"
        elif self.cpk >= 1.33:
            return "A级 - 制程能力充足"
        elif self.cpk >= 1.00:
            return "B级 - 制程能力尚可"
        elif self.cpk >= 0.67:
            return "C级 - 制程能力不足"
        else:
            return "D级 - 制程能力严重不足"
