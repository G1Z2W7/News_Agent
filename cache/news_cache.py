#新闻相关的缓存方法：新闻分类的读取和写入
# key - calue
from typing import List, Dict, Any, Optional

from config.cache_conf import get_json_cache, set_cache

CATEGORIES_KEY="news:categories"
NEWS_LIST_PREFIX="news:list"


#获取新闻分类缓存
async def get_cache_categories():
    return await get_json_cache(CATEGORIES_KEY)




#写入新闻分类缓存:缓存的数据，过期时间

#分类、配置 7200 列表 600  详情1800 验证码 120，数据越稳定缓存越久
#避免所有的Key都过期，导致缓存雪崩
async def set_cache_categories(data:List[Dict[str, Any]],expire:int=7200):
    await set_cache(CATEGORIES_KEY,data,expire)



#关于新闻列表的的写入和读取缓存
#写入缓存-新闻列表 key=news_list:分类id:页码:每页数量 + 每页数据+过期时间
async def set_cache_news_list(category_id:Optional[int],page:int,size:int,news_list:List[Dict[str, Any]],expire:int=1800):
    #调用 封装的Redis的设置方法，将新闻列表缓存到Redis中
    category_part = category_id if category_id is not None else "all"
    key=f"{NEWS_LIST_PREFIX}:{category_part}:{page}:{size}"
    return await set_cache(key,news_list,expire)


#读缓存-新闻列表 key=news_list:分类id:页码:每页数量
async def get_cache_news_list(category_id:Optional[int],page:int,size:int):
    category_part = category_id if category_id is not None else "all"
    key=f"{NEWS_LIST_PREFIX}:{category_part}:{page}:{size}"
    return await get_json_cache(key)

