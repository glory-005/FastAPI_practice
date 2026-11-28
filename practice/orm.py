# 导入标准库datetime，用于处理时间对象
import datetime
from contextlib import asynccontextmanager

# 导入FastAPI框架，用于构建异步Web接口服务
from fastapi import Depends, HTTPException
from fastapi import FastAPI
# 导入数据库DateTime时间类型
from sqlalchemy import DateTime, String, select,func
# 导入sqlalchemy异步引擎创建函数，用于连接异步数据库
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
# 导入声明式基类，所有ORM模型都继承这个基类
from sqlalchemy.orm import DeclarativeBase
# 导入ORM映射注解、字段映射装饰器
from sqlalchemy.orm import Mapped, mapped_column

from pydantic import BaseModel
# 创建异步MySQL数据库引擎
# 连接字符串格式：mysql+aiomysql://账号:密码@地址:端口/数据库名
# echo=True：打印SQL日志，开发环境开启，生产建议关闭
# pool_size：连接池常驻连接数量
# max_overflow：连接池最大可额外扩容的连接数
engine = create_async_engine(
    "mysql+aiomysql://root:MySql123@localhost:3306/fastapi_db",
    echo=True,
    pool_size=10,
    max_overflow=20,
)

# 定义数据库模型的公共基类
# 所有数据表模型继承Base，自动继承create_time、update_time公共字段
class Base(DeclarativeBase):
    # 创建时间：默认值为当前时间，新增数据时自动填充
    # ⚠️注意：这里使用datetime.datetime.now有时区隐患，推荐使用utcnow
    create_time: Mapped[datetime.datetime] = mapped_column(
        DateTime,
        default=datetime.datetime.now,
        comment="创建时间"
    )
    # 更新时间：新增时默认当前时间；数据更新时自动刷新为当前时间
    update_time: Mapped[datetime.datetime] = mapped_column(
        DateTime,
        default=datetime.datetime.now,
        onupdate=datetime.datetime.now,
        comment="更新时间"
    )


# User用户表模型，继承Base基类，自带创建、更新时间字段
class User(Base):
    # 指定数据库表名
    __tablename__ = "users"
    # 用户主键ID，自增主键
    id: Mapped[int] = mapped_column(primary_key=True, comment="用户ID")
    # 用户名字段
    username: Mapped[str] = mapped_column(String(50),comment="用户名")
    # 密码字段（注意：生产环境禁止明文存储密码，需要加密）
    password: Mapped[str] = mapped_column(String(128),comment="密码")
    # 邮箱字段
    email: Mapped[str] = mapped_column(String(100),comment="邮箱")
    # 手机号字段
    phone: Mapped[str] = mapped_column(String(15),comment="手机号")


# 异步函数：自动创建数据表（仅不存在时创建，不会覆盖已有表）
async def create_table():
    # 开启数据库事务连接
    async with engine.begin() as conn:
        # run_sync：同步执行DDL建表语句，适配异步引擎
        await conn.run_sync(Base.metadata.create_all)


# 应用启动事件：服务启动时自动执行建表
# FastAPI 0.95+ 推荐用 lifespan 替代 on_event，on_event后续会废弃
@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动阶段：建表
    await create_table()
    yield
    # 关闭阶段：释放数据库连接
    await engine.dispose()

app = FastAPI(lifespan=lifespan)

#创建会话工厂
AsyncSessionLocal = async_sessionmaker(
    bind = engine,
    class_ = AsyncSession,
    expire_on_commit=False
)

#依赖项
async def get_userdb():
    async with AsyncSessionLocal() as session: # 创建会话
        try:
            yield session # 生成会话
            await session.commit() # 提交事务
        except Exception as e:
            await session.rollback()
            raise e
        finally:
            await session.close()
# 查询操作
@app.get("/user/users")
async def get_user_list(db: AsyncSession = Depends(get_userdb)):#
    # result = await db.execute(select(User))
    # users = result.scalars().all()
    # users = result.scalars().first()  #获取第一个结果
    # user = await db.get(User,1)   #根据主键获取ID为1的用户
    # result = await db.execute(select(User).where(User.username.like("z%")))   #like()模糊查询,匹配以z开头
    # result = await db.execute(select(User).where(User.username.like("张_")))   #like()模糊查询,匹配以张开头，第二个字符是任意字符
    # result = await db.execute(select(User).where(User.username.like("z%") & (User.id>70)))  #like()模糊查询,匹配以z开头，且ID大于70


    # result = await db.execute(select(func.count(User.id)))      #聚合查询，统计用户数量        常用聚合函数：count(), sum(), avg(), max(), min()


    result = await db.execute(select(User).offset(10).limit(20))     #分页查询，跳过前10条，返回接下来的20条
    user = result.scalars().all()
    return user

@app.get("/user/user/{user_id}")
async def get_user(user_id: int, db: AsyncSession = Depends(get_userdb)):
    result = await db.execute(select(User).where(User.id == user_id))#条件查询

    user = result.scalars().all()
    return user


class UserBase(BaseModel):
    username: str
    password: str
    email: str
    phone: str

#增加用户
@app.post("/user/user")
async def create_user(user: UserBase,db: AsyncSession = Depends(get_userdb)):
    user = User(username=user.username, password=user.password, email=user.email, phone=user.phone)
    db.add(user)
    await db.commit()
    return user

#更新用户
@app.put("/user/user/{user_id}")
async def update_user(user_id: int, data: UserBase, db: AsyncSession = Depends(get_userdb)):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    user.username = data.username
    user.password = data.password
    user.email = data.email
    user.phone = data.phone
    await db.commit()
    return user


#删除用户
@app.delete("/user/user/{user_id}")
async def delete_user(user_id: int, db: AsyncSession = Depends(get_userdb)):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    await db.delete(user)
    await db.commit()
    return {"message": "User deleted successfully"}
