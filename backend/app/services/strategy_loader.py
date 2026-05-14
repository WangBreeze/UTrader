"""策略加载器 - 热加载插件策略"""

import importlib.util
import sys
from pathlib import Path
from typing import Dict, Any, List, Optional
from .strategy_base import StrategyBase


class StrategyLoader:
    """策略热加载器
    
    自动扫描 plugins/strategies/ 目录，加载所有策略类
    """
    
    def __init__(self):
        self.strategies_dir = Path(__file__).parent.parent.parent.parent / "plugins" / "strategies"
        self.strategies_dir.mkdir(parents=True, exist_ok=True)
        self._strategies: Dict[str, StrategyBase] = {}
        self._load_all()
    
    def _load_all(self):
        """加载所有策略文件"""
        self._strategies.clear()
        
        for file_path in self.strategies_dir.glob("*.py"):
            if file_path.name.startswith("_"):
                continue
            
            try:
                self._load_strategy(file_path)
            except Exception as e:
                print(f"加载策略失败 {file_path.name}: {e}")
    
    def _load_strategy(self, file_path: Path):
        """加载单个策略文件"""
        module_name = f"strategy_{file_path.stem}"
        
        # 动态导入
        spec = importlib.util.spec_from_file_location(module_name, file_path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        
        # 查找Strategy类
        if hasattr(module, "Strategy"):
            strategy_class = getattr(module, "Strategy")
            
            # 检查是否继承自StrategyBase
            if (isinstance(strategy_class, type) and 
                issubclass(strategy_class, StrategyBase) and 
                strategy_class is not StrategyBase):
                
                instance = strategy_class()
                self._strategies[instance.name] = instance
    
    def get_strategy(self, name: str) -> Optional[StrategyBase]:
        """获取策略实例"""
        # 重新加载以支持热更新
        self._load_all()
        return self._strategies.get(name)
    
    def get_strategy_info(self, name: str) -> Optional[Dict[str, Any]]:
        """获取策略信息"""
        strategy = self.get_strategy(name)
        if not strategy:
            return None
        
        return {
            "name": strategy.name,
            "description": strategy.description,
            "params": strategy.default_params
        }
    
    def list_strategies(self) -> List[Dict[str, Any]]:
        """列出所有策略"""
        self._load_all()
        return [
            {
                "name": s.name,
                "description": s.description,
                "params": s.default_params
            }
            for s in self._strategies.values()
        ]
