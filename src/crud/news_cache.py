"""
新闻相关的数据库操作（带 Redis 缓存的版本）。

设计：
- 真正的 SQL 查询统一放在 crud/news.py，本文件只负责“缓存优先 + 回填缓存”，
  避免两套 SQL 逻辑随需求变化而漂移；
- 读：先查 Redis，命中直接返回；未命中调用 crud/news.py 查库并回填；
- 缓存不可用时自动退化为直接查库（见 config/cache_conf.py 的异常处理）。

当前接入情况（routers/news.py）：
- 分类 / 新闻列表 / 相关新闻：走本文件的缓存逻辑；
- 新闻详情 / 浏览量自增：仍直接调用 crud/news.py，
  因为详情接口每次都会把 views +1，缓存详情会返回旧浏览量。
"""

from fastapi.encoders import jsonable_encoder
from sqlalchemy.ext.asyncio import AsyncSession

from cache.news_cache import (
    get_cached_categories,
    set_cache_categories,
    get_cache_news_list,
    set_cache_news_list,
    get_cached_news_detail,
    cache_news_detail,
    get_cached_related_news,
    cache_related_news,
    NEWS_DETAIL_PREFIX,
)
from config.cache_conf import delete_cache
from crud import news as news_db
from models.news import News
from schemas.base import NewsItemBase
from schemas.news import NewsDetailResponse


async def get_categories(db: AsyncSession, skip: int = 0, limit: int = 100):
    """
    获取新闻分类列表（优先走缓存）。

    Args:
        db: 数据库会话。
        skip: 跳过的记录数。
        limit: 最多返回条数。

    Returns:
        list[dict]: 分类字典列表（缓存与首次查库都会统一转成 dict）。
    """
    # 1. 先尝试从缓存中获取数据
    cached_categories = await get_cached_categories()
    if cached_categories:
        return cached_categories

    # 2. 缓存未命中，复用无缓存版查库
    categories = await news_db.get_news_categories(db, skip, limit)

    # 3. 统一转成 dict 返回；只缓存非空结果，避免把空列表缓存住
    data = jsonable_encoder(categories)
    if data:
        await set_cache_categories(data)
    return data


async def get_news_list(db: AsyncSession, category_id: int, skip: int = 0, limit: int = 10):
    """
    获取指定分类的新闻列表（优先走缓存）。

    缓存 key 的组成是 (分类ID, skip, limit)，与 SQL 的偏移量/条数一一对应，
    不需要再把 skip 反推成页码。

    Args:
        db: 数据库会话。
        category_id: 分类 ID。
        skip: 偏移量。
        limit: 每页条数。

    Returns:
        list[News]: 用缓存字典重建的 News 对象，或数据库查出的 ORM 列表。
    """
    # 1. 先尝试从缓存获取新闻列表
    cached_list = await get_cache_news_list(category_id, skip, limit)
    if cached_list:
        # 用缓存字典重新构造 News 对象，让上层拿到的类型保持一致
        return [News(**item) for item in cached_list]

    # 2. 缓存未命中，复用无缓存版查询（已含稳定排序）
    news_list = await news_db.get_news_list(db, category_id, skip, limit)

    # 3. 写入缓存：ORM -> NewsItemBase -> dict
    # 注意：NewsItemBase 不含 content，所以列表缓存里没有正文（列表接口本来也不需要）
    if news_list:
        news_data = [
            NewsItemBase.model_validate(item).model_dump(mode="json", by_alias=False)
            for item in news_list
        ]
        await set_cache_news_list(category_id, skip, limit, news_data)

    return news_list


async def get_news_count(db: AsyncSession, category_id: int):
    """
    统计指定分类的新闻总数（不缓存，直接查库）。

    Args:
        db: 数据库会话。
        category_id: 分类 ID。

    Returns:
        int: 总数。
    """
    return await news_db.get_news_count(db, category_id)


async def get_news_detail(db: AsyncSession, news_id: int):
    """
    获取新闻详情（可选缓存实现，当前路由未使用）。

    Args:
        db: 数据库会话。
        news_id: 新闻 ID。

    Returns:
        News | None: 用缓存字典重建的 News 对象，或数据库中的 ORM 对象。

    说明：详情接口每次访问都会改 views，因此路由层选择了直接查库；
    如果将来需要给“只读场景”复用详情缓存，可以直接调用本函数。
    """
    # 1. 先尝试从缓存获取
    cached_news = await get_cached_news_detail(news_id)
    if cached_news:
        # 缓存里不含 related_news（写入时已 exclude），可以直接构造 News
        return News(**cached_news)

    # 2. 缓存未命中，查数据库
    news = await news_db.get_news_detail(db, news_id)

    # 3. 查到数据则写缓存（不使用别名，保持数据库字段名，方便直接 News(**data) 还原）
    if news:
        news_dict = NewsDetailResponse.model_validate(news).model_dump(
            by_alias=False,
            mode="json",
            exclude={"related_news"},  # News 模型没有 related_news，必须排除
        )
        await cache_news_detail(news_id, news_dict)

    return news


async def increase_news_views(db: AsyncSession, news_id: int):
    """
    浏览量 +1，并让详情缓存失效。

    Args:
        db: 数据库会话。
        news_id: 新闻 ID。

    Returns:
        bool: 是否更新到了行。

    说明：路由层当前直接调用 crud/news.py 的同名函数；
    如果以后详情也走缓存，应改用本函数，保证数据库自增与缓存失效成对出现。
    """
    updated = await news_db.increase_news_view_count(db, news_id)
    # 缓存失效：删除详情缓存，下次请求会重新查库并写入最新浏览量
    await delete_cache(f"{NEWS_DETAIL_PREFIX}{news_id}")
    return updated


async def get_related_news(db: AsyncSession, news_id: int, category_id: int, limit: int = 5):
    """
    获取相关新闻（优先走缓存）。

    Args:
        db: 数据库会话。
        news_id: 当前新闻 ID。
        category_id: 当前新闻分类 ID。
        limit: 最多返回条数（缓存 key 中包含 limit，不同条数不会互相污染）。

    Returns:
        list[dict]: 已转成前端友好格式的字典列表（id/title/image/views）。
    """
    # 1. 先查缓存（key = news:related:{news_id}:{category_id}:{limit}）
    cached_related = await get_cached_related_news(news_id, category_id, limit)
    if cached_related:
        return cached_related

    # 2. 缓存未命中，复用无缓存版查询（同分类、排除自己、按浏览量/发布时间倒序）
    related_news = await news_db.get_related_news(db, news_id, category_id, limit)

    # 3. 有数据才写缓存，空结果不缓存，避免无意义地占内存
    if related_news:
        await cache_related_news(news_id, category_id, limit, related_news)

    return related_news
