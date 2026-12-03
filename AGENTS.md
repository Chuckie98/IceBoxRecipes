# AGENTS.md

IceBox 冰箱菜谱网站项目的工作区说明。ZCode 在本工作区每次会话都会自动加载本文件。

## 项目说明

- 这是 **IceBox 冰箱菜谱**网站：提醒用户冰箱食材的保质期、剩余食材情况，并按剩余食材推荐菜谱。
- 已完成：用户注册、登录、退出。其余功能（食材管理、到期提醒、菜谱推荐）待开发。

## 语言

- 所有回复使用中文。
- 代码注释使用中文。

## 文件命名

- 文件命名使用下划线加连字符。Python 文件名只能用下划线（带连字符的模块无法 import）。

## 版本管理

- 每次新代码修改都要重新提交一个新的 commit 节点，并同步到 GitHub：每完成一处新的代码修改就单独提交一次（新建提交，不要用 amend 并入上一次的提交），提交后立即 push 到 `main`，保持远程与本地同步。
- 远程仓库：`https://github.com/Chuckie98/IceBoxRecipes.git`（`origin`），默认分支 `main`。
- 提交身份（`user.name` / `user.email`）配置在本仓库的本地 git config 中；本机没有全局配置。

## Bug 管理

- 测试过程中发现 bug 必须先提单，单子记录在仓库根目录的 `BUGS.md` 中（字段和状态取值见该文件）。
- 单号格式为 `Ice-xx`：序号从 `01` 开始递增、两位补零（`Ice-01`、`Ice-02`……），不跳号、不复用。
- 修复 bug 的代码提交，commit message 第一行必须以单号开头，格式 `Ice-01: 修复xxx`；同一个 bug 的多次提交使用同一单号。
- 修复后在 `BUGS.md` 中把该单状态改为「已修复」，与修复代码放在同一次提交；验证通过后改为「已验证」。功能开发的提交不需要单号。

## 技术栈

- 后端：Python + Flask + SQLite（标准库 `sqlite3`），只提供 JSON 接口（`/api/`），不渲染模板。
- 前端：纯 HTML / CSS / JS 静态页面，通过 `fetch` 调用接口。
- 登录态：Flask session（httpOnly Cookie），有效期 7 天。

## 目录结构

- `run.py`：开发服务器入口
- `app.py`：应用工厂 `create_app()`——配置、安全响应头、页面路由（`PAGES`）
- `auth.py`：认证接口 `/api/register`、`/api/login`、`/api/logout`、`/api/me`
- `db.py`：SQLite 连接与表结构（`SCHEMA`）
- `pages/`：静态 HTML 页面；`static/css/`、`static/js/`：样式与脚本（页面脚本与页面同名）
- `tests/`：unittest 集成测试
- `instance/`：运行时数据（数据库、密钥），不纳入版本管理
- `.venv/`：Python 虚拟环境，不纳入版本管理

## 常用命令（在项目根目录执行）

- 安装依赖：`python -m venv .venv`，然后 `.venv/Scripts/python -m pip install -r requirements.txt`
- 启动开发服务器：`.venv/Scripts/python run.py`，访问 http://127.0.0.1:5000（PowerShell 下路径写成 `.venv\Scripts\python`）
- 运行测试：`.venv/Scripts/python -m unittest discover -s tests`

## 开发约定

- 前后端分离：后端只提供 JSON 接口，页面是 `pages/` 下的静态 HTML；新增页面时在 `app.py` 的 `PAGES` 里加一行路由。
- 接口出错统一返回 `{"error": "中文提示", "field": "字段名"}`（`field` 可选）；前端 `static/js/main.js` 的 `API.request` 会把它转成带 `status`、`field` 的 `Error`。
- 表单校验规则前后端各一份，必须保持一致：后端在 `auth.py`，前端在 `main.js` 的 `Validators`。
- 需要登录的接口用 `auth.current_user()` 取当前用户，返回 `None` 表示未登录；需要登录的页面在页面脚本里调用 `API.me()`，未登录（`status === 401`）时跳转 `/login?next=<当前路径>`。
- 读取请求体的 POST 接口必须只接受 JSON（防 CSRF）：认证接口通过 `auth.py` 的 `JSON_ONLY_ENDPOINTS` 控制，新增其他模块的接口时要照此处理。
- 页面里不要写内联 `<script>`：响应头 CSP 规定 `script-src 'self'`。
