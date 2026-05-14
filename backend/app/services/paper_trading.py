"""模拟实盘交易系统"""

import json
import os
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict
from pathlib import Path


@dataclass
class Position:
    """持仓"""
    symbol: str
    name: str
    quantity: int
    avg_price: float
    current_price: float
    market_value: float
    profit: float
    profit_pct: float


@dataclass
class TradeRecord:
    """交易记录"""
    timestamp: str
    symbol: str
    name: str
    direction: str  # BUY / SELL
    price: float
    quantity: int
    amount: float
    commission: float
    profit: float


class PaperTradingAccount:
    """模拟交易账户"""
    
    def __init__(self, initial_capital: float = 1000000, account_name: str = "default"):
        self.account_name = account_name
        self.initial_capital = initial_capital
        self.cash = initial_capital
        self.positions: Dict[str, Position] = {}
        self.trades: List[TradeRecord] = []
        self.commission_rate = 0.0003  # 万三
        self.stamp_tax_rate = 0.001    # 千一（卖出）
        self.data_dir = os.path.join(
            Path(__file__).parent.parent.parent.parent, "data", "paper_trading"
        )
        os.makedirs(self.data_dir, exist_ok=True)
        
        # 加载历史数据
        self._load()
    
    def _get_save_path(self) -> str:
        return os.path.join(self.data_dir, f"{self.account_name}.json")
    
    def _save(self):
        """保存账户状态"""
        data = {
            'account_name': self.account_name,
            'initial_capital': self.initial_capital,
            'cash': self.cash,
            'positions': {k: asdict(v) for k, v in self.positions.items()},
            'trades': [asdict(t) for t in self.trades[-1000:]]  # 保留最近1000条
        }
        with open(self._get_save_path(), 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def _load(self):
        """加载账户状态"""
        path = self._get_save_path()
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                self.cash = data['cash']
                self.positions = {k: Position(**v) for k, v in data['positions'].items()}
                self.trades = [TradeRecord(**t) for t in data['trades']]
            except Exception as e:
                print(f"加载账户失败: {e}")
    
    def buy(self, symbol: str, name: str, price: float, quantity: int) -> Dict:
        """买入"""
        amount = price * quantity
        commission = max(amount * self.commission_rate, 5)  # 最低5元
        total_cost = amount + commission
        
        if total_cost > self.cash:
            return {'success': False, 'message': '资金不足'}
        
        # 扣除资金
        self.cash -= total_cost
        
        # 更新持仓
        if symbol in self.positions:
            pos = self.positions[symbol]
            total_qty = pos.quantity + quantity
            pos.avg_price = (pos.avg_price * pos.quantity + price * quantity) / total_qty
            pos.quantity = total_qty
        else:
            self.positions[symbol] = Position(
                symbol=symbol, name=name, quantity=quantity,
                avg_price=price, current_price=price,
                market_value=amount, profit=0, profit_pct=0
            )
        
        # 记录交易
        self.trades.append(TradeRecord(
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            symbol=symbol, name=name, direction="BUY",
            price=price, quantity=quantity, amount=amount,
            commission=commission, profit=0
        ))
        
        self._save()
        
        return {
            'success': True,
            'message': f'买入 {name}({symbol}) {quantity}股 @ {price:.2f}',
            'commission': commission,
            'remaining_cash': self.cash
        }
    
    def sell(self, symbol: str, price: float, quantity: int) -> Dict:
        """卖出"""
        if symbol not in self.positions:
            return {'success': False, 'message': '无持仓'}
        
        pos = self.positions[symbol]
        if quantity > pos.quantity:
            return {'success': False, 'message': '持仓不足'}
        
        amount = price * quantity
        commission = max(amount * self.commission_rate, 5)
        stamp_tax = amount * self.stamp_tax_rate
        net_amount = amount - commission - stamp_tax
        
        # 计算盈亏
        profit = (price - pos.avg_price) * quantity - commission - stamp_tax
        
        # 增加资金
        self.cash += net_amount
        
        # 更新持仓
        pos.quantity -= quantity
        if pos.quantity == 0:
            del self.positions[symbol]
        
        # 记录交易
        self.trades.append(TradeRecord(
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            symbol=symbol, name=pos.name if symbol in self.positions else "",
            direction="SELL",
            price=price, quantity=quantity, amount=amount,
            commission=commission + stamp_tax, profit=profit
        ))
        
        self._save()
        
        return {
            'success': True,
            'message': f'卖出 {quantity}股 @ {price:.2f}',
            'profit': profit,
            'commission': commission + stamp_tax,
            'remaining_cash': self.cash
        }
    
    def update_prices(self, prices: Dict[str, float]):
        """更新持仓价格"""
        for symbol, price in prices.items():
            if symbol in self.positions:
                pos = self.positions[symbol]
                pos.current_price = price
                pos.market_value = price * pos.quantity
                pos.profit = (price - pos.avg_price) * pos.quantity
                pos.profit_pct = (price / pos.avg_price - 1) * 100 if pos.avg_price > 0 else 0
        self._save()
    
    def get_account_summary(self) -> Dict:
        """获取账户摘要"""
        total_market_value = sum(p.market_value for p in self.positions.values())
        total_assets = self.cash + total_market_value
        total_profit = total_assets - self.initial_capital
        total_profit_pct = (total_assets / self.initial_capital - 1) * 100
        
        return {
            'cash': self.cash,
            'market_value': total_market_value,
            'total_assets': total_assets,
            'total_profit': total_profit,
            'total_profit_pct': total_profit_pct,
            'position_count': len(self.positions),
            'trade_count': len(self.trades)
        }
    
    def get_positions(self) -> List[Dict]:
        """获取持仓列表"""
        return [asdict(p) for p in self.positions.values()]
    
    def get_trades(self, limit: int = 50) -> List[Dict]:
        """获取交易记录"""
        return [asdict(t) for t in self.trades[-limit:]]
    
    def reset(self):
        """重置账户"""
        self.cash = self.initial_capital
        self.positions = {}
        self.trades = []
        self._save()


# 全局账户
_accounts: Dict[str, PaperTradingAccount] = {}


def get_account(name: str = "default") -> PaperTradingAccount:
    """获取交易账户"""
    if name not in _accounts:
        _accounts[name] = PaperTradingAccount(account_name=name)
    return _accounts[name]


if __name__ == "__main__":
    account = get_account()
    print(f"账户资产: {account.get_account_summary()}")
