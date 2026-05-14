#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include <pybind11/functional.h>

#include "../include/engine/backtest_engine.h"
#include "../include/engine/data_loader.h"
#include "../include/engine/position_manager.h"
#include "../include/engine/portfolio_tracker.h"
#include "../include/indicators/builtin.h"
#include "../include/indicators/registry.h"
#include "../include/stats/performance.h"

namespace py = pybind11;
using namespace quant;

PYBIND11_MODULE(quant_core, m) {
    m.doc() = "A股量化交易核心引擎 - C++ 实现";
    
    // ============ Enums ============
    py::enum_<Signal>(m, "Signal")
        .value("HOLD", Signal::HOLD)
        .value("BUY", Signal::BUY)
        .value("SELL", Signal::SELL)
        .export_values();
    
    py::enum_<Direction>(m, "Direction")
        .value("LONG", Direction::LONG)
        .value("SHORT", Direction::SHORT)
        .export_values();
    
    // ============ Data Structures ============
    py::class_<BarData>(m, "BarData")
        .def(py::init<>())
        .def_readwrite("timestamp", &BarData::timestamp)
        .def_readwrite("open", &BarData::open)
        .def_readwrite("high", &BarData::high)
        .def_readwrite("low", &BarData::low)
        .def_readwrite("close", &BarData::close)
        .def_readwrite("volume", &BarData::volume)
        .def_readwrite("amount", &BarData::amount);
    
    py::class_<DataBundle>(m, "DataBundle")
        .def(py::init<>())
        .def_readwrite("timestamps", &DataBundle::timestamps)
        .def_readwrite("opens", &DataBundle::opens)
        .def_readwrite("highs", &DataBundle::highs)
        .def_readwrite("lows", &DataBundle::lows)
        .def_readwrite("closes", &DataBundle::closes)
        .def_readwrite("volumes", &DataBundle::volumes)
        .def_readwrite("amounts", &DataBundle::amounts)
        .def("size", &DataBundle::size)
        .def("to_bars", &DataBundle::to_bars);
    
    // ============ Indicator Output ============
    py::class_<IndicatorOutput>(m, "IndicatorOutput")
        .def(py::init<>())
        .def_readwrite("name", &IndicatorOutput::name)
        .def_readwrite("values", &IndicatorOutput::values);
    
    // ============ Trade Record ============
    py::class_<TradeRecord>(m, "TradeRecord")
        .def(py::init<>())
        .def_readwrite("symbol", &TradeRecord::symbol)
        .def_readwrite("direction", &TradeRecord::direction)
        .def_readwrite("quantity", &TradeRecord::quantity)
        .def_readwrite("price", &TradeRecord::price)
        .def_readwrite("amount", &TradeRecord::amount)
        .def_readwrite("commission", &TradeRecord::commission)
        .def_readwrite("timestamp", &TradeRecord::timestamp)
        .def_readwrite("pnl", &TradeRecord::pnl);
    
    // ============ Backtest Config ============
    py::class_<BacktestConfig>(m, "BacktestConfig")
        .def(py::init<>())
        .def_readwrite("initial_capital", &BacktestConfig::initial_capital)
        .def_readwrite("commission_rate", &BacktestConfig::commission_rate)
        .def_readwrite("slippage", &BacktestConfig::slippage)
        .def_readwrite("stamp_tax", &BacktestConfig::stamp_tax);
    
    // ============ Backtest Result ============
    py::class_<BacktestResult>(m, "BacktestResult")
        .def(py::init<>())
        .def_readonly("total_return", &BacktestResult::total_return)
        .def_readonly("annual_return", &BacktestResult::annual_return)
        .def_readonly("sharpe_ratio", &BacktestResult::sharpe_ratio)
        .def_readonly("max_drawdown", &BacktestResult::max_drawdown)
        .def_readonly("max_drawdown_duration", &BacktestResult::max_drawdown_duration)
        .def_readonly("win_rate", &BacktestResult::win_rate)
        .def_readonly("profit_factor", &BacktestResult::profit_factor)
        .def_readonly("avg_trade_return", &BacktestResult::avg_trade_return)
        .def_readonly("total_trades", &BacktestResult::total_trades)
        .def_readonly("equity_curve", &BacktestResult::equity_curve)
        .def_readonly("drawdown_curve", &BacktestResult::drawdown_curve)
        .def_readonly("timestamps", &BacktestResult::timestamps)
        .def_readonly("trades", &BacktestResult::trades)
        .def_readonly("indicator_outputs", &BacktestResult::indicator_outputs);
    
    // ============ Signal Context ============
    py::class_<SignalContext>(m, "SignalContext")
        .def(py::init<>())
        .def_readonly("index", &SignalContext::index)
        .def_readonly("position", &SignalContext::position)
        .def_readonly("cash", &SignalContext::cash)
        .def_readonly("equity", &SignalContext::equity)
        .def("get_close", [](const SignalContext& ctx) {
            return ctx.data->closes[ctx.index];
        })
        .def("get_open", [](const SignalContext& ctx) {
            return ctx.data->opens[ctx.index];
        })
        .def("get_high", [](const SignalContext& ctx) {
            return ctx.data->highs[ctx.index];
        })
        .def("get_low", [](const SignalContext& ctx) {
            return ctx.data->lows[ctx.index];
        })
        .def("get_volume", [](const SignalContext& ctx) {
            return ctx.data->volumes[ctx.index];
        })
        .def("get_indicator", [](const SignalContext& ctx, int indicator_index, int output_index) -> double {
            if (!ctx.indicators) return std::nan("");
            if (indicator_index < 0 || indicator_index >= static_cast<int>(ctx.indicators->size())) return std::nan("");
            const auto& ind = (*ctx.indicators)[indicator_index];
            int idx = 0;
            for (const auto& [key, values] : ind.values) {
                if (idx == output_index) {
                    return (ctx.index < static_cast<int>(values.size())) ? values[ctx.index] : std::nan("");
                }
                idx++;
            }
            return std::nan("");
        }, py::arg("indicator_index"), py::arg("output_index") = 0)
        .def("get_indicator_series", [](const SignalContext& ctx, int indicator_index, int output_index) -> std::vector<double> {
            if (!ctx.indicators) return {};
            if (indicator_index < 0 || indicator_index >= static_cast<int>(ctx.indicators->size())) return {};
            const auto& ind = (*ctx.indicators)[indicator_index];
            int idx = 0;
            for (const auto& [key, values] : ind.values) {
                if (idx == output_index) return values;
                idx++;
            }
            return {};
        }, py::arg("indicator_index"), py::arg("output_index") = 0)
        .def("data_size", [](const SignalContext& ctx) {
            return ctx.data->size();
        });
    
    // ============ Backtest Engine ============
    py::class_<BacktestEngine>(m, "BacktestEngine")
        .def(py::init<const BacktestConfig&>(), py::arg("config") = BacktestConfig())
        .def("load_data", py::overload_cast<const DataBundle&>(&BacktestEngine::load_data))
        .def("load_data", py::overload_cast<const std::map<std::string, std::vector<double>>&>(&BacktestEngine::load_data))
        .def("add_indicator", py::overload_cast<const std::string&, const std::map<std::string, double>&>(&BacktestEngine::add_indicator),
             py::arg("name"), py::arg("params") = std::map<std::string, double>{})
        .def("run", &BacktestEngine::run)
        .def("reset", &BacktestEngine::reset);
    
    // ============ Position Manager ============
    py::class_<Position>(m, "Position")
        .def(py::init<>())
        .def_readwrite("symbol", &Position::symbol)
        .def_readwrite("direction", &Position::direction)
        .def_readwrite("quantity", &Position::quantity)
        .def_readwrite("avg_price", &Position::avg_price)
        .def_readwrite("unrealized_pnl", &Position::unrealized_pnl)
        .def_readwrite("realized_pnl", &Position::realized_pnl)
        .def_readwrite("open_time", &Position::open_time);
    
    py::class_<Order>(m, "Order")
        .def(py::init<>())
        .def_readwrite("symbol", &Order::symbol)
        .def_readwrite("direction", &Order::direction)
        .def_readwrite("quantity", &Order::quantity)
        .def_readwrite("price", &Order::price)
        .def_readwrite("timestamp", &Order::timestamp)
        .def_readwrite("commission", &Order::commission);
    
    py::class_<PositionManager>(m, "PositionManager")
        .def(py::init<double, double>(), 
             py::arg("commission_rate") = 0.0003, 
             py::arg("slippage") = 0.001)
        .def("buy", &PositionManager::buy)
        .def("sell", &PositionManager::sell)
        .def("update_pnl", &PositionManager::update_pnl)
        .def("get_position", &PositionManager::get_position)
        .def("positions", &PositionManager::positions)
        .def("orders", &PositionManager::orders)
        .def("total_realized_pnl", &PositionManager::total_realized_pnl)
        .def("total_unrealized_pnl", &PositionManager::total_unrealized_pnl)
        .def("reset", &PositionManager::reset);
    
    // ============ Portfolio Tracker ============
    py::class_<EquityPoint>(m, "EquityPoint")
        .def(py::init<>())
        .def_readwrite("timestamp", &EquityPoint::timestamp)
        .def_readwrite("equity", &EquityPoint::equity)
        .def_readwrite("cash", &EquityPoint::cash)
        .def_readwrite("positions_value", &EquityPoint::positions_value)
        .def_readwrite("drawdown", &EquityPoint::drawdown);
    
    py::class_<PortfolioTracker>(m, "PortfolioTracker")
        .def(py::init<double>(), py::arg("initial_capital") = 1000000.0)
        .def("record_trade", &PortfolioTracker::record_trade)
        .def("update_equity", &PortfolioTracker::update_equity)
        .def("equity_curve", &PortfolioTracker::equity_curve)
        .def("trades", &PortfolioTracker::trades)
        .def("initial_capital", &PortfolioTracker::initial_capital)
        .def("final_equity", &PortfolioTracker::final_equity)
        .def("reset", &PortfolioTracker::reset);
    
    // ============ Standalone Indicators (for direct use) ============
    py::class_<SMA>(m, "SMA")
        .def(py::init<int>(), py::arg("period") = 20)
        .def("compute", &SMA::compute);
    
    py::class_<EMA>(m, "EMA")
        .def(py::init<int>(), py::arg("period") = 20)
        .def("compute", &EMA::compute);
    
    py::class_<MACD>(m, "MACD")
        .def(py::init<int, int, int>(), 
             py::arg("fast") = 12, py::arg("slow") = 26, py::arg("signal") = 9)
        .def("compute", &MACD::compute)
        .def("compute_multi", &MACD::compute_multi);
    
    py::class_<RSI>(m, "RSI")
        .def(py::init<int>(), py::arg("period") = 14)
        .def("compute", &RSI::compute);
    
    py::class_<BollingerBands>(m, "BollingerBands")
        .def(py::init<int, double>(), py::arg("period") = 20, py::arg("std_dev") = 2.0)
        .def("compute", &BollingerBands::compute)
        .def("compute_multi", &BollingerBands::compute_multi);
    
    py::class_<ROC>(m, "ROC")
        .def(py::init<int>(), py::arg("period") = 12)
        .def("compute", &ROC::compute);
    
    // ============ Performance Metrics ============
    py::class_<PerformanceMetrics>(m, "PerformanceMetrics")
        .def(py::init<>())
        .def_readonly("total_return", &PerformanceMetrics::total_return)
        .def_readonly("annual_return", &PerformanceMetrics::annual_return)
        .def_readonly("sharpe_ratio", &PerformanceMetrics::sharpe_ratio)
        .def_readonly("sortino_ratio", &PerformanceMetrics::sortino_ratio)
        .def_readonly("max_drawdown", &PerformanceMetrics::max_drawdown)
        .def_readonly("max_drawdown_duration", &PerformanceMetrics::max_drawdown_duration)
        .def_readonly("win_rate", &PerformanceMetrics::win_rate)
        .def_readonly("profit_factor", &PerformanceMetrics::profit_factor)
        .def_readonly("avg_trade_return", &PerformanceMetrics::avg_trade_return)
        .def_readonly("avg_win", &PerformanceMetrics::avg_win)
        .def_readonly("avg_loss", &PerformanceMetrics::avg_loss)
        .def_readonly("total_trades", &PerformanceMetrics::total_trades)
        .def_readonly("winning_trades", &PerformanceMetrics::winning_trades)
        .def_readonly("losing_trades", &PerformanceMetrics::losing_trades)
        .def_readonly("volatility", &PerformanceMetrics::volatility)
        .def_readonly("calmar_ratio", &PerformanceMetrics::calmar_ratio);
    
    // ============ Indicator Registry ============
    m.def("list_indicators", []() {
        return IndicatorRegistry::instance().list();
    }, "列出所有可用的技术指标");
}
