"""一键生成模拟测试数据: python generate_test_data.py"""
import numpy as np
import pandas as pd

np.random.seed(42)
n_total, n_normal = 200, 190
n_anomaly = n_total - n_normal  # 10

# 正常数据：均值12.0V，标准差0.05V
normal_data = np.random.normal(loc=12.0, scale=0.05, size=n_normal)

# 异常数据：一半超上限，一半超下限
n_over = n_anomaly // 2
over_data = np.random.uniform(12.21, 12.40, size=n_over)
under_data = np.random.uniform(11.60, 11.79, size=n_anomaly - n_over)
anomaly_data = np.concatenate([over_data, under_data])

all_data = np.round(np.concatenate([normal_data, anomaly_data]), 4)
np.random.shuffle(all_data)

df = pd.DataFrame({
    "样品编号": [f"PSU-{i + 1:04d}" for i in range(n_total)],
    "测试值(V)": all_data,
    "备注": [
        "异常：超规格上限" if v > 12.2 else
        "异常：低于规格下限" if v < 11.8 else ""
        for v in all_data
    ],
})
df = df.sort_values("样品编号").reset_index(drop=True)
df.to_csv("test_data.csv", index=False, encoding="utf-8-sig")

print(f"已生成 test_data.csv")
print(f"  总计: {n_total} | 正常: ~{n_normal} | 异常: ~{n_anomaly}")
print(f"  均值: {all_data.mean():.4f}V | 标准差: {all_data.std(ddof=1):.4f}V")
anom = ((all_data > 12.2) | (all_data < 11.8)).sum()
print(f"  实际异常数: {anom} | 超上限: {(all_data > 12.2).sum()} | 超下限: {(all_data < 11.8).sum()}")
