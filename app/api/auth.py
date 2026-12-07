"""登录与退出：三个角色共用一套。

群众不登录；导办员和管理员用账号表里的账号，登录后拿到 token，放请求头 X-Token。
密码加盐哈希、token 存 MySQL 的 session 表——不引 JWT，技术清单里没有它。
"""
from fastapi import APIRouter, Depends, HTTPException, Header
from pydantic import BaseModel

from app.api.deps import current_user
from app.core import db, security

router = APIRouter(prefix="/api/auth", tags=["登录"])


class LoginBody(BaseModel):
    username: str
    password: str


@router.post("/login")
def login(body: LoginBody):
    row = db.query("SELECT username, password_hash, role FROM account WHERE username=%s",
                   (body.username,), one=True)
    if not row or not security.check_password(body.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = security.issue_token(row["username"], row["role"])
    return {"token": token, "username": row["username"], "role": row["role"]}


@router.post("/logout")
def logout(x_token: str = Header(default="")):
    user = security.who(x_token)
    if not user:
        raise HTTPException(status_code=401, detail="未登录或登录已失效")
    security.revoke(x_token)
    return {"username": user["username"], "status": "已退出"}


@router.get("/me")
def me(user=Depends(current_user)):
    return user