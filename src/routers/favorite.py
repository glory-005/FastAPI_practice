"""
收藏接口路由。

对外接口（前缀 /api/favorite，全部需要登录）：
- GET    /api/favorite/check   检查是否已收藏
- POST   /api/favorite/add     添加收藏（JSON body: {"newsId": 1}）
- DELETE /api/favorite/remove  取消收藏
- GET    /api/favorite/list    分页收藏列表
- DELETE /api/favorite/clear   清空收藏

登录校验通过 `user: User = Depends(get_current_user)` 完成，
路由里拿到的 user.id 就是当前用户，避免前端伪造 user_id。
"""

from fastapi import APIRouter
from fastapi import Depends, Query, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import get_db
from models.users import User
from utils.auth import get_current_user
from utils.response import success_response
from crud.favorite import (
    is_news_favorite,
    add_news_favorite,
    delete_news_favorite,
    get_favorite_list,
    clear_news_favorite,
)
from schemas.favorite import (
    FavoriteCheckResponse,
    FavoriteAddRequest,
    FavoriteAddResponse,
    FavoriteListResponse,
)

router = APIRouter(prefix="/api/favorite", tags=["favorite"])


@router.get("/check")
async def check_favorite(
    news_id: int = Query(..., alias="newsId"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    检查当前用户是否已收藏某篇新闻。

    Args:
        news_id: 新闻 ID（查询参数 newsId）。
        user: 当前登录用户。
        db: 数据库会话。

    Returns:
        JSONResponse: data 为 {isFavorite: bool}。
    """
    is_favorite = await is_news_favorite(news_id, user.id, db)
    return success_response(message="检查收藏成功", data=FavoriteCheckResponse(isFavorite=is_favorite))


@router.post("/add")
async def add_favorite(
    data: FavoriteAddRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    添加收藏（重复收藏时幂等返回原记录）。

    Args:
        data: 请求体 {"newsId": 1}，与前端 favorite.js、API 文档一致。
        user: 当前登录用户。
        db: 数据库会话。

    Returns:
        JSONResponse: data 为 FavoriteAddResponse（id/userId/newsId/createTime）。
    """
    favorite = await add_news_favorite(data.news_id, user.id, db)
    response_data = FavoriteAddResponse(
        id=favorite.id,
        user_id=favorite.user_id,
        news_id=favorite.news_id,
        create_time=favorite.created_at,
    )
    return success_response(message="添加收藏成功", data=response_data)


@router.delete("/remove")
async def remove_favorite(
    news_id: int = Query(..., alias="newsId"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    取消收藏。

    Args:
        news_id: 新闻 ID（查询参数 newsId）。
        user: 当前登录用户。
        db: 数据库会话。

    Returns:
        JSONResponse: 成功时 data 为 null。

    Raises:
        HTTPException: 本来就没有该收藏记录时 404。
    """
    result = await delete_news_favorite(news_id, user.id, db)
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="收藏记录不存在")
    return success_response(message="取消收藏成功")


@router.get("/list")
async def get_favorite_news(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100, alias="pageSize"),
):
    """
    分页获取当前用户的收藏列表。

    Args:
        user: 当前登录用户。
        db: 数据库会话。
        page: 页码，必须 >= 1。
        page_size: 每页条数，1~100。

    Returns:
        JSONResponse: data 为 {list, total, hasMore}。

    说明：crud 返回的每一行是 (News, favorite_time, favorite_id)，
    这里显式挑出需要的字段，既避免把 SQLAlchemy 的 _sa_instance_state
    带进序列化，也保证返回字段与 FavoriteNewsItemResponse 一一对应。
    """
    rows, total = await get_favorite_list(user.id, db, page, page_size)
    favorite_list = [
        {
            "id": news.id,
            "title": news.title,
            "description": news.description,
            "image": news.image,
            "author": news.author,
            "category_id": news.category_id,
            "views": news.views,
            "publish_time": news.publish_time,
            "favorite_id": favorite_id,
            "favorite_time": favorite_time,
        }
        for news, favorite_time, favorite_id in rows
    ]
    # total > 当前页已翻到的条数，说明还有下一页
    has_more = total > page * page_size
    data = FavoriteListResponse(list=favorite_list, total=total, hasMore=has_more)
    return success_response(message="获取收藏列表成功", data=data)


@router.delete("/clear")
async def clear_favorite(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    清空当前用户的全部收藏。

    Args:
        user: 当前登录用户。
        db: 数据库会话。

    Returns:
        JSONResponse: message 中带实际删除的条数。
    """
    count = await clear_news_favorite(user.id, db)
    return success_response(message=f"清空{count}条收藏")
