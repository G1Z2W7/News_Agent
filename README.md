# 新闻智能助手后端系统

一个基于 `FastAPI + LangChain + LangGraph` 构建的新闻平台后端项目。

它既是一个完整的新闻业务后端，也是一个在真实业务系统之上演进出的智能体后端。项目在原有新闻、用户、收藏、历史、评论、通知、上传等能力基础上，新增了独立的 Agent Runtime，将业务能力抽象为可编排工具，支持多轮对话、复杂任务执行、内容创作辅助、发布管理和可观测的运行日志。

---

## 1. 项目定位

本项目的核心目标不是单纯做一个“聊天接口”，而是构建一个面向新闻场景的智能体后端，形成两层能力：

### 1.1 业务后端层

提供新闻平台的基础业务能力，包括：

- 用户注册、登录、资料查询与修改、密码修改
- 新闻分类、新闻列表、全量新闻列表、新闻详情、搜索建议、搜索
- 用户发布新闻、查看本人发布新闻、修改本人新闻、删除本人新闻
- 收藏、取消收藏、收藏列表、清空收藏
- 浏览历史、删除历史、清空历史
- 搜索历史、删除搜索历史、清空搜索历史
- 评论、回复评论、评论树
- 通知列表、未读数、标记已读、全部已读
- 图片上传

### 1.2 Agent 智能体层

在业务能力之上新增独立的 Agent 层，提供：

- 多轮会话与会话列表管理
- 上下文记忆、会话摘要、用户偏好画像
- 基于 `LangChain` 的模型调用与工具编排
- 基于 `LangGraph` 的复杂任务状态图执行
- 草稿工作区、发布/更新/删除确认机制
- 工具调用日志、任务日志、worker 日志
- 流式对话接口（SSE）

---

## 2. 技术栈与职责

| 技术 | 作用 |
|---|---|
| `FastAPI` | 提供 HTTP API、依赖注入、请求校验、SSE 流式接口 |
| `SQLAlchemy Async` | 异步 ORM，统一数据库访问与事务处理 |
| `MySQL` | 存储用户、新闻、收藏、历史、评论、通知，以及 Agent 会话、草稿、任务、日志等数据 |
| `Redis` | 缓存新闻分类、新闻列表、搜索结果，减少热点查询压力 |
| `RabbitMQ` | 处理评论通知、收藏通知等异步事件，解耦业务写操作和通知流程 |
| `LangChain` | 实现 ChatModel 接入、Tool Binding、ReAct 工具调用链 |
| `LangGraph` | 实现复杂任务状态图、Supervisor 调度、Worker 协作与失败恢复 |
| `OpenAI Compatible LLM` | 底层模型能力提供者，支持兼容 OpenAI 接口的模型服务 |
| `SSE` | Agent 流式输出 |

---

## 3. 核心能力总览

### 3.1 新闻业务能力

- 新闻分类与列表查询
- 热门/最新新闻浏览
- 新闻详情与相关推荐
- 搜索建议与关键词搜索
- 用户内容发布与自管理

### 3.2 用户交互能力

- 收藏与取消收藏
- 浏览历史记录
- 搜索历史记录
- 评论与回复
- 通知中心

### 3.3 Agent 能力

- `POST /api/agent/chat` 普通对话
- `POST /api/agent/chat/stream` 流式对话
- 会话创建、会话列表、历史消息查询、会话删除
- 草稿查询与草稿清空
- 高风险操作确认 / 取消
- 新闻草稿生成、改稿、发布、更新、删除
- 复杂任务拆解、执行、重规划和部分结果交付

### 3.4 复杂任务能力

当前复杂任务链路支持：

- 复杂任务预判
- Planner 输出结构化任务图
- Plan 校验
- Task / Node / Artifact 持久化
- `Supervisor + Worker` 执行模式
- `research / analysis / writer / verifier` 分工
- 局部 RePlan
- 失败分类与降级交付

---

## 4. 项目架构

## 4.1 整体分层

```text
Frontend / API Client
  -> FastAPI Router
  -> Business APIs
  -> Agent APIs
      -> AgentService
      -> Session / Draft / Action Services
      -> LangChain ChatModel + Tool Binding
      -> LangGraph Supervisor Runtime
      -> Tool Registry / Tool Executor
      -> CRUD / Cache / MQ / DB
```

## 4.2 Agent 执行链

普通对话链路：

```text
用户消息
  -> AgentService
  -> 会话加载
  -> 记忆构造（上下文摘要 + 用户偏好画像）
  -> LangChain ReAct Runtime
  -> ToolExecutor
  -> 最终回复 / 待确认动作
  -> 写回会话与日志
```

复杂任务链路：

```text
用户消息
  -> ComplexTaskRouter
  -> TaskPlanner
  -> PlanValidator
  -> TaskOrchestrator
  -> LangGraph SupervisorRuntime
      -> TaskScheduler
      -> WorkerDispatcher
      -> Research / Analysis / Writer / Verifier Workers
      -> TaskObserver
      -> TaskReplanner
      -> TaskPatcher
  -> 结果汇总
  -> 任务日志 / Worker 日志 / Artifact 落库
```

## 4.3 高风险操作保护

项目中的写操作不是让模型直接落库，而是采用确认机制控制风险：

- 收藏/取消收藏
- 清空历史
- 发布新闻
- 更新已发布新闻
- 删除已发布新闻

执行流程：

```text
模型产生写操作意图
  -> ToolExecutor 检测 requires_confirmation
  -> 创建 pending action
  -> 前端展示确认卡片
  -> 用户调用 confirm / cancel 接口
  -> AgentActionService 真实执行工具
```

---

## 5. 目录结构

```text
toutiao_app/
├─ agent/                    # Agent 核心能力
│  ├─ api/                   # Agent 路由
│  ├─ llm/                   # 模型适配、LangChain 支持
│  ├─ memory/                # 会话摘要、偏好画像、上下文记忆
│  ├─ runtime/               # ReAct、Supervisor、Planner、Worker 调度
│  ├─ schemas/               # Agent 请求/响应模型
│  └─ tools/                 # 业务工具封装
├─ routers/                  # 传统业务 API 路由
├─ crud/                     # 数据访问层
├─ models/                   # SQLAlchemy 模型
├─ schemas/                  # 传统业务 Pydantic Schema
├─ cache/                    # Redis 缓存逻辑
├─ mq/                       # RabbitMQ 生产者/消费者
├─ config/                   # 数据库、缓存等配置
├─ scripts/                  # 初始化、迁移、检查脚本
├─ tests/                    # 单元测试 / 回归测试
├─ agent-doc/                # Agent 分步设计与实现文档
├─ api-doc/                  # 接口联调文档
├─ uploads/                  # 上传文件目录
└─ main.py                   # 应用入口
```

---

## 6. 核心模块说明

## 6.1 业务 API 模块

主要位于 `routers/`：

- `users.py`：注册、登录、用户资料
- `news.py`：新闻分类、列表、搜索、详情、发布、自管理
- `favorite.py`：收藏管理
- `history.py`：浏览历史
- `search_history.py`：搜索历史
- `comment.py`：评论与回复
- `notification.py`：通知中心
- `upload.py`：图片上传

## 6.2 Agent API 模块

主要位于 `agent/api/router.py`：

- `POST /api/agent/chat`
- `POST /api/agent/chat/stream`
- `GET /api/agent/sessions`
- `POST /api/agent/sessions`
- `GET /api/agent/sessions/{session_id}/messages`
- `DELETE /api/agent/sessions/{session_id}`
- `GET /api/agent/sessions/{session_id}/draft`
- `DELETE /api/agent/sessions/{session_id}/draft`
- `POST /api/agent/actions/{action_id}/confirm`
- `POST /api/agent/actions/{action_id}/cancel`

## 6.3 Agent Runtime 模块

主要位于 `agent/runtime/`：

- `agent_service.py`：Agent 主入口
- `react_runtime.py`：LangChain ReAct 工具推理链
- `supervisor_runtime.py`：LangGraph Supervisor 执行图
- `task_planner.py`：复杂任务规划
- `plan_validator.py`：Plan 校验
- `task_observer.py`：结果观察与失败分类
- `task_replanner.py`：局部 RePlan
- `task_patcher.py`：计划补丁应用
- `worker_dispatcher.py`：Worker 派发
- `worker_registry.py`：Worker 注册
- `worker_context_builder.py`：最小上下文构造

## 6.4 Tool 模块

主要位于 `agent/tools/`：

- 新闻查询工具：`news.list`、`news.search`、`news.get_detail`、`news.batch_get_detail`
- 草稿工具：`draft.get_current`、`draft.update`、`draft.clear`
- 用户新闻管理工具：`news.my_list`、`news.my_detail`、`news.publish`、`news.update_my_news`、`news.delete_my_news`
- 收藏工具：`favorite.list`、`favorite.add`、`favorite.remove`
- 历史工具：`history.list`、`history.clear`

## 6.5 Memory 模块

主要位于 `agent/memory/`：

- `context_memory.py`：消息裁剪
- `session_summary.py`：会话摘要
- `profile_builder.py`：用户偏好画像
- `manager.py`：统一记忆构造与更新

---

## 7. 数据与基础设施设计

## 7.1 MySQL

数据库承担两类数据：

### 业务数据

- 用户
- 新闻
- 收藏
- 浏览历史
- 搜索历史
- 评论
- 通知

### Agent 运行时数据

- `agent_session`
- `agent_message`
- `agent_draft`
- `agent_action`
- `agent_tool_call_log`
- `agent_task_run`
- `agent_task_node`
- `agent_task_artifact`
- `agent_task_replan_log`
- `agent_worker_run_log`

## 7.2 Redis

Redis 当前主要用于缓存热点读请求：

- 新闻分类缓存
- 分类新闻列表缓存
- 全量新闻列表缓存
- 搜索建议缓存
- 搜索结果缓存

目的：

- 减少数据库重复读取
- 提升热点接口响应性能
- 给 Agent 查询型工具提供更稳定的数据读取体验

## 7.3 RabbitMQ

RabbitMQ 用于解耦异步通知链路：

- 评论成功后发送 `comment.created`
- 收藏成功后发送 `favorite.created`
- 消费端异步生成通知记录
- 支持重试队列与死信队列

这保证了：

- 用户主链路更轻
- 通知逻辑不阻塞业务接口
- 异步事件具备恢复能力

---

## 8. 关键业务流程

## 8.1 新闻查询

```text
客户端请求新闻列表
  -> Router
  -> CRUD/Cache
  -> Redis 命中返回
  -> 未命中则查 MySQL
  -> 回填缓存
```

## 8.2 评论/收藏通知

```text
用户发表评论 / 收藏新闻
  -> 主业务写库
  -> MQ Producer 发布事件
  -> RabbitMQ
  -> MQ Consumer 消费
  -> 生成通知记录
```

## 8.3 Agent 对话

```text
用户调用 /api/agent/chat
  -> 登录校验
  -> 会话获取/创建
  -> 读取消息历史
  -> 构造记忆上下文
  -> ReAct / Complex Task 分流
  -> 工具执行 / 状态图执行
  -> 回写消息、摘要、日志
```

## 8.4 草稿与发布闭环

```text
用户要求写新闻
  -> 生成/更新当前会话草稿
  -> 用户继续修改
  -> 用户要求发布/更新
  -> 创建 pending action
  -> confirm 接口触发真实写操作
  -> 标记草稿状态
```

---

## 9. 运行环境

建议准备以下依赖：

- Python 3.11+
- MySQL 8+
- Redis 6+
- RabbitMQ 3+
- 一个兼容 OpenAI API 的模型服务

---

## 10. 配置说明

项目通过 `.env` 读取配置，核心字段包括：

### 数据库

- `ASYNC_DATABASE_URL`

### Redis

- `REDIS_HOST`
- `REDIS_PORT`
- `REDIS_DB`

### RabbitMQ

- `RABBITMQ_URL`
- `RABBITMQ_EXCHANGE`
- `RABBITMQ_QUEUE`
- `RABBITMQ_ROUTING_KEY`
- `RABBITMQ_FAVORITE_ROUTING_KEY`
- `RABBITMQ_RETRY_QUEUE`
- `RABBITMQ_DEAD_LETTER_QUEUE`
- `RABBITMQ_RETRY_ROUTING_KEY`
- `RABBITMQ_DEAD_LETTER_ROUTING_KEY`
- `RABBITMQ_MAX_RETRY`
- `RABBITMQ_RETRY_TTL_MS`

### LLM / Agent

- `LLM_API_KEY`
- `LLM_BASE_URL`
- `LLM_MODEL`
- `AGENT_DB_ECHO`
- `AGENT_MAX_CONTEXT_MESSAGES`
- `AGENT_ENABLE_STREAMING`
- `AGENT_LLM_TIMEOUT_SECONDS`
- `AGENT_LLM_TEMPERATURE`
- `AGENT_LLM_MAX_TOKENS`
- `AGENT_REACT_MAX_STEPS`
- `AGENT_REACT_MAX_TOOL_CALLS_PER_STEP`
- `AGENT_MEMORY_ENABLE_SUMMARY`
- `AGENT_MEMORY_ENABLE_PROFILE`
- `AGENT_MEMORY_SUMMARY_TRIGGER_MESSAGES`
- `AGENT_MEMORY_RECENT_MESSAGES`
- `AGENT_SESSION_STORE_BACKEND`

部署相关文件见：

- `requirements.txt`
- `docker-compose.prod.yml`
- `deploy/baota-docker.md`

---

## 11. 安装与启动

## 11.1 安装依赖

建议先创建虚拟环境后安装项目依赖。项目仓库已经补齐统一依赖文件：

```powershell
pip install -r requirements.txt
```

## 11.2 初始化 Agent 相关表

项目提供了若干初始化脚本：

```powershell
python scripts/init_agent_tables.py
python scripts/init_agent_draft_tables.py
python scripts/init_agent_action_tables.py
python scripts/init_agent_tool_call_log_tables.py
```

复杂任务相关还可以根据需要执行对应迁移脚本：

- `scripts/migrate_agent_task_step14.py`
- `scripts/migrate_agent_task_step15_16.py`
- 以及其他 `migrate_agent_*.py`

> 说明：业务主表的初始化不在本 README 中展开，默认你已有新闻业务数据库基础表。

如果你需要一次性初始化当前仓库涉及的业务表、Agent 表以及复杂任务扩展列，可直接执行：

```powershell
python scripts/init_all_tables.py
```

## 11.3 启动 HTTP 服务

```powershell
uvicorn main:app --reload
```

默认后端会挂载：

- 业务 API
- Agent API
- `/uploads` 静态资源目录

## 11.4 启动 MQ 消费者

如果你需要评论/收藏通知异步链路，请单独启动消费者：

```powershell
python mq/consumer.py
```

## 11.5 宝塔 + Docker 部署

仓库已补充容器化部署文件：

- `Dockerfile`
- `docker-compose.prod.yml`
- `deploy/nginx/default.conf`
- `deploy/baota-docker.md`

如果你准备在宝塔上使用 Docker 统一部署 `MySQL / Redis / RabbitMQ / Nginx / FastAPI / MQ Consumer`，优先按 `deploy/baota-docker.md` 执行。

---

## 12. 测试与检查

## 12.1 单元测试

当前已有的核心测试位于：

- `tests/test_agent_runtime_components.py`

运行：

```powershell
python -m unittest discover -s tests -v
```

## 12.2 Agent 检查脚本

项目提供了一个针对 Agent 运行时的检查脚本：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_agent_checks.ps1
```

它会执行：

- `py_compile`
- `unittest`
- step16 并行 smoke 测试

---

## 13. 重要脚本说明

`scripts/` 目录下主要包含三类脚本：

### 初始化脚本

- `init_agent_tables.py`
- `init_agent_draft_tables.py`
- `init_agent_action_tables.py`
- `init_agent_tool_call_log_tables.py`

### 迁移脚本

- `migrate_agent_session_title.py`
- `migrate_agent_draft_step11.py`
- `migrate_agent_action_step12.py`
- `migrate_agent_task_step13.py`
- `migrate_agent_task_step14.py`
- `migrate_agent_task_step15_16.py`

### 回归 / smoke 脚本

- `agent_step11_regression.py`
- `agent_step16_parallel_smoke.py`

---

## 14. API 总览

## 14.1 业务 API

### 用户

- `POST /api/user/register`
- `POST /api/user/login`
- `GET /api/user/info`
- `PUT /api/user/update`
- `PUT /api/user/password`

### 新闻

- `GET /api/news/categories`
- `GET /api/news/list`
- `GET /api/news/all`
- `GET /api/news/detail`
- `GET /api/news/search/suggest`
- `GET /api/news/search`
- `POST /api/news/publish`
- `GET /api/news/my/list`
- `GET /api/news/my/detail`
- `PUT /api/news/updateMy/{news_id}`
- `DELETE /api/news/deleteMy/{news_id}`

### 收藏

- `GET /api/favorite/check`
- `POST /api/favorite/add`
- `DELETE /api/favorite/remove`
- `GET /api/favorite/list`
- `DELETE /api/favorite/clear`

### 历史

- `POST /api/history/add`
- `GET /api/history/list`
- `DELETE /api/history/delete/{history_id}`
- `DELETE /api/history/clear`

### 搜索历史

- `GET /api/search/search_history`
- `POST /api/search/add_search_history`
- `DELETE /api/search/add_one_history/{history_id}`
- `DELETE /api/search/clear_search_history`

### 评论

- `GET /api/comment/list`
- `GET /api/comment/replies`
- `POST /api/comment/add`
- `DELETE /api/comment/delete/{comment_id}`

### 通知

- `GET /api/notification/list`
- `GET /api/notification/unread-count`
- `PUT /api/notification/read/{notification_id}`
- `PUT /api/notification/read-all`

### 上传

- `POST /api/upload/image`

## 14.2 Agent API

- `POST /api/agent/chat`
- `POST /api/agent/chat/stream`
- `GET /api/agent/sessions`
- `POST /api/agent/sessions`
- `GET /api/agent/sessions/{session_id}/messages`
- `DELETE /api/agent/sessions/{session_id}`
- `GET /api/agent/sessions/{session_id}/draft`
- `DELETE /api/agent/sessions/{session_id}/draft`
- `POST /api/agent/actions/{action_id}/confirm`
- `POST /api/agent/actions/{action_id}/cancel`

---

## 15. 文档资源

项目内已沉淀较完整的设计与迭代文档：

- `agent-doc/`：从第一步到第十六步的 Agent 分阶段实现文档
- `agent-doc/新闻智能助手Agent设计方案.md`：总体设计方案
- `api-doc/`：前后端联调接口文档

如果你想快速理解项目演进过程，建议先看：

1. `agent-doc/新闻智能助手Agent设计方案.md`
2. `agent-doc/新闻智能助手Agent第十三步实现文档.md`
3. `agent-doc/新闻智能助手Agent第十四步实现文档.md`
4. `agent-doc/新闻智能助手Agent第十五步实现文档.md`
5. `agent-doc/新闻智能助手Agent第十六步实现文档.md`

---

## 16. 项目亮点

这个项目的价值不只在于“接了大模型”，而在于它同时具备完整后端工程能力和智能体能力：

- 不是孤立的 Demo，而是建立在真实新闻业务上的 Agent 系统
- 不是把模型逻辑塞进 Router，而是做了独立分层
- 不是只有单轮问答，而是支持多轮会话、记忆、草稿和确认执行
- 不是只有简单 Tool Calling，而是做了 `LangGraph` 复杂任务执行图
- 不是黑盒运行，而是保留了会话、工具、任务、worker 多层日志
- 不是仅靠同步 API，而是利用 Redis 和 RabbitMQ 做了基础设施支撑

---

## 17. 当前边界与后续可扩展方向

### 当前边界

- 复杂任务目前是受控的 `supervisor-worker` 架构，不是开放式 swarm
- 推荐逻辑主要基于历史/收藏/搜索等行为画像，不是完整推荐系统
- 当前重点是新闻内容助手与发布管理，不是完整 CMS 平台
- 测试已覆盖 Agent 核心组件，但仍可以继续补充接口级与端到端测试

### 可扩展方向

- 更强的用户画像与长期记忆
- 评论、通知、搜索历史更深度接入 Agent 主链
- 更丰富的复杂任务模板
- 更严格的内容审核与事实核验
- 更细粒度的流式状态事件
- 推荐系统与热点系统联动

---

## 18. 适用场景

本项目适合用于：

- 新闻资讯类产品后端
- 具备真实业务接口的 Agent 工程实践
- LangChain / LangGraph 在业务系统中的落地样例
- 简历 / 面试中展示“业务后端 + AI Agent + 基础设施”综合能力

---

## 19. 总结

这是一个从传统新闻后端逐步演进而来的智能体系统：

- 底层是完整的新闻业务平台
- 中层是 Redis / RabbitMQ / MySQL 支撑的工程底座
- 上层是 LangChain / LangGraph 驱动的 Agent Runtime

最终形成了一个既能做新闻业务，又能做智能交互、复杂任务编排和内容生产辅助的后端系统。
