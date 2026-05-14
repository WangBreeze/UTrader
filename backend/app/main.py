"""A股量化交易系统 - FastAPI 后端"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import yaml
from pathlib import Path

from .routers import backtest, data, auth, strategies, trading


def load_config():
    config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    config = load_config()
    app.state.config = config
    
    # 确保数据目录存在
    data_dir = Path(config["storage"]["data_dir"])
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "parquet").mkdir(exist_ok=True)
    (data_dir / "logs").mkdir(exist_ok=True)
    
    print("🚀 A股量化交易系统启动")
    yield
    # 关闭时
    print("👋 系统关闭")


app = FastAPI(
    title="A股量化交易系统",
    description="基于C++核心引擎的A股量化交易平台",
    version="1.0.0",
    lifespan=lifespan
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth.router, prefix="/api/auth", tags=["认证"])
app.include_router(data.router, prefix="/api/data", tags=["数据"])
app.include_router(backtest.router, prefix="/api/backtest", tags=["回测"])
app.include_router(strategies.router, prefix="/api/strategies", tags=["策略"])
app.include_router(trading.router, prefix="/api/trading", tags=["交易"])


@app.get("/")
async def root():
    return {
        "name": "A股量化交易系统",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
