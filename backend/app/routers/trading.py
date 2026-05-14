"""实时交易路由"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List, Optional, Dict
from datetime import datetime

from ..services.sim_broker import SimBroker, OrderSide, OrderStatus
from ..routers.auth import verify_token, UserInfo

router = APIRouter()

# 模拟券商实例（生产环境应使用数据库存储）
brokers: Dict[str, SimBroker] = {}


def get_broker(user: UserInfo = Depends(verify_token)) -> SimBroker:
    """获取用户的模拟券商实例"""
    if not user:
        raise HTTPException(status_code=401, detail="未登录")
    
    if user.username not in brokers:
        broker = SimBroker()
        broker.login()
        brokers[user.username] = broker
    
    return brokers[user.username]


class OrderRequest(BaseModel):
    symbol: str
    side: str  # "BUY" or "SELL"
    quantity: float
    price: float


class PriceRequest(BaseModel):
    symbol: str


@router.get("/account")
async def get_account(broker: SimBroker = Depends(get_broker)):
    """获取账户信息"""
    account = broker.get_account()
    pnl = broker.get_pnl_summary()
    
    return {
        "account_id": account.account_id,
        "cash": account.cash,
        "total_value": account.total_value,
        "pnl": pnl,
        "position_count": len(account.positions)
    }


@router.get("/positions")
async def get_positions(broker: SimBroker = Depends(get_broker)):
    """获取持仓列表"""
    positions = broker.get_positions()
    
    return [
        {
            "symbol": pos.symbol,
            "quantity": pos.quantity,
            "avg_price": pos.avg_price,
            "current_price": pos.current_price,
            "market_value": pos.market_value,
            "unrealized_pnl": pos.unrealized_pnl,
            "unrealized_pnl_pct": (pos.current_price / pos.avg_price - 1) * 100 if pos.avg_price > 0 else 0
        }
        for pos in positions
    ]


@router.post("/order")
async def place_order(
    request: OrderRequest,
    broker: SimBroker = Depends(get_broker)
):
    """下单"""
    # 验证方向
    try:
        side = OrderSide(request.side)
    except ValueError:
        raise HTTPException(status_code=400, detail="无效的订单方向，必须是 BUY 或 SELL")
    
    # 验证数量
    if request.quantity <= 0:
        raise HTTPException(status_code=400, detail="数量必须大于0")
    
    # 验证价格
    if request.price <= 0:
        raise HTTPException(status_code=400, detail="价格必须大于0")
    
    # 下单
    order = broker.place_order(
        symbol=request.symbol,
        side=side,
        quantity=request.quantity,
        price=request.price
    )
    
    if order.status == OrderStatus.REJECTED:
        raise HTTPException(status_code=400, detail="订单被拒绝：资金或持仓不足")
    
    return {
        "order_id": order.order_id,
        "symbol": order.symbol,
        "side": order.side.value,
        "quantity": order.filled_quantity,
        "price": order.filled_price,
        "commission": order.commission,
        "status": order.status.value,
        "time": order.created_at.isoformat()
    }


@router.get("/orders")
async def get_orders(broker: SimBroker = Depends(get_broker)):
    """获取订单列表"""
    orders = broker.get_orders()
    
    return [
        {
            "order_id": order.order_id,
            "symbol": order.symbol,
            "side": order.side.value,
            "quantity": order.quantity,
            "price": order.price,
            "filled_quantity": order.filled_quantity,
            "filled_price": order.filled_price,
            "commission": order.commission,
            "status": order.status.value,
            "time": order.created_at.isoformat()
        }
        for order in orders
    ]


@router.get("/history")
async def get_trade_history(broker: SimBroker = Depends(get_broker)):
    """获取交易历史"""
    return broker.get_trade_history()


@router.get("/pnl")
async def get_pnl(broker: SimBroker = Depends(get_broker)):
    """获取盈亏汇总"""
    return broker.get_pnl_summary()


@router.post("/reset")
async def reset_account(broker: SimBroker = Depends(get_broker)):
    """重置账户"""
    broker.reset()
    return {"message": "账户已重置"}


@router.get("/price/{symbol}")
async def get_price(symbol: str, broker: SimBroker = Depends(get_broker)):
    """获取股票价格"""
    price = broker.get_current_price(symbol)
    
    if price == 0:
        raise HTTPException(status_code=404, detail="无法获取价格")
    
    return {
        "symbol": symbol,
        "price": price,
        "time": datetime.now().isoformat()
    }
