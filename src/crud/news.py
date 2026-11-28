"""
新闻相关的数据库操作（CRUD）。

分层约定：
- 本文件只关心“怎么写 SQL、返回什么数据”，不处理 HTTP 状态码；
- 参数第一个通常是 AsyncSession（数据库会话），由路由通过 Depends(get_db) 注入；
- 路由层（routers/news.py）负责参数校验、组装响应、抛出 HTTPException。

注意：crud/news_cache.py 会复用本文件的查询函数做 Redis 缓存包装。
routers/news.py 中：
- 分类 / 新闻列表 / 相关新闻走缓存版；
- 新闻详情 / 浏览量自增仍走本文件（详情每次都会改 views，不适合缓存）。
"""

from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from models.news import Category, News


async def get_news_categories(db: AsyncSession, skip: int = 0, limit: int = 100):
    """
    查询新闻分类列表，按默认顺序（数据库返回顺序）分页。

    Args:
        db: 数据库会话。
        skip: 跳过多少条（用于分页）。
        limit: 最多返回多少条。

    Returns:
        list[Category]: ORM 对象列表。
    """
    stmt = select(Category).offset(skip).limit(limit)
    result = await db.execute(stmt)
    # scalars() 取出每一行的第一列（这里是 Category 实体），all() 返回列表
    return result.scalars().all()


async def get_news_list(db: AsyncSession, category_id: int, skip: int = 0, limit: int = 10):
    """
    查询指定分类下的新闻列表（分页）。

    Args:
        db: 数据库会话。
        category_id: 分类 ID。
        skip: 偏移量，由路由层用 (page - 1) * page_size 计算。
        limit: 每页条数。

    Returns:
        list[News]: 按发布时间倒序的新闻 ORM 列表。

    说明：分页查询必须带稳定排序，否则 MySQL 返回顺序不保证，
    可能出现“翻页时某条新闻重复/漏掉”的问题。
    使用 publish_time + id 双排序，保证同一时间发布的新闻顺序也是确定的。
    """
    # 查询指定分类的新闻列表（最新发布在前）
    stmt = (
        select(News)
        .where(News.category_id == category_id)
        .order_by(News.publish_time.desc(), News.id.desc())
        .offset(skip)
        .limit(limit)
    )
    result = await db.execute(stmt)
    return result.scalars().all()


async def get_news_count(db: AsyncSession, category_id: int):
    """
    统计指定分类下的新闻总数（用于分页信息的 total 字段）。

    Args:
        db: 数据库会话。
        category_id: 分类 ID。

    Returns:
        int: 总数。
    """
    stmt = select(func.count(News.id)).where(News.category_id == category_id)
    result = await db.execute(stmt)
    # scalar_one()：结果必须恰好一行一列，否则抛异常（聚合查询一定只有一行）
    return result.scalar_one()


async def get_news_detail(db: AsyncSession, news_id: int):
    """
    按主键查询新闻详情（含正文）。

    Args:
        db: 数据库会话。
        news_id: 新闻 ID。

    Returns:
        News | None: 找到返回 ORM 对象，不存在返回 None。
    """
    stmt = select(News).where(News.id == news_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def increase_news_view_count(db: AsyncSession, news_id: int):
    """
    把指定新闻的浏览次数 +1。

    使用 UPDATE ... SET views = views + 1 在数据库端自增，
    而不是先读出来再写回，避免并发下“读-改-写”造成计数丢失。

    Args:
        db: 数据库会话。
        news_id: 新闻 ID。

    Returns:
        bool: 更新到了行返回 True；新闻不存在返回 False。

    注意：这里主动 commit，而 get_db 依赖在请求结束时还会再 commit 一次。
    功能上没问题（空提交），但事务边界分散，建议后续统一由依赖层提交。
    """
    stmt = update(News).where(News.id == news_id).values(views=News.views + 1)
    result = await db.execute(stmt)
    await db.commit()
    # 检查更新是否成功：rowcount 是实际被更新的行数
    return result.rowcount > 0


async def get_related_news(db: AsyncSession, news_id: int, category_id: int, limit: int = 5):
    """
    查询“相关新闻”：同分类、排除当前新闻，按浏览量、发布时间倒序取前 limit 条。

    Args:
        db: 数据库会话。
        news_id: 当前新闻 ID（结果中要排除）。
        category_id: 当前新闻的分类 ID。
        limit: 最多返回条数。

    Returns:
        list[dict]: 只包含 id/title/image/views 的字典列表（与 RelatedNewsResponse 对齐）。

    说明：相关新闻是给详情页做“猜你喜欢”的，不需要正文和作者，
    因此这里只返回必要字段，避免响应体过大。
    """
    stmt = (
        select(News)
        .where(News.category_id == category_id, News.id != news_id)
        .order_by(News.views.desc(), News.publish_time.desc())
        .limit(limit)
    )
    result = await db.execute(stmt)
    related_news = result.scalars().all()

    return [
        {
            "id": news_detail.id,
            "title": news_detail.title,
            "image": news_detail.image,
            "views": news_detail.views,
        }
        for news_detail in related_news
    ]
