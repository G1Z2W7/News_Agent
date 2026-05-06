#新闻相关的缓存方法：新闻分类的读取和写入
# key - calue
from typing import List, Dict, Any, Optional

from config.cache_conf import get_json_cache, set_cache, delete_cache_by_prefix

CATEGORIES_KEY="news:categories"
NEWS_LIST_PREFIX="news:list"
ALL_NEWS_LIST_PREFIX = "news:all:list"

"""
分类：

```text
news:categories
```

分类新闻列表：

```text
news:list:category:{categoryId}:page:{page}:size:{pageSize}
```

全部新闻列表：

```text
news:list:all:page:{page}:size:{pageSize}:sort:{sort}
```

搜索建议：

```text
news:search:suggest:{keyword}:limit:{limit}
```

搜索结果：

```text
news:search:list:{keyword}:category:{categoryId}:page:{page}:size:{pageSize}:sort:{sort}
```
"""

NEWS_SEARCH_SUGGEST_PREFIX = "news:search:suggest"

NEWS_SEARCH_LIST_PREFIX = "news:search:list"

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

async def clear_cache_news_list(category_id: Optional[int] = None):
    if category_id is None:
        prefix = NEWS_LIST_PREFIX
    else:
        prefix = f"{NEWS_LIST_PREFIX}:{category_id}:"
    return await delete_cache_by_prefix(prefix)

async def set_cache_all_news_list(
        page: int,
        size: int,
        sort: str,
        news_list: List[Dict[str, Any]],
        expire: int = 1800
):
    key = f"{ALL_NEWS_LIST_PREFIX}:{page}:{size}:{sort}"
    return await set_cache(key, news_list, expire)

async def get_cache_all_news_list(page: int, size: int, sort: str):
    key = f"{ALL_NEWS_LIST_PREFIX}:{page}:{size}:{sort}"
    return await get_json_cache(key)

async def clear_cache_all_news_list():
    return await delete_cache_by_prefix(ALL_NEWS_LIST_PREFIX)

#获取搜索建议缓存
async def get_cache_news_search_suggest(keyword: str, limit: int):
    key = f"{NEWS_SEARCH_SUGGEST_PREFIX}:{keyword}:{limit}"
    return await get_json_cache(key)

#设置搜索建议缓存
async def set_cache_news_search_suggest(
        keyword: str,
        limit: int,
        data: List[Dict[str, Any]],
        expire: int = 300
):
    key = f"{NEWS_SEARCH_SUGGEST_PREFIX}:{keyword}:{limit}"
    return await set_cache(key, data, expire)

async def clear_cache_news_search_suggest():
    return await delete_cache_by_prefix(NEWS_SEARCH_SUGGEST_PREFIX)

#新增 key 生成逻辑建议
def _normalize_cache_part(value):
    return "all" if value is None else str(value)

#获取搜索建议列表缓存
async def get_cache_news_search_list(
        keyword: str,
        page: int,
        size: int,
        category_id: Optional[int],
        sort: str
):
    category_part = "all" if category_id is None else category_id
    key = f"{NEWS_SEARCH_LIST_PREFIX}:{keyword}:{category_part}:{page}:{size}:{sort}"
    return await get_json_cache(key)

#设置搜索建议列表缓存
async def set_cache_news_search_list(
        keyword: str,
        page: int,
        size: int,
        category_id: Optional[int],
        sort: str,
        data: Dict[str, Any],
        expire: int = 300
):
    category_part = "all" if category_id is None else category_id
    key = f"{NEWS_SEARCH_LIST_PREFIX}:{keyword}:{category_part}:{page}:{size}:{sort}"
    return await set_cache(key, data, expire)

async def clear_cache_news_search_list():
    return await delete_cache_by_prefix(NEWS_SEARCH_LIST_PREFIX)
