"""
WonderTrader 风格的策略上下文
借鉴 WonderTrader 的 CtaStraBaseCtx 设计模式
"""

from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import logging
import json
import os
from pathlib import Path


class SignalType(Enum):
    """信号类型"""
    OPEN_LONG = 0      # 开多
    CLOSE_LONG = 1     # 平多
    OPEN_SHORT = 2     # 开空
    CLOSE_SHORT = 3    # 平空
    SET_POSITION = 4   # 设置目标仓位


@dataclass
class Signal:
    """交易信号"""
    code: str
    signal_type: SignalType
    qty: float
    price: float = 0.0
    user_tag: str = ""
    timestamp: datetime = field(default_factory=datetime.now)
    limit_price: float = 0.0
    stop_price: float = 0.0


@dataclass
class Position:
    """持仓信息"""
    code: str
    long_qty: float = 0.0       # 多头数量
    short_qty: float = 0.0      # 空头数量
    long_avg_px: float = 0.0    # 多头均价
    short_avg_px: float = 0.0   # 空头均价
    long_profit: float = 0.0    # 多头浮动盈亏
    short_profit: float = 0.0   # 空头浮动盈亏
    user_tag: str = ""
    last_update: datetime = field(default_factory=datetime.now)


@dataclass
class TradeRecord:
    """成交记录"""
    code: str
    is_long: bool
    is_open: bool
    price: float
    qty: float
    fee: float
    timestamp: datetime
    user_tag: str = ""
    profit: float = 0.0


class StraBaseCtx:
    """
    策略基类上下文
    借鉴 WonderTrader 的 CtaStraBaseCtx 设计
    每个策略都有独立的上下文，管理自己的数据和状态
    """
    
    def __init__(self, name: str, engine: Any, slippage: float = 0.0):
        self._name = name
        self._engine = engine
        self._slippage = slippage
        self._context_id = id(self)
        
        # 持仓管理
        self._positions: Dict[str, Position] = {}
        
        # 信号队列
        self._signals: List[Signal] = []
        
        # 成交记录
        self._trades: List[TradeRecord] = []
        
        # 策略变量（持久化存储）
        self._variables: Dict[str, Any] = {}
        
        # 数据缓存
        self._tick_cache: Dict[str, Any] = {}
        self._bar_cache: Dict[str, List] = {}
        
        # 订阅的代码
        self._subscribed_codes: set = set()
        
        # 日志
        self._logger = logging.getLogger(f"Strategy.{name}")
        
        # 状态
        self._inited = False
        self._trading = False
        
        # 数据目录
        self._data_dir = os.path.join(
            Path(__file__).parent.parent.parent.parent,
            "data", "strategies", name
        )
        os.makedirs(self._data_dir, exist_ok=True)
    
    @property
    def name(self) -> str:
        return self._name
    
    @property
    def context_id(self) -> int:
        return self._context_id
    
    # ============ 初始化回调 ============
    
    def on_init(self):
        """策略初始化"""
        self._load_variables()
        self._load_positions()
        self._inited = True
        self._logger.info(f"策略 {self._name} 初始化完成")
    
    def on_session_begin(self, trading_date: str):
        """交易日开始"""
        self._trading = True
        self._logger.info(f"交易日 {trading_date} 开始")
    
    def on_session_end(self, trading_date: str):
        """交易日结束"""
        self._save_variables()
        self._save_positions()
        self._trading = False
        self._logger.info(f"交易日 {trading_date} 结束")
    
    def on_tick(self, code: str, tick: Any):
        """Tick数据回调"""
        self._tick_cache[code] = tick
    
    def on_bar(self, code: str, period: str, bar: Any):
        """K线数据回调"""
        key = f"{code}_{period}"
        if key not in self._bar_cache:
            self._bar_cache[key] = []
        self._bar_cache[key].append(bar)
    
    # ============ 策略接口 ============
    
    def stra_log_debug(self, msg: str):
        """调试日志"""
        self._logger.debug(msg)
    
    def stra_log_info(self, msg: str):
        """信息日志"""
        self._logger.info(msg)
    
    def stra_log_error(self, msg: str):
        """错误日志"""
        self._logger.error(msg)
    
    def stra_get_position(self, code: str, is_long: bool = True) -> float:
        """获取持仓"""
        pos = self._positions.get(code)
        if not pos:
            return 0.0
        return pos.long_qty if is_long else pos.short_qty
    
    def stra_set_position(self, code: str, qty: float, user_tag: str = "",
                          limit_price: float = 0.0, stop_price: float = 0.0):
        """
        设置目标仓位（核心接口）
        借鉴 WonderTrader 的目标仓位模式
        """
        current_pos = self._positions.get(code, Position(code=code))
        current_qty = current_pos.long_qty
        
        if qty == current_qty:
            return
        
        # 生成信号
        signal = Signal(
            code=code,
            signal_type=SignalType.SET_POSITION,
            qty=qty,
            user_tag=user_tag,
            limit_price=limit_price,
            stop_price=stop_price
        )
        
        self._signals.append(signal)
        self._logger.info(f"设置目标仓位: {code} {current_qty} -> {qty}")
    
    def stra_enter_long(self, code: str, qty: float, user_tag: str = "",
                        limit_price: float = 0.0, stop_price: float = 0.0):
        """开多"""
        signal = Signal(
            code=code,
            signal_type=SignalType.OPEN_LONG,
            qty=qty,
            user_tag=user_tag,
            limit_price=limit_price,
            stop_price=stop_price
        )
        self._signals.append(signal)
    
    def stra_exit_long(self, code: str, qty: float, user_tag: str = "",
                       limit_price: float = 0.0, stop_price: float = 0.0):
        """平多"""
        signal = Signal(
            code=code,
            signal_type=SignalType.CLOSE_LONG,
            qty=qty,
            user_tag=user_tag,
            limit_price=limit_price,
            stop_price=stop_price
        )
        self._signals.append(signal)
    
    def stra_get_price(self, code: str) -> float:
        """获取最新价格"""
        tick = self._tick_cache.get(code)
        if tick and hasattr(tick, 'price'):
            return tick.price
        return 0.0
    
    def stra_get_date(self) -> str:
        """获取当前日期"""
        return datetime.now().strftime("%Y-%m-%d")
    
    def stra_get_time(self) -> str:
        """获取当前时间"""
        return datetime.now().strftime("%H:%M:%S")
    
    def stra_get_fund_data(self, flag: int = 0) -> float:
        """
        获取资金数据
        0-权益 1-可用资金 2-盈亏
        """
        if self._engine:
            return self._engine.get_fund_data(flag)
        return 0.0
    
    # ============ 数据接口 ============
    
    def stra_get_bars(self, code: str, period: str, count: int, is_new: bool = True) -> List:
        """获取K线数据"""
        if self._engine:
            return self._engine.get_bars(code, period, count, is_new)
        return []
    
    def stra_get_ticks(self, code: str, count: int) -> List:
        """获取Tick数据"""
        if self._engine:
            return self._engine.get_ticks(code, count)
        return []
    
    def sub_tick(self, code: str):
        """订阅Tick数据"""
        self._subscribed_codes.add(code)
        if self._engine:
            self._engine.sub_tick(code)
    
    # ============ 内部方法 ============
    
    def _load_variables(self):
        """加载策略变量"""
        var_file = os.path.join(self._data_dir, "variables.json")
        if os.path.exists(var_file):
            try:
                with open(var_file, 'r', encoding='utf-8') as f:
                    self._variables = json.load(f)
            except Exception as e:
                self._logger.error(f"加载策略变量失败: {e}")
    
    def _save_variables(self):
        """保存策略变量"""
        var_file = os.path.join(self._data_dir, "variables.json")
        try:
            with open(var_file, 'w', encoding='utf-8') as f:
                json.dump(self._variables, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self._logger.error(f"保存策略变量失败: {e}")
    
    def _load_positions(self):
        """加载持仓"""
        pos_file = os.path.join(self._data_dir, "positions.json")
        if os.path.exists(pos_file):
            try:
                with open(pos_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for code, pos_data in data.items():
                        self._positions[code] = Position(**pos_data)
            except Exception as e:
                self._logger.error(f"加载持仓失败: {e}")
    
    def _save_positions(self):
        """保存持仓"""
        pos_file = os.path.join(self._data_dir, "positions.json")
        try:
            data = {}
            for code, pos in self._positions.items():
                data[code] = {
                    'code': pos.code,
                    'long_qty': pos.long_qty,
                    'short_qty': pos.short_qty,
                    'long_avg_px': pos.long_avg_px,
                    'short_avg_px': pos.short_avg_px,
                    'user_tag': pos.user_tag
                }
            with open(pos_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self._logger.error(f"保存持仓失败: {e}")
    
    def on_trade(self, code: str, is_long: bool, is_open: bool, 
                 price: float, qty: float, fee: float, user_tag: str = ""):
        """成交回调"""
        # 更新持仓
        if code not in self._positions:
            self._positions[code] = Position(code=code)
        
        pos = self._positions[code]
        
        if is_long:
            if is_open:
                # 开多
                total_cost = pos.long_avg_px * pos.long_qty + price * qty
                pos.long_qty += qty
                pos.long_avg_px = total_cost / pos.long_qty if pos.long_qty > 0 else 0
            else:
                # 平多
                profit = (price - pos.long_avg_px) * qty
                pos.long_qty -= qty
                if pos.long_qty <= 0:
                    pos.long_qty = 0
                    pos.long_avg_px = 0
        else:
            if is_open:
                # 开空
                total_cost = pos.short_avg_px * pos.short_qty + price * qty
                pos.short_qty += qty
                pos.short_avg_px = total_cost / pos.short_qty if pos.short_qty > 0 else 0
            else:
                # 平空
                profit = (pos.short_avg_px - price) * qty
                pos.short_qty -= qty
                if pos.short_qty <= 0:
                    pos.short_qty = 0
                    pos.short_avg_px = 0
        
        # 记录成交
        trade = TradeRecord(
            code=code,
            is_long=is_long,
            is_open=is_open,
            price=price,
            qty=qty,
            fee=fee,
            timestamp=datetime.now(),
            user_tag=user_tag
        )
        self._trades.append(trade)
        
        self._logger.info(
            f"成交: {code} {'多' if is_long else '空'} {'开' if is_open else '平'} "
            f"{qty}手 @ {price} 手续费:{fee:.2f}"
        )
    
    def get_signals(self) -> List[Signal]:
        """获取并清空信号队列"""
        signals = self._signals.copy()
        self._signals.clear()
        return signals
    
    def get_positions(self) -> Dict[str, Position]:
        """获取所有持仓"""
        return self._positions.copy()
    
    def get_trades(self) -> List[TradeRecord]:
        """获取成交记录"""
        return self._trades.copy()
    
    def get_variable(self, key: str, default: Any = None) -> Any:
        """获取策略变量"""
        return self._variables.get(key, default)
    
    def set_variable(self, key: str, value: Any):
        """设置策略变量"""
        self._variables[key] = value


class CtaStraCtx(StraBaseCtx):
    """
    CTA策略上下文
    借鉴 WonderTrader 的 CTA 引擎设计
    """
    
    def __init__(self, name: str, engine: Any, slippage: float = 0.0):
        super().__init__(name, engine, slippage)
        self._signal_type = "cta"
    
    def on_bar(self, code: str, period: str, bar: Any):
        """K线回调 - CTA策略的核心触发点"""
        super().on_bar(code, period, bar)
        # CTA策略在K线收盘时触发计算


class SelStraCtx(StraBaseCtx):
    """
    选股策略上下文
    借鉴 WonderTrader 的 SEL 引擎设计
    """
    
    def __init__(self, name: str, engine: Any, slippage: float = 0.0):
        super().__init__(name, engine, slippage)
        self._signal_type = "sel"
        self._rebalance_time = None
    
    def on_schedule(self, cur_date: str, cur_time: str):
        """定时调度回调 - 选股策略的核心触发点"""
        # 选股策略在指定时间触发重算
        pass
    
    def stra_get_all_codes(self) -> List[str]:
        """获取所有可交易代码"""
        if self._engine:
            return self._engine.get_all_codes()
        return []


class HftStraCtx(StraBaseCtx):
    """
    高频策略上下文
    借鉴 WonderTrader 的 HFT 引擎设计
    """
    
    def __init__(self, name: str, engine: Any, slippage: float = 0.0):
        super().__init__(name, engine, slippage)
        self._signal_type = "hft"
    
    def on_tick(self, code: str, tick: Any):
        """Tick回调 - 高频策略的核心触发点"""
        super().on_tick(code, tick)
        # 高频策略在每个Tick触发计算
    
    def stra_buy(self, code: str, price: float, qty: float, user_tag: str = ""):
        """直接买入"""
        signal = Signal(
            code=code,
            signal_type=SignalType.OPEN_LONG,
            qty=qty,
            price=price,
            user_tag=user_tag
        )
        self._signals.append(signal)
    
    def stra_sell(self, code: str, price: float, qty: float, user_tag: str = ""):
        """直接卖出"""
        signal = Signal(
            code=code,
            signal_type=SignalType.CLOSE_LONG,
            qty=qty,
            price=price,
            user_tag=user_tag
        )
        self._signals.append(signal)


if __name__ == "__main__":
    # 测试
    ctx = CtaStraCtx("test_strategy", None, slippage=0.001)
    ctx.on_init()
    
    # 模拟交易
    ctx.stra_set_position("000001", 100, "test")
    signals = ctx.get_signals()
    print(f"信号数量: {len(signals)}")
    for sig in signals:
        print(f"  {sig.code} {sig.signal_type} {sig.qty}")
