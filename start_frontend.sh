#!/bin/bash

# 启动前端可视化界面

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# 激活虚拟环境
source .venv/bin/activate

echo "=================================================="
echo "启动 A股量化交易系统 - 可视化界面"
echo "=================================================="
echo "访问地址: http://localhost:8050"
echo "=================================================="

python frontend/dash_app.py
