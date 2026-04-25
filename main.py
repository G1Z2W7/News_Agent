from fastapi import FastAPI

from routers import news, users, favorite, history, search_history, comment, notification

from fastapi.middleware.cors import CORSMiddleware

from utils.exception_handlers import register_exception_handler

app = FastAPI()

# 注册异常处理函数
register_exception_handler(app)

origins=[
    "http://localhost:5173"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,            # 允许所有来源,实际项目中应指定具体来源
    allow_credentials=True,          # 允许携带cookie,实际项目中应根据需求设置
    allow_methods=["*"],            # 允许所有请求方法,实际项目中应根据需求设置
    allow_headers=["*"],            # 允许所有请求头,实际项目中应根据需求设置
)



@app.get("/")
async def root():
    return {"message": "Hello World"}


#挂载路由
app.include_router(news.router)

app.include_router(users.router)

app.include_router(favorite.router)

app.include_router(history.router)

app.include_router(search_history.router)

app.include_router(comment.router)

app.include_router(notification.router)
