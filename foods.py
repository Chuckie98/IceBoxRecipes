"""食材接口：登记食材进冰箱、查看、修改和删除冰箱里的食材。

每个用户只能看到和操作自己的食材；登录态复用 auth 的 session。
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


def _clean_food_fields(data, creating):
    """校验并清洗食材字段。

    返回 (fields, None) 表示校验通过，fields 是允许写库的字段和清洗后的值；
    返回 (None, response) 表示校验失败，response 是要返回给前端的错误。

    creating=True：六个字段全部必填，到期日期不能早于今天（登记新食材的规则）。
    creating=False：只校验请求里给出的字段（未给出的不修改），到期日期允许早于
    今天——列表里允许存在已过期的食材，编辑时不应被迫改日期。
    """
    fields = {}

    if creating or "name" in data:
        name = _text(data.get("name"))
        if not name:
            return None, ({"error": "请输入食材名称", "field": "name"}, 400)
        if len(name) > NAME_MAX or CONTROL_CHARS_RE.search(name):
            return None, ({"error": f"食材名称不能超过 {NAME_MAX} 个字符，且不能包含换行等控制字符", "field": "name"}, 400)
        fields["name"] = name

    if creating or "category" in data:
        category = data.get("category")
        if category not in CATEGORIES:
            return None, ({"error": "请选择食材分类", "field": "category"}, 400)
        fields["category"] = category

    if creating or "quantity" in data:
        quantity = data.get("quantity")
        if not _quantity_valid(quantity):
            return None, ({"error": f"数量需为大于 0 且不超过 {QUANTITY_MAX} 的数字，最多两位小数", "field": "quantity"}, 400)
        fields["quantity"] = quantity

    if creating or "unit" in data:
        unit = data.get("unit")
        if unit not in UNITS:
            return None, ({"error": "请选择数量单位", "field": "unit"}, 400)
        fields["unit"] = unit

    if creating or "expires_on" in data:
        expires_on = _text(data.get("expires_on"))
        expires = _parse_date(expires_on)
        if expires is None:
            return None, ({"error": "到期日期格式错误，需为 YYYY-MM-DD 格式的有效日期", "field": "expires_on"}, 400)
        if creating and expires < date.today():
            return None, ({"error": "到期日期不能早于今天", "field": "expires_on"}, 400)
        fields["expires_on"] = expires_on

    if creating or "notes" in data:
        notes = _text(data.get("notes"))
        if len(notes) > NOTES_MAX or CONTROL_CHARS_RE.search(notes):
            return None, ({"error": f"备注不能超过 {NOTES_MAX} 个字符，且不能包含换行等控制字符", "field": "notes"}, 400)
        fields["notes"] = notes

    return fields, None


# 需要读取 JSON 请求体的接口；列表接口是 GET，不在此列
JSON_ONLY_ENDPOINTS = {"foods.create_food", "foods.update_food"}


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

    fields, error = _clean_food_fields(data, creating=True)
    if error is not None:
        return error

    db = get_db()
    columns = ", ".join(fields)
    placeholders = ", ".join("?" for _ in fields)
    cursor = db.execute(
        f"INSERT INTO foods (user_id, {columns}) VALUES (?, {placeholders})",
        (user["id"], *fields.values()),
    )
    db.commit()
    food = db.execute(f"SELECT {FOOD_COLUMNS} FROM foods WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return {"food": dict(food)}, 201


@bp.patch("/foods/<int:food_id>")
def update_food(food_id):
    user = current_user()
    if user is None:
        return {"error": "未登录"}, 401

    data = _json_object()
    if data is None:
        return {"error": "请求格式错误：需要 JSON 对象"}, 400

    # 部分更新：只改请求里给出的字段，规则见 _clean_food_fields
    fields, error = _clean_food_fields(data, creating=False)
    if error is not None:
        return error
    if not fields:
        return {"error": "请求里没有可修改的字段"}, 400

    db = get_db()
    # SET 部分的列名来自 _clean_food_fields 的字段白名单，值全部走参数绑定
    set_clause = ", ".join(f"{column} = ?" for column in fields)
    # WHERE 带上 user_id：别人的食材和不存在的一样按 404 处理，不暴露存在性
    cursor = db.execute(
        f"UPDATE foods SET {set_clause} WHERE id = ? AND user_id = ?",
        (*fields.values(), food_id, user["id"]),
    )
    if cursor.rowcount == 0:
        return {"error": "食材不存在或已被删除"}, 404
    db.commit()
    food = db.execute(f"SELECT {FOOD_COLUMNS} FROM foods WHERE id = ?", (food_id,)).fetchone()
    return {"food": dict(food)}


@bp.delete("/foods/<int:food_id>")
def delete_food(food_id):
    user = current_user()
    if user is None:
        return {"error": "未登录"}, 401

    db = get_db()
    # WHERE 带上 user_id：别人的食材和不存在的一样按 404 处理，不暴露存在性
    cursor = db.execute("DELETE FROM foods WHERE id = ? AND user_id = ?", (food_id, user["id"]))
    if cursor.rowcount == 0:
        return {"error": "食材不存在或已被删除"}, 404
    db.commit()
    # 204 No Content：删除成功没有需要返回的内容
    return "", 204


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
