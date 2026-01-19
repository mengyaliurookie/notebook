## 目标与范围
- 做一个本地可运行的“简单博客”：首页文章列表、文章详情页、关于页、基础样式、404 页面
- 文章用 Markdown 文件维护（无需后台管理），支持标题/日期/摘要/slug 元信息

## 技术选型（按你的要求）
- 后端：FastAPI
- 模板：Jinja2（通过 Starlette 的 `Jinja2Templates`）
- 运行：Uvicorn
- Markdown 渲染：`markdown` Python 包
- 数据来源：`content/posts/*.md`

## 项目结构（将创建）
- `main.py`：FastAPI 应用入口、路由、模板/静态挂载
- `blog/`
  - `loader.py`：扫描 Markdown、解析元信息、渲染 HTML、按日期排序
  - `models.py`：文章数据结构（Pydantic/TypedDict 轻量定义）
- `templates/`
  - `base.html`、`index.html`、`post.html`、`about.html`、`404.html`
- `static/`
  - `styles.css`
- `content/posts/`：示例文章（2 篇）
- `requirements.txt`：fastapi、uvicorn、jinja2、markdown、pytest、httpx 等
- `tests/`：最小化测试

## 关键实现细节
- Markdown 文件格式：顶部可选元信息块（简单 key: value），例如：
  - `title:`、`date:`（YYYY-MM-DD）、`slug:`、`summary:`
  - 若缺省 slug 则由文件名推导
- 内容加载：
  - 启动时扫描并缓存文章列表
  - 开发模式下提供一个简单“按请求重载”的开关（用环境变量控制），避免复杂文件监听
- 路由：
  - `/`：首页文章列表
  - `/post/{slug}`：文章详情页
  - `/about`：关于页
  - 静态资源：`/static`
- 404：注册 FastAPI exception handler，渲染模板
- 安全：Markdown 渲染默认不启用会导致原始 HTML 直接执行的危险扩展；模板中只对渲染后的内容做受控输出

## 验证方式
- 用 pytest + FastAPI TestClient：
  - 首页 200 且包含示例文章标题
  - 文章页 200
  - 不存在的 slug 返回 404 且渲染 404 模板

## 交付物与使用方式
- 安装依赖：`pip install -r requirements.txt`
- 启动：`uvicorn main:app --reload`
- 新增文章：在 `content/posts` 新建 `*.md` 文件即可

如果你确认这个方案，我就开始在当前目录生成完整代码、样式与示例内容，并跑测试验证。