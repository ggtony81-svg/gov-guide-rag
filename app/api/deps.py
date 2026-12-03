"""接口层公共依赖：取当前登录用户、限定角色。

token 走请求头 X-Token；群众的接口不需要这个依赖。
"""
from fastapi import Header, HTTPException

from app.core import security


def current_user(x_token: str = Header(default="")):
    user = security.who(x_token)
    if not user:
        raise HTTPException(status_code=401, detail="未登录或登录已失效")
    return user


def require(*roles):
    """生成一个只允许指定角色通过的依赖：Depends(require('管理员'))。"""
    def dep(x_token: str = Header(default="")):
        user = security.who(x_token)
        if not user:
            raise HTTPException(status_code=401, detail="未登录或登录已失效")
        if user["role"] not in roles:
            raise HTTPException(status_code=403, detail="需要 %s 权限" % "/".join(roles))
        return user
    return dep