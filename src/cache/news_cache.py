"""
新闻业务的 Redis 缓存 Key 管理与读写封装。

Key 设计：
    news:categories                            分类列表（全量）
    news_list:{分类ID}:{skip}:{limit}           分类新闻列表（直接使用 SQL 的偏移量/条数）
    news:detail:{新闻ID}                        新闻详情
    news:related:{新闻ID}:{分类ID}:{limit}       相关新闻列表

过期时间策略（数据越稳定，缓存可以越久）：
    分类/配置 7200s > 列表 1800s > 详情 300s > 验证码 120s
并给不同业务设置不同 TTL，避免所有 key 同一时刻集中失效（缓存雪崩）。

本模块只负责“按业务拼 key + 调用通用读写”，
真正的 Redis 连接与 JSON 序列化在 config/cache_conf.py。
"""

from typing import List, Dict, Any, Optional

from config.cache_conf import get_json_cache, set_cache

# 所有 key 统一前缀，方便在 Redis 中按前缀排查、批量清理
CATEGORIES_KEY = "news:categories"
NEWS_LIST_PREFIX = "news_list:"
NEWS_DETAIL_PREFIX = "news:detail:"
RELATED_NEWS_PREFIX = "news:related:"


# 获取新闻分类缓存
async def get_cached_categories():
    """
    读取分类列表缓存。

    Returns:
        list[dict] | None: 命中返回分类字典列表，未命中/异常返回 None。
    """
    return await get_json_cache(CATEGORIES_KEY)


# 写入新闻分类缓存: 缓存的数据, 过期时间
# 分类、配置 7200；列表：1800；详情：300；验证码：120 -- 数据越稳定，缓存越持久
# 避免所有 key 同时过期 引起缓存雪崩
async def set_cache_categories(data: List[Dict[str, Any]], expire: int = 7200):
    """
    写入分类列表缓存。

    Args:
        data: 分类列表（dict 列表）。
        expire: 过期秒数，默认 2 小时。

    Returns:
        bool: 写入成功与否。
    """
    return await set_cache(CATEGORIES_KEY, data, expire)


# 写入缓存-新闻列表
# key = news_list:{分类id}:{skip}:{limit} + 列表数据 + 过期时间
async def set_cache_news_list(
    category_id: Optional[int],
    skip: int,
    limit: int,
    news_list: List[Dict[str, Any]],
    expire: int = 1800,
):
    """
    写入新闻列表缓存。

    Args:
        category_id: 分类 ID；None 表示全部分类（key 中写成 "all"）。
        skip: SQL 偏移量（第几条开始）。
        limit: 每页条数。
        news_list: 新闻列表数据（dict 列表）。
        expire: 过期秒数，默认 30 分钟。

    Returns:
        bool: 写入成功与否。

    说明：key 直接用 skip/limit，而不是“页码 + 每页数量”，
    这样无论路由怎么计算分页，都不会出现“页码反推错误导致读到别的页”的问题。
    """
    category_part = category_id if category_id is not None else "all"
    key = f"{NEWS_LIST_PREFIX}{category_part}:{skip}:{limit}"
    return await set_cache(key, news_list, expire)


# 读取缓存-新闻列表
async def get_cache_news_list(category_id: Optional[int], skip: int, limit: int):
    """
    读取新闻列表缓存。

    Args:
        category_id: 分类 ID；None 表示全部分类。
        skip: SQL 偏移量。
        limit: 每页条数。

    Returns:
        list[dict] | None: 命中返回列表，未命中返回 None。
    """
    category_part = category_id if category_id is not None else "all"
    key = f"{NEWS_LIST_PREFIX}{category_part}:{skip}:{limit}"
    return await get_json_cache(key)


async def get_cached_news_detail(news_id: int) -> Optional[Dict[str, Any]]:
    """
    获取缓存的新闻详情。

    Args:
        news_id: 新闻 ID。

    Returns:
        Optional[Dict[str, Any]]: 新闻数据字典，不存在则返回 None。
    """
    key = f"{NEWS_DETAIL_PREFIX}{news_id}"
    return await get_json_cache(key)


async def cache_news_detail(news_id: int, news_data: Dict[str, Any], expire: int = 300) -> bool:
    """
    缓存新闻详情。

    Args:
        news_id: 新闻 ID。
        news_data: 新闻数据字典（不含 related_news）。
        expire: 过期时间（秒），默认 5 分钟。

    Returns:
        bool: 缓存成功返回 True。
    """
    key = f"{NEWS_DETAIL_PREFIX}{news_id}"
    return await set_cache(key, news_data, expire)


async def cache_related_news(
    news_id: int,
    category_id: int,
    limit: int,
    related_list: List[Dict[str, Any]],
    expire: int = 1800,
) -> bool:
    """
    缓存相关新闻列表。

    Args:
        news_id: 当前新闻 ID。
        category_id: 新闻分类 ID。
        limit: 请求的相关新闻条数（必须放进 key，否则 5 条和 10 条的缓存会互相污染）。
        related_list: 相关新闻列表数据。
        expire: 过期时间（秒）。

    Returns:
        bool: 缓存成功返回 True。
    """
    key = f"{RELATED_NEWS_PREFIX}{news_id}:{category_id}:{limit}"
    return await set_cache(key, related_list, expire)


async def get_cached_related_news(
    news_id: int,
    category_id: int,
    limit: int,
) -> Optional[List[Dict[str, Any]]]:
    """
    获取缓存的相关新闻列表。

    Args:
        news_id: 当前新闻 ID。
        category_id: 新闻分类 ID。
        limit: 请求条数。

    Returns:
        Optional[List[Dict[str, Any]]]: 相关新闻列表数据，不存在则返回 None。
    """
    key = f"{RELATED_NEWS_PREFIX}{news_id}:{category_id}:{limit}"
    return await get_json_cache(key)
