"""
收藏相关的数据库操作（CRUD）。

收藏表的业务约束：
- (user_id, news_id) 唯一：同一用户对同一新闻只能收藏一次；
- 收藏列表需要“新闻摘要 + 收藏时间/收藏ID”，因此查询时把 favorite 和 news 做 JOIN。
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, func

from models.favorite import Favorite
from models.news import News


async def is_news_favorite(news_id: int, user_id: int, db: AsyncSession) -> bool:
    """
    判断某用户是否已收藏某新闻。

    Args:
        news_id: 新闻 ID。
        user_id: 用户 ID。
        db: 数据库会话。

    Returns:
        bool: 已收藏 True，否则 False。
    """
    stmt = select(Favorite).where(Favorite.user_id == user_id, Favorite.news_id == news_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none() is not None


async def add_news_favorite(news_id: int, user_id: int, db: AsyncSession):
    """
    新增一条收藏记录。

    Args:
        news_id: 新闻 ID。
        user_id: 用户 ID。
        db: 数据库会话。

    Returns:
        Favorite: 新建或已存在的收藏 ORM 对象。

    说明：先查一次，已收藏就直接返回旧记录，保证 /add 幂等，
    不会因为唯一约束报错；并发场景下仍由数据库唯一约束兜底。
    """
    existing = await db.execute(
        select(Favorite).where(Favorite.user_id == user_id, Favorite.news_id == news_id)
    )
    favorite = existing.scalar_one_or_none()
    if favorite is not None:
        return favorite

    favorite = Favorite(user_id=user_id, news_id=news_id)
    db.add(favorite)
    await db.commit()
    await db.refresh(favorite)
    return favorite


async def delete_news_favorite(news_id: int, user_id: int, db: AsyncSession):
    """
    取消收藏（按 user_id + news_id 删除）。

    Args:
        news_id: 新闻 ID。
        user_id: 用户 ID。
        db: 数据库会话。

    Returns:
        bool: 删除到了记录返回 True，本来就没收藏返回 False。
    """
    stmt = delete(Favorite).where(Favorite.user_id == user_id, Favorite.news_id == news_id)
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount > 0


async def get_favorite_list(
    user_id: int,
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10,
):
    """
    分页查询某用户的收藏列表。

    Args:
        user_id: 用户 ID。
        db: 数据库会话。
        page: 页码，从 1 开始。
        page_size: 每页条数。

    Returns:
        tuple[list, int]: (行列表, 总条数)；
        行是 (News, favorite_time, favorite_id) 三元组，由路由层组装成响应模型。
    """
    # 先查总数，供前端判断是否还有下一页
    stmt = select(func.count()).where(Favorite.user_id == user_id)
    result = await db.execute(stmt)
    total = result.scalar_one_or_none()

    offset = (page - 1) * page_size
    # 同时取 news 实体和 favorite 的两个字段：
    # 给 created_at 和 id 起别名，避免与 News.created_at / News.id 重名
    query = (
        select(News, Favorite.created_at.label("favorite_time"), Favorite.id.label("favorite_id"))
        .join(Favorite, Favorite.news_id == News.id)
        .where(Favorite.user_id == user_id)
        .order_by(Favorite.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    result = await db.execute(query)
    rows = result.all()
    return rows, total


async def clear_news_favorite(user_id: int, db: AsyncSession):
    """
    清空某用户的全部收藏。

    Args:
        user_id: 用户 ID。
        db: 数据库会话。

    Returns:
        int: 实际删除的行数。

    说明：直接返回 rowcount，路由层才能拼出“清空 N 条收藏”的正确提示。
    """
    stmt = delete(Favorite).where(Favorite.user_id == user_id)
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount
