"""策略基类"""

from abc import ABC, abstractmethod
from typing import Dict, Any


class StrategyBase(ABC):
    """策略基类
    
    所有自定义策略都需要继承此类并实现以下方法:
    - configure_indicators: 配置技术指标
    - create_signal_fn: 创建信号函数
    """
    
    name: str = "未命名策略"
    description: str = ""
    default_params: Dict[str, Any] = {}
    
    @abstractmethod
    def configure_indicators(self, engine, params: Dict[str, Any]):
        """配置技术指标
        
        Args:
            engine: BacktestEngine实例
            params: 策略参数
        """
        pass
    
    @abstractmethod
    def create_signal_fn(self, params: Dict[str, Any]):
        """创建信号函数
        
        Args:
            params: 策略参数
            
        Returns:
            signal_fn: 接受SignalContext参数，返回Signal枚举值
                - 0 (HOLD): 持有
                - 1 (BUY): 买入
                - -1 (SELL): 卖出
        """
        pass
    
    def get_params(self, user_params: Dict[str, Any] = None) -> Dict[str, Any]:
        """获取合并后的参数"""
        params = self.default_params.copy()
        if user_params:
            params.update(user_params)
        return params
