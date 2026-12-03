"""食材接口：登记食材进冰箱、查看冰箱里的食材。

每个用户只能看到和登记自己的食材；登录态复用 auth 的 session。
"""

import math
import re
from datetime import date

from flask import Blueprint, request

from auth import current_user
from db import get_db

bp = Blueprint("foods", __name__, url_prefix="/api")

# 分类和单位是固定选项，与前端 static/js/main.js 的 FOOD_CATEGORIES、FOOD_UNITS 保持一致
CATEGORIES = ("蔬菜", "水果", "肉禽", "水产", "蛋奶", "豆制品", "熟食", "主食", "调味料", "饮品", "其他")
UNITS = ("个", "克", "公斤", "毫升", "升", "袋", "包", "盒", "瓶", "罐", "块", "把", "根", "片", "份")

# 校验规则，与前端 main.js 中的 Validators 保持一致
NAME_MAX, NOTES_MAX = 50, 200
QUANTITY_MAX = 9999
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")

# 列表和登记接口共用的字段：只取可以下发给前端的列
FOOD_COLUMNS = "id, name, category, quantity, unit, expires_on, notes, created_at"


def _text(value):
    """把表单字段规整为去掉首尾空白的字符串；非字符串一律返回空串。"""
    return value.strip() if isinstance(value, str) else ""


def _json_object():
    """读取 JSON 请求体；请求体不是 JSON 对象时返回 None。"""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def _quantity_valid(value):
    """数量需为大于 0、不超过 9999 的数字，最多两位小数。"""
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return 0 < value <= QUANTITY_MAX
    if isinstance(value, float):
        return math.isfinite(value) and 0 < value <= QUANTITY_MAX and round(value, 2) == value
    return False


def _parse_date(value):
    """解析 YYYY-MM-DD 格式的日期；格式不对或不是真实日期时返回 None。"""
    if not DATE_RE.match(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


# 需要读取 JSON 请求体的接口；列表接口是 GET，不在此列
JSON_ONLY_ENDPOINTS = {"foods.create_food"}


@bp.before_request
def require_json_body():
    # 带请求体的接口只接受 JSON：浏览器的跨站表单发不出 application/json，
    # 配合 SameSite Cookie，可以防止 CSRF
    if request.endpoint in JSON_ONLY_ENDPOINTS and not request.is_json:
        return {"error": "请求格式错误：需要 JSON"}, 400
    return None


@bp.post("/foods")
def create_food():
    user = current_user()
    if user is None:
        return {"error": "未登录"}, 401

    data = _json_object()
    if data is None:
        return {"error": "请求格式错误：需要 JSON 对象"}, 400

    name = _text(data.get("name"))
    category = data.get("category")
    quantity = data.get("quantity")
    unit = data.get("unit")
    expires_on = _text(data.get("expires_on"))
    notes = _text(data.get("notes"))

    # 逐项校验，返回第一条不通过的规则
    if not name:
        return {"error": "请输入食材名称", "field": "name"}, 400
    if len(name) > NAME_MAX or CONTROL_CHARS_RE.search(name):
        return {"error": f"食材名称不能超过 {NAME_MAX} 个字符，且不能包含换行等控制字符", "field": "name"}, 400
    if category not in CATEGORIES:
        return {"error": "请选择食材分类", "field": "category"}, 400
    if not _quantity_valid(quantity):
        return {"error": f"数量需为大于 0 且不超过 {QUANTITY_MAX} 的数字，最多两位小数", "field": "quantity"}, 400
    if unit not in UNITS:
        return {"error": "请选择数量单位", "field": "unit"}, 400
    expires = _parse_date(expires_on)
    if expires is None:
        return {"error": "到期日期格式错误，需为 YYYY-MM-DD 格式的有效日期", "field": "expires_on"}, 400
    if expires < date.today():
        return {"error": "到期日期不能早于今天", "field": "expires_on"}, 400
    if len(notes) > NOTES_MAX or CONTROL_CHARS_RE.search(notes):
        return {"error": f"备注不能超过 {NOTES_MAX} 个字符，且不能包含换行等控制字符", "field": "notes"}, 400

    db = get_db()
    cursor = db.execute(
        "INSERT INTO foods (user_id, name, category, quantity, unit, expires_on, notes) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (user["id"], name, category, quantity, unit, expires_on, notes),
    )
    db.commit()
    food = db.execute(f"SELECT {FOOD_COLUMNS} FROM foods WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return {"food": dict(food)}, 201


@bp.get("/foods")
def list_foods():
    user = current_user()
    if user is None:
        return {"error": "未登录"}, 401
    # 快到期的排在前面，同样到期日期的按登记先后排
    rows = get_db().execute(
        f"SELECT {FOOD_COLUMNS} FROM foods WHERE user_id = ? ORDER BY expires_on, id", (user["id"],)
    ).fetchall()
    return {"foods": [dict(row) for row in rows]}
