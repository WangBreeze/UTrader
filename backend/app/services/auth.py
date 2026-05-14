"""账户认证服务"""

import os
import json
import hashlib
import secrets
import time
from typing import Optional, Dict, List
from pathlib import Path
from dataclasses import dataclass, field
from datetime import datetime, timedelta


@dataclass
class User:
    """用户信息"""
    username: str
    password_hash: str
    email: str = ""
    display_name: str = ""
    role: str = "user"  # admin, user
    created_at: str = ""
    last_login: str = ""
    is_active: bool = True
    settings: Dict = field(default_factory=dict)


class AuthManager:
    """认证管理器"""
    
    def __init__(self, data_dir: str = None):
        if data_dir is None:
            data_dir = os.path.join(
                Path(__file__).parent.parent.parent.parent,
                "data", "auth"
            )
        
        self.data_dir = data_dir
        os.makedirs(data_dir, exist_ok=True)
        
        self.users_file = os.path.join(data_dir, "users.json")
        self.sessions_file = os.path.join(data_dir, "sessions.json")
        
        self.users: Dict[str, User] = {}
        self.sessions: Dict[str, Dict] = {}  # session_token -> {username, expire}
        
        self._load_users()
        self._load_sessions()
        
        # 如果没有用户，创建默认管理员
        if not self.users:
            self._create_default_admin()
    
    def _load_users(self):
        """加载用户数据"""
        if os.path.exists(self.users_file):
            try:
                with open(self.users_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for username, user_data in data.items():
                        self.users[username] = User(**user_data)
            except Exception as e:
                print(f"加载用户数据失败: {e}")
    
    def _save_users(self):
        """保存用户数据"""
        data = {}
        for username, user in self.users.items():
            data[username] = {
                'username': user.username,
                'password_hash': user.password_hash,
                'email': user.email,
                'display_name': user.display_name,
                'role': user.role,
                'created_at': user.created_at,
                'last_login': user.last_login,
                'is_active': user.is_active,
                'settings': user.settings
            }
        
        with open(self.users_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def _load_sessions(self):
        """加载会话数据"""
        if os.path.exists(self.sessions_file):
            try:
                with open(self.sessions_file, 'r', encoding='utf-8') as f:
                    self.sessions = json.load(f)
                    # 清理过期会话
                    self._cleanup_sessions()
            except Exception as e:
                print(f"加载会话数据失败: {e}")
    
    def _save_sessions(self):
        """保存会话数据"""
        with open(self.sessions_file, 'w', encoding='utf-8') as f:
            json.dump(self.sessions, f, ensure_ascii=False, indent=2)
    
    def _cleanup_sessions(self):
        """清理过期会话"""
        now = time.time()
        expired = [
            token for token, session in self.sessions.items()
            if session.get('expire', 0) < now
        ]
        for token in expired:
            del self.sessions[token]
        if expired:
            self._save_sessions()
    
    def _create_default_admin(self):
        """创建默认管理员账户"""
        self.create_user(
            username="admin",
            password="admin123",
            email="admin@trader.local",
            display_name="管理员",
            role="admin"
        )
        print("已创建默认管理员账户: admin / admin123")
    
    @staticmethod
    def hash_password(password: str, salt: str = None) -> tuple:
        """哈希密码"""
        if salt is None:
            salt = secrets.token_hex(16)
        
        hash_obj = hashlib.sha256()
        hash_obj.update((password + salt).encode('utf-8'))
        password_hash = salt + ":" + hash_obj.hexdigest()
        
        return password_hash, salt
    
    @staticmethod
    def verify_password(password: str, password_hash: str) -> bool:
        """验证密码"""
        try:
            salt, hash_value = password_hash.split(':')
            hash_obj = hashlib.sha256()
            hash_obj.update((password + salt).encode('utf-8'))
            return hash_obj.hexdigest() == hash_value
        except:
            return False
    
    def create_user(
        self,
        username: str,
        password: str,
        email: str = "",
        display_name: str = "",
        role: str = "user"
    ) -> Optional[User]:
        """创建用户"""
        if username in self.users:
            return None
        
        password_hash, _ = self.hash_password(password)
        
        user = User(
            username=username,
            password_hash=password_hash,
            email=email,
            display_name=display_name or username,
            role=role,
            created_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
        
        self.users[username] = user
        self._save_users()
        
        return user
    
    def login(self, username: str, password: str, remember: bool = False) -> Optional[str]:
        """用户登录
        
        Args:
            username: 用户名
            password: 密码
            remember: 是否记住登录
            
        Returns:
            session_token 或 None
        """
        user = self.users.get(username)
        
        if not user:
            return None
        
        if not user.is_active:
            return None
        
        if not self.verify_password(password, user.password_hash):
            return None
        
        # 创建会话
        session_token = secrets.token_hex(32)
        expire_time = time.time() + (30 * 24 * 3600 if remember else 24 * 3600)
        
        self.sessions[session_token] = {
            'username': username,
            'expire': expire_time,
            'created': time.time()
        }
        
        # 更新最后登录时间
        user.last_login = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        self._save_users()
        self._save_sessions()
        
        return session_token
    
    def logout(self, session_token: str):
        """用户登出"""
        if session_token in self.sessions:
            del self.sessions[session_token]
            self._save_sessions()
    
    def get_user_by_session(self, session_token: str) -> Optional[User]:
        """通过会话获取用户"""
        session = self.sessions.get(session_token)
        
        if not session:
            return None
        
        if session.get('expire', 0) < time.time():
            del self.sessions[session_token]
            self._save_sessions()
            return None
        
        username = session.get('username')
        return self.users.get(username)
    
    def change_password(self, username: str, old_password: str, new_password: str) -> bool:
        """修改密码"""
        user = self.users.get(username)
        
        if not user:
            return False
        
        if not self.verify_password(old_password, user.password_hash):
            return False
        
        user.password_hash, _ = self.hash_password(new_password)
        self._save_users()
        
        return True
    
    def update_user(self, username: str, **kwargs) -> bool:
        """更新用户信息"""
        user = self.users.get(username)
        
        if not user:
            return False
        
        for key, value in kwargs.items():
            if hasattr(user, key) and key not in ['username', 'password_hash']:
                setattr(user, key, value)
        
        self._save_users()
        return True
    
    def delete_user(self, username: str) -> bool:
        """删除用户"""
        if username not in self.users:
            return False
        
        # 不能删除自己
        del self.users[username]
        self._save_users()
        
        return True
    
    def get_all_users(self) -> List[Dict]:
        """获取所有用户"""
        users = []
        for user in self.users.values():
            users.append({
                'username': user.username,
                'email': user.email,
                'display_name': user.display_name,
                'role': user.role,
                'created_at': user.created_at,
                'last_login': user.last_login,
                'is_active': user.is_active
            })
        return users


# 全局实例
_auth_manager = None


def get_auth_manager() -> AuthManager:
    global _auth_manager
    if _auth_manager is None:
        _auth_manager = AuthManager()
    return _auth_manager


if __name__ == "__main__":
    auth = get_auth_manager()
    
    print("测试认证系统...")
    
    # 创建用户
    user = auth.create_user("test", "test123", "test@example.com", "测试用户")
    print(f"创建用户: {user.username if user else '失败'}")
    
    # 登录
    token = auth.login("test", "test123")
    print(f"登录成功: {token[:20]}..." if token else "登录失败")
    
    # 获取用户
    user = auth.get_user_by_session(token)
    print(f"获取用户: {user.username if user else '失败'}")
