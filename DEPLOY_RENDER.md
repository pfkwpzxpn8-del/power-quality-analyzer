# 电源质量分析系统 - Render.com 公网部署指南

将本 Flask Web 应用部署到 [Render.com](https://render.com)，获得一个公网链接，**任何人都无需任何门槛**即可通过浏览器访问、上传数据、查看报告。

本仓库已包含全部部署配置（`Procfile` / `render.yaml` / `runtime.txt` / 生产环境适配），
推送 GitHub 后按下方步骤操作即可。

---

## 一、前置条件

| 项目 | 状态 |
|---|---|
| 代码已推送到 GitHub 仓库 | ✅ 见「四、提交代码」 |
| `requirements.txt` 含 gunicorn | ✅ 已添加 |
| `Procfile`（gunicorn 启动命令） | ✅ 已创建 |
| `render.yaml`（Blueprint 自动配置） | ✅ 已创建 |
| `runtime.txt`（锁定 Python 3.12.4） | ✅ 已创建 |
| 中文字体适配（Linux 图表不乱码） | ✅ chart_generator 自动探测 + build 时安装 Noto CJK |
| `WEB_DEBUG = False` | ✅ config.py 已是 False |

---

## 二、注册 Render 账号

1. 打开 <https://render.com>，点击 **Sign up**
2. 选择 **Continue with GitHub**（推荐，用 GitHub 账号一键登录，且登录后即可直接连接仓库）
   - 若 GitHub 账号为中国大陆手机号注册，可能需在 GitHub 设置里确认邮箱/开启 2FA，按提示操作即可
3. 登录成功后进入 Render Dashboard（控制台）

> 免费额度：每账号每月 750 小时实例运行时间（约一台免费实例可常开）。适合本系统演示。

---

## 三、连接 GitHub 仓库（在 Render 侧授权）

1. Dashboard 右上角 → **New +** → 选 **Blueprint** 或 **Web Service**
2. 首次使用会弹出 **Connect a repository**
   - 点 **Connect account** → 用 GitHub OAuth 授权 Render 访问你的仓库
   - 授权时建议选择 **Only select repositories**，勾选本仓库 `power-quality-analyzer`
3. 授权完成后，仓库列表即可看到该仓库（后面步骤选择）

---

## 四、提交代码到 GitHub（若尚未推送）

```bash
cd C:\Users\Lenovo\power_quality_analyzer
git add -A
git commit -m "feat: 添加 Render 部署配置"
git push origin main
```

---

## 五、创建 Web Service

### 方式 A：Blueprint 一键创建（推荐，自动读取 render.yaml）

1. Dashboard → **New +** → **Blueprint**
2. 选择已授权的仓库 `power-quality-analyzer`
3. 点击 **Apply**，Render 会自动按 `render.yaml` 配置好服务（名称、构建命令、启动命令、环境变量）
4. 等待第一次部署完成（首次约 3~5 分钟，含安装依赖 + 中文字体）

### 方式 B：手动创建 Web Service（等效，可控性更强）

1. Dashboard → **New +** → **Web Service**
2. **Connect a repository** → 选择 `power-quality-analyzer`
3. 填写作以下配置：

   | 配置项 | 填写值 |
   |---|---|
   | Name | `power-quality-analyzer`（可自定义） |
   | Region | 任选（免费实例固定 Oregon US） |
   | Branch | `main` |
   | Root Directory | （留空，使用仓库根目录） |
   | **Runtime** | `Python 3`（自动读取 `runtime.txt`） |
   | **Build Command** | `apt-get update && apt-get install -y --no-install-recommends fonts-noto-cjk && pip install -r requirements.txt` |
   | **Start Command** | `gunicorn app:app --bind 0.0.0.0:$PORT --timeout 120 --workers 1` |
   | Instance Type | **Free** |
   | Environment Variables | `PYTHONUNBUFFERED=true`（其余由 runtime.txt/代码配置） |

4. 点击 **Create Web Service** → 进入部署日志页面，等待状态变为 **Live**（绿色）

---

## 六、访问公网链接

部署完成后，页面顶部会显示 **Service URL**，形如：

```
https://power-quality-analyzer.onrender.com
```

- 这就是**公网链接**，任何人（无需登录、无需安装）在浏览器打开即可使用
- 打开后即可看到首页 → **上传数据**（CSV/Excel）→ 自动分析 → 跳转报告
- 报告页每 60 秒自动刷新，适合产线现场大屏展示
- 部署日志页底部也有直达链接；也可在服务页 **Settings → Domains** 查看/绑定自定义域名

> 免费实例无对外访问 15 分钟后会**休眠**（页面变慢或提示 500），刷新一次即自动唤醒。
> 在 Settings → Web Service 关闭 **Free Instance Auto-Sleep** 可保持常醒（不推荐，会耗尽免费时长）。

---

## 七、后续更新代码 → 自动重新部署

1. 本地改代码 → commit → `git push origin main`
2. Render 监听 GitHub 仓库的 **Push 事件**，推送即触发**自动重新部署**
3. 在服务的 **Events / Deploy History** 页面可看到每次部署记录与日志

> 免费实例推送后自动部署需在 Settings → Web Service 勾选 **Auto-Deploy**（默认开启）。

---

## 八、注意事项（重要）

1. **临时磁盘（免费实例）**：免费实例的文件系统是临时的，`data/`（上传的文件）和
   `output/`（生成的报告）在**重启/重新部署后会清空**。作为演示/实时监测够用；
   如需长期保存历史报告，可在 `render.yaml` 添加 `disk`（付费实例）：
   ```yaml
   disk:
     name: data-storage
     mountPath: /data
     sizeGB: 1
   ```
   并将 `config.py` 中的路径指向该挂载点。

2. **图表中文字体**：`render.yaml` 的 Build Command 会安装 `fonts-noto-cjk`，
   图表中文可正常显示；`chart_generator.py` 启动时自动探测系统字体。

3. **Python 版本**：由 `runtime.txt`（`python-3.12.4`）锁定。若 Render 提示版本不可用，
   改为 `python-3.12.0` 或当前支持的 3.12.x。

4. **并发上传**：单 worker + 后台线程串行分析（代码已加互斥锁），多人上传会排队依次分析。

5. **安全提示**：公网部署意味着任何人都能上传文件并执行分析。本系统仅做内存中的
   数据处理，不写系统、不执行用户输入，无远程代码执行风险；但上传量过大仍可能
   消耗免费实例资源，正式使用建议在 Nginx 层加限流或加访问密码。

---

## 九、常见问题

| 问题 | 解决 |
|---|---|
| 部署失败：`ModuleNotFoundError: gunicorn` | 确认 requirements.txt 末尾有 `gunicorn>=20.0.0` |
| 访问显示 `Bad Gateway / 502` | Start Command 必须绑定 `$PORT`，检查命令是否含 `--bind 0.0.0.0:$PORT` |
| 图表中文显示为方块 | 确认 Build Command 安装了 `fonts-noto-cjk`，且部署日志里能看到 `[字体] 使用中文字体` |
| 页面很慢/首次打开几秒 | 免费实例休眠唤醒，属正常现象 |
| 端口占用/监听失败 | 不要用固定的 5000 端口，一律用 Render 分配的 `$PORT` |
