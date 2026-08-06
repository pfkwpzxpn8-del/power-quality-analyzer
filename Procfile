# Render.com 启动命令
# 注意：必须绑定 0.0.0.0:$PORT —— Render 为每个服务动态分配端口并写入环境变量 PORT，
#       gunicorn 默认绑定 8000，不绑定 $PORT 会导致公网无法访问。
web: gunicorn app:app --bind 0.0.0.0:$PORT --timeout 120 --workers 1
