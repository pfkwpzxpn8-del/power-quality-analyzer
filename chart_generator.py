"""
图表生成模块
生成直方图（带规格线）和不良率趋势图
"""

import matplotlib
matplotlib.use("Agg")  # 非交互后端，避免弹窗
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import numpy as np
import pandas as pd
from pathlib import Path

# 中文字体设置：本地 Windows 用 SimHei/微软雅黑；Linux 服务器（Render/阿里云等）
# 用 Noto Sans CJK / WenQuanYi（需系统已安装）。运行时探测可用字体，避免图表中文变方块。
_CJK_FONT_CANDIDATES = [
    "SimHei",                  # Windows 黑体
    "Microsoft YaHei",         # Windows 微软雅黑
    "PingFang SC",             # macOS 苹方
    "Noto Sans CJK SC",        # Linux Noto 简体中文
    "Noto Sans SC",
    "WenQuanYi Micro Hei",     # Linux 文泉驿微米黑
    "WenQuanYi Zen Hei",
    "Source Han Sans SC",      # 思源黑体
]


def _setup_chinese_font() -> list:
    """探测并启用系统已安装的中文字体，返回启用的字体名列表（空 = 无中文字体）。"""
    available = {f.name for f in fm.fontManager.ttflist}
    chosen = [c for c in _CJK_FONT_CANDIDATES if c in available]
    if not chosen:                       # 无任何中文字体 → 退化为默认，仅日志提示
        print("  [字体] 警告: 未找到中文字体，图表中文可能显示为方块")
    else:
        print(f"  [字体] 使用中文字体: {chosen}")
    plt.rcParams["font.sans-serif"] = chosen + ["DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    return chosen


_setup_chinese_font()


def generate_histogram(data: pd.Series, usl: float, lsl: float,
                       output_dir: str = "./output") -> str:
    """生成带规格线的直方图，返回图片路径"""
    fig, ax = plt.subplots(figsize=(10, 6))

    values = data.dropna()
    n, bins, patches = ax.hist(values, bins=25, edgecolor="white",
                               color="steelblue", alpha=0.8)

    # 规格线
    ax.axvline(lsl, color="red", linestyle="--", linewidth=2, label=f"规格下限 LSL={lsl}V")
    ax.axvline(usl, color="red", linestyle="--", linewidth=2, label=f"规格上限 USL={usl}V")
    ax.axvline(values.mean(), color="green", linestyle="-", linewidth=1.5,
               label=f"均值={values.mean():.3f}V")

    # 异常区域着色
    y_max = ax.get_ylim()[1]
    ax.fill_betweenx([0, y_max], lsl, usl, alpha=0.08, color="green", label="合格区域")
    ax.fill_betweenx([0, y_max], min(values) - 0.1, lsl, alpha=0.08, color="red")

    # 超标柱变色（标记异常bin）
    for patch, left, right in zip(patches, bins[:-1], bins[1:]):
        if right <= lsl or left >= usl:
            patch.set_facecolor("crimson")
            patch.set_alpha(0.7)

    ax.set_xlabel("输出电压 (V)", fontsize=13)
    ax.set_ylabel("频数", fontsize=13)
    ax.set_title("电源输出电压分布直方图（含规格线）", fontsize=15)
    ax.legend(loc="upper right", fontsize=10)
    ax.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    path = Path(output_dir) / "histogram.png"
    fig.savefig(str(path), dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  [图表] 直方图已保存: {path}")
    return str(path)


def generate_trend_chart(df: pd.DataFrame, usl: float, lsl: float,
                         batch_size: int = 20,
                         output_dir: str = "./output",
                         value_col: str = None) -> str:
    """生成按批次的不良率趋势图，返回图片路径

    df        : DataLoader 返回的 DataFrame
    value_col : 要统计的测量列。缺省自动识别：优先标准列 "Voltage"，
                兼容旧列名 "测试值(V)"。
    """
    if value_col is None:                                  # 自动识别测量列
        value_col = "Voltage" if "Voltage" in df.columns else "测试值(V)"

    fig, ax1 = plt.subplots(figsize=(12, 6))

    n = len(df)
    batches = list(range(0, n, batch_size))
    batch_labels = []
    defect_rates = []

    for i, start in enumerate(batches):
        end = min(start + batch_size, n)
        batch = df.iloc[start:end]
        total = len(batch)
        defect = int(((batch[value_col] < lsl) | (batch[value_col] > usl)).sum())
        rate = defect / total * 100 if total else 0
        defect_rates.append(rate)
        batch_labels.append(f"#{start + 1}-{end}" if i % 3 == 0 else "")

    # 不良率折线
    color1 = "crimson"
    ax1.set_xlabel("批次", fontsize=13)
    ax1.set_ylabel("不良率 (%)", fontsize=13, color=color1)
    ax1.plot(range(len(batches)), defect_rates, marker="o", color=color1,
             linewidth=1.8, markersize=5, label="批次不良率")
    ax1.axhline(y=np.mean(defect_rates), color=color1, linestyle="--",
                alpha=0.5, label=f"平均不良率 {np.mean(defect_rates):.2f}%")
    ax1.tick_params(axis="y", labelcolor=color1)
    ax1.set_xticks(range(len(batches)))
    ax1.set_xticklabels(batch_labels, rotation=45, ha="right", fontsize=8)
    ax1.set_ylim(0, max(defect_rates) * 1.3 if max(defect_rates) > 0 else 10)

    # 双Y轴：累计不良率
    ax2 = ax1.twinx()
    cum_defects = np.cumsum(
        [int(((df.iloc[s:min(s + batch_size, n)][value_col] < lsl) |
              (df.iloc[s:min(s + batch_size, n)][value_col] > usl)).sum())
         for s in batches]
    )
    cum_totals = np.cumsum([min(batch_size, n - s) for s in batches])
    cum_rates = cum_defects / cum_totals * 100
    color2 = "darkorange"
    ax2.set_ylabel("累计不良率 (%)", fontsize=13, color=color2)
    ax2.plot(range(len(batches)), cum_rates, marker="s", color=color2,
             linewidth=1.5, markersize=4, linestyle="--", label="累计不良率")
    ax2.tick_params(axis="y", labelcolor=color2)

    # 合并图例
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=9)

    ax1.set_title("批次不良率趋势图", fontsize=15)
    ax1.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    path = Path(output_dir) / "trend_chart.png"
    fig.savefig(str(path), dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  [图表] 趋势图已保存: {path}")
    return str(path)
