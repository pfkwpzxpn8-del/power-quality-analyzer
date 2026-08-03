# 电源质量实时监测系统 - 部署说明

基于 Flask + Bootstrap4 的轻量级 Web 应用，支持多人上传数据、查看实时报告与历史记录。

## 一、环境准备

需要 **Python 3.8+**。首次部署安装依赖（进入项目目录）：

```bash
# Windows
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

# Mac / Linux
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

> `requirements.txt` 已包含 `flask`、`werkzeug`，以及数据分析所需的
> `pandas`、`numpy`、`scipy`、`matplotlib`、`openpyxl`。

## 二、启动 Web 服务

```bash
python app.py
```

启动后控制台会打印访问地址：

```
本机访问  : http://127.0.0.1:5000
局域网访问: http://<本机IP>:5000
```

也可以双击 **`start_web.bat`**（Windows）一键启动。

常用配置（`config.py`）：

| 配置项 | 默认值 | 说明 |
|---|---|---|
| `WEB_HOST` | `"0.0.0.0"` | 监听所有网卡，允许局域网访问 |
| `WEB_PORT` | `5000` | 服务端口 |
| `WEB_DEBUG` | `False` | 生产/演示请保持 `False` |
| `MONITOR_INTERVAL` | `60` | 可选：同时启动 `monitor.py` 时数据扫描间隔 |

## 三、防火墙配置（允许 5000 端口）

局域网内其他电脑要访问，需要放行端口。**Windows 以管理员身份**运行 cmd / PowerShell：

```bat
netsh advfirewall firewall add rule name="电源质量监测系统" dir=in action=allow protocol=TCP localport=5000
```

查看/删除规则：

```bat
netsh advfirewall firewall show rule name="电源质量监测系统"
netsh advfirewall firewall delete rule name="电源质量监测系统"
```

## 四、使用流程

1. 打开 `http://<本机IP>:5000`
2. **上传数据**：拖入或选择 CSV / Excel 文件 → 自动分析 → 自动跳转报告
3. **查看报告**：报告页每 60 秒自动刷新，展示最新分析结果
4. **历史记录**：查看每次分析保存的时间戳快照

## 五、目录说明

```
data/          上传的产线数据（Web 与 monitor.py 共用，放入即触发监控）
output/        分析产物：quality_report.html（最新）+ 时间戳历史副本 + 图表
templates/     Bootstrap4 页面模板
monitor.py     可选：独立运行的文件夹监控（python monitor.py）
```

> 小提示：如果同时跑 `monitor.py`（自动监控 data/ 文件夹），Web 上传的文件
> 也会被它检测到并再分析一次 —— 两者共享 data/ 与 output/，结果一致，互不影响。
