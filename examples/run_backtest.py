"""完整回测示例

演示从数据获取到回测的完整流程
"""

import sys
from pathlib import Path

# 添加路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "cpp_core" / "build"))


def run_sample_backtest():
    """运行样本数据回测"""
    import quant_core
    
    print("=" * 60)
    print("A股量化交易系统 - 回测示例")
    print("=" * 60)
    
    # 1. 创建样本数据
    print("\n[1] 创建样本数据...")
    data = quant_core.DataBundle()
    n = 252  # 一年交易日
    data.timestamps = list(range(n))
    
    # 模拟股价：随机游走 + 趋势
    import random
    random.seed(42)
    
    closes = []
    price = 100.0
    for i in range(n):
        # 添加一些趋势和随机性
        trend = 0.0002  # 微小上涨趋势
        noise = random.gauss(0, 0.015)
        price *= (1 + trend + noise)
        closes.append(price)
    
    data.opens = closes[:]
    data.highs = [p * (1 + abs(random.gauss(0, 0.005))) for p in closes]
    data.lows = [p * (1 - abs(random.gauss(0, 0.005))) for p in closes]
    data.closes = closes
    data.volumes = [random.uniform(500000, 2000000) for _ in range(n)]
    data.amounts = [c * v for c, v in zip(closes, data.volumes)]
    
    print(f"   数据量: {n} 天")
    print(f"   起始价格: {closes[0]:.2f}")
    print(f"   结束价格: {closes[-1]:.2f}")
    print(f"   价格变化: {(closes[-1]/closes[0]-1)*100:.2f}%")
    
    # 2. 配置回测引擎
    print("\n[2] 配置回测引擎...")
    config = quant_core.BacktestConfig()
    config.initial_capital = 1000000  # 100万
    config.commission_rate = 0.0003   # 万三佣金
    config.slippage = 0.001           # 0.1%滑点
    config.stamp_tax = 0.001          # 千一印花税
    
    engine = quant_core.BacktestEngine(config)
    engine.load_data(data)
    
    # 3. 添加技术指标
    print("\n[3] 添加技术指标...")
    engine.add_indicator("SMA", {"period": 5})
    engine.add_indicator("SMA", {"period": 20})
    engine.add_indicator("RSI", {"period": 14})
    print("   - SMA(5)")
    print("   - SMA(20)")
    print("   - RSI(14)")
    
    # 4. 定义交易策略
    print("\n[4] 运行回测: 双均线策略...")
    
    def dual_ma_strategy(ctx):
        """双均线策略"""
        fast_ma = ctx.get_indicator(0)  # SMA(5)
        slow_ma = ctx.get_indicator(1)  # SMA(20)
        rsi = ctx.get_indicator(2)      # RSI(14)
        
        # NaN 检查
        if fast_ma != fast_ma or slow_ma != slow_ma or rsi != rsi:
            return quant_core.Signal.HOLD
        
        # 金叉 + RSI 确认
        if fast_ma > slow_ma and ctx.position == 0 and rsi < 70:
            return quant_core.Signal.BUY
        
        # 死叉 或 RSI 超买
        if (fast_ma < slow_ma or rsi > 80) and ctx.position > 0:
            return quant_core.Signal.SELL
        
        return quant_core.Signal.HOLD
    
    result = engine.run(dual_ma_strategy)
    
    # 5. 输出结果
    print("\n" + "=" * 60)
    print("回测结果")
    print("=" * 60)
    
    print(f"\n【绩效指标】")
    print(f"  总收益率:     {result.total_return*100:>10.2f}%")
    print(f"  年化收益率:   {result.annual_return*100:>10.2f}%")
    print(f"  夏普比率:     {result.sharpe_ratio:>10.2f}")
    print(f"  最大回撤:     {result.max_drawdown*100:>10.2f}%")
    print(f"  胜率:         {result.win_rate*100:>10.1f}%")
    print(f"  盈亏比:       {result.profit_factor:>10.2f}")
    print(f"  总交易次数:   {result.total_trades:>10d}")
    
    # 6. 输出交易记录
    if result.trades:
        print(f"\n【最近交易记录】(最多显示10笔)")
        print(f"  {'时间':>12} {'方向':>6} {'价格':>10} {'盈亏':>12}")
        print(f"  {'-'*42}")
        
        for trade in result.trades[-10:]:
            direction = "买入" if trade.direction == "BUY" else "卖出"
            pnl_str = f"{trade.pnl:+.2f}" if trade.direction == "SELL" else "-"
            print(f"  {trade.timestamp:>12} {direction:>6} {trade.price:>10.2f} {pnl_str:>12}")
    
    # 7. 输出净值曲线统计
    if result.equity_curve:
        initial = result.equity_curve[0]
        final = result.equity_curve[-1]
        print(f"\n【净值曲线】")
        print(f"  初始资金:     {initial:>12.2f}")
        print(f"  最终资金:     {final:>12.2f}")
        print(f"  利润:         {final-initial:>+12.2f}")
    
    print("\n" + "=" * 60)
    print("回测完成!")
    print("=" * 60)
    
    return result


if __name__ == "__main__":
    run_sample_backtest()
