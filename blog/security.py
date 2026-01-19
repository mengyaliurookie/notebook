from __future__ import annotations

import secrets
import hashlib
import base64
from typing import Optional

from passlib.context import CryptContext

# 虽然配置了 bcrypt_sha256，但为了防止环境问题导致 fallback 到原生 bcrypt (72 bytes 限制)
# 我们保留这个配置，但在 hash_password 中增加兜底逻辑
pwd_context = CryptContext(schemes=["bcrypt_sha256", "bcrypt"], deprecated=["bcrypt"])


def hash_password(password: str) -> str:
    # 兜底逻辑：如果密码字节数超过 70，手动做一次 SHA256 预处理
    # 使用 base64 编码摘要，确保传给 bcrypt 的字符安全且在 ASCII 范围内
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > 70:
        digest = hashlib.sha256(password_bytes).digest()
        # base64 编码后长度约为 44 字符，远小于 72 限制
        password = base64.b64encode(digest).decode('ascii')
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    # 验证时也要做同样的预处理逻辑
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > 70:
         # 尝试直接验证（为了兼容旧数据，万一旧数据是长密码且没报错存进去了）
        if pwd_context.verify(password, password_hash):
            return True
        # 如果直接验证失败，再试预处理后的验证
        digest = hashlib.sha256(password_bytes).digest()
        password = base64.b64encode(digest).decode('ascii')
    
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

