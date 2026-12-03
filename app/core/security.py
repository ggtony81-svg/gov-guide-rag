"""登录：加盐哈希 + token 存 MySQL。

token 不再放进程内存：后端一重启就全掉线，演示时很坑（2026-11-29 改）。
会话写进 session 表，12 小时过期；仍然不引 JWT——MySQL 就在任务书的技术栈里。
"""
import hashlib
import secrets

from app.core import db

SALT = "gov-guide-2026"
TTL_HOURS = 12

# 进程内小缓存：命中和改之前的内存版一样快，未命中才回数据库。
# 单进程部署下够用；多进程时各进程缓存独立，退出登录只清当前进程。
_CACHE = {}


def hash_password(password):
    return hashlib.sha256((SALT + password).encode("utf-8")).hexdigest()


def check_password(password, stored):
    return hash_password(password) == stored


def issue_token(username, role):
    token = secrets.token_hex(16)
    db.execute("DELETE FROM session WHERE created_at < DATE_SUB(NOW(), INTERVAL %s HOUR)",
               (TTL_HOURS,))
    db.execute("INSERT INTO session (token, username, role) VALUES (%s,%s,%s)",
               (token, username, role))
    _CACHE[token] = {"username": username, "role": role}
    return token


def who(token):
    """返回 {"username","role"} 或 None；先查缓存，未命中再查库。"""
    if not token:
        return None
    user = _CACHE.get(token)
    if user:
        return user
    row = db.query(
        "SELECT username, role FROM session WHERE token=%s "
        "AND created_at > DATE_SUB(NOW(), INTERVAL %s HOUR)",
        (token, TTL_HOURS), one=True)
    if not row:
        return None
    _CACHE[token] = dict(row)
    return _CACHE[token]


def revoke(token):
    if token:
        db.execute("DELETE FROM session WHERE token=%s", (token,))
        _CACHE.pop(token, None)


def reset_tokens():
    """测试用：清空所有会话。"""
    db.execute("DELETE FROM session")
    _CACHE.clear()