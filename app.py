"""
电源质量实时监测系统 - Web 应用
================================
基于 Flask + Bootstrap4 的轻量级 Web 界面，支持多人上传数据、查看报告。

页面：
  /                 首页（系统状态 + 入口）
  /upload           上传 CSV/Excel，自动分析并跳转报告
  /report           展示最新报告（每 60 秒自动刷新）
  /history          历史报告快照列表
  /api/analysis_status  上传页轮询分析进度

运行：python app.py（默认 0.0.0.0:5000，可在 config.py 修改 WEB_HOST/WEB_PORT）
"""

from __future__ import annotations

import os
import re
import shutil
import tempfile
import threading
import traceback
from datetime import datetime
from pathlib import Path

from flask import (Flask, request, render_template, redirect, url_for,
                   jsonify, send_from_directory, abort)

import config
from main import run_analysis, DATA_DIR, get_data_dirs, ensure_data_dirs

# ---------------------------------------------------------------------------
# Web 配置（优先读取 config.py，未配置时使用默认值）
# ---------------------------------------------------------------------------
WEB_HOST = getattr(config, "WEB_HOST", "0.0.0.0")
WEB_PORT = getattr(config, "WEB_PORT", 5000)
WEB_DEBUG = getattr(config, "WEB_DEBUG", False)

# 报告输出目录（同时作为静态资源目录，供报告内图表引用）
OUTPUT_DIR = Path(__file__).resolve().parent / "output"

# 在 gunicorn 等 WSGI 服务器下（不执行 __main__ 启动块）也保证目录存在，
# 避免首个请求因 data/、output/ 不存在而报错。
ensure_data_dirs()
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# 允许上传的文件类型
ALLOWED_EXTS = {".csv", ".xlsx", ".xls"}

# 每次分析生成的报告文件前缀（历史记录页只列出这些带时间戳的副本）
REPORT_PREFIX = "quality_report"

# ---------------------------------------------------------------------------
# Flask 应用：output/ 作为静态目录，模板放在 templates/
# ---------------------------------------------------------------------------
app = Flask(__name__, static_folder=str(OUTPUT_DIR), static_url_path="/output")
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024   # 上传大小上限 50MB

# 分析任务状态（供上传页轮询）。分析在后台线程 + 临时目录中进行，
# 使用互斥锁序列化，避免并发分析时 matplotlib 等共享状态的冲突。
_analysis_lock = threading.Lock()
_analysis_status = {"running": False, "message": "空闲", "file": "", "time": ""}


def _set_status(message: str, running: bool | None = None) -> None:
    """更新全局分析状态"""
    global _analysis_status
    _analysis_status["message"] = message
    if running is not None:
        _analysis_status["running"] = running
    _analysis_status["time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def run_analysis_isolated(file_path) -> None:
    """在临时文件夹中执行一次完整分析，完成后把报告/图表复制到 output/。

    临时目录隔离保证多次上传/监控互不干扰：各自的分析产物不会互相覆盖；
    最终报告统一落到 output/，供报告页与历史页读取。
    """
    with _analysis_lock:                     # 序列化分析，避免并发冲突
        _set_status(f"开始分析 {os.path.basename(file_path)} ...", running=True)
        tmp_dir = tempfile.mkdtemp(prefix="pqa_analysis_")
        try:
            run_analysis(str(file_path), report_name="quality_report.html", output_dir=tmp_dir)

            # 把临时目录产物复制到正式 output/
            #   - 主报告/图表（quality_report.html / histogram.png / trend_chart.png）
            #     表示"最新分析结果"，直接覆盖，保证报告页展示最新
            #   - 时间戳历史副本（quality_report_YYYYMMDD_HHMMSS.html）累加保存，
            #     同一秒内撞名时加序号避免覆盖
            MAIN_FILES = {"quality_report.html", "histogram.png", "trend_chart.png"}
            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            for f in Path(tmp_dir).iterdir():
                dst = OUTPUT_DIR / f.name
                if f.name in MAIN_FILES:
                    shutil.copy2(f, dst)     # 最新产物直接覆盖
                else:
                    if dst.exists():         # 时间戳副本同名时加序号
                        base, ext = os.path.splitext(f.name)
                        i = 1
                        while (OUTPUT_DIR / f"{base}_{i}{ext}").exists():
                            i += 1
                        dst = OUTPUT_DIR / f"{base}_{i}{ext}"
                    shutil.copy2(f, dst)

            _set_status("分析完成，报告已更新", running=False)
        except Exception as exc:
            _set_status(f"分析失败: {exc}", running=False)
            traceback.print_exc()
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)


def _analyze_async(file_path) -> None:
    """后台线程启动分析，前端轮询状态后跳转报告页"""
    t = threading.Thread(target=run_analysis_isolated, args=(str(file_path),),
                         daemon=True)
    t.start()


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------
def _safe_report_path(filename: str) -> Path | None:
    """校验并返回 output/ 下合法的报告文件路径（防目录穿越/任意文件读取）"""
    if not filename or "/" in filename or "\\" in filename:
        return None
    if not filename.startswith(REPORT_PREFIX) or not filename.endswith(".html"):
        return None
    p = (OUTPUT_DIR / filename).resolve()
    if not str(p).startswith(str(OUTPUT_DIR.resolve())):   # 必须位于 output/ 内
        return None
    return p if p.exists() else None


def _latest_report_time() -> str | None:
    """最近一次报告生成时间（取 output/ 内最新报告文件的修改时间）"""
    reports = list(OUTPUT_DIR.glob(f"{REPORT_PREFIX}_*.html"))
    if not reports:
        # 退化情况：只有主报告 quality_report.html
        main_report = OUTPUT_DIR / f"{REPORT_PREFIX}.html"
        reports = [main_report] if main_report.exists() else []
    if not reports:
        return None
    newest = max(reports, key=lambda p: p.stat().st_mtime)
    return datetime.fromtimestamp(newest.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")


def _read_report_html(path: Path) -> str:
    """读取报告 HTML，并把图片相对路径改写为 /output/ 下的静态路径"""
    html = path.read_text(encoding="utf-8")
    # 报告模板里图表 src 是 "histogram.png" / "trend_chart.png"，改写成可访问的 URL
    return re.sub(r'src="([^"]+?\.png)"', r'src="/output/\1"', html)


# ---------------------------------------------------------------------------
# 路由
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    """首页：系统状态 + 入口按钮"""
    data_files = []
    for d in get_data_dirs():               # data/ + config.EXTRA_DATA_DIRS
        if d.exists():
            data_files.extend(p for p in d.iterdir()
                              if p.is_file() and p.suffix.lower() in ALLOWED_EXTS)
    latest = max(data_files, key=lambda p: p.stat().st_mtime) if data_files else None
    return render_template(
        "index.html",
        file_count=len(data_files),
        latest_name=latest.name if latest else None,
        last_analysis=_latest_report_time(),
    )


@app.route("/upload", methods=["GET", "POST"])
def upload():
    """上传页：拖拽/点击上传，保存到 data/ 后后台分析并跳转报告"""
    if request.method == "GET":
        return render_template("upload.html")

    # ---- POST：处理上传 ----
    if "file" not in request.files:
        return render_template("upload.html", error="未选择文件")
    file = request.files["file"]
    if not file or file.filename == "":
        return render_template("upload.html", error="未选择文件")

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTS:
        return render_template(
            "upload.html",
            error=f"不支持的文件类型 {ext}（仅支持 {sorted(ALLOWED_EXTS)}）",
        )

    # 保存到 data/ 目录（复用现有监控逻辑），文件名加时间戳避免多人重名覆盖
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    save_name = f"{Path(file.filename).stem}_{stamp}{ext}"
    save_path = DATA_DIR / save_name
    file.save(str(save_path))

    # 后台线程分析，前端轮询状态后自动跳转到报告页
    _analyze_async(save_path)
    return render_template("processing.html", filename=save_name)


@app.route("/api/analysis_status")
def analysis_status():
    """上传页轮询的分析进度接口"""
    return jsonify(_analysis_status)


@app.route("/report")
def report():
    """报告页：以 iframe 展示最新报告，报告内 meta 每 60 秒自动刷新"""
    has_report = (OUTPUT_DIR / f"{REPORT_PREFIX}.html").exists()
    return render_template(
        "report.html",
        has_report=has_report,
        report_url=url_for("report_content"),
    )


@app.route("/report/content")
@app.route("/report/content/<path:filename>")
def report_content(filename: str = f"{REPORT_PREFIX}.html"):
    """返回报告 HTML 内容（含自动刷新 meta 标签，图表走 /output/ 静态路径）"""
    path = _safe_report_path(filename)
    if path is None:
        abort(404)
    return _read_report_html(path)


@app.route("/history")
def history():
    """历史记录：列出 output/ 下所有带时间戳的报告副本"""
    reports = sorted(OUTPUT_DIR.glob(f"{REPORT_PREFIX}_*.html"),
                     key=lambda p: p.stat().st_mtime, reverse=True)
    items = []
    for r in reports:
        m = re.search(rf"{REPORT_PREFIX}_(\d{{8}})_(\d{{6}})\.html", r.name)
        if m:
            try:
                display = datetime.strptime(f"{m.group(1)}_{m.group(2)}",
                                            "%Y%m%d_%H%M%S").strftime("%Y-%m-%d %H:%M:%S")
            except ValueError:
                display = r.name
        else:
            display = r.name
        items.append({"name": r.name, "display": display})
    return render_template("history.html", items=items)


@app.route("/history/<path:filename>")
def history_view(filename: str):
    """查看某一份历史快照报告"""
    if _safe_report_path(filename) is None:
        abort(404)
    return render_template(
        "report.html",
        has_report=True,
        report_url=url_for("report_content", filename=filename),
    )


# ---------------------------------------------------------------------------
# 启动
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    ensure_data_dirs()                      # 创建 data/ 与所有额外数据目录
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print("=" * 56)
    print("  电源质量实时监测系统 - Web 服务")
    print(f"  本机访问  : http://127.0.0.1:{WEB_PORT}")
    print(f"  局域网访问: http://<本机IP>:{WEB_PORT}")
    print("  按 Ctrl+C 退出")
    print("=" * 56)
    # 局域网访问需在防火墙放行 WEB_PORT（见 DEPLOY.md）
    app.run(host=WEB_HOST, port=WEB_PORT, debug=WEB_DEBUG)
