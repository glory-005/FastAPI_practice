"""
认证依赖模块。

get_current_user() 是一个 FastAPI 依赖项（Dependency）：
需要登录的接口在参数里写 `user: User = Depends(get_current_user)`，
FastAPI 就会在进入路由函数之前先执行这里的逻辑，完成“取 token -> 查用户”的动作。

当前实现是“数据库 token 表”方案（不是 JWT）：
- 登录/注册时由 crud.users.create_token() 生成 UUID token 并落库；
- 前端把 token 放在请求头 Authorization 中；
- 这里取出 token，再到 user_token 表里反查用户。
"""

from fastapi import Header, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from crud import users
from config.db_conf import get_db


async def get_current_user(
    # Header(None, ...)：默认值为 None，缺少请求头时不会直接被 FastAPI 判成 422，
    # 而是进入函数内部，由我们返回语义更准确的 401 Unauthorized。
    authorization: str | None = Header(None, alias="Authorization"),
    db: AsyncSession = Depends(get_db),
):
    """
    根据请求头中的 token 获取当前登录用户。

    Args:
        authorization: 请求头 Authorization 的值，支持 "Bearer <token>" 和裸 token。
        db: 数据库会话（由 get_db 依赖注入）。

    Returns:
        User: 当前登录用户 ORM 对象。

    Raises:
        HTTPException: 缺少 token、token 无效/过期或用户不存在时返回 401。
    """
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="缺少认证信息",
        )

    # 兼容两种发送方式：
    # - 标准写法：Authorization: Bearer <token>
    # - 前端当前写法：Authorization: <token>
    scheme, _, credentials = authorization.partition(" ")
    token = credentials if scheme.lower() == "bearer" else authorization.strip()

    user = await users.get_user_by_token(db, token)
    if not user:
        # 无论是“token 不存在”还是“token 已过期”，都统一按未登录处理（避免泄露细节）
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录已失效，请重新登录")
    return user
