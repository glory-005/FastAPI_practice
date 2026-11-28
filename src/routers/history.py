"""
浏览历史接口路由。

对外接口（前缀 /api/history，全部需要登录）：
- POST   /api/history/add           添加/刷新浏览记录（JSON body: {"newsId": 1}）
- GET    /api/history/list          分页历史列表
- DELETE /api/history/delete/{id}   按历史记录 ID 删除单条历史
- DELETE /api/history/clear         清空历史

历史记录与收藏不同：重复浏览不会新增记录，只更新浏览时间。
"""

from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from starlette import status

from config.db_conf import get_db
from crud import history
from models.users import User
from schemas.history import (
    HistoryAddRequest,
    HistoryAddResponse,
    HistoryNewsItemResponse,
    HistoryListResponse,
)
from utils.auth import get_current_user
from utils.response import success_response

router = APIRouter(prefix="/api/history", tags=["history"])


@router.post("/add")
async def add_history(
    data: HistoryAddRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    添加浏览历史（同一新闻重复浏览只更新时间）。

    Args:
        data: 请求体 {newsId}。
        user: 当前登录用户。
        db: 数据库会话。

    Returns:
        JSONResponse: data 为 HistoryAddResponse（id/userId/newsId/viewTime）。
    """
    result = await history.add_history(db, user.id, data.news_id)
    response_data = HistoryAddResponse(
        id=result.id,
        user_id=result.user_id,
        news_id=result.news_id,
        view_time=result.view_time,
    )
    return success_response(message="添加成功", data=response_data)


@router.get("/list")
async def get_history_list(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100, alias="pageSize"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    分页获取当前用户的浏览历史（按浏览时间倒序）。

    Args:
        page: 页码，必须 >= 1。
        page_size: 每页条数，1~100。
        user: 当前登录用户。
        db: 数据库会话。

    Returns:
        JSONResponse: data 为 {list, total, hasMore}。

    说明：crud 返回 (News, view_time, history_id) 三元组，
    这里显式挑字段后交给 HistoryNewsItemResponse 校验，
    最终输出 camelCase 的 historyId/viewTime 字段。
    """
    rows, total = await history.get_history_list(db, user.id, page, page_size)

    # 当前页之后是否还有数据
    has_more = total > page * page_size

    history_list = [
        {
            "id": news.id,
            "title": news.title,
            "description": news.description,
            "image": news.image,
            "author": news.author,
            "category_id": news.category_id,
            "views": news.views,
            "publish_time": news.publish_time,
            "history_id": history_id,
            "view_time": view_time,
        }
        for news, view_time, history_id in rows
    ]

    data = HistoryListResponse(list=history_list, total=total, hasMore=has_more)
    return success_response(message="获取历史记录成功", data=data)


@router.delete("/delete/{history_id}")
async def delete_history(
    history_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    按历史记录 ID 删除单条浏览历史。

    Args:
        history_id: 历史记录主键 history.id（不是新闻 ID）。
        user: 当前登录用户。
        db: 数据库会话。

    Returns:
        JSONResponse: 成功时 data 为 null。

    Raises:
        HTTPException: 没有删除到记录时 404。

    说明：删除条件为 (history.id, user_id)，
    既保证只删自己的记录，也避免误把新闻 ID 当历史 ID 使用。
    """
    result = await history.delete_history_by_id(db, user.id, history_id)
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="历史记录不存在")
    return success_response(message="删除成功")


@router.delete("/clear")
async def clear_history(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    清空当前用户的全部浏览历史。

    Args:
        user: 当前登录用户。
        db: 数据库会话。

    Returns:
        JSONResponse: message 中带实际删除的条数。
    """
    count = await history.clear_history(db, user.id)
    return success_response(message=f"清空{count}条历史记录")
