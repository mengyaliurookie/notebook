from __future__ import annotations

import secrets
import hashlib
from typing import Optional

from passlib.context import CryptContext

# 虽然配置了 bcrypt_sha256，但为了防止环境问题导致 fallback 到原生 bcrypt (72 bytes 限制)
# 我们保留这个配置，但在 hash_password 中增加兜底逻辑
pwd_context = CryptContext(schemes=["bcrypt_sha256", "bcrypt"], deprecated=["bcrypt"])


def hash_password(password: str) -> str:
    # 兜底逻辑：如果密码字节数超过 70，手动做一次 SHA256 预处理
    # 这样传给底层 bcrypt 的永远是 64 字符的 hex 串，彻底绕过限制
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > 70:
        # 使用 sha256 生成 hex 摘要（64 字符），确保安全且不冲突
        password = hashlib.sha256(password_bytes).hexdigest()
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    # 验证时也要做同样的预处理逻辑
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > 70:
         # 尝试直接验证（为了兼容旧数据，万一旧数据是长密码且没报错存进去了）
        if pwd_context.verify(password, password_hash):
            return True
        # 如果直接验证失败，再试预处理后的验证
        password = hashlib.sha256(password_bytes).hexdigest()
    
    return pwd_context.verify(password, password_hash)


def ensure_csrf_token(session: dict) -> str:
    token = session.get("csrf_token")
    if isinstance(token, str) and token:
        return token
    token = secrets.token_urlsafe(32)
    session["csrf_token"] = token
    return token


def validate_csrf_token(session: dict, token: Optional[str]) -> bool:
    expected = session.get("csrf_token")
    if not expected or not token:
        return False
    return secrets.compare_digest(str(expected), str(token))

