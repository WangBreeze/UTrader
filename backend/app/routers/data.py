"""数据管理路由"""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import List, Optional
from datetime import date
import pandas as pd
from pathlib import Path

router = APIRouter()


class SyncRequest(BaseModel):
    symbols: List[str] = []
    start_date: str = "20200101"
    end_date: Optional[str] = None
    frequency: str = "daily"


class SymbolInfo(BaseModel):
    code: str
    name: str
    market: str


class DataStatus(BaseModel):
    total_symbols: int
    total_records: int
    latest_date: Optional[str]
    storage_size_mb: float


@router.get("/symbols", response_model=List[SymbolInfo])
async def list_symbols(
    market: Optional[str] = Query(None, description="市场: SH/SZ"),
    keyword: Optional[str] = Query(None, description="关键词搜索")
):
    """获取股票列表"""
    try:
        import akshare as ak
        
        # 获取A股列表
        df = ak.stock_zh_a_spot_em()
        
        symbols = []
        for _, row in df.iterrows():
            code = row["代码"]
            name = row["名称"]
            
            # 判断市场
            if code.startswith("6"):
                mkt = "SH"
            elif code.startswith(("0", "3")):
                mkt = "SZ"
            else:
                continue
            
            if market and mkt != market:
                continue
            if keyword and keyword not in name and keyword not in code:
                continue
            
            symbols.append(SymbolInfo(code=code, name=name, market=mkt))
        
        return symbols[:100]  # 限制返回数量
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/sync")
async def sync_data(request: SyncRequest):
    """同步股票数据"""
    try:
        from ...data_fetcher.stock_data import StockDataFetcher
        
        fetcher = StockDataFetcher()
        
        # 如果未指定股票，默认同步沪深300成分股
        if not request.symbols:
            import akshare as ak
            df = ak.index_stock_cons_csindex(symbol="000300")
            request.symbols = df["成分券代码"].tolist()[:50]  # 先同步50只
        
        result = fetcher.batch_download(
            symbols=request.symbols,
            start_date=request.start_date,
            end_date=request.end_date,
            frequency=request.frequency
        )
        
        return {
            "message": f"同步完成",
            "success": result["success"],
            "failed": result["failed"],
            "records": result["total_records"]
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/bars/{symbol}")
async def get_bars(
    symbol: str,
    start_date: str = Query(..., description="开始日期 YYYYMMDD"),
    end_date: str = Query(..., description="结束日期 YYYYMMDD"),
    frequency: str = Query("daily", description="频率: daily/weekly/monthly")
):
    """获取K线数据"""
    try:
        from ...data_fetcher.stock_data import StockDataFetcher
        
        fetcher = StockDataFetcher()
        df = fetcher.load_bars(symbol, start_date, end_date, frequency)
        
        if df is None or df.empty:
            raise HTTPException(status_code=404, detail="未找到数据")
        
        return {
            "symbol": symbol,
            "frequency": frequency,
            "count": len(df),
            "data": df.to_dict(orient="records")
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status", response_model=DataStatus)
async def get_data_status():
    """获取数据状态"""
    try:
        from ...data_fetcher.stock_data import StockDataFetcher
        
        fetcher = StockDataFetcher()
        status = fetcher.get_status()
        
        return DataStatus(
            total_symbols=status["total_symbols"],
            total_records=status["total_records"],
            latest_date=status["latest_date"],
            storage_size_mb=status["storage_size_mb"]
        )
    except Exception as e:
        return DataStatus(
            total_symbols=0,
            total_records=0,
            latest_date=None,
            storage_size_mb=0
        )
