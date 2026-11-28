"""
浏览历史相关的数据库操作（CRUD）。

历史记录的特点：
- 同一用户对同一篇新闻只保留一条，重复浏览只更新浏览时间（“最近浏览”语义）；
- 列表接口要把新闻摘要和历史记录字段一起返回，因此需要 JOIN news 表。
"""

from datetime import datetime

from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession

from models.history import History
from models.news import News


async def add_history(db: AsyncSession, user_id: int, news_id: int):
    """
    添加/更新一条浏览历史。

    逻辑：先按 (user_id, news_id) 查；已存在则只刷新 view_time，
    不存在才插入新记录，从而保证“一篇新闻只留一条历史”。

    Args:
        db: 数据库会话。
        user_id: 用户 ID。
        news_id: 新闻 ID。

    Returns:
        History: 新增或更新后的 ORM 对象。

    说明：数据库 history 表上已有 (user_id, news_id) 唯一约束，
    并发请求即使同时通过“先查”检查，也只会有一条插入成功；
    另一个请求会收到 IntegrityError（由全局异常处理器转成 400）。
    """
    query = select(History).where(History.user_id == user_id, History.news_id == news_id)
    result = await db.execute(query)
    existing_history = result.scalar_one_or_none()
    if existing_history:
        # 已存在：只更新浏览时间，让它排到列表最前面
        existing_history.view_time = datetime.now()
        await db.commit()
        await db.refresh(existing_history)
        return existing_history
    else:
        # 不存在：新增一条
        history = History(user_id=user_id, news_id=news_id)
        db.add(history)
        await db.commit()
        await db.refresh(history)
        return history


async def get_history_list(db: AsyncSession, user_id: int, page: int = 1, page_size: int = 10):
    """
    分页查询某用户的浏览历史，按浏览时间倒序。

    Args:
        db: 数据库会话。
        user_id: 用户 ID。
        page: 页码，从 1 开始。
        page_size: 每页条数。

    Returns:
        tuple[list, int]: (行列表, 总条数)；
        行是 (News, view_time, history_id) 三元组，供路由层组装响应。
    """
    offset = (page - 1) * page_size
    count_query = select(func.count(History.id)).where(History.user_id == user_id)
    count_result = await db.execute(count_query)
    total = count_result.scalar_one()

    # 同时查 News 实体 + history 的两个字段（起别名避免与 News 的 id/created_at 重名）
    query = (
        select(News, History.view_time.label("view_time"), History.id.label("history_id"))
        .join(History, History.news_id == News.id)
        .where(History.user_id == user_id)
        .order_by(History.view_time.desc())
        .offset(offset)
        .limit(page_size)
    )

    result = await db.execute(query)
    rows = result.all()
    return rows, total


async def delete_history(db: AsyncSession, user_id: int, news_id: int):
    """
    删除某用户对某篇新闻的历史记录。

    Args:
        db: 数据库会话。
        user_id: 用户 ID。
        news_id: 新闻 ID（不是历史记录 ID）。
            注意：本函数是“按新闻删除”，删除条件为 user_id + news_id。
            如果调用方手里只有 history_id，请使用 delete_history_by_id()。

    Returns:
        bool: 删除到了记录返回 True，否则 False。
    """
    query = delete(History).where(History.user_id == user_id, History.news_id == news_id)
    result = await db.execute(query)
    await db.commit()

    return result.rowcount > 0


async def delete_history_by_id(db: AsyncSession, user_id: int, history_id: int):
    """
    按“历史记录 ID”删除一条浏览历史（路由 /delete/{history_id} 使用）。

    删除条件同时带上 user_id，防止用户 A 删掉用户 B 的记录（越权删除）。

    Args:
        db: 数据库会话。
        user_id: 当前登录用户 ID。
        history_id: 历史记录主键 history.id。

    Returns:
        bool: 删除到了记录返回 True，否则 False。
    """
    query = delete(History).where(History.id == history_id, History.user_id == user_id)
    result = await db.execute(query)
    await db.commit()
    return result.rowcount > 0


async def clear_history(db: AsyncSession, user_id: int):
    """
    清空某用户的全部浏览历史。

    Args:
        db: 数据库会话。
        user_id: 用户 ID。

    Returns:
        int: 删除的行数。
    """
    query = delete(History).where(History.user_id == user_id)
    result = await db.execute(query)
    await db.commit()

    return result.rowcount or 0
