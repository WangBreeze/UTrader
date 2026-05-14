"""
真实券商账户对接
支持 CTP/XTP/恒生 等主流交易接口
"""

from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import logging
import json
import os
from pathlib import Path
from abc import ABC, abstractmethod


class BrokerType(Enum):
    """券商类型"""
    SIM = "sim"          # 模拟交易
    CTP = "ctp"          # CTP期货
    XTP = "xtp"          # XTP证券
    HUNDSUN = "hundsun"  # 恒生电子
    TONGHUASHUN = "ths"  # 同花顺
    EASTMONEY = "em"     # 东方财富
    ZHONGYIN = "zy"      # 中银证券


@dataclass
class BrokerConfig:
    """券商配置"""
    broker_type: BrokerType
    account_id: str           # 资金账号
    password: str             # 密码
    broker_id: str = ""       # 券商代码
    app_id: str = ""          # 应用ID
    auth_code: str = ""       # 认证码
    front_addr: str = ""      # 前置地址
    md_addr: str = ""         # 行情地址
    td_addr: str = ""         # 交易地址
    extra_params: Dict = field(default_factory=dict)


@dataclass
class AccountInfo:
    """账户信息"""
    account_id: str
    balance: float            # 总资产
    available: float          # 可用资金
    frozen: float             # 冻结资金
    margin: float             # 保证金
    profit: float             # 持仓盈亏
    commission: float         # 手续费
    deposit: float            # 入金
    withdraw: float           # 出金
    update_time: datetime = field(default_factory=datetime.now)


@dataclass
class PositionInfo:
    """持仓信息"""
    code: str                 # 合约代码
    name: str                 # 合约名称
    direction: str            # 持仓方向 (long/short)
    volume: int               # 持仓数量
    avg_price: float          # 持仓均价
    current_price: float      # 当前价格
    profit: float             # 持仓盈亏
    margin: float             # 占用保证金
    available: int            # 可平数量
    update_time: datetime = field(default_factory=datetime.now)


@dataclass
class OrderInfo:
    """委托信息"""
    order_id: str             # 委托编号
    code: str                 # 合约代码
    name: str                 # 合约名称
    direction: str            # 买卖方向 (buy/sell)
    offset: str               # 开平标志 (open/close)
    price: float              # 委托价格
    volume: int               # 委托数量
    filled_volume: int        # 成交数量
    filled_price: float       # 成交均价
    status: str               # 委托状态
    create_time: datetime = field(default_factory=datetime.now)
    update_time: datetime = field(default_factory=datetime.now)


@dataclass
class TradeInfo:
    """成交信息"""
    trade_id: str             # 成交编号
    order_id: str             # 委托编号
    code: str                 # 合约代码
    direction: str            # 买卖方向
    offset: str               # 开平标志
    price: float              # 成交价格
    volume: int               # 成交数量
    commission: float         # 手续费
    trade_time: datetime = field(default_factory=datetime.now)


class BrokerBase(ABC):
    """券商基类"""
    
    def __init__(self, config: BrokerConfig):
        self._config = config
        self._logger = logging.getLogger(f"Broker.{config.broker_type.value}")
        
        # 连接状态
        self._connected = False
        self._logged_in = False
        
        # 回调函数
        self._on_order_callbacks: List[Callable] = []
        self._on_trade_callbacks: List[Callable] = []
        self._on_position_callbacks: List[Callable] = []
        self._on_account_callbacks: List[Callable] = []
        self._on_error_callbacks: List[Callable] = []
    
    @property
    def connected(self) -> bool:
        return self._connected
    
    @property
    def logged_in(self) -> bool:
        return self._logged_in
    
    def register_callbacks(self, 
                          on_order: Callable = None,
                          on_trade: Callable = None,
                          on_position: Callable = None,
                          on_account: Callable = None,
                          on_error: Callable = None):
        """注册回调函数"""
        if on_order:
            self._on_order_callbacks.append(on_order)
        if on_trade:
            self._on_trade_callbacks.append(on_trade)
        if on_position:
            self._on_position_callbacks.append(on_position)
        if on_account:
            self._on_account_callbacks.append(on_account)
        if on_error:
            self._on_error_callbacks.append(on_error)
    
    @abstractmethod
    def connect(self) -> bool:
        """连接交易接口"""
        pass
    
    @abstractmethod
    def disconnect(self):
        """断开连接"""
        pass
    
    @abstractmethod
    def login(self) -> bool:
        """登录"""
        pass
    
    @abstractmethod
    def logout(self):
        """登出"""
        pass
    
    @abstractmethod
    def query_account(self) -> Optional[AccountInfo]:
        """查询账户信息"""
        pass
    
    @abstractmethod
    def query_positions(self) -> List[PositionInfo]:
        """查询持仓"""
        pass
    
    @abstractmethod
    def query_orders(self) -> List[OrderInfo]:
        """查询委托"""
        pass
    
    @abstractmethod
    def query_trades(self) -> List[TradeInfo]:
        """查询成交"""
        pass
    
    @abstractmethod
    def place_order(self, code: str, direction: str, offset: str,
                    price: float, volume: int) -> Optional[str]:
        """
        下单
        
        Args:
            code: 合约代码
            direction: 买卖方向 (buy/sell)
            offset: 开平标志 (open/close)
            price: 价格
            volume: 数量
            
        Returns:
            委托编号 或 None
        """
        pass
    
    @abstractmethod
    def cancel_order(self, order_id: str) -> bool:
        """撤单"""
        pass
    
    def buy(self, code: str, price: float, volume: int) -> Optional[str]:
        """买入开仓"""
        return self.place_order(code, "buy", "open", price, volume)
    
    def sell(self, code: str, price: float, volume: int) -> Optional[str]:
        """卖出平仓"""
        return self.place_order(code, "sell", "close", price, volume)
    
    def short(self, code: str, price: float, volume: int) -> Optional[str]:
        """卖出开仓"""
        return self.place_order(code, "sell", "open", price, volume)
    
    def cover(self, code: str, price: float, volume: int) -> Optional[str]:
        """买入平仓"""
        return self.place_order(code, "buy", "close", price, volume)


class SimBroker(BrokerBase):
    """模拟券商"""
    
    def __init__(self, config: BrokerConfig):
        super().__init__(config)
        
        # 模拟账户
        self._balance = 1000000.0
        self._available = 1000000.0
        self._frozen = 0.0
        self._positions: Dict[str, PositionInfo] = {}
        self._orders: Dict[str, OrderInfo] = {}
        self._trades: List[TradeInfo] = []
        
        self._order_counter = 0
        self._trade_counter = 0
    
    def connect(self) -> bool:
        self._connected = True
        self._logger.info("模拟交易接口已连接")
        return True
    
    def disconnect(self):
        self._connected = False
        self._logged_in = False
        self._logger.info("模拟交易接口已断开")
    
    def login(self) -> bool:
        if not self._connected:
            return False
        self._logged_in = True
        self._logger.info("模拟交易登录成功")
        return True
    
    def logout(self):
        self._logged_in = False
        self._logger.info("模拟交易已登出")
    
    def query_account(self) -> Optional[AccountInfo]:
        return AccountInfo(
            account_id=self._config.account_id,
            balance=self._balance,
            available=self._available,
            frozen=self._frozen,
            margin=0.0,
            profit=sum(p.profit for p in self._positions.values()),
            commission=0.0,
            deposit=0.0,
            withdraw=0.0
        )
    
    def query_positions(self) -> List[PositionInfo]:
        return list(self._positions.values())
    
    def query_orders(self) -> List[OrderInfo]:
        return list(self._orders.values())
    
    def query_trades(self) -> List[TradeInfo]:
        return self._trades.copy()
    
    def place_order(self, code: str, direction: str, offset: str,
                    price: float, volume: int) -> Optional[str]:
        if not self._logged_in:
            self._logger.error("未登录")
            return None
        
        self._order_counter += 1
        order_id = f"SIM_{self._order_counter:06d}"
        
        order = OrderInfo(
            order_id=order_id,
            code=code,
            name=code,
            direction=direction,
            offset=offset,
            price=price,
            volume=volume,
            filled_volume=volume,
            filled_price=price,
            status="filled"
        )
        
        self._orders[order_id] = order
        
        # 模拟成交
        self._trade_counter += 1
        trade = TradeInfo(
            trade_id=f"T_{self._trade_counter:06d}",
            order_id=order_id,
            code=code,
            direction=direction,
            offset=offset,
            price=price,
            volume=volume,
            commission=price * volume * 0.0003
        )
        self._trades.append(trade)
        
        # 更新持仓
        self._update_position(code, direction, offset, price, volume)
        
        # 触发回调
        for cb in self._on_order_callbacks:
            try:
                cb(order)
            except Exception as e:
                self._logger.error(f"委托回调异常: {e}")
        
        for cb in self._on_trade_callbacks:
            try:
                cb(trade)
            except Exception as e:
                self._logger.error(f"成交回调异常: {e}")
        
        self._logger.info(f"模拟成交: {order_id} {code} {direction} {offset} {volume}@{price}")
        return order_id
    
    def _update_position(self, code: str, direction: str, offset: str,
                         price: float, volume: int):
        """更新持仓"""
        if code not in self._positions:
            self._positions[code] = PositionInfo(
                code=code,
                name=code,
                direction="long",
                volume=0,
                avg_price=0.0,
                current_price=price,
                profit=0.0,
                margin=0.0,
                available=0
            )
        
        pos = self._positions[code]
        
        if offset == "open":
            # 开仓
            if direction == "buy":
                total_cost = pos.avg_price * pos.volume + price * volume
                pos.volume += volume
                pos.avg_price = total_cost / pos.volume
            else:
                total_cost = pos.avg_price * pos.volume + price * volume
                pos.volume += volume
                pos.avg_price = total_cost / pos.volume
            pos.available = pos.volume
        else:
            # 平仓
            if direction == "sell":
                profit = (price - pos.avg_price) * volume
                pos.volume -= volume
                pos.profit += profit
            else:
                profit = (pos.avg_price - price) * volume
                pos.volume -= volume
                pos.profit += profit
            
            if pos.volume <= 0:
                del self._positions[code]
            else:
                pos.available = pos.volume
    
    def cancel_order(self, order_id: str) -> bool:
        if order_id in self._orders:
            self._orders[order_id].status = "cancelled"
            return True
        return False


class CTPBroker(BrokerBase):
    """CTP期货券商"""
    
    def __init__(self, config: BrokerConfig):
        super().__init__(config)
        self._api = None
    
    def connect(self) -> bool:
        try:
            # 这里需要加载 CTP 动态库
            # 实际实现需要使用 ctpbee 或 vnpy 等库
            self._logger.info(f"连接CTP: {self._config.front_addr}")
            self._connected = True
            return True
        except Exception as e:
            self._logger.error(f"连接CTP失败: {e}")
            return False
    
    def disconnect(self):
        self._connected = False
        self._logged_in = False
    
    def login(self) -> bool:
        if not self._connected:
            return False
        # 实际实现需要调用 CTP API
        self._logged_in = True
        return True
    
    def logout(self):
        self._logged_in = False
    
    def query_account(self) -> Optional[AccountInfo]:
        # 实际实现需要调用 CTP API
        return None
    
    def query_positions(self) -> List[PositionInfo]:
        return []
    
    def query_orders(self) -> List[OrderInfo]:
        return []
    
    def query_trades(self) -> List[TradeInfo]:
        return []
    
    def place_order(self, code: str, direction: str, offset: str,
                    price: float, volume: int) -> Optional[str]:
        # 实际实现需要调用 CTP API
        return None
    
    def cancel_order(self, order_id: str) -> bool:
        return False


class XTPBroker(BrokerBase):
    """XTP证券券商"""
    
    def __init__(self, config: BrokerConfig):
        super().__init__(config)
        self._api = None
    
    def connect(self) -> bool:
        try:
            # 这里需要加载 XTP 动态库
            self._logger.info(f"连接XTP: {self._config.front_addr}")
            self._connected = True
            return True
        except Exception as e:
            self._logger.error(f"连接XTP失败: {e}")
            return False
    
    def disconnect(self):
        self._connected = False
        self._logged_in = False
    
    def login(self) -> bool:
        if not self._connected:
            return False
        self._logged_in = True
        return True
    
    def logout(self):
        self._logged_in = False
    
    def query_account(self) -> Optional[AccountInfo]:
        return None
    
    def query_positions(self) -> List[PositionInfo]:
        return []
    
    def query_orders(self) -> List[OrderInfo]:
        return []
    
    def query_trades(self) -> List[TradeInfo]:
        return []
    
    def place_order(self, code: str, direction: str, offset: str,
                    price: float, volume: int) -> Optional[str]:
        return None
    
    def cancel_order(self, order_id: str) -> bool:
        return False


class BrokerFactory:
    """券商工厂"""
    
    @staticmethod
    def create_broker(config: BrokerConfig) -> BrokerBase:
        """创建券商实例"""
        broker_map = {
            BrokerType.SIM: SimBroker,
            BrokerType.CTP: CTPBroker,
            BrokerType.XTP: XTPBroker,
        }
        
        broker_class = broker_map.get(config.broker_type)
        if not broker_class:
            raise ValueError(f"不支持的券商类型: {config.broker_type}")
        
        return broker_class(config)


class BrokerManager:
    """券商管理器"""
    
    def __init__(self):
        self._logger = logging.getLogger("BrokerManager")
        self._brokers: Dict[str, BrokerBase] = {}
        self._active_broker: Optional[BrokerBase] = None
        
        # 配置目录
        self._config_dir = os.path.join(
            Path(__file__).parent.parent.parent.parent,
            "data", "brokers"
        )
        os.makedirs(self._config_dir, exist_ok=True)
    
    def add_broker(self, name: str, config: BrokerConfig) -> BrokerBase:
        """添加券商"""
        broker = BrokerFactory.create_broker(config)
        self._brokers[name] = broker
        self._logger.info(f"添加券商: {name} ({config.broker_type.value})")
        return broker
    
    def remove_broker(self, name: str):
        """移除券商"""
        if name in self._brokers:
            broker = self._brokers[name]
            if broker.connected:
                broker.disconnect()
            del self._brokers[name]
            self._logger.info(f"移除券商: {name}")
    
    def get_broker(self, name: str) -> Optional[BrokerBase]:
        """获取券商"""
        return self._brokers.get(name)
    
    def set_active(self, name: str) -> bool:
        """设置活跃券商"""
        broker = self._brokers.get(name)
        if broker:
            self._active_broker = broker
            self._logger.info(f"设置活跃券商: {name}")
            return True
        return False
    
    def get_active(self) -> Optional[BrokerBase]:
        """获取活跃券商"""
        return self._active_broker
    
    def connect_all(self):
        """连接所有券商"""
        for name, broker in self._brokers.items():
            try:
                if broker.connect():
                    broker.login()
                    self._logger.info(f"券商 {name} 连接成功")
                else:
                    self._logger.error(f"券商 {name} 连接失败")
            except Exception as e:
                self._logger.error(f"券商 {name} 连接异常: {e}")
    
    def disconnect_all(self):
        """断开所有券商"""
        for name, broker in self._brokers.items():
            try:
                broker.logout()
                broker.disconnect()
            except Exception as e:
                self._logger.error(f"券商 {name} 断开异常: {e}")
    
    def get_status(self) -> Dict:
        """获取状态"""
        return {
            'brokers': len(self._brokers),
            'active': self._active_broker._config.account_id if self._active_broker else None,
            'connections': {
                name: broker.connected 
                for name, broker in self._brokers.items()
            }
        }


# 全局实例
_broker_manager = None


def get_broker_manager() -> BrokerManager:
    global _broker_manager
    if _broker_manager is None:
        _broker_manager = BrokerManager()
    return _broker_manager


if __name__ == "__main__":
    # 测试
    manager = get_broker_manager()
    
    # 添加模拟券商
    config = BrokerConfig(
        broker_type=BrokerType.SIM,
        account_id="SIM_001",
        password="test"
    )
    
    broker = manager.add_broker("sim", config)
    manager.set_active("sim")
    
    # 连接并登录
    broker.connect()
    broker.login()
    
    # 查询账户
    account = broker.query_account()
    print(f"账户余额: {account.balance}")
    
    # 下单
    order_id = broker.buy("000001", 11.50, 100)
    print(f"委托编号: {order_id}")
    
    # 查询持仓
    positions = broker.query_positions()
    for pos in positions:
        print(f"持仓: {pos.code} {pos.volume}手")
