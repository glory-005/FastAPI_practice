from fastapi import FastAPI, Path, Query, HTTPException, Depends
from pydantic import BaseModel,Field
from fastapi.responses import HTMLResponse,FileResponse
app = FastAPI()

#路径参数Path
@app.get("/users/{id}")
async def get_id(id: int = Path(...,gt = 10,description="输入大于10的数")):
    return {"id": id}

#查询参数Query
@app.get("/usernames")
async def get_usernames(name: str = Query(description="姓名",min_length=2,max_length=10)):
    return {"usernames": name}

#请求体参数
class User(BaseModel):
    username: str = Field(default = "张三")
    password: str

@app.post("/register")
async def register(user: User):
    return user

#响应HTML
@app.get("/get_html",response_class=HTMLResponse)
async def get_html():
    return "<h1>一级标题</h1>"

#响应文件
@app.get("/picture")
async def get_picture():
    file_path = r"D:\Document\photos\壁纸\【哲风壁纸】光效-动态感-动漫.png"
    return FileResponse(file_path)

#自定义响应数据类型
class News(BaseModel):
    title: str
    content: str
    author: str

@app.get("/news/{title}",response_model=News)
async def news(title: str):
    return {
        "title": title,
        "content": "你好",
        "author": "Pycharm",
    }

#异常处理
@app.get("/id/{id}")
async def get_id(id: int):
    id_list = [1,2,3,4,5,6,7,8,9]
    if id in id_list:
        return {"id": id}
    else:
        raise HTTPException(status_code=404,detail=f"id为{id}的用户不存在")

#中间件(函数)  应用：日志记录，身份认证，跨域处理，响应头处理，性能监控...
#使用@app.middleware("http")
@app.middleware("http")
async def middleware2(request, call_next):
    print("中间件2 start")
    response = await call_next(request)
    print("中间件2 end")
    return response

@app.middleware("http")
async def middleware1(request, call_next):
    print("中间件1 start")
    response = await call_next(request)
    print("中间件1 end")
    return response

@app.get("/")
async def index():
    print("====执行路由接口====")
    return {"msg": "hello"}


#依赖注入
async def common_parameters(skip: int = 0,limit: int = 100):
    return {"skip": skip, "limit": limit}

@app.get("/users")
async def get_users( common = Depends(common_parameters)):
    return {"users": common}
