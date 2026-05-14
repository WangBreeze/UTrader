"""模拟券商

用于策略回测和模拟交易
"""

import uuid
from datetime import datetime
from typing import List, Dict, Optional
from .broker_base import (
    BrokerBase, Order, Position, Account,
    OrderSide, OrderStatus
)


class SimBroker(BrokerBase):
    """模拟券商
    
    提供完整的模拟交易功能，包括：
    - 买卖下单
    - 仓位管理
    - 盈亏计算
    - 佣金和滑点
    """
    
    def __init__(
        self,
        initial_capital: float = 1000000,
        commission_rate: float = 0.0003,
        slippage: float = 0.001,
        stamp_tax: float = 0.001
    ):
        self.account_id = f"SIM_{uuid.uuid4().hex[:8]}"
        self.initial_capital = initial_capital
        self.cash = initial_capital
        self.commission_rate = commission_rate
        self.slippage = slippage
        self.stamp_tax = stamp_tax
        
        self.positions: Dict[str, Position] = {}
        self.orders: List[Order] = []
        self.is_logged_in = False
        
        # 价格缓存
        self.price_cache: Dict[str, float] = {}
    
    def login(self, account: str = "", password: str = "") -> bool:
        """登录（模拟账户无需认证）"""
        self.is_logged_in = True
        return True
    
    def set_price(self, symbol: str, price: float):
        """设置股票价格（用于模拟）"""
        self.price_cache[symbol] = price
    
    def get_current_price(self, symbol: str) -> float:
        """获取当前价格"""
        if symbol in self.price_cache:
            return self.price_cache[symbol]
        
        # 尝试从 akshare 获取实时价格
        try:
            import akshare as ak
            df = ak.stock_zh_a_spot_em()
            row = df[df['代码'] == symbol]
            if not row.empty:
                price = float(row.iloc[0]['最新价'])
                self.price_cache[symbol] = price
                return price
        except Exception:
            pass
        
        # 如果都没有，返回持仓均价或0
        if symbol in self.positions:
            return self.positions[symbol].avg_price
        return 0
    
    def get_account(self) -> Account:
        """获取账户信息"""
        # 更新持仓市值
        total_market_value = 0
        for symbol, pos in self.positions.items():
            current_price = self.get_current_price(symbol)
            pos.current_price = current_price
            pos.market_value = pos.quantity * current_price
            pos.unrealized_pnl = (current_price - pos.avg_price) * pos.quantity
            total_market_value += pos.market_value
        
        return Account(
            account_id=self.account_id,
            cash=self.cash,
            total_value=self.cash + total_market_value,
            positions=self.positions.copy(),
            orders=self.orders.copy()
        )
    
    def get_positions(self) -> List[Position]:
        """获取持仓"""
        account = self.get_account()
        return list(account.positions.values())
    
    def get_orders(self) -> List[Order]:
        """获取订单"""
        return self.orders.copy()
    
    def place_order(
        self,
        symbol: str,
        side: OrderSide,
        quantity: float,
        price: float
    ) -> Order:
        """下单"""
        # 计算执行价格（含滑点）
        if side == OrderSide.BUY:
            exec_price = price * (1 + self.slippage)
        else:
            exec_price = price * (1 - self.slippage)
        
        # 计算金额
        amount = exec_price * quantity
        
        # 计算佣金
        commission = amount * self.commission_rate
        
        # 卖出时加印花税
        if side == OrderSide.SELL:
            commission += amount * self.stamp_tax
        
        # 检查资金/持仓
        if side == OrderSide.BUY:
            if self.cash < amount + commission:
                return Order(
                    order_id=uuid.uuid4().hex[:8],
                    symbol=symbol,
                    side=side,
                    quantity=quantity,
                    price=price,
                    status=OrderStatus.REJECTED
                )
        else:
            if symbol not in self.positions or self.positions[symbol].quantity < quantity:
                return Order(
                    order_id=uuid.uuid4().hex[:8],
                    symbol=symbol,
                    side=side,
                    quantity=quantity,
                    price=price,
                    status=OrderStatus.REJECTED
                )
        
        # 创建订单
        order = Order(
            order_id=uuid.uuid4().hex[:8],
            symbol=symbol,
            side=side,
            quantity=quantity,
            price=price,
            status=OrderStatus.FILLED,
            filled_quantity=quantity,
            filled_price=exec_price,
            commission=commission
        )
        
        # 执行交易
        if side == OrderSide.BUY:
            self._execute_buy(symbol, quantity, exec_price, commission)
        else:
            self._execute_sell(symbol, quantity, exec_price, commission)
        
        self.orders.append(order)
        return order
    
    def _execute_buy(self, symbol: str, quantity: float, price: float, commission: float):
        """执行买入"""
        amount = price * quantity
        
        # 扣除资金
        self.cash -= (amount + commission)
        
        # 更新持仓
        if symbol in self.positions:
            pos = self.positions[symbol]
            total_cost = pos.avg_price * pos.quantity + price * quantity
            pos.quantity += quantity
            pos.avg_price = total_cost / pos.quantity
        else:
            self.positions[symbol] = Position(
                symbol=symbol,
                quantity=quantity,
                avg_price=price,
                current_price=price
            )
    
    def _execute_sell(self, symbol: str, quantity: float, price: float, commission: float):
        """执行卖出"""
        amount = price * quantity
        
        # 增加资金
        self.cash += (amount - commission)
        
        # 更新持仓
        pos = self.positions[symbol]
        realized_pnl = (price - pos.avg_price) * quantity - commission
        pos.realized_pnl += realized_pnl
        pos.quantity -= quantity
        
        # 清空持仓
        if pos.quantity <= 0:
            del self.positions[symbol]
    
    def cancel_order(self, order_id: str) -> bool:
        """撤单（模拟盘订单直接成交，无法撤单）"""
        return False
    
    def get_trade_history(self) -> List[Dict]:
        """获取交易历史"""
        history = []
        for order in self.orders:
            if order.status == OrderStatus.FILLED:
                history.append({
                    "order_id": order.order_id,
                    "symbol": order.symbol,
                    "side": order.side.value,
                    "quantity": order.filled_quantity,
                    "price": order.filled_price,
                    "amount": order.filled_price * order.filled_quantity,
                    "commission": order.commission,
                    "time": order.created_at.isoformat()
                })
        return history
    
    def get_pnl_summary(self) -> Dict:
        """获取盈亏汇总"""
        # 先更新持仓市值
        account = self.get_account()
        
        total_realized = sum(pos.realized_pnl for pos in self.positions.values())
        total_unrealized = sum(pos.unrealized_pnl for pos in self.positions.values())
        total_commission = sum(order.commission for order in self.orders)
        
        return {
            "initial_capital": self.initial_capital,
            "current_value": account.total_value,
            "total_return": (account.total_value - self.initial_capital) / self.initial_capital,
            "cash": self.cash,
            "market_value": sum(pos.market_value for pos in self.positions.values()),
            "realized_pnl": total_realized,
            "unrealized_pnl": total_unrealized,
            "total_pnl": total_realized + total_unrealized,
            "commission": total_commission,
            "trade_count": len([o for o in self.orders if o.status == OrderStatus.FILLED])
        }
    
    def reset(self):
        """重置账户"""
        self.cash = self.initial_capital
        self.positions.clear()
        self.orders.clear()
        self.price_cache.clear()
