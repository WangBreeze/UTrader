cmake_minimum_required(VERSION 3.20)
project(quant_core VERSION 1.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

# Find pybind11
find_package(pybind11 REQUIRED)

# Find Eigen3 (optional for vectorization)
find_package(Eigen3 3.3 QUIET NO_MODULE)

# Find OpenMP (optional)
find_package(OpenMP QUIET)

# Source files
set(ENGINE_SOURCES
    src/engine/backtest_engine.cpp
    src/engine/position_manager.cpp
    src/engine/portfolio_tracker.cpp
    src/engine/data_loader.cpp
)

set(INDICATOR_SOURCES
    src/indicators/indicator_base.cpp
    src/indicators/builtin.cpp
    src/indicators/registry.cpp
)

set(STATS_SOURCES
    src/stats/performance.cpp
    src/stats/sharpe.cpp
    src/stats/drawdown.cpp
)

# Static library for C++ core
add_library(quant_core_lib STATIC
    ${ENGINE_SOURCES}
    ${INDICATOR_SOURCES}
    ${STATS_SOURCES}
)

target_include_directories(quant_core_lib PUBLIC include)

if(Eigen3_FOUND)
    target_link_libraries(quant_core_lib PUBLIC Eigen3::Eigen)
    target_compile_definitions(quant_core_lib PUBLIC HAS_EIGEN)
endif()

if(OpenMP_CXX_FOUND)
    target_link_libraries(quant_core_lib PUBLIC OpenMP::OpenMP_CXX)
endif()

# pybind11 module
pybind11_add_module(quant_core src/python_bindings.cpp)
target_link_libraries(quant_core PRIVATE quant_core_lib)

# Tests
enable_testing()
add_subdirectory(tests)

# Benchmarks (optional)
find_package(benchmark QUIET)
if(benchmark_FOUND)
    add_subdirectory(benchmarks)
endif()
