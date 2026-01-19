# 项目代码结构说明（FastAPI 简单博客）

本文档解释本项目的目录结构、各文件职责、它们之间的调用关系，并补充 FastAPI / Starlette / SQLAlchemy 的关键原理（简化版）。

---

## 目录结构总览

- `main.py`：应用入口（创建 FastAPI app、路由、模板渲染、会话、启动初始化）
- `requirements.txt`：依赖列表
- `blog/`：业务与基础设施代码（数据库、仓储、解析、安全）
- `templates/`：Jinja2 模板（页面）
- `static/`：静态资源（CSS）
- `content/posts/`：Markdown 示例文章（用于首次导入/内容样例）
- `tests/`：pytest 用例
- `blog.db`：默认 SQLite 数据库文件（运行后生成/更新）

---

## 各模块职责与相互关系

### 1) Web 组装层：`main.py`

`main.py` 是“组装层/入口层”，把数据库、模板、安全与路由拼起来。

关键点：

- `create_app(database_url=None, secret_key=None)`：创建 FastAPI 实例，并把数据库 engine/session、会话中间件、静态目录挂载、异常处理、路由注册等全部组装好。
- `render(request, template_name, context, status_code=200)`：统一模板渲染入口，额外注入：
  - `current_user`：根据 `request.session["user_id"]` 从数据库查到当前用户（若已登录）
  - `csrf_token`：每个会话自动生成并注入，用于表单 POST 防 CSRF
- `startup` 事件：
  - 调用 `init_db(engine)` 建表
  - 若数据库里还没有文章，则读取 `content/posts/*.md` 并导入到数据库（首次初始化用）
- 路由（部分）：
  - `/`：首页文章列表（数据库驱动）
  - `/post/{slug}`：文章详情（数据库驱动）
  - `/register`、`/login`、`/logout`：注册/登录/退出（会话 Cookie）
  - `/admin/new`：登录后可写文章（表单提交写入数据库）

它依赖的内部模块主要包括：

- `blog/db.py`：提供数据库连接与 Session 创建方式
- `blog/db_models.py`：定义 ORM 模型与建表逻辑
- `blog/repository.py`：封装“读写数据库”的仓储函数（路由层不直接写 SQL）
- `blog/security.py`：密码哈希与 CSRF token 相关工具
- `blog/loader.py`：用于首次导入示例 Markdown（以及提供 slug/summary 等工具函数）

### 2) 数据库连接与会话：`blog/db.py`

这个文件只负责“如何连数据库、如何创建 Session”：

- `get_database_url()`：读取环境变量 `BLOG_DATABASE_URL`，默认 `sqlite:///./blog.db`
- `make_session_maker(database_url)`：创建 SQLAlchemy `engine` 和 `sessionmaker`
- `get_db(session_local)`：生成器形式的 Session 依赖；在路由调用完后自动 `close()`

### 3) ORM 模型：`blog/db_models.py`

把数据库表映射成 Python 类（SQLAlchemy ORM）：

- `User`：用户表（用户名唯一、保存密码哈希）
- `BlogPost`：文章表（title/slug/summary/content_md/content_html 等字段）
- `init_db(engine)`：`Base.metadata.create_all(...)`，启动时建表

### 4) 仓储层（Repository）：`blog/repository.py`

仓储层把“对数据库的操作”封装成函数，让 `main.py` 的路由逻辑更清晰：

文章相关：

- `list_posts(db)`：按时间倒序取文章列表，返回 `PostSummary`（给首页用）
- `get_post(db, slug)`：按 slug 取文章详情，返回 `Post`（给详情页用）
- `create_post(db, ...)`：创建文章，处理：
  - slug 唯一化（冲突会自动加 `-2/-3/...`）
  - summary 缺省推断
  - Markdown 渲染为 HTML（写入 `content_html`）

用户相关：

- `create_user(db, username, password)`：注册，写入密码哈希
- `authenticate_user(db, username, password)`：登录验证（哈希校验）
- `get_user_by_id/get_user_by_username`：查用户

它复用了 `blog/loader.py` 的工具函数 `slugify` / `infer_summary` 来避免重复实现。

### 5) 安全相关：`blog/security.py`

两类能力：

密码：

- `hash_password` / `verify_password`：通过 `passlib[bcrypt]` 进行密码哈希/校验（不会把明文密码存入数据库）

CSRF：

- `ensure_csrf_token(session)`：确保当前 session 有一个随机 token
- `validate_csrf_token(session, token)`：对比表单提交 token 与 session 内 token

说明：项目采用“基于 Cookie 的 Session + CSRF token”的传统 Web 模式（更适合模板站点）。

### 6) 视图数据结构：`blog/models.py`

用 Pydantic 定义“页面渲染用的数据结构”，与数据库 ORM 模型分离：

- `PostSummary`：列表页用（title/slug/date/summary）
- `Post`：详情页用（额外包含 `html`）

这样做的好处是：

- ORM 模型字段变动时，不会直接影响模板层
- 可以对模板层暴露更“干净”的字段集合

### 7) Markdown 解析与首次导入：`blog/loader.py`

这个文件目前主要用于“首次初始化导入示例文章”，以及提供一些通用工具函数：

- `load_source_posts(content_dir)`：扫描 `content/posts/*.md`，解析 front matter（`--- ... ---`），得到标题、日期、slug、摘要与正文
- `slugify` / `infer_summary` / `parse_front_matter` / `parse_date`：通用文本处理工具

历史遗留：文件里还保留了 `BlogRepository`（文件驱动版本的读写），但当前主流程已改为数据库驱动。

### 8) 模板与静态资源：`templates/` + `static/`

模板（Jinja2）：

- `templates/base.html`：布局模板（导航栏、页脚），根据 `current_user` 判断显示：
  - 未登录：登录/注册
  - 已登录：写文章、用户名、退出按钮（退出为 POST 且携带 CSRF）
- `templates/index.html`：文章列表页（渲染 `posts`）
- `templates/post.html`：文章详情页（渲染 `post`，并输出 `post.html`）
- `templates/login.html`、`templates/register.html`：登录/注册表单页
- `templates/new_post.html`：写文章表单页
- `templates/404.html`：404 页面

静态资源：

- `static/styles.css`：站点样式（布局、卡片、表单、导航等）

### 9) 测试：`tests/`

- `tests/test_loader.py`：验证 slugify/front matter/date/summary 等工具函数行为
- `tests/test_app.py`：端到端流程测试：
  - 首页/详情/404
  - 注册 + 登录态 + 发文 + 跳转详情的完整链路
- `tests/conftest.py`：把项目根目录加入 `sys.path`，并固定 anyio 后端为 `asyncio`

---

## 运行时调用链（两个例子）

### 例 1：访问首页 `GET /`

1. Uvicorn 接收请求并以 ASGI 协议调用 FastAPI 应用
2. FastAPI 匹配路由到 `index(...)`
3. `Depends(db_dep)` 创建一个数据库 Session（来自 `blog/db.py`）
4. `repository.list_posts(db)` 查询文章列表并返回 `PostSummary[]`
5. `render(...)` 注入 `current_user` 与 `csrf_token`，交给 Jinja2 渲染 `templates/index.html`
6. 返回 `HTMLResponse`

### 例 2：写文章 `POST /admin/new`

1. SessionMiddleware 从 Cookie 里解析 session（拿到 `user_id` 与 `csrf_token`）
2. 路由函数检查已登录（`request.session["user_id"]`）
3. 校验 CSRF token（表单字段 vs session 内）
4. `repository.create_post(db, ...)`：
   - 生成并确保 slug 唯一
   - 渲染 Markdown 为 HTML
   - 写入数据库并提交事务
5. 返回 303 重定向到 `/post/{slug}`，浏览器再发 GET 展示详情页

---

## 框架原理（简化版）

### FastAPI / Starlette / Uvicorn 的关系

- **Uvicorn**：ASGI 服务器，负责网络层（监听端口、收发 HTTP），把请求交给 ASGI app。
- **FastAPI**：Web 框架，负责“路由匹配、参数解析、依赖注入、校验与响应组装”等。
- **Starlette**：FastAPI 的底座，提供中间件、Request/Response、模板适配、异常处理等基础能力。

你在项目里直接用到的 Starlette 组件包括：

- `SessionMiddleware`：基于签名 Cookie 的会话机制
- `Jinja2Templates`：Jinja2 模板渲染适配

### Depends（依赖注入）在做什么

`Depends` 让你把“创建数据库 Session”这种横切逻辑，从每个路由里抽离出去。

- FastAPI 在执行路由函数前，会先执行依赖函数（本项目中是 `db_dep()`）
- 依赖函数通过 `yield` 提供资源（一个 Session）
- 请求结束后，FastAPI 会让生成器继续执行清理逻辑（`finally: db.close()`）

### SQLAlchemy Session 与事务（概念）

- `engine`：数据库连接与 SQL 执行的底层入口
- `Session`：一次工作单元（Unit of Work）
  - 负责把查询/新增/修改集中在一起
  - `commit()` 提交事务，`rollback()` 回滚（本项目中由各 repository 函数自行 commit）

### 模板站点的登录态与 CSRF

本项目属于“服务端渲染（SSR）+ Cookie Session”模式：

- 登录成功后把 `user_id` 写入 `request.session`
- 后续请求都带 Cookie，SessionMiddleware 自动解码 session
- 对所有会改变状态的 POST 表单，要求携带 `csrf_token` 并与 session 内 token 比对，抵御跨站请求伪造

---

## 你可以从哪里开始改造/扩展

- 想做“文章归属到用户/权限控制”：扩展 `BlogPost` 增加 `author_id` 外键，并在 `/admin/new` 写入作者；列表/编辑/删除时做权限判断。
- 想做“管理后台”：新增 `/admin/posts` 列表、编辑、删除等路由与模板。
- 想做“API + 前端分离”：把模板页替换成 JSON API，前端用 React/Vue/… 消费即可。

