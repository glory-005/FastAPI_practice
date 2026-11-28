"""
用户接口路由。

对外接口（前缀 /api/user）：
- POST /api/user/register  注册
- POST /api/user/login     登录
- GET  /api/user/info      获取当前登录用户信息（需 token）
- PUT  /api/user/update    更新当前用户资料（需 token）
- PUT  /api/user/password  修改当前用户密码（需 token）

注册/登录成功后都会返回 {token, userInfo}，
后续请求把 token 放进请求头 Authorization 即可。
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import get_db
from crud import users
from models.users import User
from schemas.users import (
    UserRequest,
    UserAuthResponse,
    UserInfoResponse,
    UserUpdateRequest,
    PasswordUpdateRequest,
)
from utils.auth import get_current_user
from utils.response import success_response
from utils.security import verify_password

# 前缀与 API 文档、前端保持一致，使用单数 /api/user
router = APIRouter(prefix="/api/user", tags=["user"])


@router.post("/register")
async def register(userdata: UserRequest, db: AsyncSession = Depends(get_db)):
    """
    用户注册：检查用户名 -> 创建用户 -> 生成 token。

    Args:
        userdata: {username, password} 请求体。
        db: 数据库会话。

    Returns:
        JSONResponse: code/message/data，data 为 {token, userInfo}。

    Raises:
        HTTPException: 用户名已存在时 400。
    """
    # 注册逻辑：用户是否存在 -> 不存在 -> 创建用户 -> 生成 token
    existing_user = await users.get_user_by_username(db, userdata.username)
    if existing_user:
        raise HTTPException(status_code=400, detail="用户名已存在")

    # 注意：“先查再插”不是原子操作，并发注册同一用户名时，
    # 后到的请求会撞数据库唯一索引，由全局 IntegrityError 处理器返回 400。
    user = await users.create_user(db, userdata)
    token = await users.create_token(db, user.id)

    # token 是 UserToken ORM 对象，响应模型需要的是字符串，因此取 token.token
    response_data = UserAuthResponse(token=token.token, user_info=UserInfoResponse.model_validate(user))
    return success_response(message="注册成功", data=response_data)


@router.post("/login")
async def login(userdata: UserRequest, db: AsyncSession = Depends(get_db)):
    """
    用户登录：校验用户名/密码 -> 生成（或覆盖）token。

    Args:
        userdata: {username, password} 请求体。
        db: 数据库会话。

    Returns:
        JSONResponse: data 为 {token, userInfo}。

    Raises:
        HTTPException: 用户名或密码错误时 401。
    """
    # 登录逻辑：用户是否存在 -> 存在 -> 密码是否正确 -> 正确 -> 生成 token
    user = await users.authenticate_user(db, userdata.username, userdata.password)
    if not user:
        # 统一提示，避免暴露“用户名存在但密码错”这类信息
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")
    token = await users.create_token(db, user.id)

    # 同样只取字符串 token
    response_data = UserAuthResponse(token=token.token, user_info=UserInfoResponse.model_validate(user))
    return success_response(message="登录成功", data=response_data)


@router.get("/info")
async def get_user_info(user: User = Depends(get_current_user)):
    """
    获取当前登录用户的信息。

    Args:
        user: 由 get_current_user 依赖注入的当前用户。

    Returns:
        JSONResponse: data 为 UserInfoResponse（不含密码）。
    """
    # model_validate 需要 UserInfoResponse 配置了 from_attributes=True
    return success_response(message="获取用户信息成功", data=UserInfoResponse.model_validate(user))


@router.put("/update")
async def update_user_info(
    user_data: UserUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    更新当前登录用户的资料（只更新传入的字段）。

    Args:
        user_data: 可选的资料字段。
        user: 当前登录用户。
        db: 数据库会话。

    Returns:
        JSONResponse: data 为更新后的 UserInfoResponse。
    """
    user = await users.update_user(db, user.username, user_data)
    return success_response(
        message="更新用户信息成功",
        data=UserInfoResponse.model_validate(user),
    )


@router.put("/password")
async def update_password(
    data: PasswordUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    修改当前登录用户的密码。

    Args:
        data: {oldPassword, newPassword} 请求体。
        user: 当前登录用户。
        db: 数据库会话。

    Returns:
        JSONResponse: 成功时 data 为 null。

    Raises:
        HTTPException: 旧密码不正确时 400。

    流程：先校验旧密码（防止 token 被盗后直接改密）-> 生成新哈希 -> 写库。
    """
    if not verify_password(data.old_password, user.password):
        raise HTTPException(status_code=400, detail="当前密码错误")

    updated = await users.update_password(db, user.id, data.new_password)
    if not updated:
        raise HTTPException(status_code=404, detail="用户不存在")
    return success_response(message="密码修改成功")
