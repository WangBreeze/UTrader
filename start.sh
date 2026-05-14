#!/bin/bash

# A股量化交易系统 - 启动脚本

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=================================================="
echo "A股量化交易系统"
echo "=================================================="

# 检查虚拟环境
if [ ! -d ".venv" ]; then
    echo "创建虚拟环境..."
    python3 -m venv .venv
    source .venv/bin/activate
    echo "安装依赖..."
    pip install -r requirements.txt
else
    source .venv/bin/activate
fi

# Python 路径（激活 venv 后）
PYTHON="$(pwd)/.venv/bin/python"

# 检查 C++ 模块
if [ ! -f "cpp_core/build/quant_core"*.so ]; then
    echo "编译 C++ 核心..."
    bash build_cpp.sh
fi

# 创建数据目录
mkdir -p data/parquet data/logs

echo ""
echo "请选择启动模式:"
echo ""
echo "  1) 回测分析界面 (端口 8050)"
echo "  2) 实时交易终端 (端口 8051)"
echo "  3) 后端 API (端口 8000)"
echo "  4) 全部启动"
echo "  5) 运行回测示例"
echo "  6) 运行测试"
echo ""
read -p "请选择 [1]: " choice
choice=${choice:-1}

case $choice in
    1)
        echo ""
        echo "启动回测分析界面..."
        echo "访问地址: http://localhost:8050"
        echo ""
        $PYTHON frontend/dash_app.py
        ;;
    2)
        echo ""
        echo "启动实时交易终端..."
        echo "访问地址: http://localhost:8051"
        echo ""
        $PYTHON frontend/trading_app.py
        ;;
    3)
        echo ""
        echo "启动后端 API..."
        echo "API 文档: http://localhost:8000/docs"
        echo ""
        cd backend
        $PYTHON -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
        ;;
    4)
        echo ""
        echo "启动所有服务..."
        echo ""
        
        # 后端
        echo "启动后端 API (端口 8000)..."
        cd backend
        $PYTHON -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 &
        BACKEND_PID=$!
        cd ..
        sleep 2
        
        # 回测界面
        echo "启动回测界面 (端口 8050)..."
        $PYTHON frontend/dash_app.py &
        DASH_PID=$!
        
        # 交易终端
        echo "启动交易终端 (端口 8051)..."
        $PYTHON frontend/trading_app.py &
        TRADING_PID=$!
        
        echo ""
        echo "=================================================="
        echo "系统已启动"
        echo "=================================================="
        echo "回测界面: http://localhost:8050"
        echo "交易终端: http://localhost:8051"
        echo "API 文档: http://localhost:8000/docs"
        echo "=================================================="
        echo "按 Ctrl+C 停止系统"
        echo ""
        
        trap "kill $BACKEND_PID $DASH_PID $TRADING_PID 2>/dev/null; exit" INT TERM
        wait
        ;;
    5)
        echo ""
        echo "运行回测示例..."
        echo ""
        $PYTHON examples/run_backtest.py
        ;;
    6)
        echo ""
        echo "运行测试..."
        echo ""
        $PYTHON -m pytest tests/ -v
        echo ""
        echo "C++ 测试:"
        cd cpp_core/build && ./tests/quant_tests
        ;;
    *)
        echo "无效选择"
        exit 1
        ;;
esac
