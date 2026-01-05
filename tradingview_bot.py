#!/usr/bin/env python3
"""
TradingView信号钉钉推送机器人 - 支持新格式
"""

import json
import re
from flask import Flask, request, jsonify
import requests
from datetime import datetime

app = Flask(__name__)

# ============ 配置区域 ============
CONFIG = {
    "dingtalk_webhook": "https://oapi.dingtalk.com/robot/send?access_token=5d54df6432d724725429bfd90b8f402c9de8b3a2d9b91a139ca2df573a5aad6c",
    "dingtalk_keyword": "交易信号",
    "port": 5000,
    "debug": True,
    "public_url": "https://1184xr2869az5.vicp.fun"
}


# ============ 配置结束 ============

class TradingViewBot:
    def __init__(self, config):
        self.config = config
        self.message_log = []

    def normalize_message(self, message):
        """标准化消息格式，处理各种空格问题"""
        # 移除换行符和多余空格
        message = message.replace('\n', ' ').replace('\r', ' ').strip()
        # 将多个连续空格替换为单个空格
        message = re.sub(r'\s+', ' ', message)
        return message

    def extract_symbol(self, message):
        """提取交易品种 - 支持多种格式"""
        patterns = [
            # 格式1: 品种:BTCUSDT 或 品种: BTCUSDT 或 品种:btcusdt
            r'品种[:：]\s*([A-Za-z]+USDT)',
            # 格式2: 成交币种:BTCUSDT 或 成交币种: BTCUSDT 或 成交币种:btcusdt
            r'成交币种[:：]\s*([A-Za-z]+USDT)',
            # 格式3: 币种:BTCUSDT 或 币种:btcusdt
            r'币种[:：]\s*([A-Za-z]+USDT)',
            # 格式4: 通用格式，匹配任何交易对
            r'品种[:：]\s*(\w+)',
            r'成交币种[:：]\s*(\w+)',
            # 格式5: 直接搜索USDT交易对（不区分大小写）
            r'([A-Za-z]+USDT)',
        ]

        for pattern in patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                symbol = match.group(1).strip().upper()  # 转换为大写
                print(f"✅ 使用模式 '{pattern}' 提取到品种: {symbol}")
                return symbol

        print(f"❌ 未提取到品种，消息: {message[:100]}...")
        return None

    def parse_tradingview_message(self, raw_message):
        """解析TradingView原始消息 - 支持新格式"""
        # 如果消息是JSON格式，提取raw_message字段
        if isinstance(raw_message, dict):
            # 获取原始消息内容
            raw_msg = raw_message.get("raw_message", str(raw_message))
            # 重新调用自身处理字符串
            return self.parse_tradingview_message(raw_msg)

        # 如果是字符串，尝试解析
        parsed_data = {
            "raw_message": raw_message,
            "symbol": "未知品种",
            "signal": "信号",
            "price": "N/A",
            "strategy": "RSI",
            "action": "",
            "contracts": "",
            "position_size": "",
            "timeframe": "14"
        }

        # 1. 标准化消息格式,删除换行符和空格
        clean_message = self.normalize_message(raw_message)

        if CONFIG["debug"]:
            print(f"📝 标准化后消息: '{clean_message}'")

        # ============ 解析逻辑 ============

        # 2. 提取策略名称 - 允许空格
        strategy_match = re.search(r'策略[:：]\s*(\w+)', clean_message)
        if strategy_match:
            parsed_data["strategy"] = strategy_match.group(1).strip()
            print(f"🔍 提取到策略: {parsed_data['strategy']}")
        else:
            # 尝试其他模式
            strategy_match2 = re.search(r'策略名称[:：]\s*(\w+)', clean_message)
            if strategy_match2:
                parsed_data["strategy"] = strategy_match2.group(1).strip()
                print(f"🔍 提取到策略名称: {parsed_data['strategy']}")

        # 3. 提取方向 - 允许空格
        direction_match = re.search(r'方向[:：]\s*(\w+)', clean_message)
        if not direction_match:
            # 尝试英文格式
            direction_match = re.search(r'direction[:：]\s*(\w+)', clean_message, re.IGNORECASE)

        if direction_match:
            direction = direction_match.group(1).strip().lower()
            print(f"🔍 提取到方向: {direction}")
            if "buy" in direction or "买入" in direction:
                parsed_data["signal"] = "买入"
                parsed_data["action"] = "买入"
            elif "sell" in direction or "卖出" in direction:
                parsed_data["signal"] = "卖出"
                parsed_data["action"] = "卖出"

        # 4. 提取数量 - 允许空格
        quantity_match = re.search(r'数量[:：]\s*([\d.-]+)', clean_message)
        if not quantity_match:
            # 尝试英文格式
            quantity_match = re.search(r'quantity[:：]\s*([\d.-]+)', clean_message, re.IGNORECASE)
            if not quantity_match:
                quantity_match = re.search(r'volume[:：]\s*([\d.-]+)', clean_message, re.IGNORECASE)

        if quantity_match:
            parsed_data["contracts"] = quantity_match.group(1).strip()
            parsed_data["position_size"] = parsed_data["contracts"]
            print(f"🔍 提取到数量: {parsed_data['contracts']}")

        # 5. 提取交易品种
        symbol = self.extract_symbol(clean_message)
        if symbol:
            parsed_data["symbol"] = symbol

        # 6. 提取价格 - 多个模式，允许空格
        price_patterns = [
            r'买入价格[:：]\s*([\d.-]+)',
            r'卖出价格[:：]\s*([\d.-]+)',
            r'价格[:：]\s*([\d.-]+)',
            r'price[:：]\s*([\d.-]+)',
        ]

        for pattern in price_patterns:
            match = re.search(pattern, clean_message, re.IGNORECASE)
            if match:
                parsed_data["price"] = match.group(1).strip()
                print(f"🔍 使用模式 '{pattern}' 提取到价格: {parsed_data['price']}")
                break

        # 7. 如果没有提取到信号，尝试从整个消息判断
        if not parsed_data["signal"]:
            if "buy" in clean_message.lower() or "买入" in clean_message:
                parsed_data["signal"] = "买入"
                parsed_data["action"] = "买入"
            elif "sell" in clean_message.lower() or "卖出" in clean_message:
                parsed_data["signal"] = "卖出"
                parsed_data["action"] = "卖出"

        # 8. 调试输出
        if CONFIG["debug"]:
            print(f"\n📊 最终解析结果:")
            print(f"   品种: {parsed_data['symbol']}")
            print(f"   方向: {parsed_data['signal']}")
            print(f"   策略: {parsed_data['strategy']}")
            print(f"   数量: {parsed_data['contracts']}")
            print(f"   价格: {parsed_data['price']}")

            # 显示所有关键字的匹配情况
            print(f"\n🔍 关键字匹配测试:")
            keywords = ['策略', '方向', '数量', '品种', '价格', '成交币种']
            for keyword in keywords:
                if keyword in clean_message:
                    idx = clean_message.find(keyword)
                    context = clean_message[max(0, idx - 10):min(len(clean_message), idx + 20)]
                    print(f"   '{keyword}' 找到: ...{context}...")

        return parsed_data

    def format_signal_message(self, signal_data):
        """格式化交易信号为钉钉消息"""
        # 如果signal_data是字符串，先解析
        if isinstance(signal_data, str):
            signal_data = self.parse_tradingview_message(signal_data)

        # 获取字段值
        symbol = signal_data.get("symbol", "未知品种")
        raw_message = signal_data.get("raw_message", "")
        signal_type = signal_data.get("signal", "")

        # 如果signal字段为空，从action字段获取
        if not signal_type and "action" in signal_data:
            signal_type = signal_data["action"]

        # 如果还是没有，从原始消息判断
        if not signal_type:
            if "buy" in raw_message.lower() or "买入" in raw_message:
                signal_type = "买入"
            elif "sell" in raw_message.lower() or "卖出" in raw_message:
                signal_type = "卖出"
            else:
                signal_type = "交易"

        price = signal_data.get("price", "N/A")
        timeframe = signal_data.get("timeframe", "14")
        strategy = signal_data.get("strategy", "RSI")
        contracts = signal_data.get("contracts", "")
        position_size = signal_data.get("position_size", "")
        action = signal_data.get("action", signal_type)

        # 判断信号类型
        if "buy" in signal_type.lower() or "买入" in signal_type:
            emoji = "🟢"
            action_display = "买入"
        elif "sell" in signal_type.lower() or "卖出" in signal_type:
            emoji = "🔴"
            action_display = "卖出"
        else:
            emoji = "🔔"
            action_display = signal_type

        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 构建详细消息
        title = f"{emoji} {symbol} {action_display}信号"

        # 基础信息
        message_lines = [
            f"## {title}",
            "",
            f"**交易品种**: {symbol}",
            f"**信号类型**: {action_display} {emoji}",
            f"**策略名称**: {strategy}",
            f"**触发时间**: {current_time}",
            ""
        ]

        # 交易详情
        details = []
        if contracts:
            details.append(f"**交易数量**: {contracts}")

        if price and price != "N/A":
            details.append(f"**成交价格**: {price}")

        if position_size and position_size != contracts:
            try:
                pos = float(position_size)
                pos_emoji = "📈" if pos > 0 else "📉" if pos < 0 else "⚖️"
                details.append(f"**持仓大小**: {pos_emoji} {position_size}")
            except:
                details.append(f"**持仓大小**: {position_size}")

        if details:
            message_lines.append("---")
            message_lines.append("### 📊 交易详情:")
            message_lines.extend(details)

        # # 原始消息 - 清理换行显示
        # if raw_message:
        #     message_lines.append("")
        #     message_lines.append("---")
        #     message_lines.append("### 📝 原始消息:")
        #     # 清理换行和多余空格
        #     clean_display = raw_message.replace('\n', ' ').replace('  ', ' ').strip()
        #     message_lines.append(f"`{clean_display}`")

        # # 建议操作
        # message_lines.append("")
        # message_lines.append("---")
        # message_lines.append("### 💡 建议操作:")
        # message_lines.append("1. 确认信号有效性")
        # message_lines.append("2. 检查风险管理")
        # message_lines.append("3. 执行交易计划")

        # 添加关键词（必须）
        message_lines.append("")
        message_lines.append(f"**关键词**: {self.config['dingtalk_keyword']}")

        return "\n".join(message_lines)

    def send_to_dingtalk(self, signal_data):
        """发送消息到钉钉"""
        try:
            # 格式化消息
            message = self.format_signal_message(signal_data)

            # 钉钉消息格式
            dingtalk_msg = {
                "msgtype": "markdown",
                "markdown": {
                    "title": f"{signal_data.get('symbol', '交易')}信号",
                    "text": message
                },
                "at": {
                    "atMobiles": [],
                    "isAtAll": False
                }
            }

            # 发送到钉钉
            headers = {'Content-Type': 'application/json'}
            response = requests.post(
                self.config["dingtalk_webhook"],
                headers=headers,
                data=json.dumps(dingtalk_msg),
                timeout=10
            )

            result = response.json()

            if result.get("errcode") == 0:
                symbol = signal_data.get('symbol', '未知') if isinstance(signal_data, dict) else '解析消息'
                print(f"✅ 信号发送成功: {symbol}")
                return True
            else:
                print(f"❌ 钉钉发送失败: {result.get('errmsg')}")
                return False

        except Exception as e:
            print(f"❌ 发送失败: {str(e)}")
            return False


bot = TradingViewBot(CONFIG)


@app.route('/webhook', methods=['POST'])
def webhook_handler():
    """处理Webhook请求"""
    try:
        # 获取原始数据
        raw_data = request.get_data(as_text=True).strip()

        if CONFIG["debug"]:
            print(f"📥 收到原始数据: '{raw_data}'")
            print(f"数据类型: {type(raw_data)}")

        # 尝试解析为JSON
        try:
            data = json.loads(raw_data)
            if isinstance(data, dict):
                signal_data = data
            else:
                signal_data = {"raw_message": str(data)}
        except json.JSONDecodeError:
            # 纯字符串处理
            signal_data = {"raw_message": raw_data}

        # 解析消息
        parsed_data = bot.parse_tradingview_message(signal_data)

        # 发送到钉钉
        success = bot.send_to_dingtalk(parsed_data)

        if success:
            return jsonify({"status": "success", "message": "信号已发送", "data": parsed_data}), 200
        else:
            return jsonify({"status": "error", "message": "发送失败", "data": parsed_data}), 500

    except Exception as e:
        error_msg = f"处理Webhook时出错: {str(e)}"
        print(f"❌ {error_msg}")
        return jsonify({"status": "error", "message": error_msg}), 500


@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({
        "status": "running",
        "service": "TradingView钉钉推送机器人",
        "timestamp": datetime.now().isoformat()
    })


@app.route('/test', methods=['POST'])
def test_parse():
    """测试解析接口"""
    try:
        raw_data = request.get_data(as_text=True).strip()
        result = bot.parse_tradingview_message(raw_data)
        return jsonify({
            "status": "success",
            "input": raw_data,
            "parsed": result
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


if __name__ == '__main__':
    print("=" * 60)
    print("TradingView钉钉推送机器人 - 支持新格式")
    print("=" * 60)
    print(f"📡 本地地址: http://localhost:{CONFIG['port']}/webhook")
    print(f"📡 内网地址: http://192.168.10.110:{CONFIG['port']}/webhook")
    print(f"🌐 公网地址: {CONFIG['public_url']}/webhook")
    print("=" * 60)
    print("✅ 支持的消息格式:")
    print('   1. "策略:RSI方向:sell数量:3.6788品种:ETHUSDT买入价格:3611"')
    print('   2. "策略:MACD方向:buy数量:2.5品种:BTCUSDT买入价格:52000"')
    print('   3. "方向:sell数量:2品种:BTCUSDT价格:50000"')
    print('   4. "策略:布林带方向:卖出数量:10成交币种:AAPL买入价格:180"')
    print("=" * 60)

    # 启动前测试
    print("\n🚀 启动前测试解析功能:")
    test_messages = [
        "策略:RSI方向:sell数量:3.6788品种:ETHUSDT买入价格:3611",
        "策略:MACD方向:buy数量:2.5品种:BTCUSDT买入价格:52000",
        "方向:sell数量:2品种:BTCUSDT价格:50000",
        "策略:布林带方向:卖出数量:10成交币种:AAPL买入价格:180",
        "策略:RSI方向:buy数量:1.5品种:ETHUSDT",
    ]

    for msg in test_messages:
        print(f"\n{'=' * 40}")
        print(f"测试消息: {msg}")
        result = bot.parse_tradingview_message(msg)
        print(f"解析结果:")
        print(f"  品种: {result['symbol']}")
        print(f"  方向: {result['signal']}")
        print(f"  策略: {result['strategy']}")
        print(f"  数量: {result['contracts']}")
        print(f"  价格: {result['price']}")

    print("=" * 60)
    print("🚀 启动服务器...")
    app.run(host='0.0.0.0', port=CONFIG['port'], debug=CONFIG['debug'])
