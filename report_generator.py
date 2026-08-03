"""
HTML 质量报告生成模块
整合统计分析结果、异常数据和图表，生成可直接展示的HTML报告
"""

import pandas as pd
from pathlib import Path
from datetime import datetime

# HTML 自动刷新间隔（秒）：监控模式下浏览器每隔该秒数自动刷新，展示最新报告
REFRESH_INTERVAL = 60


def generate_html_report(
    metrics_summary: dict,
    anomaly_df: pd.DataFrame,
    histogram_path: str,
    trend_path: str,
    raw_df: pd.DataFrame,
    output_dir: str = "./output",
    report_name: str = "quality_report.html",
) -> str:
    """生成完整的 HTML 质量分析报告

    report_name : 报告文件名（默认 quality_report.html）。
                  每次生成除主报告外，还会保存一份带时间戳的历史副本
                  （如 quality_report_20260803_153000.html），方便追溯。
    """

    s = metrics_summary
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 异常数据表格行
    # 兼容两套列名：新(Voltage/SampleID)与旧(测试值(V)/样品编号)
    anomaly_rows = ""
    if len(anomaly_df) > 0:
        for _, row in anomaly_df.iterrows():
            sample = row.get("样品编号") or row.get("SampleID") or "-"
            val = row.get("测试值(V)", row.get("Voltage", 0.0))
            atype = row["异常类型"]
            dev = row["偏差量(V)"]
            # 高亮行颜色
            row_color = "#fff0f0" if atype == "超上限" else "#fff5e0"
            anomaly_rows += f"""
            <tr style="background:{row_color}">
                <td>{sample}</td>
                <td>{val:.4f}</td>
                <td><span class="badge fail">{atype}</span></td>
                <td>{dev:.4f}</td>
            </tr>"""
    else:
        anomaly_rows = '<tr><td colspan="4" style="text-align:center;color:green;">无异常数据</td></tr>'

    # CPK 等级颜色
    cpk = s["CPK"]
    if cpk >= 1.33:
        cpk_color = "#27ae60"
        cpk_bg = "#e8f8f0"
    elif cpk >= 1.0:
        cpk_color = "#f39c12"
        cpk_bg = "#fef9e7"
    elif cpk >= 0.67:
        cpk_color = "#e67e22"
        cpk_bg = "#fdf2e9"
    else:
        cpk_color = "#e74c3c"
        cpk_bg = "#fdedec"

    yield_color = "#27ae60" if s["合格率(%)"] >= 95 else "#e74c3c"

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<!-- 实时监测：浏览器每隔 REFRESH_INTERVAL 秒自动刷新，展示最新报告 -->
<meta http-equiv="refresh" content="{REFRESH_INTERVAL}">
<title>电源测试数据质量分析报告</title>
<style>
    * {{ margin:0; padding:0; box-sizing:border-box; }}
    body {{ font-family: "Microsoft YaHei", "PingFang SC", sans-serif; background:#f4f6f9; color:#333; }}
    .container {{ max-width:1000px; margin:0 auto; padding:20px; }}
    .header {{ background:linear-gradient(135deg, #1a3a5c, #2c5f8a); color:white; padding:30px; border-radius:12px 12px 0 0; text-align:center; }}
    .header h1 {{ font-size:26px; margin-bottom:6px; }}
    .header .subtitle {{ font-size:14px; opacity:0.85; }}
    .card {{ background:white; border-radius:8px; box-shadow:0 2px 8px rgba(0,0,0,0.08); margin:16px 0; overflow:hidden; }}
    .card-title {{ background:#f8f9fa; padding:14px 20px; font-size:17px; font-weight:bold; border-bottom:1px solid #eee; }}
    .card-body {{ padding:20px; }}

    .kpi-grid {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(150px, 1fr)); gap:12px; }}
    .kpi {{ text-align:center; padding:16px; border-radius:8px; background:#f8f9fa; }}
    .kpi .value {{ font-size:28px; font-weight:bold; }}
    .kpi .label {{ font-size:13px; color:#888; margin-top:4px; }}

    .highlight {{ background:{cpk_bg}; border-left:4px solid {cpk_color}; }}

    table {{ width:100%; border-collapse:collapse; }}
    th, td {{ padding:10px 14px; text-align:left; border-bottom:1px solid #eee; }}
    th {{ background:#f8f9fa; font-weight:bold; }}
    .badge {{ display:inline-block; padding:3px 10px; border-radius:12px; font-size:12px; font-weight:bold; }}
    .badge.pass {{ background:#e8f8f0; color:#27ae60; }}
    .badge.fail {{ background:#fdedec; color:#e74c3c; }}

    .chart-img {{ width:100%; border-radius:8px; margin:10px 0; border:1px solid #eee; }}

    .footer {{ text-align:center; padding:20px; color:#aaa; font-size:13px; }}

    .section-title {{ font-size:15px; font-weight:bold; margin:20px 0 10px; color:#1a3a5c; }}
</style>
</head>
<body>
<div class="container">

  <div class="header">
    <h1>电源测试数据质量分析报告</h1>
    <div class="subtitle">长城电源 | 报告生成时间: {now}</div>
  </div>

  <!-- KPI 指标卡片 -->
  <div class="card">
    <div class="card-title">质量指标总览</div>
    <div class="card-body">
      <div class="kpi-grid">
        <div class="kpi"><div class="value">{s['样本数']}</div><div class="label">样本总数</div></div>
        <div class="kpi"><div class="value">{s['均值(V)']}</div><div class="label">均值 (V)</div></div>
        <div class="kpi"><div class="value">{s['标准差(V)']}</div><div class="label">标准差 (V)</div></div>
        <div class="kpi"><div class="value">{s['极差(V)']}</div><div class="label">极差 (V)</div></div>
        <div class="kpi">
          <div class="value" style="color:{yield_color}">{s['合格率(%)']}%</div>
          <div class="label">合格率</div>
        </div>
        <div class="kpi">
          <div class="value" style="color:#e74c3c">{s['不良率(%)']}%</div>
          <div class="label">不良率</div>
        </div>
        <div class="kpi highlight">
          <div class="value" style="color:{cpk_color}">{s['CPK']}</div>
          <div class="label">CPK</div>
        </div>
        <div class="kpi"><div class="value">{s['CP']}</div><div class="label">CP</div></div>
      </div>
    </div>
  </div>

  <!-- 规格与判定 -->
  <div class="card">
    <div class="card-title">规格与判定</div>
    <div class="card-body">
      <table>
        <tr><th>项目</th><th>数值</th><th>项目</th><th>数值</th></tr>
        <tr><td>规格下限 (LSL)</td><td>{s['规格下限(V)']} V</td><td>规格上限 (USL)</td><td>{s['规格上限(V)']} V</td></tr>
        <tr><td>规格中心 (T)</td><td>{s['规格中心(V)']} V</td><td>偏移度 k</td><td>{s['偏移度k']}</td></tr>
        <tr><td>中位数</td><td>{s['中位数(V)']} V</td><td>最小值 / 最大值</td><td>{s['最小值(V)']} / {s['最大值(V)']} V</td></tr>
        <tr><td>合格数量</td><td style="color:green;font-weight:bold;">{s['合格数量']}</td>
            <td>不良数量</td><td style="color:red;font-weight:bold;">{s['不良数量']}</td></tr>
      </table>
    </div>
  </div>

  <!-- 直方图 -->
  <div class="card">
    <div class="card-title">电压分布直方图（含规格线）</div>
    <div class="card-body">
      <img class="chart-img" src="{Path(histogram_path).name}" alt="直方图">
    </div>
  </div>

  <!-- 趋势图 -->
  <div class="card">
    <div class="card-title">批次不良率趋势</div>
    <div class="card-body">
      <img class="chart-img" src="{Path(trend_path).name}" alt="趋势图">
    </div>
  </div>

  <!-- 异常明细 -->
  <div class="card">
    <div class="card-title">异常数据明细（不良样品清单）</div>
    <div class="card-body" style="max-height:400px;overflow-y:auto;">
      <table>
        <thead><tr><th>样品编号</th><th>测量值</th><th>异常类型</th><th>偏差量</th></tr></thead>
        <tbody>{anomaly_rows}</tbody>
      </table>
    </div>
  </div>

  <div class="footer">
    Power Quality Analyzer v1.0 | 长城电源<br>
    报告由 Python 自动生成 | {now}
  </div>

</div>
</body>
</html>"""

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 主报告：覆盖写入（监控模式下浏览器每 60s 自动刷新查看最新结果）
    path = out_dir / report_name
    path.write_text(html, encoding="utf-8")
    print(f"  [报告] HTML 报告已保存: {path}")

    # 历史副本：带时间戳保存，方便追溯每次分析结果
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = out_dir / f"{Path(report_name).stem}_{stamp}{Path(report_name).suffix}"
    backup_path.write_text(html, encoding="utf-8")
    print(f"  [备份] 历史报告副本: {backup_path}")
    return str(path)
