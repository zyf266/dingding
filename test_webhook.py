# test_new_format.py
import requests

# 新格式测试消息
test_messages = [
    # 您的新格式
    "策略:RSI 方向:sell 数量:3.6788 品种:ETHUSDT 买入价格:3611",

    # 可能的变体
    "策略:MACD 方向:buy 数量:2.5 品种:BTCUSDT 买入价格:52000",
    # "策略:布林带方向:卖出数量:10成交币种:AAPL买入价格:180",
    #
    # # 缺少部分字段
    # "策略:RSI方向:buy数量:1.5品种:ETHUSDT",
    # "方向:sell数量:2品种:BTCUSDT价格:50000",
]

for i, test_message in enumerate(test_messages, 1):
    print(f"\n{'=' * 60}")
    print(f"测试用例 {i}:")
    print(f"{'=' * 60}")
    print(f"消息: {test_message}")

    try:
        response = requests.post(
            "https://1184xr2869az5.vicp.fun/webhook",
            data=test_message,
            headers={'Content-Type': 'text/plain'},
            timeout=10
        )

        print(f"状态码: {response.status_code}")
        print(f"响应: {response.text}")

    except Exception as e:
        print(f"错误: {e}")