"""
WonderTrader 风格的风险管理系统
借鉴 WonderTrader 的多级风控设计
"""

from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import logging
import json
import os
from pathlib import Path


class RiskLevel(Enum):
    """风险等级"""
    NORMAL = 0      # 正常
    WARNING = 1     # 警告
    DANGER = 2      # 危险
    EMERGENCY = 3   # 紧急


class RiskAction(Enum):
    """风险动作"""
    NONE = 0            # 无动作
    ALERT = 1           # 告警
    REDUCE_POSITION = 2  # 减仓
    CLOSE_POSITION = 3   # 平仓
    STOP_TRADING = 4     # 停止交易
    EMERGENCY_EXIT = 5   # 紧急退出


@dataclass
class RiskEvent:
    """风险事件"""
    level: RiskLevel
    action: RiskAction
    message: str
    timestamp: datetime = field(default_factory=datetime.now)
    details: Dict = field(default_factory=dict)


@dataclass
class RiskConfig:
    """风控配置"""
    # 资金风控
    max_drawdown: float = 0.10          # 最大回撤 10%
    daily_loss_limit: float = 0.05      # 日亏损限额 5%
    total_loss_limit: float = 0.20      # 总亏损限额 20%
    
    # 仓位风控
    max_position_ratio: float = 0.8     # 最大仓位比例 80%
    single_stock_limit: float = 0.2     # 单只股票仓位限制 20%
    
    # 交易风控
    max_daily_trades: int = 100         # 最大日交易次数
    max_daily_orders: int = 200         # 最大日下单次数
    max_cancel_ratio: float = 0.5       # 最大撤单比例 50%
    
    # 频率风控
    min_order_interval: float = 0.1     # 最小下单间隔（秒）
    max_orders_per_minute: int = 30     # 每分钟最大下单数
    
    # 波动率风控
    volatility_threshold: float = 0.05  # 波动率阈值
    price_deviation_limit: float = 0.03 # 价格偏离限制


class FundRiskMonitor:
    """
    资金风控监控
    借鉴 WonderTrader 的组合盘资金风控
    """
    
    def __init__(self, config: RiskConfig):
        self._config = config
        self._logger = logging.getLogger("Risk.Fund")
        
        # 资金记录
        self._initial_capital = 0.0
        self._peak_equity = 0.0
        self._current_equity = 0.0
        self._daily_start_equity = 0.0
        
        # 风控状态
        self._is_triggered = False
        self._trigger_time = None
    
    def set_capital(self, capital: float):
        """设置初始资金"""
        self._initial_capital = capital
        self._peak_equity = capital
        self._current_equity = capital
        self._daily_start_equity = capital
    
    def update_equity(self, equity: float) -> Optional[RiskEvent]:
        """更新权益"""
        self._current_equity = equity
        
        # 更新峰值
        if equity > self._peak_equity:
            self._peak_equity = equity
        
        # 检查回撤
        drawdown = (self._peak_equity - equity) / self._peak_equity if self._peak_equity > 0 else 0
        
        if drawdown >= self._config.max_drawdown:
            return RiskEvent(
                level=RiskLevel.EMERGENCY,
                action=RiskAction.STOP_TRADING,
                message=f"最大回撤触发: {drawdown:.2%} >= {self._config.max_drawdown:.2%}",
                details={'drawdown': drawdown, 'equity': equity}
            )
        
        if drawdown >= self._config.max_drawdown * 0.8:
            return RiskEvent(
                level=RiskLevel.DANGER,
                action=RiskAction.REDUCE_POSITION,
                message=f"接近最大回撤: {drawdown:.2%}",
                details={'drawdown': drawdown, 'equity': equity}
            )
        
        if drawdown >= self._config.max_drawdown * 0.6:
            return RiskEvent(
                level=RiskLevel.WARNING,
                action=RiskAction.ALERT,
                message=f"回撤警告: {drawdown:.2%}",
                details={'drawdown': drawdown, 'equity': equity}
            )
        
        return None
    
    def check_daily_loss(self, daily_pnl: float) -> Optional[RiskEvent]:
        """检查日亏损"""
        daily_loss = -daily_pnl / self._daily_start_equity if self._daily_start_equity > 0 else 0
        
        if daily_loss >= self._config.daily_loss_limit:
            return RiskEvent(
                level=RiskLevel.DANGER,
                action=RiskAction.STOP_TRADING,
                message=f"日亏损限额触发: {daily_loss:.2%} >= {self._config.daily_loss_limit:.2%}",
                details={'daily_loss': daily_loss, 'daily_pnl': daily_pnl}
            )
        
        return None


class PositionRiskMonitor:
    """
    仓位风控监控
    借鉴 WonderTrader 的仓位风控
    """
    
    def __init__(self, config: RiskConfig):
        self._config = config
        self._logger = logging.getLogger("Risk.Position")
    
    def check_position(self, total_position_value: float, total_equity: float,
                       positions: Dict[str, float]) -> Optional[RiskEvent]:
        """检查仓位"""
        if total_equity <= 0:
            return None
        
        # 检查总仓位比例
        position_ratio = total_position_value / total_equity
        if position_ratio > self._config.max_position_ratio:
            return RiskEvent(
                level=RiskLevel.WARNING,
                action=RiskAction.ALERT,
                message=f"仓位比例过高: {position_ratio:.2%} > {self._config.max_position_ratio:.2%}",
                details={'position_ratio': position_ratio}
            )
        
        # 检查单只股票仓位
        for code, value in positions.items():
            single_ratio = value / total_equity
            if single_ratio > self._config.single_stock_limit:
                return RiskEvent(
                    level=RiskLevel.WARNING,
                    action=RiskAction.ALERT,
                    message=f"单只股票仓位过高: {code} {single_ratio:.2%} > {self._config.single_stock_limit:.2%}",
                    details={'code': code, 'ratio': single_ratio}
                )
        
        return None


class TradeRiskMonitor:
    """
    交易风控监控
    借鉴 WonderTrader 的通道流量风控
    """
    
    def __init__(self, config: RiskConfig):
        self._config = config
        self._logger = logging.getLogger("Risk.Trade")
        
        # 交易统计
        self._daily_trades = 0
        self._daily_orders = 0
        self._daily_cancels = 0
        self._last_order_time = None
        self._orders_this_minute = 0
        self._minute_start = None
    
    def reset_daily(self):
        """重置日统计"""
        self._daily_trades = 0
        self._daily_orders = 0
        self._daily_cancels = 0
    
    def check_new_order(self) -> Optional[RiskEvent]:
        """检查新下单"""
        now = datetime.now()
        
        # 检查日下单次数
        if self._daily_orders >= self._config.max_daily_orders:
            return RiskEvent(
                level=RiskLevel.DANGER,
                action=RiskAction.STOP_TRADING,
                message=f"日下单次数超限: {self._daily_orders} >= {self._config.max_daily_orders}",
                details={'orders': self._daily_orders}
            )
        
        # 检查下单频率
        if self._last_order_time:
            interval = (now - self._last_order_time).total_seconds()
            if interval < self._config.min_order_interval:
                return RiskEvent(
                    level=RiskLevel.WARNING,
                    action=RiskAction.ALERT,
                    message=f"下单过于频繁: 间隔{interval:.2f}秒 < {self._config.min_order_interval}秒",
                    details={'interval': interval}
                )
        
        # 检查每分钟下单数
        current_minute = now.replace(second=0, microsecond=0)
        if self._minute_start != current_minute:
            self._minute_start = current_minute
            self._orders_this_minute = 0
        
        if self._orders_this_minute >= self._config.max_orders_per_minute:
            return RiskEvent(
                level=RiskLevel.WARNING,
                action=RiskAction.ALERT,
                message=f"每分钟下单数超限: {self._orders_this_minute} >= {self._config.max_orders_per_minute}",
                details={'orders_this_minute': self._orders_this_minute}
            )
        
        # 更新统计
        self._daily_orders += 1
        self._orders_this_minute += 1
        self._last_order_time = now
        
        return None
    
    def check_cancel_ratio(self) -> Optional[RiskEvent]:
        """检查撤单比例"""
        if self._daily_orders == 0:
            return None
        
        cancel_ratio = self._daily_cancels / self._daily_orders
        if cancel_ratio > self._config.max_cancel_ratio:
            return RiskEvent(
                level=RiskLevel.WARNING,
                action=RiskAction.ALERT,
                message=f"撤单比例过高: {cancel_ratio:.2%} > {self._config.max_cancel_ratio:.2%}",
                details={'cancel_ratio': cancel_ratio}
            )
        
        return None
    
    def record_cancel(self):
        """记录撤单"""
        self._daily_cancels += 1


class RiskManager:
    """
    风险管理器
    借鉴 WonderTrader 的多级风控体系
    """
    
    def __init__(self, config: RiskConfig = None):
        self._config = config or RiskConfig()
        self._logger = logging.getLogger("RiskManager")
        
        # 子监控器
        self._fund_monitor = FundRiskMonitor(self._config)
        self._position_monitor = PositionRiskMonitor(self._config)
        self._trade_monitor = TradeRiskMonitor(self._config)
        
        # 风险事件
        self._events: List[RiskEvent] = []
        self._event_callbacks: List[Callable] = []
        
        # 状态
        self._is_running = True
        self._emergency_stop = False
        
        # 数据目录
        self._data_dir = os.path.join(
            Path(__file__).parent.parent.parent.parent,
            "data", "risk"
        )
        os.makedirs(self._data_dir, exist_ok=True)
    
    def set_capital(self, capital: float):
        """设置初始资金"""
        self._fund_monitor.set_capital(capital)
    
    def register_callback(self, callback: Callable):
        """注册风险事件回调"""
        self._event_callbacks.append(callback)
    
    def _emit_event(self, event: RiskEvent):
        """触发风险事件"""
        self._events.append(event)
        self._logger.warning(f"风险事件: [{event.level.name}] {event.message}")
        
        # 调用回调
        for callback in self._event_callbacks:
            try:
                callback(event)
            except Exception as e:
                self._logger.error(f"风险回调执行失败: {e}")
        
        # 保存事件
        self._save_event(event)
    
    def _save_event(self, event: RiskEvent):
        """保存风险事件"""
        try:
            event_file = os.path.join(self._data_dir, "risk_events.jsonl")
            with open(event_file, 'a', encoding='utf-8') as f:
                data = {
                    'level': event.level.name,
                    'action': event.action.name,
                    'message': event.message,
                    'timestamp': event.timestamp.isoformat(),
                    'details': event.details
                }
                f.write(json.dumps(data, ensure_ascii=False) + '\n')
        except Exception as e:
            self._logger.error(f"保存风险事件失败: {e}")
    
    def update_equity(self, equity: float) -> Optional[RiskEvent]:
        """更新权益"""
        event = self._fund_monitor.update_equity(equity)
        if event:
            self._emit_event(event)
            if event.level == RiskLevel.EMERGENCY:
                self._emergency_stop = True
        return event
    
    def check_position(self, total_position_value: float, total_equity: float,
                       positions: Dict[str, float]) -> Optional[RiskEvent]:
        """检查仓位"""
        event = self._position_monitor.check_position(
            total_position_value, total_equity, positions
        )
        if event:
            self._emit_event(event)
        return event
    
    def check_new_order(self) -> Optional[RiskEvent]:
        """检查新下单"""
        if self._emergency_stop:
            return RiskEvent(
                level=RiskLevel.EMERGENCY,
                action=RiskAction.STOP_TRADING,
                message="紧急停止状态，禁止下单"
            )
        
        event = self._trade_monitor.check_new_order()
        if event:
            self._emit_event(event)
        return event
    
    def can_trade(self) -> bool:
        """是否可以交易"""
        return self._is_running and not self._emergency_stop
    
    def emergency_stop(self):
        """紧急停止"""
        self._emergency_stop = True
        self._emit_event(RiskEvent(
            level=RiskLevel.EMERGENCY,
            action=RiskAction.STOP_TRADING,
            message="手动紧急停止"
        ))
    
    def resume(self):
        """恢复交易"""
        self._emergency_stop = False
        self._is_running = True
    
    def get_status(self) -> Dict:
        """获取风控状态"""
        return {
            'is_running': self._is_running,
            'emergency_stop': self._emergency_stop,
            'recent_events': len([e for e in self._events 
                                 if e.timestamp > datetime.now() - timedelta(hours=24)])
        }
    
    def get_events(self, hours: int = 24) -> List[RiskEvent]:
        """获取最近的风险事件"""
        cutoff = datetime.now() - timedelta(hours=hours)
        return [e for e in self._events if e.timestamp > cutoff]


# 全局实例
_risk_manager = None


def get_risk_manager() -> RiskManager:
    global _risk_manager
    if _risk_manager is None:
        _risk_manager = RiskManager()
    return _risk_manager


if __name__ == "__main__":
    # 测试
    manager = RiskManager()
    manager.set_capital(1000000)
    
    # 模拟权益变化
    events = []
    for equity in [980000, 950000, 920000, 900000, 880000]:
        event = manager.update_equity(equity)
        if event:
            print(f"权益 {equity}: {event.message}")
    
    print(f"风控状态: {manager.get_status()}")
