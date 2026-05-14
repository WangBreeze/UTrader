"""回测异步任务"""

from .celery_app import app
from typing import Dict, Any
import sys
from pathlib import Path

# 添加C++模块路径
cpp_build_path = Path(__file__).parent.parent.parent / "cpp_core" / "build"
if cpp_build_path.exists():
    sys.path.insert(0, str(cpp_build_path))


@app.task(bind=True, name="backtest.run")
def run_backtest_task(self, request: Dict[str, Any]) -> Dict[str, Any]:
    """异步执行回测任务
    
    Args:
        request: 回测请求参数
        
    Returns:
        回测结果
    """
    try:
        # 更新状态
        self.update_state(state="PROGRESS", meta={"progress": 0, "status": "初始化"})
        
        # 导入C++核心
        try:
            import quant_core
        except ImportError:
            return {"error": "C++核心模块未编译"}
        
        # 加载数据
        self.update_state(state="PROGRESS", meta={"progress": 10, "status": "加载数据"})
        
        from backend.data_fetcher.stock_data import StockDataFetcher
        fetcher = StockDataFetcher()
        df = fetcher.load_bars(
            request["symbol"],
            request["start_date"],
            request["end_date"]
        )
        
        if df is None or df.empty:
            return {"error": f"未找到 {request['symbol']} 的数据"}
        
        # 准备数据
        self.update_state(state="PROGRESS", meta={"progress": 30, "status": "准备数据"})
        
        data_bundle = quant_core.DataBundle()
        data_bundle.timestamps = df.index.astype(int).tolist()
        data_bundle.opens = df["open"].tolist()
        data_bundle.highs = df["high"].tolist()
        data_bundle.lows = df["low"].tolist()
        data_bundle.closes = df["close"].tolist()
        data_bundle.volumes = df["volume"].tolist()
        data_bundle.amounts = df["amount"].tolist() if "amount" in df.columns else [0] * len(df)
        
        # 创建引擎
        self.update_state(state="PROGRESS", meta={"progress": 40, "status": "创建引擎"})
        
        config = quant_core.BacktestConfig()
        config.initial_capital = request.get("initial_capital", 1000000)
        config.commission_rate = request.get("commission_rate", 0.0003)
        config.slippage = request.get("slippage", 0.001)
        
        engine = quant_core.BacktestEngine(config)
        engine.load_data(data_bundle)
        
        # 加载策略
        self.update_state(state="PROGRESS", meta={"progress": 50, "status": "加载策略"})
        
        from backend.services.strategy_loader import StrategyLoader
        loader = StrategyLoader()
        strategy = loader.get_strategy(request["strategy_name"])
        
        if not strategy:
            return {"error": f"策略 {request['strategy_name']} 不存在"}
        
        # 配置指标
        self.update_state(state="PROGRESS", meta={"progress": 60, "status": "计算指标"})
        strategy.configure_indicators(engine, request.get("params", {}))
        
        # 运行回测
        self.update_state(state="PROGRESS", meta={"progress": 70, "status": "运行回测"})
        result = engine.run(strategy.create_signal_fn(request.get("params", {})))
        
        # 返回结果
        self.update_state(state="PROGRESS", meta={"progress": 100, "status": "完成"})
        
        return {
            "total_return": result.total_return,
            "annual_return": result.annual_return,
            "sharpe_ratio": result.sharpe_ratio,
            "max_drawdown": result.max_drawdown,
            "win_rate": result.win_rate,
            "profit_factor": result.profit_factor,
            "total_trades": result.total_trades,
            "equity_curve": result.equity_curve,
            "drawdown_curve": result.drawdown_curve,
            "timestamps": result.timestamps,
            "trades": [{
                "symbol": t.symbol,
                "direction": t.direction,
                "quantity": t.quantity,
                "price": t.price,
                "amount": t.amount,
                "commission": t.commission,
                "timestamp": t.timestamp,
                "pnl": t.pnl
            } for t in result.trades]
        }
        
    except Exception as e:
        return {"error": str(e)}
