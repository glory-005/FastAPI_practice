"""
新闻接口路由。

对外接口（前缀 /api/news）：
- GET /api/news/categories  分类列表
- GET /api/news/list        分类下的新闻列表（分页）
- GET /api/news/detail      新闻详情（含相关新闻，并给浏览量 +1）

路由层职责：参数校验 -> 调用 crud -> 组装统一响应结构。
其中分类、列表、相关新闻使用 Redis 缓存（crud/news_cache.py）。
"""

from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import get_db
from crud import news, news_cache
from schemas.base import NewsItemBase

# 创建 APIRouter 实例：
# prefix 让本文件所有路径自动带上 /api/news；tags 用于 Swagger 文档分组
router = APIRouter(prefix="/api/news", tags=["news"])

# 接口实现流程
# 1. 模块化路由（APIRouter + include_router）
# 2. 定义模型类（models/）
# 3. 在 crud 文件中实现操作数据库的方法
# 4. 在路由文件中调用 crud 方法，拼装响应


@router.get("/categories")
async def get_news_categories(skip: int = 0, limit: int = 100, db: AsyncSession = Depends(get_db)):
    """
    获取新闻分类列表。

    Args:
        skip: 跳过的记录数（默认 0）。
        limit: 返回的记录数上限（默认 100）。
        db: 数据库会话。

    Returns:
        dict: {code, message, data}，data 为分类字典列表（缓存命中时直接来自 Redis）。

    注意：分类数据变化很少，走 news_cache（Redis）缓存；
    缓存不可用时会自动退化为直接查库（见 config/cache_conf.py）。
    """
    categories = await news_cache.get_categories(db, skip, limit)
    return {
        "code": 200,
        "message": "获取新闻分类成功",
        "data": categories,
    }


@router.get("/list")
async def get_news_list(
    # Query(..., alias="categoryId")：必填查询参数，前端用 categoryId 传值
    category_id: int = Query(..., alias="categoryId"),
    page: int = Query(1, ge=1),
    # le=100 限制每页最大条数，防止前端一次拉取过多数据
    page_size: int = Query(10, alias="pageSize", le=100),
    db: AsyncSession = Depends(get_db),
):
    """
    获取指定分类下的新闻列表（分页）。

    Args:
        category_id: 分类 ID（查询参数名为 categoryId）。
        page: 页码，从 1 开始。
        page_size: 每页条数，最大 100。
        db: 数据库会话。

    Returns:
        dict: data 中包含 list/total/hasMore 三个字段。

    说明：list 里的新闻会先经过 NewsItemBase 校验/序列化，
    输出前端需要的 camelCase 字段（categoryId、publishTime），
    并且不返回正文 content，减小列表响应体。
    """
    offset = (page - 1) * page_size
    # 列表读多写少：优先走 Redis 缓存，未命中再查库并回填缓存
    news_list = await news_cache.get_news_list(db, category_id, offset, page_size)
    total = await news_cache.get_news_count(db, category_id)
    # 已取到的条数 + 偏移量 < 总数，说明后面还有数据
    has_more = (offset + len(news_list)) < total
    # 统一转成前端字段：NewsItemBase 已配置 alias + from_attributes
    news_data = [
        NewsItemBase.model_validate(item).model_dump(mode="json", by_alias=True)
        for item in news_list
    ]
    return {
        "code": 200,
        "message": "获取新闻列表成功",
        "data": {
            "list": news_data,
            "total": total,
            "hasMore": has_more,
        },
    }


@router.get("/detail")
async def get_news_detail(
    news_id: int = Query(..., alias="id"),
    db: AsyncSession = Depends(get_db),
):
    """
    获取新闻详情，并把浏览量 +1，同时附带 5 条相关新闻。

    Args:
        news_id: 新闻 ID。查询参数名使用 id（与 API 文档、前端一致），
                 在函数内部再映射为 news_id，便于调用 crud。
        db: 数据库会话。

    Returns:
        dict: data 为详情字段 + relatedNews。

    Raises:
        HTTPException: 新闻不存在时 404。

    缓存策略：
    - 详情保持直接查库（news.get_news_detail），不做缓存：
      详情接口每次都会把 views +1，缓存会导致返回旧浏览量；
    - 相关新闻走 Redis 缓存（news_cache.get_related_news）。
    """
    news_detail = await news.get_news_detail(db, news_id)
    if not news_detail:
        raise HTTPException(status_code=404, detail="News not found")

    # 先查存在性再自增，避免对不存在的新闻做无意义 UPDATE
    view_res = await news.increase_news_view_count(db, news_id)
    if not view_res:
        raise HTTPException(status_code=404, detail="News not found")

    # 相关新闻同样读多写少，走缓存（key 中包含 news_id/category_id/limit）
    related_news = await news_cache.get_related_news(db, news_detail.id, news_detail.category_id, 5)

    return {
        "code": 200,
        "message": "获取新闻详情成功",
        "data": {
            "id": news_detail.id,
            "title": news_detail.title,
            "content": news_detail.content,
            "image": news_detail.image,
            "author": news_detail.author,
            "publishTime": news_detail.publish_time,
            "categoryId": news_detail.category_id,
            # 数据库里的 views 在自增前读取，响应里 +1 保证前端看到“本次访问已计入”
            "views": news_detail.views + 1,
            "relatedNews": related_news,
        },
    }
