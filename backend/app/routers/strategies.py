"""策略管理路由"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from pathlib import Path
import importlib.util

router = APIRouter()


class StrategyInfo(BaseModel):
    name: str
    description: str
    params: Dict[str, Any]
    version: str = "1.0.0"


class StrategyCreate(BaseModel):
    name: str
    code: str
    description: str = ""
    params: Dict[str, Any] = {}


@router.get("/list", response_model=List[StrategyInfo])
async def list_strategies():
    """列出所有策略"""
    from ...services.strategy_loader import StrategyLoader
    
    loader = StrategyLoader()
    strategies = loader.list_strategies()
    
    return [
        StrategyInfo(
            name=s["name"],
            description=s.get("description", ""),
            params=s.get("params", {})
        )
        for s in strategies
    ]


@router.get("/{strategy_name}")
async def get_strategy(strategy_name: str):
    """获取策略详情"""
    from ...services.strategy_loader import StrategyLoader
    
    loader = StrategyLoader()
    strategy = loader.get_strategy_info(strategy_name)
    
    if not strategy:
        raise HTTPException(status_code=404, detail="策略不存在")
    
    return strategy


@router.post("/create")
async def create_strategy(request: StrategyCreate):
    """创建新策略"""
    strategies_dir = Path(__file__).parent.parent.parent.parent / "plugins" / "strategies"
    strategies_dir.mkdir(parents=True, exist_ok=True)
    
    # 生成策略文件
    file_path = strategies_dir / f"{request.name.lower().replace(' ', '_')}.py"
    
    if file_path.exists():
        raise HTTPException(status_code=400, detail="策略已存在")
    
    # 策略模板
    template = f'''"""策略: {request.name}

{request.description}
"""

from backend.services.strategy_base import StrategyBase


class Strategy(StrategyBase):
    """{request.name}策略"""
    
    name = "{request.name}"
    description = """{request.description}"""
    
    default_params = {request.params}
    
    def configure_indicators(self, engine, params):
        """配置技术指标"""
        # 添加你的指标
        # engine.add_indicator("SMA", {{"period": params.get("fast", 5)}})
        pass
    
    def create_signal_fn(self, params):
        """创建信号函数"""
        def signal_fn(ctx):
            # ctx.index - 当前索引
            # ctx.position - 当前持仓
            # ctx.cash - 可用资金
            # ctx.equity - 总权益
            # ctx.get_close() - 当前收盘价
            # ctx.get_indicator("SMA", 0) - 获取指标值
            
            # 你的交易逻辑
            return 0  # 0=HOLD, 1=BUY, -1=SELL
        
        return signal_fn
'''
    
    file_path.write_text(template, encoding="utf-8")
    
    return {"message": "策略创建成功", "file": str(file_path)}


@router.delete("/{strategy_name}")
async def delete_strategy(strategy_name: str):
    """删除策略"""
    strategies_dir = Path(__file__).parent.parent.parent.parent / "plugins" / "strategies"
    file_path = strategies_dir / f"{strategy_name.lower().replace(' ', '_')}.py"
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="策略不存在")
    
    file_path.unlink()
    
    return {"message": "策略已删除"}
