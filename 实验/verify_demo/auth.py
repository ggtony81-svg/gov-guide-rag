"""最简登录：用户名 + 密码，登录后发一个随机 token，存在内存里。

不引入 JWT、不引入权限框架——任务书技术栈里只有 FastAPI 和 MySQL，
密码用标准库 hashlib 加盐哈希，token 用标准库 secrets 生成。

角色只有一个区分（群众 / 管理员），不做细粒度权限：
管理员才能调用的接口自己检查 role，够用就行。
"""
import hashlib
import secrets

SALT = "gov-guides-2026"

# token -> {"username":..., "role":...}
_TOKENS = {}

# 测试用：把 token 的清空函数暴露出来
def reset_tokens():
    _TOKENS.clear()


def hash_password(password):
    """加盐哈希，不存明文。"""
    return hashlib.sha256((SALT + password).encode("utf-8")).hexdigest()


def check_password(password, stored_hash):
    return hash_password(password) == stored_hash


def issue_token(username, role):
    token = secrets.token_hex(16)
    _TOKENS[token] = {"username": username, "role": role}
    return token


def who(token):
    """返回 {"username","role"} 或 None。"""
    if not token:
        return None
    return _TOKENS.get(token)


def revoke(token):
    _TOKENS.pop(token, None)