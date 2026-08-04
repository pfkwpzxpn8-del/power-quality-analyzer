"""
可选配置文件（Power Quality Analyzer）
======================================
不想用命令行时，在这里配置真实产线的数据路径与列名映射。
系统加载优先级：命令行 --file > 本文件 DATA_PATH > 演示模式。
"""

# 真实产线数据文件路径（.csv / .xlsx）
# 留空 = 未配置，系统将回退到命令行参数或演示模式
DATA_PATH = r""

# 列名映射：{文件里的列名: 标准列名}
# 标准列名：Timestamp / Voltage / Current / THD / Frequency
# 例：
#   COLUMN_MAPPING = {
#       "时间": "Timestamp",
#       "电压值(V)": "Voltage",
#       "电流值(A)": "Current",
#   }
COLUMN_MAPPING = {}

# 产品规格限（12V 电源默认值，可按产品修改）——供主程序/CLI 使用
USL = 12.2   # 规格上限
LSL = 11.8   # 规格下限

# 实时监测模式配置（monitor.py 使用）
# monitor.py 每隔 MONITOR_INTERVAL 秒扫描一次 data/ 文件夹，发现新数据自动分析
MONITOR_INTERVAL = 60   # 扫描间隔（秒）

# Web 服务配置（app.py 使用）
# 默认监听 0.0.0.0:5000，允许局域网内其他电脑通过 http://<本机IP>:5000 访问
WEB_HOST = "0.0.0.0"
WEB_PORT = 5000
WEB_DEBUG = False   # 生产/演示建议 False；True 仅用于本地调试

# 额外的数据目录（相对项目根目录）
# 除 data/（Web 上传目录）外，这些文件夹内的 CSV/Excel 也会被自动扫描分析。
# 例：EXTRA_DATA_DIRS = ["产线数据"]  → 把真实产线数据放进 产线数据/ 即可被自动读取
EXTRA_DATA_DIRS = ["产线数据"]
