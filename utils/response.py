from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
def success_response(message: str,data=None):
    content = {
        "code": 200,
        "message": message,
        "data": data
    }
    #m目标:把任何的FastAPI、Pydantic,ORM等转换为JSON响应 -> 通用成功响应结果格式
    return JSONResponse(content=jsonable_encoder(content))
