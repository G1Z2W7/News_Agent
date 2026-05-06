import json
from typing import Any
import random
import redis.asyncio as redis

from utils.config_utils import REDIS_HOST,REDIS_PORT,REDIS_DB


redis_clint=redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    db=REDIS_DB,
    decode_responses=True,
)


def add_expire_jitter(expire: int, jitter: int = 300):
    return expire + random.randint(0, jitter)

#设置和读取(字符串和列表或字典)
#读取字符串
async def get_cache(key:str):
    try:
        return await redis_clint.get(key)
    except Exception as e:
        print(f"读取缓存失败: {e}")
        return None

#读取列表或字典
async def get_json_cache(key:str):
    try:
        data=await redis_clint.get(key)
        if data:
            return json.loads(data)  #将字符串转换为json对象
        return None
    except Exception as e:
        print(f"读取缓存失败: {e}")
        return None


#设置缓存 setex(key,expire,value)
async def set_cache(key:str, value:Any,expire:int=3600):
    try:
        if isinstance(value,(list,tuple,dict)):
            value=json.dumps(value,ensure_ascii=False)  #将列表或元组转换为json字符串,不使用_ascii编码,中文字符正常显示
        expire=add_expire_jitter(expire)
        await redis_clint.setex(key,expire,value)  #设置缓存,过期时间为expire秒
        return True
    except Exception as e:
        print(f"设置缓存失败: {e}")
        return False

async def delete_cache(key: str):
    try:
        return await redis_clint.delete(key)
    except Exception as e:
        print(f"删除缓存失败: {e}")
        return 0


async def delete_cache_by_prefix(prefix: str):
    try:
        keys = []
        async for key in redis_clint.scan_iter(match=f"{prefix}*"):
            keys.append(key)

        if not keys:
            return 0

        return await redis_clint.delete(*keys)
    except Exception as e:
        print(f"按前缀删除缓存失败: {e}")
        return 0


