"""
Redis 缓存基础配置与通用读写方法。

本模块只负责“最底层的 key-value 读写 + JSON 序列化/反序列化”，
具体的业务 key 命名、过期时间策略放在 cache/news_cache.py 中。

设计原则（缓存降级）：
Redis 只是加速层，不是数据源。因此这里的读写方法都捕获异常并返回 None/False，
这样即使 Redis 宕机，接口也能继续查数据库，只是变慢，而不会直接 500。
"""

import os
import json
from typing import Any

import redis.asyncio as redis

# 连接参数优先从环境变量读取，默认值只用于本地开发
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_DB = int(os.getenv("REDIS_DB", "0"))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD") or None

# 全局 Redis 异步客户端（内部自带连接池，可复用）
redis_client = redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    db=REDIS_DB,
    password=REDIS_PASSWORD,
    # decode_responses=True 让 Redis 返回 str 而不是 bytes，省去手动 decode()
    decode_responses=True,
    # 缓存是加速层：设置较短超时，Redis 异常时尽快退化为直接查库，
    # 避免接口因为等待缓存连接而变慢/卡住。
    socket_connect_timeout=2,
    socket_timeout=2,
)


async def get_cache(key: str):
    """
    读取字符串缓存。

    Args:
        key: 缓存键。

    Returns:
        str | None: 命中返回字符串，未命中或 Redis 异常返回 None。
    """
    try:
        return await redis_client.get(key)
    except Exception as e:
        # 缓存故障不影响主流程：打印后按“未命中”处理
        print(e)
        return None


async def get_json_cache(key: str):
    """
    读取 JSON 缓存并反序列化为 Python 对象。

    Args:
        key: 缓存键。

    Returns:
        dict | list | None: 命中并解析成功返回对象；未命中、解析失败或 Redis 异常返回 None。
    """
    try:
        data = await redis_client.get(key)
        if data:
            # 只用 json.loads，不对数据做校验；如果缓存内容被污染，会抛异常并被下面捕获
            return json.loads(data)
        return None
    except Exception as e:
        print(e)
        return None


async def set_cache(key: str, value: Any, expire: int = 3600) -> bool:
    """
    写入缓存，并设置过期时间（秒）。

    Args:
        key: 缓存键。
        value: 可以是 str，也可以是 dict/list（会自动 JSON 序列化）。
        expire: 过期时间（秒），默认 1 小时。

    Returns:
        bool: 写入成功返回 True，Redis 异常返回 False。

    说明：这里用 setex 实现“写入 + 过期”的原子操作，
    避免先 set 再 expire 之间进程崩溃导致 key 永不过期（缓存雪崩的隐患之一）。
    """
    try:
        # dict/list 先序列化成 JSON 字符串；ensure_ascii=False 保留中文，便于调试时直接看 Redis 内容
        if isinstance(value, (dict, list)):
            value = json.dumps(value, ensure_ascii=False)
        await redis_client.setex(key, expire, value)
        return True
    except Exception as e:
        print(e)
        return False


async def delete_cache(key: str) -> bool:
    """
    删除一个缓存键（数据更新后主动失效缓存时使用）。

    Args:
        key: 缓存键。

    Returns:
        bool: 删除了至少一个 key 返回 True，未命中或 Redis 异常返回 False。
    """
    try:
        return await redis_client.delete(key) > 0
    except Exception as e:
        print(e)
        return False
