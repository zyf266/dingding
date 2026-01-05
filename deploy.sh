#!/bin/bash
# 部署脚本

echo "📦 安装依赖..."
pip install flask requests

echo "🚀 启动服务..."
nohup python3 tradingview_bot.py > bot.log 2>&1 &

echo "✅ 服务已启动！"
echo "📝 查看日志: tail -f bot.log"
echo "🌐 Webhook地址: http://$(curl -s ifconfig.me):5000/webhook"