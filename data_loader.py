"""
电源质量分析 - 数据加载模块（重构版）
========================================
统一的数据入口 DataLoader，覆盖两类场景：

【真实产线数据】 load_from_file(file_path, column_mapping=None)
  - 支持 .csv / .xlsx / .xls
  - CSV 自动检测编码：utf-8-sig → utf-8 → gbk → gb2312（防止中文乱码）
  - 列名自动识别（模糊匹配）：
      含 "时 / 时间 / 日期 / date / time"       → Timestamp
      含 "谐 / 谐波 / 畸变 / thd"               → THD
      含 "压 / 伏 / voltage / v"               → Voltage
      含 "流 / 安 / current / a"               → Current
      含 "频 / 频率 / frequency / hz"          → Frequency
  - 也可通过 column_mapping 显式指定映射，如 {"电压值": "Voltage"}
  - 无时间列时自动生成采样序号索引；有时间列则强制转为 Pandas Datetime
  - 校验 Voltage / Current 关键列，缺失时打印全部列名并给出友好报错

【一键演示模式】 load_from_file(None) / load_demo_data()
  - 自动调用 generate_test_data.py 生成模拟数据（向领导展示用）
  - 生成含 电压/电流/谐波/频率/时间 的五通道模拟数据，含超限异常
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# 标准内部列名：DataLoader 输出的 DataFrame 统一使用以下英文列名
# ---------------------------------------------------------------------------
COL_TIMESTAMP = "Timestamp"
COL_VOLTAGE   = "Voltage"
COL_CURRENT   = "Current"
COL_THD       = "THD"
COL_FREQUENCY = "Frequency"
COL_SAMPLE_ID = "SampleID"
COL_COMMENT   = "备注"

# 关键列：缺少则拒绝加载（真实产线数据必须能识别出电压和电流）
REQUIRED_COLUMNS = (COL_VOLTAGE, COL_CURRENT)

# 可选测量列：存在即纳入标准化，缺失不影响加载
OPTIONAL_COLUMNS = (COL_THD, COL_FREQUENCY)

# 标准列名 → 用户可接受的中文别名（用于 column_mapping 的取值归一化）
STANDARD_ALIASES = {
    "timestamp": COL_TIMESTAMP, "时间": COL_TIMESTAMP, "时间戳": COL_TIMESTAMP,
    "日期": COL_TIMESTAMP, "采样时间": COL_TIMESTAMP,
    "voltage": COL_VOLTAGE, "电压": COL_VOLTAGE, "电压值": COL_VOLTAGE,
    "current": COL_CURRENT, "电流": COL_CURRENT, "电流值": COL_CURRENT,
    "thd": COL_THD, "谐波": COL_THD, "谐波畸变率": COL_THD, "畸变率": COL_THD,
    "frequency": COL_FREQUENCY, "频率": COL_FREQUENCY,
    "sampleid": COL_SAMPLE_ID, "样品编号": COL_SAMPLE_ID, "编号": COL_SAMPLE_ID,
    "备注": COL_COMMENT,
}

# ---------------------------------------------------------------------------
# 列名模糊匹配规则（真实产线数据用）
# 每条规则：(标准列名, [中文关键词], [英文关键词], [单字母/简写关键词])
#   中文关键词     按子串匹配
#   英文关键词     转小写后按子串匹配
#   单字母关键词   按单词边界匹配（避免把 "Data" 里的 a 误判为电流）
# 匹配优先级 = 规则顺序：Timestamp → THD → Voltage → Current → Frequency
# （THD 放在 Voltage/Current 之前，是为了把 "电压谐波/电流谐波" 正确识别为 THD）
# ---------------------------------------------------------------------------
FUZZY_RULES = [
    (COL_TIMESTAMP, ["时", "时间", "日期"],        ["date", "time", "datetime", "timestamp"], []),
    (COL_THD,       ["谐", "谐波", "畸变"],         ["thd"], []),
    (COL_VOLTAGE,   ["压", "伏"],                  ["voltage", "volt"], ["v"]),
    (COL_CURRENT,   ["流", "安"],                  ["current", "ampere"], ["a"]),
    (COL_FREQUENCY, ["频", "频率"],                ["frequency", "freq", "hz"], []),
]


# ===========================================================================
# 数据加载器
# ===========================================================================
class DataLoader:
    """统一数据加载器：真实产线文件 + 一键演示模式"""

    def __init__(self, config: dict | None = None):
        self.config = config or {}

    # ------------------------------------------------------------------ #
    # 对外接口
    # ------------------------------------------------------------------ #
    def load_from_file(self, file_path=None, column_mapping=None) -> pd.DataFrame:
        """加载数据（唯一入口，数据流统一从这里开始）

        参数
        ----
        file_path      : 真实数据文件路径(.csv/.xlsx/.xls)。
                         为 None 或空字符串 → 演示模式（自动生成模拟数据）。
        column_mapping : 可选，{原列名: 标准列名}，如 {"电压值": "Voltage"}。
                         未提供时自动模糊匹配列名。

        返回
        ----
        标准化后的 DataFrame，列名为：
            Timestamp / Voltage / Current / THD / Frequency / SampleID / 备注 ...
        """
        if file_path is None or str(file_path).strip() in ("", "demo"):
            return self.load_demo_data()

        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(
                f"数据文件不存在: {path}\n"
                f"  （若想进入演示模式，请勿传 file_path / 不要加 --file 参数）"
            )

        # 1. 读取原始数据（csv 自动识别编码，excel 用 openpyxl）
        df = self._read_raw(path)

        # 2. 列名清洗 + 用户显式映射 + 自动模糊匹配
        df.columns = [str(c).strip() for c in df.columns]
        df = self._apply_mapping(df, column_mapping or {})
        df = self._fuzzy_map_columns(df)

        # 3. 关键列校验（缺失 → 打印全部列名并友好报错）
        self._validate_required_columns(df, path)

        # 4. 时间列：真实时间 → datetime；无时间列 → 生成采样序号索引
        df = self._normalize_timestamp(df)

        # 5. 数值化 + 清理缺失/非法测量值
        df = self._normalize_numeric(df)

        print(f"  [OK] 成功加载 {len(df)} 行 x {df.shape[1]} 列  <-  {path}")
        return df.reset_index(drop=True)

    def load_demo_data(self) -> pd.DataFrame:
        """【演示模式】调用 generate_test_data.py 生成模拟数据，再走统一加载流程"""
        print("\n[演示模式] 未指定数据文件，自动生成模拟数据...")
        demo_file = Path(__file__).resolve().parent / "test_data.csv"
        try:
            from generate_test_data import generate_demo_data
            generate_demo_data(str(demo_file))
        except Exception as exc:          # 兜底：脚本缺失/版本过旧也保证演示可用
            print(f"  [提示] generate_test_data 不可用（{exc}），改用内置生成器")
            _build_demo_dataframe().to_csv(demo_file, index=False, encoding="utf-8-sig")
        return self.load_from_file(str(demo_file))

    def print_summary(self, df: pd.DataFrame, source: str = "") -> None:
        """打印加载摘要（CLI / 演示模式使用）"""
        print("\n" + "=" * 56)
        print("  数据加载摘要")
        print("=" * 56)
        if source:
            print(f"  数据来源 : {source}")
        print(f"  样本数量 : {len(df)}")
        print(f"  列名     : {list(df.columns)}")
        ts = df[COL_TIMESTAMP]
        if pd.api.types.is_datetime64_any_dtype(ts):
            print(f"  时间范围 : {ts.min()}  ~  {ts.max()}")
        else:
            print(f"  时间列   : 采样序号索引 0 ~ {ts.max()}（原文件无时间列）")
        for col in (COL_VOLTAGE, COL_CURRENT, COL_THD, COL_FREQUENCY):
            if col in df.columns:
                s = df[col]
                print(f"  {col:<9}: 均值={s.mean():.4f}  最小={s.min():.4f}  最大={s.max():.4f}")
        print("=" * 56)

    # ------------------------------------------------------------------ #
    # 内部实现
    # ------------------------------------------------------------------ #
    def _read_raw(self, path: Path) -> pd.DataFrame:
        """按扩展名读取原始数据，CSV 自动检测编码"""
        ext = path.suffix.lower()
        if ext == ".csv":
            encoding = self._detect_encoding(path)
            return pd.read_csv(path, encoding=encoding)
        if ext in (".xlsx", ".xls"):
            # .xlsx 依赖 openpyxl；.xls 依赖 xlrd（如未安装会在此报错）
            return pd.read_excel(path)
        raise ValueError(f"不支持的文件格式: {ext}（仅支持 .csv / .xlsx / .xls）")

    @staticmethod
    def _detect_encoding(path: Path) -> str:
        """自动检测 CSV 编码，防止中文乱码。

        检测顺序：utf-8-sig → utf-8 → gbk → gb2312 → gb18030（gbk 超集）
        """
        raw = path.read_bytes()
        for enc in ("utf-8-sig", "utf-8", "gbk", "gb2312"):
            try:
                raw.decode(enc)
                return enc
            except (UnicodeDecodeError, UnicodeError):
                continue
        try:
            raw.decode("gb18030")
            return "gb18030"
        except (UnicodeDecodeError, UnicodeError):
            raise ValueError(f"无法识别 CSV 编码: {path}，请转为 UTF-8 后重试")

    @staticmethod
    def _apply_mapping(df: pd.DataFrame, column_mapping: dict) -> pd.DataFrame:
        """应用用户显式列名映射 {原列名: 标准列名}"""
        rename = {}
        for src, dst in column_mapping.items():
            dst = str(dst).strip()
            std = STANDARD_ALIASES.get(dst.lower(), dst)   # 中文别名 → 标准名
            if src in df.columns:
                rename[src] = std
            else:
                print(f"  [提示] 映射的源列不存在，已忽略: {src!r}")
        if rename:
            print(f"  [映射] 用户指定列名: {rename}")
        return df.rename(columns=rename)

    @staticmethod
    def _fuzzy_map_columns(df: pd.DataFrame) -> pd.DataFrame:
        """对剩余未映射列做关键词模糊匹配，统一为标准列名（每个标准列取第一个匹配）"""
        rename, used = {}, set()
        for std_col, cn_kws, en_kws, token_kws in FUZZY_RULES:
            if std_col in df.columns:
                continue                          # 列名已是标准名，无需匹配
            for col in df.columns:
                if col in used:                   # 已被更优先规则占用
                    continue
                if DataLoader._match_fuzzy(col, cn_kws, en_kws, token_kws):
                    rename[col] = std_col
                    used.add(col)
                    break
        if rename:
            print(f"  [自动识别] 列名映射: {rename}")
        return df.rename(columns=rename)

    @staticmethod
    def _match_fuzzy(col: str, cn_kws: list, en_kws: list, token_kws: list) -> bool:
        lower = col.lower()
        if any(kw in col for kw in cn_kws):
            return True
        if any(kw in lower for kw in en_kws):
            return True
        for tok in token_kws:                     # 单字母按词边界，避免 "Data"→电流
            if re.search(rf"\b{re.escape(tok)}\b", lower):
                return True
        return False

    @staticmethod
    def _validate_required_columns(df: pd.DataFrame, path: Path) -> None:
        """关键列校验：缺 Voltage/Current 时打印全部列名并友好报错"""
        missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
        if missing:
            print("\n  [错误] 数据加载失败！")
            print(f"    文件     : {path}")
            print(f"    全部列名 : {list(df.columns)}")
            raise ValueError(
                "缺少关键列 Voltage(电压) 和/或 Current(电流)。\n"
                "  解决方法（任选其一）：\n"
                "    a) 命令行指定映射，例如：\n"
                f'       --mapping "你的电压列=Voltage, 你的电流列=Current"\n'
                "    b) 或在代码中传入 column_mapping={'你的电压列': 'Voltage', ...}\n"
                "    c) 或修改 config.py 的 COLUMN_MAPPING\n"
                "    d) 或确保文件列名含 压/V、流/A 等关键词以触发自动识别"
            )

    @staticmethod
    def _normalize_timestamp(df: pd.DataFrame) -> pd.DataFrame:
        """时间列处理：
        - 有真实时间列 → 强制转为 Pandas Datetime（解析失败的行被丢弃）
        - 无时间列     → 自动生成从 0 开始的采样序号索引
        """
        if COL_TIMESTAMP in df.columns:
            before = len(df)
            df[COL_TIMESTAMP] = pd.to_datetime(df[COL_TIMESTAMP], errors="coerce")
            df = df.dropna(subset=[COL_TIMESTAMP])
            if len(df) < before:
                print(f"  [提示] 已丢弃 {before - len(df)} 行时间解析失败的记录")
        else:
            df[COL_TIMESTAMP] = pd.RangeIndex(0, len(df))   # 0, 1, 2, ...
            print("  [提示] 文件无时间列，已自动生成采样序号索引 (0, 1, 2, ...)")
        return df

    @staticmethod
    def _normalize_numeric(df: pd.DataFrame) -> pd.DataFrame:
        """数值化测量列，移除缺失/非法值（真实产线数据常见的脏值）"""
        for col in REQUIRED_COLUMNS + OPTIONAL_COLUMNS:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
        before = len(df)
        df = df.dropna(subset=list(REQUIRED_COLUMNS))
        if len(df) < before:
            print(f"  [提示] 已移除 {before - len(df)} 行含缺失/非法测量值的记录")
        if len(df) == 0:
            raise ValueError("有效数据为空：Voltage / Current 全为缺失值，请检查文件")
        return df


# ===========================================================================
# 演示模式数据生成（内置兜底；generate_test_data.py 复用本函数）
# ===========================================================================
def _build_demo_dataframe(n: int = 300, seed: int = 42) -> pd.DataFrame:
    """构造演示用模拟数据：模拟一台 12V 电源的 300 个采样点。

    - Voltage  : 12.0V 附近，含少量超上限(>12.2) / 超下限(<11.8) 异常
    - Current  : 5.0A 附近，含少量异常
    - THD      : 约 2.4% 谐波畸变率，偶发尖峰(>5%)
    - Frequency: 约 50Hz 工频
    - Timestamp: 2024-05-01 08:00:00 起每 10s 一个采样点
    """
    rng = np.random.default_rng(seed)

    voltage = rng.normal(12.0, 0.05, n)
    current = rng.normal(5.0, 0.05, n)
    thd     = rng.gamma(shape=3.0, scale=0.8, size=n)   # 右偏分布，均值≈2.4%
    freq    = rng.normal(50.0, 0.05, n)

    # 电压异常：6 个超上限、4 个超下限
    idx = rng.choice(n, size=10, replace=False)
    voltage[idx[:6]] = rng.uniform(12.21, 12.40, 6)
    voltage[idx[6:]] = rng.uniform(11.60, 11.79, 4)

    # 电流异常：3 个超上限、2 个超下限
    idx = rng.choice(n, size=5, replace=False)
    current[idx[:3]] = rng.uniform(5.21, 5.40, 3)
    current[idx[3:]] = rng.uniform(4.60, 4.79, 2)

    # THD 尖峰：5 个点谐波明显偏高
    idx = rng.choice(n, size=5, replace=False)
    thd[idx] = rng.uniform(5.0, 7.5, 5)

    remarks = ["" for _ in range(n)]
    for i, v in enumerate(voltage):
        if v > 12.2:
            remarks[i] = "异常：电压超上限"
        elif v < 11.8:
            remarks[i] = "异常：电压超下限"
    for i, c in enumerate(current):
        if c > 5.2 and not remarks[i]:
            remarks[i] = "异常：电流超上限"
        elif c < 4.8 and not remarks[i]:
            remarks[i] = "异常：电流超下限"

    return pd.DataFrame({
        COL_TIMESTAMP: pd.date_range("2024-05-01 08:00:00", periods=n, freq="10s"),
        COL_SAMPLE_ID: [f"PSU-{i + 1:04d}" for i in range(n)],
        COL_VOLTAGE:   np.round(voltage, 4),
        COL_CURRENT:   np.round(current, 4),
        COL_THD:       np.round(thd, 3),
        COL_FREQUENCY: np.round(freq, 3),
        COL_COMMENT:   remarks,
    })


# ===========================================================================
# 命令行入口
#   真实数据 : python data_loader.py --file "数据.csv" --mapping "时间=Timestamp, 电压值=Voltage"
#   演示模式 : python data_loader.py
# ===========================================================================
def _parse_mapping(text: str | None) -> dict:
    """解析命令行映射文本："时间=Timestamp, 电压值=Voltage" → {时间: Timestamp, ...}"""
    mapping = {}
    if not text:
        return mapping
    for part in text.split(","):
        part = part.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            mapping[k.strip()] = v.strip()
    return mapping


def _load_config() -> dict:
    """读取可选 config.py（不存在则返回空配置）"""
    if not Path("config.py").exists():
        return {}
    try:
        import config
        return {
            "DATA_PATH": getattr(config, "DATA_PATH", ""),
            "COLUMN_MAPPING": getattr(config, "COLUMN_MAPPING", {}) or {},
        }
    except ImportError:
        return {}


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Power Quality Analyzer - 数据加载（真实产线 CSV/Excel 或演示模式）"
    )
    parser.add_argument("--file", help="数据文件路径（.csv / .xlsx）；缺省则进入演示模式")
    parser.add_argument("--mapping", help='列名映射，例如 "时间=Timestamp, 电压值=Voltage"')
    parser.add_argument("--no-config", action="store_true", help="忽略 config.py 中的配置")
    args = parser.parse_args(argv)

    # 配置优先级：命令行 --file > config.py 的 DATA_PATH > 演示模式
    file_path = args.file
    mapping = _parse_mapping(args.mapping)
    cfg = _load_config() if not args.no_config else {}
    if not file_path and cfg.get("DATA_PATH"):
        file_path = cfg["DATA_PATH"]
        mapping = {**(cfg.get("COLUMN_MAPPING") or {}), **mapping}   # 命令行映射优先
        print(f"  [config] 使用 config.py 中的数据路径: {file_path}")

    loader = DataLoader()
    df = loader.load_from_file(file_path, column_mapping=mapping)
    loader.print_summary(df, source=file_path or "演示模式模拟数据")
    return df


# ===========================================================================
# 向后兼容：旧接口 load_test_data → DataLoader（输出旧列名 测试值(V)/样品编号）
# 这样未升级的 main.py 等旧调用方无需改动也能继续运行。
# ===========================================================================
def load_test_data(file_path: str, **kwargs) -> pd.DataFrame:
    """【兼容层】旧版 load_test_data(file_path)，底层走 DataLoader。

    输出列名保持旧的 测试值(V)/样品编号，避免调用方大改。
    """
    df = DataLoader().load_from_file(file_path, **kwargs)
    return df.rename(columns={COL_VOLTAGE: "测试值(V)", COL_SAMPLE_ID: "样品编号"})


if __name__ == "__main__":
    main()
