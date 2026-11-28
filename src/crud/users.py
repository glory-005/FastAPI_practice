"""
用户相关的数据库操作（CRUD）。

包括：
- 按用户名查用户、创建用户；
- 用户登录认证（校验密码哈希）；
- 生成 / 校验登录 token（存 user_token 表）；
- 更新用户资料。
"""

from datetime import timedelta, datetime
import uuid

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from models.users import User, UserToken
from utils.security import get_hash_password, verify_password
from schemas.users import UserRequest, UserUpdateRequest
from fastapi import HTTPException


async def get_user_by_username(db: AsyncSession, username: str):
    """
    按用户名查询用户。

    Args:
        db: 数据库会话。
        username: 用户名。

    Returns:
        User | None: 找到返回 ORM 对象，否则 None。
    """
    result = await db.execute(select(User).where(User.username == username))
    return result.scalar_one_or_none()


async def create_user(db: AsyncSession, user_data: UserRequest):
    """
    创建新用户（密码在入库前做 bcrypt 哈希）。

    Args:
        db: 数据库会话。
        user_data: 注册请求体（明文密码）。

    Returns:
        User: 新建并已 refresh 的 ORM 对象（包含自增 id、默认头像等）。

    注意：用户名唯一性由路由先查一次 + 数据库唯一索引兜底；
    高并发下仍可能两个请求同时通过“先查”检查，此时后者会触发
    IntegrityError，由全局异常处理器转成 400。
    """
    hashed_password = get_hash_password(user_data.password)
    user = User(username=user_data.username, password=hashed_password)
    db.add(user)
    await db.commit()
    # refresh 把数据库生成的字段（id、created_at、默认值等）同步回 ORM 对象
    await db.refresh(user)
    return user


async def create_token(db: AsyncSession, user_id: int):
    """
    为用户生成登录 token：存在则覆盖，不存在则新建。

    设计：一个用户只保留一条 token 记录，重新登录会让旧 token 失效
    （相当于“单端登录”）。

    Args:
        db: 数据库会话。
        user_id: 用户 ID。

    Returns:
        UserToken: token ORM 对象（注意是对象，不是字符串）。
            路由层取 token 字符串时要用 token.token。

    说明：更新分支也显式 commit + refresh，
    不再依赖 get_db 在请求结束时“顺带”提交，事务边界更清晰。
    """
    token = str(uuid.uuid4())  # 随机 UUID，作为不可猜测的凭证
    expires_at = datetime.now() + timedelta(days=7)  # 7 天有效期
    query = select(UserToken).where(UserToken.user_id == user_id)
    result = await db.execute(query)
    user_token = result.scalar_one_or_none()
    if user_token:
        # 已有 token：覆盖即可（旧 token 立即失效）
        user_token.token = token
        user_token.expires_at = expires_at
        await db.commit()
        await db.refresh(user_token)
    else:
        # 没有 token：新建一条
        user_token = UserToken(user_id=user_id, token=token, expires_at=expires_at)
        db.add(user_token)
        await db.commit()
        await db.refresh(user_token)
    return user_token


async def authenticate_user(db: AsyncSession, username: str, password: str):
    """
    校验用户名 + 密码，成功返回用户，失败返回 None。

    Args:
        db: 数据库会话。
        username: 用户名。
        password: 明文密码。

    Returns:
        User | None: 认证成功返回用户 ORM 对象。

    说明：用户不存在和密码错误都返回 None，由路由统一提示“用户名或密码错误”，
    避免攻击者通过提示语枚举出哪些用户名已注册。
    """
    user = await get_user_by_username(db, username)
    if not user:
        return None
    if not verify_password(password, user.password):
        return None
    return user


async def get_user_by_token(db: AsyncSession, token: str):
    """
    根据 token 反查用户，并校验是否过期。

    Args:
        db: 数据库会话。
        token: 请求头中携带的 token 字符串。

    Returns:
        User | None: token 有效返回用户，否则 None。

    注意：这里用 datetime.now() 与数据库中的 naive datetime 比较，
    项目已统一使用服务器本地时间写入（models/favorite.py 也已从 utcnow 改为 now）。
    旧数据如果按 UTC 写入，可能相差 8 小时，必要时做一次数据迁移。
    """
    # 用 JOIN 一条 SQL 同时完成“查 token + 校验过期 + 取用户”，
    # 比先查 token 再查 user 少一次数据库往返。
    stmt = (
        select(User)
        .join(UserToken, UserToken.user_id == User.id)
        .where(UserToken.token == token, UserToken.expires_at > datetime.now())
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def update_user(db: AsyncSession, username: str, user_data: UserUpdateRequest):
    """
    更新用户资料（只更新请求里显式传了的字段）。

    Args:
        db: 数据库会话。
        username: 当前登录用户名。
        user_data: 更新请求体，未传的字段为 None。

    Returns:
        User: 更新后的用户 ORM 对象。

    Raises:
        HTTPException: 目标用户不存在时返回 404。

    注意：
    - 先确认用户存在，再执行更新；
    - exclude_unset=True 只更新“请求里出现过”的字段；
    - exclude_none=True 会忽略显式传 null 的字段，
      所以目前无法通过该接口把昵称/简介清空（只能改成空字符串）。
    """
    user = await get_user_by_username(db, username)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    values = user_data.model_dump(exclude_unset=True, exclude_none=True)
    if values:
        # 直接修改 ORM 对象的属性，commit 时 SQLAlchemy 会自动生成 UPDATE
        for field, value in values.items():
            setattr(user, field, value)
        await db.commit()
        await db.refresh(user)
    return user


async def update_password(db: AsyncSession, user_id: int, new_password: str) -> bool:
    """
    修改指定用户的密码（只写入新的 bcrypt 哈希）。

    Args:
        db: 数据库会话。
        user_id: 用户 ID。
        new_password: 新密码明文（调用方应已校验旧密码）。

    Returns:
        bool: 更新到了用户行返回 True。

    说明：这里不校验旧密码，旧密码校验放在路由层（需要用到当前登录用户对象）；
    修改密码后不会让已有 token 失效，如需“改密后强制重新登录”，
    可以同时删除 user_token 表中该用户的记录。
    """
    hashed_password = get_hash_password(new_password)
    stmt = update(User).where(User.id == user_id).values(password=hashed_password)
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount > 0
