# 新闻资讯学习项目（FastAPI + Vue 3）

一个用于学习全栈开发的前后端分离新闻应用：后端提供 REST API、数据库访问、Redis 缓存与 token 认证；前端使用 Vue 3 + Vant 实现移动端风格的新闻浏览、收藏、历史、个人中心与 AI 问答。

> 说明：本项目以学习为目的，代码中保留了较详细的中文注释，接口实现与常见坑点会在下文说明。

---

## 1. 功能清单

- 新闻分类、分类下新闻列表（分页）、新闻详情、相关新闻推荐
- 用户注册 / 登录 / 获取个人信息 / 修改资料 / 修改密码
- 收藏新闻：检查、添加、取消、分页列表、清空
- 浏览历史：添加、分页列表、按历史记录删除、清空
- 浏览量自增
- Redis 缓存：分类、新闻列表、相关新闻（Redis 不可用时自动退化为查库）
- 前端：首页分类切换、详情页、收藏页、历史页、个人中心、设置、AI 问答、多语言与主题切换

---

## 2. 技术栈

| 层次 | 技术 |
|---|---|
| 后端框架 | FastAPI 0.165、Starlette、Uvicorn |
| ORM / 数据库 | SQLAlchemy 2.x（异步）、aiomysql、MySQL 8 |
| 数据校验 | Pydantic 2 |
| 认证 | 数据库 token（UUID，存 `user_token` 表） |
| 缓存 | Redis 8（`redis.asyncio`） |
| 密码 | passlib + bcrypt |
| 前端 | Vue 3、Vite 7、Pinia、Vue Router、Vant 4、Axios |
| AI 问答 | Moonshot（Kimi）OpenAI 兼容接口，浏览器端 SSE 流式输出 |

Python 版本要求：`>=3.11`（见 `.python-version`）。

---

## 3. 目录结构

```text
fastapi_learning/
├── src/                          # 后端源码（启动时工作目录必须是 src）
│   ├── main.py                   # FastAPI 入口、CORS、异常处理器、路由注册、lifespan
│   ├── cache/
│   │   └── news_cache.py         # 新闻缓存 key 设计与读写封装
│   ├── config/
│   │   ├── db_conf.py            # 异步数据库引擎、会话工厂、get_db 依赖
│   │   └── cache_conf.py         # Redis 客户端与通用 get/set/delete
│   ├── crud/                     # 数据库操作层
│   │   ├── news.py               # 新闻查询（无缓存）
│   │   ├── news_cache.py         # 新闻查询（缓存优先，复用 news.py）
│   │   ├── users.py              # 用户、token、密码
│   │   ├── favorite.py           # 收藏
│   │   └── history.py            # 浏览历史
│   ├── models/                   # SQLAlchemy ORM 模型
│   │   ├── base.py               # 统一 Base + TimestampMixin
│   │   ├── news.py               # news_category、news
│   │   ├── users.py              # user、user_token
│   │   ├── favorite.py           # favorite
│   │   └── history.py            # history
│   ├── routers/                  # 路由层
│   │   ├── news.py
│   │   ├── users.py
│   │   ├── favorite.py
│   │   └── history.py
│   ├── schemas/                  # Pydantic 请求/响应模型
│   └── utils/                    # 认证、密码、统一响应、异常处理
├── frontend/                     # Vue 3 前端
│   ├── src/
│   │   ├── views/                # Home、NewsDetail、Favorite、History、My、Settings、AIChat ...
│   │   ├── components/           # NewsItem、TabBar 等
│   │   ├── store/                # Pinia：user、news、favorite、history、theme、language
│   │   ├── router/
│   │   ├── i18n/
│   │   └── config/api.js         # 后端地址与 AI 配置（读取 .env.local）
│   ├── .env.example              # 环境变量模板
│   └── vite.config.js
├── sql/
│   └── 20261128_add_history_unique.sql   # history 表唯一约束迁移
├── practice/                     # 学习用的 FastAPI/ORM 小示例，非主应用
├── API接口规范文档.md             # 详细接口文档
├── pyproject.toml                # 后端依赖（uv）
├── uv.lock
└── README.md
```

---

## 4. 快速开始

### 4.1 环境要求

- Python 3.11+
- Node.js 20.19+ 或 22.12+（Vite 7 的要求）
- MySQL 8（数据库名示例：`news_app`）
- Redis 8（服务端可选；不可用时接口会退化为直接查库，但 Python 的 `redis` 包仍需安装）

### 4.2 安装后端依赖

项目使用 [uv](https://docs.astral.sh/uv/) 管理依赖：

```powershell
uv sync
```

`uv sync` 会根据 `pyproject.toml` 和 `uv.lock` 创建 / 更新 `.venv`。如果本机已经装好依赖，可跳过这一步。

### 4.3 启动后端

代码中使用 `from routers import ...` 这类顶层包导入，因此**工作目录必须是 `src/`**：

```powershell
cd src
uv run uvicorn main:app --reload --port 8000
```

或直接使用虚拟环境：

```powershell
cd src
..\.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
```

启动后可访问：

- Swagger UI：<http://127.0.0.1:8000/docs>
- ReDoc：<http://127.0.0.1:8000/redoc>

### 4.4 启动前端

```powershell
cd frontend
npm install
npm run dev
```

默认地址：<http://localhost:5173>。前端通过 `VITE_API_BASE_URL` 访问后端，默认 `http://127.0.0.1:8000`。

### 4.5 数据库与 Redis

项目**没有在启动时自动建表**（也没有集成 Alembic）。首次运行前需要：

1. 创建数据库：

   ```sql
   CREATE DATABASE news_app DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```

2. 按 `src/models/` 中的模型创建表；或在一次性脚本中导入全部模型后执行（在 `src/` 目录下运行）：

   ```python
   import asyncio
   import models.news, models.users, models.favorite, models.history  # noqa: F401
   from models.base import Base
   from config.db_conf import engine

   async def create_all():
       async with engine.begin() as conn:
           await conn.run_sync(Base.metadata.create_all)

   asyncio.run(create_all())
   ```

3. 如果 `history` 表没有唯一约束，执行 [sql/20261128_add_history_unique.sql](sql/20261128_add_history_unique.sql)。

Redis 默认连接 `localhost:6379/0`，无需密码；可通过环境变量覆盖（见下一节）。

---

## 5. 配置说明

### 5.1 后端环境变量

后端直接读取进程环境变量（未集成 `.env` 文件），可在 PowerShell、IDE 运行配置或部署平台中设置：

| 变量 | 默认值 | 说明 |
|---|---|---|
| `DATABASE_URL` | `mysql+aiomysql://root:MySql123@localhost:3306/news_app?charset=utf8mb4` | 数据库连接串；生产环境务必覆盖 |
| `SQL_ECHO` | `1` | `1` 打印 SQL，生产建议 `0` |
| `REDIS_HOST` | `localhost` | Redis 主机 |
| `REDIS_PORT` | `6379` | Redis 端口 |
| `REDIS_DB` | `0` | Redis 库号 |
| `REDIS_PASSWORD` | 空 | Redis 密码（可选） |
| `DEBUG_MODE` | `1` | `1` 时异常响应包含 traceback，生产必须设为 `0` |

PowerShell 示例：

```powershell
$env:DATABASE_URL = "mysql+aiomysql://user:pass@127.0.0.1:3306/news_app?charset=utf8mb4"
$env:DEBUG_MODE = "0"
$env:SQL_ECHO = "0"
```

### 5.2 前端环境变量

复制 `frontend/.env.example` 为 `frontend/.env.local`（该文件已被 `.gitignore` 忽略）：

| 变量 | 说明 |
|---|---|
| `VITE_API_BASE_URL` | 后端地址，默认 `http://127.0.0.1:8000` |
| `VITE_AI_API_ENDPOINT` | AI 接口地址，默认 `https://api.moonshot.cn/v1/chat/completions` |
| `VITE_AI_API_KEY` | Moonshot API Key |
| `VITE_AI_MODEL` | 模型名，默认 `kimi-k3` |

修改 `.env.local` 后需要重启 `npm run dev` 才会生效。

> 安全提醒：`VITE_` 开头的变量会被打包进浏览器代码，**不能当作真正的服务端密钥**。生产环境应让前端请求自己的后端，由后端代理调用 AI 服务。

---

## 6. 数据库设计

| 表 | 说明 | 关键约束 |
|---|---|---|
| `news_category` | 新闻分类 | `name` 唯一 |
| `news` | 新闻正文 | `category_id` 外键 → `news_category.id`；`publish_time` 索引 |
| `user` | 用户 | `username`、`phone` 唯一；密码存 bcrypt 哈希 |
| `user_token` | 登录 token | `token` 唯一；`user_id` 外键 → `user.id` |
| `favorite` | 收藏 | `(user_id, news_id)` 唯一 |
| `history` | 浏览历史 | `(user_id, news_id)` 唯一（迁移后）；`view_time` 索引 |

时间字段统一使用服务器本地时间（`datetime.now`），不再混用 UTC。历史数据若按 UTC 写入，展示时可能有 8 小时偏差，需要时做一次数据迁移。

---

## 7. 接口说明

### 7.1 统一响应格式

```json
{
  "code": 200,
  "message": "success",
  "data": {}
}
```

- 成功：`code = 200`，`data` 为业务数据或 `null`
- 业务异常：`code = 4xx`，`message` 为提示信息
- 服务器异常：`code = 500`；`DEBUG_MODE=1` 时 `data` 中会包含异常类型与 traceback
- 参数校验失败（422）由 FastAPI 默认处理，返回 `{"detail": [...]}`，不套用上述 envelope

### 7.2 认证方式

除公开接口外，需要登录的接口在请求头携带 token：

```http
Authorization: Bearer <token>
```

也兼容不带 `Bearer ` 前缀的裸 token。

### 7.3 接口一览

| 方法 | 路径 | 认证 | 说明 |
|---|---|---|---|
| GET | `/` | 否 | 健康检查 |
| GET | `/api/news/categories` | 否 | 分类列表（`skip`、`limit`） |
| GET | `/api/news/list` | 否 | 分类新闻列表（`categoryId`、`page`、`pageSize`） |
| GET | `/api/news/detail?id=1` | 否 | 新闻详情 + 相关新闻，浏览量 +1 |
| POST | `/api/user/register` | 否 | 注册，返回 token + userInfo |
| POST | `/api/user/login` | 否 | 登录 |
| GET | `/api/user/info` | 是 | 当前用户信息 |
| PUT | `/api/user/update` | 是 | 更新昵称/头像/性别/简介/手机号 |
| PUT | `/api/user/password` | 是 | 修改密码（`oldPassword`、`newPassword`） |
| GET | `/api/favorite/check?newsId=1` | 是 | 是否已收藏 |
| POST | `/api/favorite/add` | 是 | 添加收藏，JSON body `{"newsId": 1}` |
| DELETE | `/api/favorite/remove?newsId=1` | 是 | 取消收藏 |
| GET | `/api/favorite/list` | 是 | 收藏分页列表（`page`、`pageSize`） |
| DELETE | `/api/favorite/clear` | 是 | 清空收藏 |
| POST | `/api/history/add` | 是 | 添加/刷新历史，JSON body `{"newsId": 1}` |
| GET | `/api/history/list` | 是 | 历史分页列表 |
| DELETE | `/api/history/delete/{history_id}` | 是 | 按历史记录 ID 删除 |
| DELETE | `/api/history/clear` | 是 | 清空历史 |

更完整的字段、示例与错误说明见 [API接口规范文档.md](API接口规范文档.md)。

### 7.4 分页约定

- `page` 从 1 开始
- `pageSize` 范围 1–100，默认 10
- 列表响应统一包含 `list`、`total`、`hasMore`

---

## 8. 缓存设计

缓存只用于读多写少的接口，目标是降低数据库压力，同时保证 Redis 故障时不影响主流程。

### 8.1 缓存 key 与 TTL

| Key | 内容 | TTL |
|---|---|---|
| `news:categories` | 分类列表 | 2 小时 |
| `news_list:{categoryId}:{skip}:{limit}` | 分类新闻列表 | 30 分钟 |
| `news:related:{newsId}:{categoryId}:{limit}` | 相关新闻 | 30 分钟 |
| `news:detail:{newsId}` | 新闻详情（可选实现，当前路由未启用） | 5 分钟 |

### 8.2 接入情况

- 分类、新闻列表、相关新闻：`routers/news.py` 调用 `crud/news_cache.py`，优先读 Redis，未命中再查库并回填。
- 新闻详情、浏览量自增：直接查库，避免每次访问都返回缓存的旧 `views`。
- `crud/news_cache.py` 复用 `crud/news.py` 的查询函数，避免两套 SQL 逻辑漂移。
- Redis 连接/读写超时为 2 秒；连接失败时缓存层返回 `None`/`False`，接口自动退化为查库。

### 8.3 注意事项

- 列表缓存中也包含 `views`，浏览量变化后最多可能滞后一个 TTL（30 分钟）。
- 分类数据变动后如需立即生效，可手动删除 `news:categories`。
- 若后续新增新闻发布/编辑接口，需要同步失效对应的列表与详情缓存。

---

## 9. AI 问答（Moonshot）

前端 [frontend/src/views/AIChat.vue](frontend/src/views/AIChat.vue) 直接请求 Moonshot 的 OpenAI 兼容接口，使用 SSE 流式输出。

### 9.1 请求配置

```js
POST https://api.moonshot.cn/v1/chat/completions
Headers:
  Content-Type: application/json
  Authorization: Bearer <MOONSHOT_API_KEY>
Body:
  { "model": "kimi-k3", "messages": [...], "stream": true }
```

### 9.2 已知坑：自定义请求头导致 CORS 预检失败

浏览器对 `Authorization`、`Content-Type: application/json` 以及自定义头都会触发 CORS 预检。Moonshot 的预检响应只允许：

```text
access-control-allow-headers: authorization,content-type
```

如果额外发送 `X-DashScope-SSE`（这是阿里云 DashScope 的头，Moonshot 不需要），预检将**不返回任何 CORS 头**，浏览器直接拦截，前端表现为：

```text
Failed to fetch
```

当前代码已移除该请求头，只保留 `Content-Type` 和 `Authorization`；同时把 `TypeError` 转换成更明确的网络/CORS 提示。

### 9.3 排查清单

| 现象 | 原因 | 处理 |
|---|---|---|
| `API Key未配置` | `.env.local` 缺少 `VITE_AI_API_KEY` | 填写后重启 `npm run dev` |
| `Failed to fetch` | 自定义头触发 CORS、网络不通、接口地址错误 | 只保留 `Content-Type`/`Authorization`；检查网络与 URL |
| 401 `Invalid Authentication` | Key 无效、被吊销或平台不匹配 | 到 Moonshot 控制台重新生成 Key |
| 404 `resource_not_found_error` | 模型名不存在或无权限 | 用 `/v1/models` 确认模型 ID |
| 回复为空/很慢 | `kimi-k3` 是推理模型，先输出 `reasoning_content`，最后才输出 `content` | 正常现象；界面会先显示打字动画，内容到达后再显示答案 |
| 429/额度错误 | 频率或余额限制 | 查看控制台账单与限流说明 |

### 9.4 安全建议

- 明文 Key 不要提交到仓库；本项目使用 `frontend/.env.local` 并在 `.gitignore` 中忽略。
- 曾在源码中出现过的 Key 建议立即吊销并重新生成。
- 生产环境建议增加后端代理接口（如 `POST /api/ai/chat`），由服务端持有 Key，前端不再直接访问第三方 API。

---

## 10. 常见问题排查

| 现象 | 可能原因 | 处理 |
|---|---|---|
| 启动报 `ModuleNotFoundError: routers` | 工作目录不是 `src/` | `cd src` 后再启动 |
| `Table 'news_app.news_category' doesn't exist` | 表未创建或表名不一致 | 按 `models/` 建表；分类表名是单数 `news_category` |
| 接口 401 `登录已失效` | token 缺失/过期/被新登录覆盖 | 重新登录，前端带上最新 token |
| 接口 422 | 缺少查询参数或 JSON 字段名不对 | 对照接口表：`categoryId`、`newsId`、`oldPassword` 等使用驼峰 |
| 前端所有用户接口 404 | 后端前缀与前端不一致 | 后端前缀应为 `/api/user`（单数） |
| 后端 CORS 报错 | `allow_origins` 与 `allow_credentials` 组合不合法 | 当前配置为 `allow_origins=["*"]`、`allow_credentials=False` |
| Redis 报连接错误 | Redis 未启动 | 可暂时不启动；接口会退化为查库，但日志会打印异常 |
| 脚本中 `Event loop is closed` | 异步引擎连接被跨事件循环复用 | 使用 `TestClient` 上下文管理器，或在退出时 `engine.dispose()` |
| 修改时间字段后数据不对 | 历史数据使用 UTC，新数据使用本地时间 | 必要时执行时区迁移 |

---

## 11. 主要修复记录

本项目在开发过程中修复了以下关键问题（便于回顾学习）：

1. **分类接口递归**：路由函数与 CRUD 函数同名，导致调用自身；改为 `news.get_news_categories(db, skip, limit)`。
2. **分类表名错误**：模型原为 `news_categories`，数据库实际为 `news_category`，已对齐模型与外键。
3. **注册/登录 500**：把 `UserToken` ORM 对象直接传给 `token: str`；改为 `token.token`。
4. **用户接口 404**：路由前缀 `/api/users` 与文档/前端 `/api/user` 不一致，已统一。
5. **详情接口 422**：前端传 `?id=`，后端参数名却是 `news_id`；增加 `alias="id"`。
6. **收藏添加 422**：前端发 JSON body，后端用 Query 接收；统一为 `FavoriteAddRequest`。
7. **历史删除语义**：接口名为 `history_id`，实际按 `news_id` 删除；新增按历史 ID 删除的函数并同步前端。
8. **时间字段**：`default=datetime.now()` 在导入时求值；统一改为 `datetime.now`，收藏从 `utcnow` 改为本地时间。
9. **ORM Base 分散**：每个模型文件各自定义 `Base`，已统一到 `models/base.py`。
10. **历史重复记录**：增加 `(user_id, news_id)` 唯一约束及迁移 SQL。
11. **缓存未接入**：分类/列表/相关新闻已接入 Redis，并修复缓存 key、分页与失效问题。
12. **AI 请求 CORS**：移除多余的 `X-DashScope-SSE` 请求头，详见第 9 节。

---

## 12. 安全与部署注意事项

- `DEBUG_MODE` 生产环境设为 `0`，避免 traceback 泄露。
- `SQL_ECHO` 生产环境设为 `0`，避免日志膨胀。
- 数据库账号密码、Redis 密码、AI Key 都通过环境变量注入，不要硬编码。
- `frontend/.env.local`、`node_modules/`、`dist/` 已在 `.gitignore` 中忽略。
- 当前 CORS 允许所有来源且不携带 Cookie；认证依赖请求头 token，若未来改用 Cookie 会话，需要改成明确的 origin 列表并开启 credentials。
- token 明文存储在 `user_token` 表中；生产环境可考虑哈希存储、短期有效 + 刷新机制，或在改密后强制失效旧 token。
- AI Key 放在浏览器端始终存在泄露风险，生产环境建议使用后端代理。

---

## 13. 学习说明

- `practice/` 目录是 FastAPI、SQLAlchemy 的学习示例，不属于主应用。
- 代码中保留了较多中文注释，适合按模块阅读：`routers`（接口）→ `crud`（数据操作）→ `models`（表结构）→ `schemas`（数据校验）。
- 修改数据库结构后，记得同步模型、迁移 SQL 与接口文档。
# FastAPI-
