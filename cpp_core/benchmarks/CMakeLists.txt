find_package(benchmark REQUIRED)

add_executable(quant_benchmarks
    bench_indicators.cpp
)

target_link_libraries(quant_benchmarks 
    PRIVATE 
    quant_core_lib 
    benchmark::benchmark
)
