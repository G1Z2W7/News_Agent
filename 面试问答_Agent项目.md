# Agent 项目面试问答整理

> 口径：回答时不要把 LangChain 说成“所有状态都由框架自动存”。这个项目的重点是：LangChain / LangGraph 负责模型调用、工具编排和任务图执行，真正的会话、业务状态、复杂任务状态由我们自己的数据库模型持久化。

## 1. LangChain 的持久化怎么做

可以这样回答：

我没有直接依赖 LangChain 自带的临时 Memory 去做生产持久化，而是把 LangChain 当成模型调用和工具编排层，持久化放在业务层做。

项目里有一个 `SessionStore` 抽象，开发或测试可以用 `InMemorySessionStore`，生产环境用 `DatabaseSessionStore`。每次对话都会根据 `session_id` 找到会话，把用户消息和助手回复追加到数据库。复杂任务执行时，LangGraph 的运行状态也不是只放在内存里，而是同步写入 `agent_task_run`、`agent_task_node`、`agent_task_artifact`、`agent_task_replan_log` 等表。

如果按 LangChain 官方标准能力来说，现在 Agent 持久化一般是 `thread_id + checkpointer`。同一个 `thread_id` 代表同一条会话线程，`checkpointer` 负责保存状态快照。本项目没有完全交给 checkpointer，而是用自己的业务表做更可控的落库，方便权限校验、会话列表、历史消息展示和任务排障。

## 2. LangChain 的对话存储粒度：一条消息一条数据，还是一个对话一条数据

可以这样回答：

这个项目是“一条消息一条数据”，同时有一张会话表承载会话级元信息。

`agent_session` 是一条对话一条记录，保存 `session_id`、`user_id`、`title`、`summary`、`summarized_message_count`、创建时间和更新时间。

`agent_message` 是一条消息一条记录，保存 `agent_session_id`、`role`、`content`、`message_order`、`created_at`。这样做比把整个对话 JSON 存成一条数据更适合后续分页、追加、审计、删除单个会话、统计消息数量，也便于做摘要压缩。

## 3. Agent 开发如何历史调用：回到某个历史对话，继续使用上下文和 tool

可以这样回答：

前端进入某个历史会话时，会带上历史会话的 `session_id`。后端先通过 `session_id + user_id` 做权限校验，确认这个会话属于当前用户，然后加载该会话的消息、摘要和当前草稿状态。

继续对话时，流程是：

1. 查 `agent_session`，确认会话存在且属于当前用户。
2. 查 `agent_message`，按 `message_order` 取历史消息。
3. 用 `ContextMemoryManager` 做上下文裁剪，只保留最近若干轮。
4. 用 `AgentMemoryManager` 拼接 `summary` 和用户画像。
5. 根据当前用户和会话创建 `ToolRegistry`，只注册当前用户有权限使用的工具。
6. 调用 ReActRuntime 或复杂任务 Orchestrator。

所以历史对话不是单纯“把旧 prompt 拿出来”，而是恢复会话上下文、业务草稿、待确认动作和工具权限。

## 4. LangChain 时间回溯 / 历史回溯相关问题

可以这样回答：

LangGraph 官方的时间回溯主要依赖 checkpoint。图在每个 super-step 边界保存状态快照，所以可以 replay 某个 checkpoint 之后的步骤，也可以从某个 checkpoint fork 出另一条执行路径。

但在这个项目里，我没有把“时间回溯”做成完整的 checkpoint fork 功能，而是做了工程上更直接的追踪和恢复能力：

- 会话消息完整保存，可以回到任意历史会话继续对话。
- 复杂任务保存 `task_run` 和 `task_node`，能看到每个节点的输入、输出、状态、失败原因、重试次数。
- 任务失败时可以根据 `observation` 触发 retry 或 replan。
- replan 的输入、输出和应用后的 patch 会保存到 `agent_task_replan_log`。

如果要进一步实现严格的 LangGraph time travel，我会引入持久化 checkpointer，把 `thread_id` 和业务 `session_id` / `run_id` 绑定起来，保存每个 super-step 的 checkpoint_id，然后支持从 checkpoint replay 或 fork。

## 5. LangGraph 怎么设计的，中间过程怎么存数据库

可以这样回答：

我这里的复杂任务不是简单一次 tool calling，而是先由 planner 把用户目标拆成结构化任务计划，然后交给 SupervisorRuntime 执行。LangGraph 部分主要是一个状态图：

- `START -> tick`
- `tick` 根据当前节点状态调度可执行节点
- `tick` 根据结果继续循环，或者进入 `finalize_success` / `finalize_failure`
- 最后到 `END`

中间过程会落库：

- `agent_task_run`：保存一次复杂任务运行，包括 `run_id`、`session_id`、`user_id`、用户目标、planner 输入输出、最终结果、supervisor 状态、最后观察结果、失败信息、replan 次数、活跃 worker 数。
- `agent_task_node`：保存每个任务节点，包括节点 key、类型、目标、依赖、执行模式、worker、输入输出、状态、dispatch 状态、观察结果、失败类型、重试次数。
- `agent_task_artifact`：保存节点产物，比如研究结果、列表、总结等。
- `agent_task_replan_log`：保存重规划过程，包括触发节点、观察结果、planner 输入输出、应用的 patch 和错误信息。

所以 LangGraph 负责控制流程，数据库负责记录过程和可观测性。

## 6. LangChain 最基础的 Message 包含哪些字段

可以这样回答：

LangChain 的 Message 是模型上下文的基本单位。最基础可以理解为三类信息：

- `role`：消息角色，比如 system、user/human、assistant/ai、tool。
- `content`：消息内容，可以是字符串，也可以是多模态内容块列表。
- `metadata`：可选元数据，比如 message id、name、response_metadata、usage_metadata。

AIMessage 还会有 `tool_calls`，ToolMessage 会有 `tool_call_id`，用于把工具返回结果和模型上一次发起的工具调用关联起来。

在我们项目里，数据库只保存必要字段：`role`、`content`、`message_order`。在真正调用模型前，再通过 `convert_message_dict_to_langchain` 转成 `HumanMessage`、`AIMessage`、`SystemMessage`、`ToolMessage`。

## 7. content block 是什么

可以这样回答：

content block 是 LangChain 对消息内容的结构化表示。以前很多场景下 `content` 就是一段字符串，但现在模型支持图片、文件、音频、视频、reasoning、citation、tool call 等内容，所以 LangChain 用 content blocks 把不同类型的内容统一成 typed dict。

比如：

```python
{"type": "text", "text": "请总结这篇新闻"}
{"type": "image", "url": "https://example.com/a.png"}
{"type": "reasoning", "reasoning": "..."}
```

项目里目前主要处理文本，所以 `normalize_message_content` 会把字符串直接返回，如果遇到 list，就提取里面的 text 字段拼接起来。也就是说，我们兼容了 content block 的输入，但业务上先落地文本对话。

## 8. 怎么解决状态字段的聚合

可以这样回答：

状态聚合我分两层理解。

第一层是 LangGraph 的 state 聚合。LangGraph 每个节点都会返回对 state 的局部更新，如果多个节点并行写同一个字段，就需要 reducer 定义怎么合并，比如 message 列表一般是 append，而不是覆盖。

第二层是项目里的数据库状态聚合。复杂任务的真实状态不是只看内存 state，而是聚合 `agent_task_node` 的状态：

- 如果还有 pending 节点，就继续调度。
- 如果没有 pending 且没有 failed，就进入成功收尾。
- 如果节点失败，根据 `failure_type`、`retry_count`、`replan_count` 判断是 retry、replan、降级，还是整体失败。
- `completed_outputs` 在运行时聚合节点输出，最终产出 reply 和 artifacts。

所以回答重点是：内存状态用明确的 reducer / 合并策略，数据库状态用节点状态机和任务运行表做最终可信状态。

## 9. 除了 LangChain / LangGraph，还了解哪些 Agent 框架

可以这样回答：

除了 LangChain / LangGraph，我还了解一些不同定位的 Agent 框架：

- OpenAI Agents SDK：偏轻量，适合直接围绕 OpenAI 或兼容模型构建 tool calling、handoff、guardrail。
- AutoGen：偏多智能体协作，适合多 agent 对话、角色分工、代码执行类任务。
- CrewAI：更强调角色、任务、流程，适合业务流程型 multi-agent。
- Semantic Kernel：微软生态，适合和企业系统、插件、planner 结合。
- LlamaIndex：更偏数据和 RAG，但也有 agent workflow 能力。
- Pydantic AI：强调类型安全、依赖注入和结构化输出。
- Haystack：偏搜索、RAG、pipeline。

我会根据场景选择。这个项目有明确业务状态、复杂任务调度和数据库可观测性，所以 LangGraph 比较适合，因为它能把流程节点化。

## 10. LangChain 的 DeepAgent 是否了解

可以这样回答：

了解。Deep Agents 可以理解为基于 LangChain / LangGraph 构建的更高层 agent harness。它把一些复杂任务常用能力预置好了，比如 planning、subagents、文件系统、长期记忆、上下文管理、人类审批等。

它和我这个项目的思路有相似点：都不是只做一次 tool calling，而是要解决复杂任务的拆解、上下文增长、工具执行和过程恢复。

但我这个项目没有直接用 Deep Agents。原因是项目里已经有自己的业务状态，比如新闻草稿、待确认发布动作、用户权限、任务节点表和重规划日志。如果直接上 Deep Agents，还需要把它的文件系统、记忆、中间件体系和我们的业务数据库做适配。当前选择是用 LangGraph 底层能力自己实现 supervisor / worker，更贴合业务表结构。

## 11. LangChain 最新版本，以及怎么创建 Agent

可以这样回答：

截至 2026-06-03，我查到 PyPI 上 `langchain` 最新稳定版是 `1.3.4`，发布时间是 2026-06-02。这个版本信息要以 PyPI 为准，因为 LangChain 版本迭代比较快。

现在创建 Agent 的主流入口是 `create_agent`：

```python
from langchain.agents import create_agent

agent = create_agent(
    model="openai:gpt-5.4",
    tools=tools,
    system_prompt="You are a helpful assistant.",
)

result = agent.invoke({
    "messages": [{"role": "user", "content": "帮我总结今天的新闻"}]
})
```

如果要持久化多轮对话，需要加 checkpointer，并在调用时传入同一个 `thread_id`。

## 12. 创建 Agent 有哪些参数

可以这样回答：

常用参数包括：

- `model`：模型标识字符串或模型实例。
- `tools`：工具列表，可以是 Python callable、LangChain Tool 或结构化 tool。
- `system_prompt`：系统提示词。
- `middleware`：中间件列表，用来增强 agent loop。
- `response_format`：结构化输出 schema。
- `checkpointer`：短期会话状态持久化。
- `store`：跨线程或长期记忆存储。
- `context_schema`：运行时上下文类型，比如 user_id。
- `state_schema`：自定义状态字段。
- `name`：agent 名称，作为子图或多 agent 系统节点名时有用。

在本项目里没有直接使用 `create_agent`，而是用 `ChatOpenAI.bind_tools()` 加 ReActRuntime，以及 LangGraph 的 `StateGraph` 自定义 supervisor。这是因为我们需要更细粒度地控制 tool 权限、确认流程和数据库状态。

## 13. Agent 中间件

可以这样回答：

Agent 中间件就是插入 agent loop 的扩展点。它可以在模型调用前后、工具调用前后、上下文构建、错误重试、摘要压缩、权限过滤等环节做增强。

LangChain / Deep Agents 里常见中间件包括：

- retry middleware：模型或工具失败后重试。
- summarization middleware：上下文太长时摘要。
- filesystem middleware：给 agent 一个跨轮次工作区。
- memory middleware：加载长期记忆或项目知识。
- skills middleware：按需加载技能说明。
- human-in-the-loop middleware：关键动作前中断等待人工确认。

本项目虽然没有按 LangChain middleware 类实现，但有类似分层：`AgentMemoryManager` 负责摘要和用户画像，`ToolRegistry` 负责工具注册和权限过滤，`AgentActionService` 负责高风险动作确认，`PlanValidator` / `ReplanValidator` 负责计划校验。

## 14. FastAPI 怎么做权限验证，怎么做关联权限

可以这样回答：

项目里权限验证主要通过 FastAPI 的依赖注入实现。

登录后会生成 token 存到 `user_token` 表。接口请求时前端在 `Authorization` header 里带 `Bearer token`。后端的 `get_current_user` 从 header 取 token，查数据库，如果 token 不存在或过期，就抛 401；如果有效，就返回当前用户对象。

关联权限不是只验证“有没有登录”，还要验证资源归属。比如访问某个 agent session 时，会按 `user_id + session_id` 查询；获取草稿时，也会先查当前用户是否拥有这个会话；修改或删除新闻时，会按 `news_id + current_user.id` 查，查不到就返回“无权限或不存在”。

所以权限分两层：认证解决“你是谁”，资源关联校验解决“这个资源是不是你的”。

## 15. FastAPI 自定义数据类型

可以这样回答：

FastAPI 的请求和响应模型主要靠 Pydantic。项目里用 `BaseModel` 定义了很多自定义结构，比如 `AgentChatRequest`、`AgentChatResponse`、`AgentDraftPayload`、`PendingActionPayload`、`ComplexTaskPlan` 等。

这些模型的作用是：

- 自动校验请求字段。
- 生成接口文档。
- 统一响应结构。
- 把数据库对象转换成前端需要的字段。

比如 agent chat 请求里有 `session_id` 和 `message`，草稿 payload 里有 `draftId`、`version`、`title`、`content`、`categoryId`、`missingFields`。复杂任务计划也用 Pydantic 限定 task id、type、objective、dependencies、retryPolicy 等字段。

如果需要更强的自定义类型，可以用 Pydantic 的 validator / field_validator，或者定义自定义类型并实现校验逻辑。

## 16. FastAPI 如何定义全局异常捕获器

可以这样回答：

FastAPI 可以通过 `app.add_exception_handler(ExceptionType, handler)` 注册全局异常处理器。handler 是一个 async 函数，参数一般是 `Request` 和异常对象，返回 `JSONResponse`。

项目里定义了几类异常处理：

- `HTTPException`：返回业务指定状态码和 detail。
- `IntegrityError`：处理唯一键冲突、外键约束等数据库完整性问题。
- `SQLAlchemyError`：处理数据库操作异常。
- `Exception`：兜底处理其他异常。

统一返回格式是：

```json
{
  "code": 500,
  "message": "...",
  "data": null
}
```

开发环境下还会把错误类型、错误详情、traceback、请求路径放到 data 里，方便排查。

## 17. 怎么把异常捕获器注入到 FastAPI

可以这样回答：

项目里把异常注册封装成了 `register_exception_handler(app)`，在 `main.py` 创建 FastAPI 实例后直接调用：

```python
app = FastAPI()
register_exception_handler(app)
```

函数内部按“具体异常在前，父类异常在后”的顺序注册：

```python
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(IntegrityError, integrity_error_handler)
app.add_exception_handler(SQLAlchemyError, sqlalchemy_error_handler)
app.add_exception_handler(Exception, general_exception_handler)
```

这样所有路由抛出的这些异常都会走统一 JSON 响应。

## 18. 平时使用哪些 AI 工具：Codex / Claude Code，工作流怎样

可以这样回答：

我平时主要用 Codex 和 Claude Code 辅助开发，但不是直接让它们“盲写代码”。我的工作流一般是：

1. 先让 AI 阅读项目结构和关键文件，确认现有设计。
2. 对复杂需求先拆任务，明确数据表、接口、状态流和风险点。
3. 小步实现，每一步只改有限范围。
4. 改完后让 AI 跑单元测试、接口 smoke test 或静态检查。
5. 对涉及权限、删除、发布这种高风险逻辑，会额外让 AI 做 review。
6. 最后人工看 diff，重点看业务边界、异常处理和数据一致性。

这个项目里，AI 工具比较适合用来梳理 Agent 状态流、写 Pydantic schema、补回归脚本、检查权限遗漏。但核心设计，比如高风险动作必须 pending confirmation、草稿必须带 version、会话必须按 user_id 校验，是我自己先定边界，再让 AI 辅助实现。

## 19. 怎么使用 Skills，流程是什么，每个流程用什么命令

可以这样回答：

Skills 本质是把可复用的开发流程写成一个 `SKILL.md`，让 AI 在合适场景按固定步骤执行。它不是项目运行时依赖，而是开发侧提效工具。

典型流程是：

1. 创建 skill 目录，比如 `.claude/skills/api-review/` 或个人目录 `~/.claude/skills/api-review/`。
2. 编写 `SKILL.md`，顶部写 frontmatter，比如 `description`、`allowed-tools`、是否允许模型自动调用。
3. 在正文写清楚触发场景、步骤、检查清单、输出格式。
4. 在 Claude Code 里可以直接用 `/skill-name` 调用，也可以让模型根据 description 自动使用。
5. 如果 skill 需要模板、脚本、示例，可以放在同一目录下，让 `SKILL.md` 按需引用。

我会把重复性强的流程做成 skill，比如接口 review、权限检查、Agent 工具注册检查、复杂任务测试清单。这样可以减少每次重复 prompt，也能保证流程一致。

## 20. Brainstorm 类型 Skill 里有哪些命令，每个命令干什么

可以这样回答：

如果说的是 Superpowers 这类开发工作流，Brainstorm 类型 skill 的核心命令一般是 `/superpowers:brainstorm` 或 `/brainstorming`，作用是在写代码前先澄清需求、约束、方案和验收标准。

它通常会做几件事：

- 先问问题，不急着实现。
- 梳理目标用户、业务边界、技术约束。
- 给出多个设计方案和取舍。
- 形成设计说明或 spec。
- 在用户确认前不进入实现阶段。

在实际开发里，我会把 brainstorm 用在大改动前，比如这个项目里的复杂任务编排、草稿发布确认、历史会话恢复。如果只是修一个字段名或小 bug，就不需要完整 brainstorm，直接定位和修改更高效。

Superpowers 工作流里常见的后续命令还有：

- `writing-plans`：把确认后的设计转成可执行计划。
- `executing-plans`：按计划分步骤实现，并在关键节点验证。
- `systematic-debugging`：遇到 bug 或测试失败时先找根因再修。
- `test-driven-development`：按红绿重构节奏开发。
- `verification-before-completion`：结束前强制跑验证。
- `subagent-driven-development`：把独立任务拆给子 agent。
- `dispatching-parallel-agents`：多个互不依赖的问题并行分析。

## 21. 同一个会话里做大项目不行，怎么拆分

可以这样回答：

同一个会话做大项目最大的问题是上下文会膨胀，模型容易丢失早期约束，也容易把不同任务的状态混在一起。所以我会按“设计、计划、实现、验证、复盘”拆分。

具体做法：

1. 第一段会话只做需求澄清和架构设计，产出设计文档。
2. 第二段会话基于设计文档写实现计划，把任务拆成小模块。
3. 后续每个会话只执行一个相对独立的模块，比如会话持久化、草稿状态、pending action、LangGraph task run。
4. 每个模块结束都更新文档，记录改了哪些文件、接口契约、验证命令和遗留问题。
5. 新会话开始时只加载必要文档和相关文件，不把所有历史聊天塞进去。

这和本项目的 Agent 设计也一致：长上下文要摘要，复杂任务要拆节点，节点之间通过 artifacts 和状态表传递结果，而不是让一个上下文无限变长。

## 22. Super Power 这个 Skill 有什么意义

可以这样回答：

Superpowers 这类 skill 的意义不是让 AI 更“聪明”，而是给 AI 加开发流程约束。它把优秀工程师本来就会做的步骤固化下来：先 brainstorm，再写 plan，再实现，再测试，再 review。

它解决的问题是：

- 防止 AI 一上来就写代码，忽略需求边界。
- 防止大任务在一个上下文里越做越乱。
- 强制把设计、计划、实现、验证拆开。
- 遇到 bug 时要求先定位根因，而不是猜测式修改。
- 对大项目可以引入子 agent 和并行分析，降低主会话上下文压力。

结合本项目，我觉得它最有价值的地方在复杂 Agent 系统开发。比如设计 LangGraph supervisor 时，如果不先拆清楚状态表、节点状态机、失败重试、replan、artifact，就很容易写成一个不可维护的大函数。Superpowers 的价值就是把这些步骤流程化，让 AI 辅助开发更稳定。

## 项目回答速记版

- LangChain 不是我的数据库，生产持久化在业务层。
- 会话粒度是：`agent_session` 存会话，`agent_message` 存单条消息。
- 历史对话恢复靠 `session_id + user_id`，同时恢复摘要、最近消息、草稿和工具权限。
- 长上下文靠 summary + recent messages，不把完整历史每次都塞给模型。
- LangGraph 做复杂任务状态图，数据库记录 task run、task node、artifact、replan log。
- 高风险工具调用不是直接执行，而是 pending action + 用户确认。
- FastAPI 权限是 `Depends(get_current_user)`，资源权限靠 `user_id + resource_id` 查询。
- 全局异常处理通过 `register_exception_handler(app)` 注入。
- Skills 是开发流程工具，不是项目运行时依赖；价值是把 brainstorm、plan、execute、verify 流程固化。

## 参考链接

- LangChain Messages: https://docs.langchain.com/oss/python/langchain/messages
- LangChain Agents / create_agent: https://docs.langchain.com/oss/python/langchain/agents
- LangGraph Persistence / Time Travel: https://docs.langchain.com/oss/python/langgraph/persistence
- Deep Agents Overview: https://docs.langchain.com/oss/python/deepagents/overview
- PyPI langchain release history: https://pypi.org/project/langchain/
- Claude Code Skills: https://code.claude.com/docs/en/slash-commands
- Superpowers Brainstorm: https://www.claudepluginhub.com/commands/lunartech-x-superpowers/commands/brainstorm
