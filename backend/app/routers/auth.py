"""认证路由"""

from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from datetime import datetime, timedelta
import jwt
import hashlib
import sqlite3
from pathlib import Path

router = APIRouter()
security = HTTPBearer(auto_error=False)

# 默认配置（实际应从app.state获取）
SECRET_KEY = "your-secret-key-change-in-production"
ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = 8


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserInfo(BaseModel):
    username: str
    role: str


def get_db():
    db_path = Path(__file__).parent.parent.parent.parent / "data" / "users.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            role TEXT DEFAULT 'user',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    # 默认管理员账户
    admin_hash = hashlib.sha256("admin123".encode()).hexdigest()
    conn.execute(
        "INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (?, ?, ?)",
        ("admin", admin_hash, "admin")
    )
    conn.commit()
    conn.close()


def create_token(username: str, role: str) -> str:
    expire = datetime.utcnow() + timedelta(hours=TOKEN_EXPIRE_HOURS)
    payload = {
        "sub": username,
        "role": role,
        "exp": expire
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if not credentials:
        return None
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        return UserInfo(username=payload["sub"], role=payload["role"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token已过期")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="无效的Token")


@router.on_event("startup")
async def startup():
    init_db()


@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest):
    """用户登录"""
    conn = get_db()
    password_hash = hashlib.sha256(request.password.encode()).hexdigest()
    
    user = conn.execute(
        "SELECT * FROM users WHERE username = ? AND password_hash = ?",
        (request.username, password_hash)
    ).fetchone()
    conn.close()
    
    if not user:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    
    token = create_token(user["username"], user["role"])
    return TokenResponse(
        access_token=token,
        expires_in=TOKEN_EXPIRE_HOURS * 3600
    )


@router.get("/me", response_model=UserInfo)
async def get_current_user(user: UserInfo = Depends(verify_token)):
    """获取当前用户信息"""
    if not user:
        raise HTTPException(status_code=401, detail="未登录")
    return user


@router.post("/register")
async def register(request: LoginRequest):
    """用户注册"""
    conn = get_db()
    
    # 检查用户是否存在
    existing = conn.execute(
        "SELECT username FROM users WHERE username = ?",
        (request.username,)
    ).fetchone()
    
    if existing:
        conn.close()
        raise HTTPException(status_code=400, detail="用户名已存在")
    
    password_hash = hashlib.sha256(request.password.encode()).hexdigest()
    conn.execute(
        "INSERT INTO users (username, password_hash) VALUES (?, ?)",
        (request.username, password_hash)
    )
    conn.commit()
    conn.close()
    
    return {"message": "注册成功"}
