"""
WonderTrader 风格的执行管理器
借鉴 WonderTrader 的信号与执行分离设计
"""

from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import logging
import threading
from queue import Queue, Empty


class OrderSide(Enum):
    """订单方向"""
    BUY = 0     # 买入
    SELL = 1    # 卖出


class OrderType(Enum):
    """订单类型"""
    MARKET = 0   # 市价单
    LIMIT = 1    # 限价单


class OrderStatus(Enum):
    """订单状态"""
    PENDING = 0     # 待提交
    SUBMITTED = 1   # 已提交
    PARTIAL = 2     # 部分成交
    FILLED = 3      # 全部成交
    CANCELLED = 4   # 已撤单
    REJECTED = 5    # 已拒绝


@dataclass
class Order:
    """订单"""
    order_id: str
    code: str
    side: OrderSide
    order_type: OrderType
    qty: float
    price: float = 0.0
    status: OrderStatus = OrderStatus.PENDING
    filled_qty: float = 0.0
    filled_price: float = 0.0
    create_time: datetime = field(default_factory=datetime.now)
    update_time: datetime = field(default_factory=datetime.now)
    user_tag: str = ""
    error_msg: str = ""


@dataclass
class TargetPosition:
    """目标仓位"""
    code: str
    target_qty: float
    current_qty: float = 0.0
    user_tag: str = ""
    update_time: datetime = field(default_factory=datetime.now)


class ExecUnit:
    """
    执行单元
    借鉴 WonderTrader 的执行单元设计
    """
    
    def __init__(self, name: str, broker: Any):
        self._name = name
        self._broker = broker
        self._logger = logging.getLogger(f"ExecUnit.{name}")
        
        # 目标仓位
        self._target_positions: Dict[str, TargetPosition] = {}
        
        # 待执行订单
        self._pending_orders: Queue = Queue()
        
        # 订单历史
        self._orders: Dict[str, Order] = {}
        
        # 订单ID计数
        self._order_counter = 0
        
        # 执行状态
        self._is_running = False
        self._exec_thread: Optional[threading.Thread] = None
    
    def start(self):
        """启动执行单元"""
        if self._is_running:
            return
        
        self._is_running = True
        self._exec_thread = threading.Thread(target=self._exec_loop, daemon=True)
        self._exec_thread.start()
        self._logger.info(f"执行单元 {self._name} 已启动")
    
    def stop(self):
        """停止执行单元"""
        self._is_running = False
        if self._exec_thread:
            self._exec_thread.join(timeout=5)
        self._logger.info(f"执行单元 {self._name} 已停止")
    
    def set_target_position(self, code: str, target_qty: float, 
                           current_qty: float = 0.0, user_tag: str = ""):
        """
        设置目标仓位（核心接口）
        借鉴 WonderTrader 的目标仓位模式
        """
        self._target_positions[code] = TargetPosition(
            code=code,
            target_qty=target_qty,
            current_qty=current_qty,
            user_tag=user_tag
        )
        
        # 计算需要执行的数量
        delta_qty = target_qty - current_qty
        if abs(delta_qty) > 0.001:
            self._logger.info(
                f"目标仓位变更: {code} {current_qty} -> {target_qty} (需执行: {delta_qty:+.0f})"
            )
            # 生成执行订单
            self._generate_order(code, delta_qty, user_tag)
    
    def _generate_order(self, code: str, delta_qty: float, user_tag: str):
        """生成执行订单"""
        self._order_counter += 1
        order_id = f"{self._name}_{self._order_counter:06d}"
        
        side = OrderSide.BUY if delta_qty > 0 else OrderSide.SELL
        qty = abs(delta_qty)
        
        order = Order(
            order_id=order_id,
            code=code,
            side=side,
            order_type=OrderType.MARKET,
            qty=qty,
            user_tag=user_tag
        )
        
        self._pending_orders.put(order)
        self._orders[order_id] = order
        
        self._logger.info(f"生成订单: {order_id} {code} {'买入' if side == OrderSide.BUY else '卖出'} {qty}")
    
    def _exec_loop(self):
        """执行循环"""
        while self._is_running:
            try:
                order = self._pending_orders.get(timeout=1)
                self._execute_order(order)
            except Empty:
                continue
            except Exception as e:
                self._logger.error(f"执行循环异常: {e}")
    
    def _execute_order(self, order: Order):
        """执行订单"""
        if not self._broker:
            order.status = OrderStatus.REJECTED
            order.error_msg = "无交易接口"
            return
        
        try:
            # 更新状态
            order.status = OrderStatus.SUBMITTED
            order.update_time = datetime.now()
            
            # 调用交易接口
            if order.side == OrderSide.BUY:
                result = self._broker.buy(
                    order.code,
                    order.price if order.order_type == OrderType.LIMIT else 0,
                    order.qty
                )
            else:
                result = self._broker.sell(
                    order.code,
                    order.price if order.order_type == OrderType.LIMIT else 0,
                    order.qty
                )
            
            if result and result.get('success'):
                order.status = OrderStatus.FILLED
                order.filled_qty = order.qty
                order.filled_price = result.get('price', order.price)
                self._logger.info(f"订单成交: {order.order_id}")
            else:
                order.status = OrderStatus.REJECTED
                order.error_msg = result.get('error', '未知错误')
                self._logger.warning(f"订单拒绝: {order.order_id} {order.error_msg}")
            
            order.update_time = datetime.now()
            
        except Exception as e:
            order.status = OrderStatus.REJECTED
            order.error_msg = str(e)
            order.update_time = datetime.now()
            self._logger.error(f"订单执行异常: {order.order_id} {e}")
    
    def get_target_positions(self) -> Dict[str, TargetPosition]:
        """获取目标仓位"""
        return self._target_positions.copy()
    
    def get_orders(self, status: Optional[OrderStatus] = None) -> List[Order]:
        """获取订单"""
        if status:
            return [o for o in self._orders.values() if o.status == status]
        return list(self._orders.values())
    
    def get_pending_count(self) -> int:
        """获取待执行订单数"""
        return self._pending_orders.qsize()


class ExecutionManager:
    """
    执行管理器
    借鉴 WonderTrader 的 M+1+N 架构
    M: 策略组合
    1: 执行管理器
    N: 交易账户
    """
    
    def __init__(self):
        self._logger = logging.getLogger("ExecutionManager")
        
        # 执行单元
        self._exec_units: Dict[str, ExecUnit] = {}
        
        # 目标仓位（策略层面）
        self._strategy_targets: Dict[str, Dict[str, float]] = {}
        
        # 合并后的目标仓位
        self._merged_targets: Dict[str, float] = {}
    
    def add_exec_unit(self, name: str, broker: Any):
        """添加执行单元"""
        self._exec_units[name] = ExecUnit(name, broker)
        self._logger.info(f"添加执行单元: {name}")
    
    def remove_exec_unit(self, name: str):
        """移除执行单元"""
        if name in self._exec_units:
            self._exec_units[name].stop()
            del self._exec_units[name]
            self._logger.info(f"移除执行单元: {name}")
    
    def start_all(self):
        """启动所有执行单元"""
        for unit in self._exec_units.values():
            unit.start()
    
    def stop_all(self):
        """停止所有执行单元"""
        for unit in self._exec_units.values():
            unit.stop()
    
    def set_strategy_target(self, strategy_name: str, code: str, target_qty: float):
        """
        设置策略目标仓位
        借鉴 WonderTrader 的策略组合管理
        """
        if strategy_name not in self._strategy_targets:
            self._strategy_targets[strategy_name] = {}
        
        self._strategy_targets[strategy_name][code] = target_qty
        
        # 合并所有策略的目标仓位
        self._merge_targets()
    
    def _merge_targets(self):
        """
        合并目标仓位
        借鉴 WonderTrader 的目标仓位合并执行
        """
        merged = {}
        for strategy_targets in self._strategy_targets.values():
            for code, qty in strategy_targets.items():
                merged[code] = merged.get(code, 0) + qty
        
        self._merged_targets = merged
        
        # 更新所有执行单元
        for unit in self._exec_units.values():
            for code, target_qty in merged.items():
                # 获取当前持仓
                current_qty = self._get_current_position(code)
                unit.set_target_position(code, target_qty, current_qty)
    
    def _get_current_position(self, code: str) -> float:
        """获取当前持仓"""
        # 这里应该从交易接口获取实际持仓
        # 简化处理，返回0
        return 0.0
    
    def get_strategy_targets(self) -> Dict[str, Dict[str, float]]:
        """获取策略目标仓位"""
        return self._strategy_targets.copy()
    
    def get_merged_targets(self) -> Dict[str, float]:
        """获取合并后的目标仓位"""
        return self._merged_targets.copy()
    
    def get_exec_unit_status(self) -> Dict[str, Dict]:
        """获取执行单元状态"""
        status = {}
        for name, unit in self._exec_units.items():
            status[name] = {
                'pending_orders': unit.get_pending_count(),
                'target_positions': len(unit.get_target_positions()),
                'total_orders': len(unit.get_orders())
            }
        return status


# 全局实例
_exec_manager = None


def get_exec_manager() -> ExecutionManager:
    global _exec_manager
    if _exec_manager is None:
        _exec_manager = ExecutionManager()
    return _exec_manager


if __name__ == "__main__":
    # 测试
    manager = ExecutionManager()
    
    # 模拟策略设置目标仓位
    manager.set_strategy_target("strategy_1", "000001", 100)
    manager.set_strategy_target("strategy_2", "000001", 50)
    
    print(f"合并后的目标仓位: {manager.get_merged_targets()}")
