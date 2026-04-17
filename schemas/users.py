from typing import Optional

from pydantic import BaseModel, Field, ConfigDict


class UserRequest(BaseModel):
    username: str
    password: str


#userInfo数据类型:基础类+模型类配置

class UserInfoBase(BaseModel):
    """用户信息基础类"""
    nickname:Optional[str] = Field(None,max_length=50,description="昵称")
    avatar:Optional[str] = Field(None,max_length=255,description="头像URL")
    gender:Optional[str] = Field(None,max_length=10,description="性别")
    bio:Optional[str] = Field(None,max_length=500,description="个人简介")

class UserInfoResponse(UserInfoBase):
    id: int
    username: str

    # 模型类配置
    model_config = ConfigDict(
        from_attributes=True  # 允许从ORM对象中直接赋值
    )


#data数据类型
class UserAuthResponse(BaseModel):
    token: str
    user_info: UserInfoResponse =Field(..., alias='userInfo')

    #模型类配置
    model_config = ConfigDict(
        populate_by_name=True,   #alias与字段名兼容
        from_attributes=True        #允许从ORM对象中直接赋值
    )


#更新用户信息的模型类
class UserUpdateRequest(BaseModel):
    nickname:str=None
    avatar:str=None
    gender:str=None
    bio:str=None
    phone:str=None


#修改密码的模型类
class UserchangePasswordRequest(BaseModel):
    old_password:str=Field(...,alias="oldPassword",description="旧密码")
    new_password:str=Field(...,alias="newPassword",min_length=6,description="新密码")

