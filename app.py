"""Flask 应用：配置、接口蓝图注册、静态页面路由。"""

import os
import secrets
from datetime import timedelta
from pathlib import Path

from flask import Flask, request, send_from_directory
from werkzeug.exceptions import HTTPException

from auth import bp as auth_bp
from db import close_db, init_db
from foods import bp as foods_bp
from recipes import bp as recipes_bp

ROOT = Path(__file__).resolve().parent

# 页面路由 -> pages/ 目录下的静态 HTML 文件；新增页面时在这里加一行
PAGES = {
    "/": "index.html",
    "/login": "login.html",
    "/register": "register.html",
    "/fridge": "fridge.html",
    "/recipes": "recipes.html",
}


def _load_secret_key(instance_dir):
    """读取持久化的 secret_key；不存在时生成一个并写入文件。

    固定保存是为了重启服务后已登录用户的 session 仍然有效。
    instance/ 目录不纳入版本管理。
    """
    path = instance_dir / "secret_key"
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    key = secrets.token_hex(32)
    path.write_text(key, encoding="utf-8")
    return key


def create_app(instance_dir=None, config=None):
    """应用工厂。

    instance_dir: 存放运行时数据（数据库、密钥）的目录，默认是项目下的 instance/，
                  可用环境变量 ICEBOX_INSTANCE_DIR 覆盖；测试时传入临时目录。
    config:      额外的配置项，优先级最高。
    """
    if instance_dir is None:
        instance_dir = Path(os.environ.get("ICEBOX_INSTANCE_DIR", ROOT / "instance"))
    instance_dir.mkdir(parents=True, exist_ok=True)

    app = Flask(__name__, instance_path=str(instance_dir))
    app.config.update(
        DATABASE_PATH=str(instance_dir / "icebox.db"),
        SECRET_KEY=_load_secret_key(instance_dir),
        PERMANENT_SESSION_LIFETIME=timedelta(days=7),  # 登录态有效期 7 天
        SESSION_COOKIE_HTTPONLY=True,  # 页面脚本读不到 session Cookie，降低 XSS 的危害
        SESSION_COOKIE_SAMESITE="Lax",  # 跨站请求不带 Cookie，防止 CSRF
        # 线上走 HTTPS 时设为 True：设置环境变量 ICEBOX_ENV=production
        SESSION_COOKIE_SECURE=os.environ.get("ICEBOX_ENV") == "production",
        MAX_CONTENT_LENGTH=16 * 1024,  # 请求体上限 16KB
    )
    if config:
        app.config.update(config)

    app.teardown_appcontext(close_db)
    app.register_blueprint(auth_bp)
    app.register_blueprint(foods_bp)
    app.register_blueprint(recipes_bp)

    with app.app_context():
        init_db()

    @app.after_request
    def set_security_headers(response):
        # script-src 只允许同源脚本，所以页面里不要写内联 script，JS 全部放在 static/js/
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        return response

    # /api/ 下的 HTTP 错误统一返回 JSON，方便前端展示
    @app.errorhandler(HTTPException)
    def json_errors_for_api(exc):
        if request.path.startswith("/api/"):
            return {"error": exc.description}, exc.code
        return exc

    for route, filename in PAGES.items():
        # 用默认参数绑定 filename，避免闭包晚绑定
        app.add_url_rule(
            route,
            f"page_{filename}",
            lambda f=filename: send_from_directory(ROOT / "pages", f),
        )

    return app
