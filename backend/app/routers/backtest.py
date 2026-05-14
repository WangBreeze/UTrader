"""回测路由"""

from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import date
import sys
from pathlib import Path

# 添加C++模块路径
cpp_build_path = Path(__file__).parent.parent.parent.parent / "cpp_core" / "build"
if cpp_build_path.exists():
    sys.path.insert(0, str(cpp_build_path))

router = APIRouter()


class BacktestRequest(BaseModel):
    strategy_name: str
    symbol: str
    start_date: str
    end_date: str
    params: Dict[str, Any] = {}
    initial_capital: float = 1000000.0
    commission_rate: float = 0.0003
    slippage: float = 0.001


class BacktestResponse(BaseModel):
    task_id: str
    status: str
    message: str


class BacktestResult(BaseModel):
    total_return: float
    annual_return: float
    sharpe_ratio: float
    max_drawdown: float
    win_rate: float
    profit_factor: float
    total_trades: int
    equity_curve: List[float]
    drawdown_curve: List[float]
    timestamps: List[int]
    trades: List[Dict]


# 任务存储（生产环境应使用Redis）
tasks = {}


@router.post("/run", response_model=BacktestResponse)
async def run_backtest(
    request: BacktestRequest,
    background_tasks: BackgroundTasks
):
    """提交回测任务"""
    import uuid
    task_id = str(uuid.uuid4())[:8]
    
    tasks[task_id] = {"status": "pending", "result": None}
    
    # 异步执行回测
    background_tasks.add_task(
        execute_backtest,
        task_id,
        request
    )
    
    return BacktestResponse(
        task_id=task_id,
        status="pending",
        message="回测任务已提交"
    )


@router.get("/status/{task_id}")
async def get_backtest_status(task_id: str):
    """获取回测任务状态"""
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    return tasks[task_id]


@router.get("/result/{task_id}", response_model=BacktestResult)
async def get_backtest_result(task_id: str):
    """获取回测结果"""
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    task = tasks[task_id]
    if task["status"] != "completed":
        raise HTTPException(status_code=400, detail=f"任务状态: {task['status']}")
    
    return task["result"]


@router.get("/strategies")
async def list_strategies():
    """列出可用策略"""
    from ...services.strategy_loader import StrategyLoader
    
    loader = StrategyLoader()
    strategies = loader.list_strategies()
    
    return {"strategies": strategies}


def execute_backtest(task_id: str, request: BacktestRequest):
    """执行回测（后台任务）"""
    try:
        tasks[task_id]["status"] = "running"
        
        # 导入C++核心
        try:
            import quant_core
        except ImportError:
            tasks[task_id]["status"] = "error"
            tasks[task_id]["result"] = {"error": "C++核心模块未编译"}
            return
        
        # 加载数据
        from ...data_fetcher.stock_data import StockDataFetcher
        fetcher = StockDataFetcher()
        df = fetcher.load_bars(request.symbol, request.start_date, request.end_date)
        
        if df is None or df.empty:
            tasks[task_id]["status"] = "error"
            tasks[task_id]["result"] = {"error": f"未找到 {request.symbol} 的数据"}
            return
        
        # 准备数据
        data_bundle = quant_core.DataBundle()
        data_bundle.timestamps = df.index.astype(int).tolist()
        data_bundle.opens = df["open"].tolist()
        data_bundle.highs = df["high"].tolist()
        data_bundle.lows = df["low"].tolist()
        data_bundle.closes = df["close"].tolist()
        data_bundle.volumes = df["volume"].tolist()
        data_bundle.amounts = df["amount"].tolist() if "amount" in df.columns else [0] * len(df)
        
        # 创建回测引擎
        config = quant_core.BacktestConfig()
        config.initial_capital = request.initial_capital
        config.commission_rate = request.commission_rate
        config.slippage = request.slippage
        
        engine = quant_core.BacktestEngine(config)
        engine.load_data(data_bundle)
        
        # 加载策略
        from ...services.strategy_loader import StrategyLoader
        loader = StrategyLoader()
        strategy = loader.get_strategy(request.strategy_name)
        
        if not strategy:
            tasks[task_id]["status"] = "error"
            tasks[task_id]["result"] = {"error": f"策略 {request.strategy_name} 不存在"}
            return
        
        # 配置指标
        strategy.configure_indicators(engine, request.params)
        
        # 运行回测
        result = engine.run(strategy.create_signal_fn(request.params))
        
        # 返回结果
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["result"] = BacktestResult(
            total_return=result.total_return,
            annual_return=result.annual_return,
            sharpe_ratio=result.sharpe_ratio,
            max_drawdown=result.max_drawdown,
            win_rate=result.win_rate,
            profit_factor=result.profit_factor,
            total_trades=result.total_trades,
            equity_curve=result.equity_curve,
            drawdown_curve=result.drawdown_curve,
            timestamps=result.timestamps,
            trades=[{
                "symbol": t.symbol,
                "direction": t.direction,
                "quantity": t.quantity,
                "price": t.price,
                "amount": t.amount,
                "commission": t.commission,
                "timestamp": t.timestamp,
                "pnl": t.pnl
            } for t in result.trades]
        )
        
    except Exception as e:
        tasks[task_id]["status"] = "error"
        tasks[task_id]["result"] = {"error": str(e)}
