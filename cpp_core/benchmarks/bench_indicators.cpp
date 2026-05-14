#include <benchmark/benchmark.h>
#include "../include/indicators/builtin.h"
#include <vector>
#include <random>

using namespace quant;

static std::vector<double> generateData(int size) {
    std::mt19937 rng(42);
    std::uniform_real_distribution<double> dist(90.0, 110.0);
    
    std::vector<double> data(size);
    for (int i = 0; i < size; ++i) {
        data[i] = dist(rng);
    }
    return data;
}

static void BM_SMA_1M(benchmark::State& state) {
    auto data = generateData(1000000);
    SMA sma(20);
    
    for (auto _ : state) {
        auto result = sma.compute(data);
        benchmark::DoNotOptimize(result);
    }
}
BENCHMARK(BM_SMA_1M);

static void BM_EMA_1M(benchmark::State& state) {
    auto data = generateData(1000000);
    EMA ema(20);
    
    for (auto _ : state) {
        auto result = ema.compute(data);
        benchmark::DoNotOptimize(result);
    }
}
BENCHMARK(BM_EMA_1M);

static void BM_MACD_1M(benchmark::State& state) {
    auto data = generateData(1000000);
    MACD macd(12, 26, 9);
    
    for (auto _ : state) {
        auto result = macd.compute_multi(data);
        benchmark::DoNotOptimize(result);
    }
}
BENCHMARK(BM_MACD_1M);

static void BM_RSI_1M(benchmark::State& state) {
    auto data = generateData(1000000);
    RSI rsi(14);
    
    for (auto _ : state) {
        auto result = rsi.compute(data);
        benchmark::DoNotOptimize(result);
    }
}
BENCHMARK(BM_RSI_1M);

static void BM_BBANDS_1M(benchmark::State& state) {
    auto data = generateData(1000000);
    BollingerBands bb(20, 2.0);
    
    for (auto _ : state) {
        auto result = bb.compute_multi(data);
        benchmark::DoNotOptimize(result);
    }
}
BENCHMARK(BM_BBANDS_1M);

BENCHMARK_MAIN();
