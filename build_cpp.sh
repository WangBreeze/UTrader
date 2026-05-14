#!/bin/bash

# 编译 C++ 核心引擎

set -e

echo "=== 编译 C++ 核心引擎 ==="

# 激活虚拟环境
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/.venv/bin/activate"

cd "$SCRIPT_DIR/cpp_core"

# 创建构建目录
mkdir -p build
cd build

# 获取 pybind11 cmake 路径
PYBIND11_DIR=$(python3 -m pybind11 --cmakedir)
PYTHON_EXECUTABLE=$(which python3)

echo "Python: $PYTHON_EXECUTABLE"
echo "pybind11: $PYBIND11_DIR"

# 配置 CMake
echo "配置 CMake..."
cmake .. -DPYTHON_EXECUTABLE=$PYTHON_EXECUTABLE \
         -Dpybind11_DIR=$PYBIND11_DIR \
         -DCMAKE_BUILD_TYPE=Release

# 编译
echo "编译中..."
make -j$(nproc)

echo "=== 编译完成 ==="
echo "模块位置: $(pwd)/quant_core*.so"
