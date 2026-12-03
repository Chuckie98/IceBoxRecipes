"""用户认证接口：注册、登录、退出、获取当前用户。

前端是纯静态页面，通过 fetch 调用这里的 JSON 接口；登录态保存在
Flask session（httpOnly Cookie）中。
"""

import re
import sqlite3
import time
from collections import deque

from flask import Blueprint, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db

bp = Blueprint("auth", __name__, url_prefix="/api")

# 校验规则，与前端 static/js/main.js 中的 Validators 保持一致
USERNAME_RE = re.compile(r"^[A-Za-z0-9_\u4e00-\u9fff]{2,20}$")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
PASSWORD_MIN, PASSWORD_MAX = 8, 64

# 登录失败限流：同一 (IP, 账号) 在 LOGIN_WINDOW 秒内失败 LOGIN_MAX_FAILS 次后暂时拒绝登录。
# 只存在进程内存里，服务重启后清空。
LOGIN_MAX_FAILS = 5
LOGIN_WINDOW = 10 * 60
_login_failures = {}

# 账号不存在时也执行一次哈希校验，避免通过响应时间判断账号是否存在
_DUMMY_HASH = generate_password_hash("dummy-password")


def _text(value):
    """把表单字段规整为去掉首尾空白的字符串；非字符串一律返回空串。"""
    return value.strip() if isinstance(value, str) else ""


def _json_object():
    """读取 JSON 请求体；请求体缺失或不是 JSON 对象（例如数组）时返回空字典。"""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _password_valid(password):
    """密码需为 8~64 位，且同时包含字母和数字。"""
    if not isinstance(password, str) or not PASSWORD_MIN <= len(password) <= PASSWORD_MAX:
        return False
    has_letter = any(c.isascii() and c.isalpha() for c in password)
    has_digit = any(c.isascii() and c.isdigit() for c in password)
    return has_letter and has_digit


def public_user(user):
    """返回可以下发给前端的用户信息（不含密码哈希）。"""
    return {"id": user["id"], "username": user["username"], "email": user["email"]}


def current_user():
    """从 session 取当前登录用户；未登录或用户已不存在时返回 None。"""
    user_id = session.get("user_id")
    if user_id is None:
        return None
    return get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def _log_in(user):
    """写入登录态。先清空 session，避免会话固定攻击。"""
    session.clear()
    session["user_id"] = user["id"]
    # 标记为永久 session，有效期由 PERMANENT_SESSION_LIFETIME 决定（7 天）
    session.permanent = True


def _is_login_blocked(key):
    """判断是否触发登录限流；顺便清理时间窗口之外的旧记录。"""
    failures = _login_failures.get(key)
    if not failures:
        return False
    now = time.monotonic()
    while failures and now - failures[0] > LOGIN_WINDOW:
        failures.popleft()
    if not failures:
        _login_failures.pop(key, None)
        return False
    return len(failures) >= LOGIN_MAX_FAILS


def _record_login_failure(key):
    _login_failures.setdefault(key, deque()).append(time.monotonic())


# 需要读取 JSON 请求体的接口；退出接口没有请求体，不在此列
JSON_ONLY_ENDPOINTS = {"auth.register", "auth.login"}


@bp.before_request
def require_json_body():
    # 带请求体的接口只接受 JSON：浏览器的跨站表单发不出 application/json，
    # 配合 SameSite Cookie，可以防止 CSRF
    if request.endpoint in JSON_ONLY_ENDPOINTS and not request.is_json:
        return {"error": "请求格式错误：需要 JSON"}, 400
    return None


@bp.post("/register")
def register():
    data = _json_object()
    username = _text(data.get("username"))
    email = _text(data.get("email")).lower()
    password = data.get("password")

    # 逐项校验，返回第一条不通过的规则
    if not USERNAME_RE.match(username):
        return {"error": "用户名需为 2~20 个字符，只能包含字母、数字、下划线或中文", "field": "username"}, 400
    if len(email) > 254 or not EMAIL_RE.match(email):
        return {"error": "请输入有效的邮箱地址", "field": "email"}, 400
    if not _password_valid(password):
        return {"error": "密码需为 8~64 位，且同时包含字母和数字", "field": "password"}, 400

    db = get_db()
    existing = db.execute(
        "SELECT username, email FROM users WHERE username = ? OR email = ?",
        (username, email),
    ).fetchone()
    if existing is not None:
        # 先判断用户名冲突，再判断邮箱冲突
        if existing["username"].lower() == username.lower():
            return {"error": "该用户名已被注册", "field": "username"}, 409
        return {"error": "该邮箱已被注册", "field": "email"}, 409

    try:
        cursor = db.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            (username, email, generate_password_hash(password)),
        )
        db.commit()
    except sqlite3.IntegrityError:
        # 并发注册时的兜底：数据库唯一约束保证不会写入重复账号
        return {"error": "该用户名或邮箱已被注册"}, 409

    user = db.execute("SELECT * FROM users WHERE id = ?", (cursor.lastrowid,)).fetchone()
    _log_in(user)
    return {"user": public_user(user)}, 201


@bp.post("/login")
def login():
    data = _json_object()
    account = _text(data.get("account"))
    password = data.get("password")
    if not account or not isinstance(password, str) or not password:
        return {"error": "请输入账号和密码"}, 400

    limit_key = (request.remote_addr, account.lower())
    if _is_login_blocked(limit_key):
        return {"error": f"尝试次数过多，请 {LOGIN_WINDOW // 60} 分钟后再试"}, 429

    user = get_db().execute(
        "SELECT * FROM users WHERE username = ? OR email = ?", (account, account)
    ).fetchone()
    # 账号不存在时用假哈希校验一次，让两种失败情况的耗时接近
    password_ok = check_password_hash(user["password_hash"] if user else _DUMMY_HASH, password)
    if user is None or not password_ok:
        _record_login_failure(limit_key)
        return {"error": "账号或密码错误"}, 401

    _login_failures.pop(limit_key, None)
    _log_in(user)
    return {"user": public_user(user)}


@bp.post("/logout")
def logout():
    session.clear()
    return "", 204


@bp.get("/me")
def me():
    user = current_user()
    if user is None:
        return {"error": "未登录"}, 401
    return {"user": public_user(user)}
