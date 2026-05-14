"""
WonderTrader 风格的策略引擎
整合策略上下文、风险管理、执行管理、数据管理
"""

from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import logging
import threading
import time

from .strategy_context import (
    StraBaseCtx, CtaStraCtx, SelStraCtx, HftStraCtx,
    Signal, SignalType, Position, TradeRecord
)
from .risk_manager import RiskManager, RiskConfig, RiskEvent, get_risk_manager
from .execution_manager import ExecutionManager, get_exec_manager
from .data_manager import DataManager, TickData, BarData, get_data_manager


class EngineType(Enum):
    """引擎类型"""
    CTA = "cta"      # 同步策略引擎
    SEL = "sel"      # 异步策略引擎
    HFT = "hft"      # 高频策略引擎


class EngineState(Enum):
    """引擎状态"""
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"


class BaseEngine:
    """
    基础引擎
    借鉴 WonderTrader 的 WtEngine 设计
    """
    
    def __init__(self, name: str, engine_type: EngineType):
        self._name = name
        self._engine_type = engine_type
        self._state = EngineState.IDLE
        self._logger = logging.getLogger(f"Engine.{name}")
        
        # 策略上下文
        self._contexts: Dict[str, StraBaseCtx] = {}
        
        # 数据管理器
        self._data_manager = get_data_manager()
        
        # 风险管理器
        self._risk_manager = get_risk_manager()
        
        # 执行管理器
        self._exec_manager = get_exec_manager()
        
        # 交易日期
        self._trading_date = ""
        self._cur_date = ""
        self._cur_time = ""
        
        # 回调
        self._on_signal_callbacks: List[Callable] = []
        self._on_trade_callbacks: List[Callable] = []
    
    @property
    def name(self) -> str:
        return self._name
    
    @property
    def state(self) -> EngineState:
        return self._state
    
    def register_signal_callback(self, callback: Callable):
        """注册信号回调"""
        self._on_signal_callbacks.append(callback)
    
    def register_trade_callback(self, callback: Callable):
        """注册成交回调"""
        self._on_trade_callbacks.append(callback)
    
    def add_strategy(self, name: str, strategy_class: type, params: Dict = None):
        """添加策略"""
        # 创建策略上下文
        ctx = self._create_context(name)
        
        # 初始化策略
        strategy = strategy_class(ctx, **(params or {}))
        
        # 存储
        self._contexts[name] = ctx
        
        self._logger.info(f"添加策略: {name}")
        return ctx
    
    def _create_context(self, name: str) -> StraBaseCtx:
        """创建策略上下文"""
        if self._engine_type == EngineType.CTA:
            return CtaStraCtx(name, self)
        elif self._engine_type == EngineType.SEL:
            return SelStraCtx(name, self)
        elif self._engine_type == EngineType.HFT:
            return HftStraCtx(name, self)
        else:
            return StraBaseCtx(name, self)
    
    def start(self):
        """启动引擎"""
        if self._state == EngineState.RUNNING:
            return
        
        self._state = EngineState.RUNNING
        self._logger.info(f"引擎 {self._name} 已启动")
        
        # 初始化所有策略
        for ctx in self._contexts.values():
            ctx.on_init()
    
    def stop(self):
        """停止引擎"""
        self._state = EngineState.STOPPED
        self._logger.info(f"引擎 {self._name} 已停止")
    
    def pause(self):
        """暂停引擎"""
        self._state = EngineState.PAUSED
        self._logger.info(f"引擎 {self._name} 已暂停")
    
    def resume(self):
        """恢复引擎"""
        self._state = EngineState.RUNNING
        self._logger.info(f"引擎 {self._name} 已恢复")
    
    def on_tick(self, code: str, tick: TickData):
        """处理Tick数据"""
        if self._state != EngineState.RUNNING:
            return
        
        # 更新时间
        self._cur_date = tick.timestamp.strftime("%Y-%m-%d")
        self._cur_time = tick.timestamp.strftime("%H:%M:%S")
        
        # 通知所有策略
        for ctx in self._contexts.values():
            ctx.on_tick(code, tick)
        
        # 处理信号
        self._process_signals()
    
    def on_bar(self, code: str, period: str, bar: BarData):
        """处理K线数据"""
        if self._state != EngineState.RUNNING:
            return
        
        # 通知所有策略
        for ctx in self._contexts.values():
            ctx.on_bar(code, period, bar)
        
        # 处理信号
        self._process_signals()
    
    def _process_signals(self):
        """处理策略信号"""
        for ctx in self._contexts.values():
            signals = ctx.get_signals()
            for signal in signals:
                # 风险检查
                risk_event = self._risk_manager.check_new_order()
                if risk_event and risk_event.level.value >= 2:
                    self._logger.warning(f"风控拒绝: {risk_event.message}")
                    continue
                
                # 执行信号
                self._execute_signal(ctx.name, signal)
    
    def _execute_signal(self, strategy_name: str, signal: Signal):
        """执行信号"""
        self._logger.info(
            f"执行信号: {strategy_name} {signal.code} "
            f"{signal.signal_type.name} {signal.qty}"
        )
        
        # 设置目标仓位
        if signal.signal_type == SignalType.SET_POSITION:
            self._exec_manager.set_strategy_target(
                strategy_name, signal.code, signal.qty
            )
        
        # 通知回调
        for callback in self._on_signal_callbacks:
            try:
                callback(strategy_name, signal)
            except Exception as e:
                self._logger.error(f"信号回调执行失败: {e}")
    
    def on_session_begin(self, trading_date: str):
        """交易日开始"""
        self._trading_date = trading_date
        for ctx in self._contexts.values():
            ctx.on_session_begin(trading_date)
    
    def on_session_end(self, trading_date: str):
        """交易日结束"""
        for ctx in self._contexts.values():
            ctx.on_session_end(trading_date)
    
    def get_fund_data(self, flag: int = 0) -> float:
        """获取资金数据"""
        # 简化实现
        return 0.0
    
    def get_all_codes(self) -> List[str]:
        """获取所有可交易代码"""
        return self._data_manager.get_subscribed_codes()
    
    def get_status(self) -> Dict:
        """获取引擎状态"""
        return {
            'name': self._name,
            'type': self._engine_type.value,
            'state': self._state.value,
            'strategies': len(self._contexts),
            'trading_date': self._trading_date
        }


class CtaEngine(BaseEngine):
    """
    CTA引擎
    借鉴 WonderTrader 的 CTA 引擎设计
    - 同步策略引擎
    - 事件+时间驱动
    """
    
    def __init__(self, name: str = "CTA"):
        super().__init__(name, EngineType.CTA)
        self._ticker = None
    
    def on_bar(self, code: str, period: str, bar: BarData):
        """CTA引擎在K线收盘时触发"""
        super().on_bar(code, period, bar)


class SelEngine(BaseEngine):
    """
    选股引擎
    借鉴 WonderTrader 的 SEL 引擎设计
    - 异步策略引擎
    - 时间驱动
    """
    
    def __init__(self, name: str = "SEL"):
        super().__init__(name, EngineType.SEL)
        self._schedule_times: List[str] = []
    
    def add_schedule_time(self, time_str: str):
        """添加调度时间"""
        self._schedule_times.append(time_str)
    
    def on_schedule(self, cur_date: str, cur_time: str):
        """定时调度"""
        if self._state != EngineState.RUNNING:
            return
        
        # 通知所有策略
        for ctx in self._contexts.values():
            if isinstance(ctx, SelStraCtx):
                ctx.on_schedule(cur_date, cur_time)


class HftEngine(BaseEngine):
    """
    高频引擎
    借鉴 WonderTrader 的 HFT 引擎设计
    - 高频策略引擎
    - 事件驱动
    """
    
    def __init__(self, name: str = "HFT"):
        super().__init__(name, EngineType.HFT)
    
    def on_tick(self, code: str, tick: TickData):
        """HFT引擎在每个Tick触发"""
        super().on_tick(code, tick)


class EngineFactory:
    """引擎工厂"""
    
    @staticmethod
    def create_engine(engine_type: EngineType, name: str = None) -> BaseEngine:
        """创建引擎"""
        if engine_type == EngineType.CTA:
            return CtaEngine(name or "CTA")
        elif engine_type == EngineType.SEL:
            return SelEngine(name or "SEL")
        elif engine_type == EngineType.HFT:
            return HftEngine(name or "HFT")
        else:
            raise ValueError(f"未知引擎类型: {engine_type}")


class EngineManager:
    """
    引擎管理器
    管理多个策略引擎
    """
    
    def __init__(self):
        self._logger = logging.getLogger("EngineManager")
        self._engines: Dict[str, BaseEngine] = {}
        
        # 数据管理器
        self._data_manager = get_data_manager()
        
        # 订阅数据
        self._data_manager.subscribe_tick("*", self._on_tick)
    
    def create_engine(self, name: str, engine_type: EngineType) -> BaseEngine:
        """创建引擎"""
        engine = EngineFactory.create_engine(engine_type, name)
        self._engines[name] = engine
        self._logger.info(f"创建引擎: {name} ({engine_type.value})")
        return engine
    
    def get_engine(self, name: str) -> Optional[BaseEngine]:
        """获取引擎"""
        return self._engines.get(name)
    
    def start_all(self):
        """启动所有引擎"""
        for engine in self._engines.values():
            engine.start()
    
    def stop_all(self):
        """停止所有引擎"""
        for engine in self._engines.values():
            engine.stop()
    
    def _on_tick(self, tick: TickData):
        """处理Tick数据"""
        for engine in self._engines.values():
            engine.on_tick(tick.code, tick)
    
    def get_status(self) -> Dict:
        """获取所有引擎状态"""
        return {
            name: engine.get_status() 
            for name, engine in self._engines.items()
        }


# 全局实例
_engine_manager = None


def get_engine_manager() -> EngineManager:
    global _engine_manager
    if _engine_manager is None:
        _engine_manager = EngineManager()
    return _engine_manager


if __name__ == "__main__":
    # 测试
    manager = EngineManager()
    
    # 创建CTA引擎
    cta = manager.create_engine("cta_1", EngineType.CTA)
    cta.start()
    
    print(f"引擎状态: {manager.get_status()}")
