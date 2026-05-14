"""券商基类"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional, Dict
from datetime import datetime
from enum import Enum


class OrderSide(Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderStatus(Enum):
    PENDING = "PENDING"
    FILLED = "FILLED"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"


@dataclass
class Order:
    """订单"""
    order_id: str
    symbol: str
    side: OrderSide
    quantity: float
    price: float
    status: OrderStatus
    filled_quantity: float = 0
    filled_price: float = 0
    commission: float = 0
    created_at: datetime = None
    updated_at: datetime = None
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()


@dataclass
class Position:
    """持仓"""
    symbol: str
    quantity: float
    avg_price: float
    current_price: float = 0
    market_value: float = 0
    unrealized_pnl: float = 0
    realized_pnl: float = 0


@dataclass
class Account:
    """账户信息"""
    account_id: str
    cash: float
    total_value: float
    positions: Dict[str, Position]
    orders: List[Order]


class BrokerBase(ABC):
    """券商基类
    
    所有券商接入都需要继承此类
    """
    
    @abstractmethod
    def login(self, account: str, password: str) -> bool:
        """登录"""
        pass
    
    @abstractmethod
    def get_account(self) -> Account:
        """获取账户信息"""
        pass
    
    @abstractmethod
    def get_positions(self) -> List[Position]:
        """获取持仓"""
        pass
    
    @abstractmethod
    def get_orders(self) -> List[Order]:
        """获取订单"""
        pass
    
    @abstractmethod
    def place_order(self, symbol: str, side: OrderSide, 
                    quantity: float, price: float) -> Order:
        """下单"""
        pass
    
    @abstractmethod
    def cancel_order(self, order_id: str) -> bool:
        """撤单"""
        pass
    
    @abstractmethod
    def get_current_price(self, symbol: str) -> float:
        """获取当前价格"""
        pass
